"""조향 제어기(EPS) — 실습 ① 4단계.

ADS의 조향 명령과 ESC의 차속을 받아, 운전대를 목표각으로 따라 돌리고
상태 메시지(EPS_STEER_STATUS)를 20ms마다 보낸다.
규칙은 docs/eps-spec.md의 EPS-01 ~ EPS-10 (해피 케이스).

각도와 차속은 버스에 실리는 raw 정수 그대로 계산한다 (factor를 곱해 소수로 바꾸지 않는다).
  각도 raw 1 = 0.1도   (30.0도 = 300)
  차속 raw 1 = 0.01km/h (40km/h = 4000)
소수 계산의 오차가 없고 값을 == 로 정확히 비교할 수 있다. 사람이 보는 출력만 도·km/h로 바꾼다.

실행: uv run python lab1/ecu_sim/eps.py   (Ctrl+C로 종료)
"""

import time
from dataclasses import dataclass
from pathlib import Path

import can
import cantools

# ── 설정 ──────────────────────────────────────────────────────────────
CHANNEL = "239.74.163.2"  # 가상 버스 주소 (IPv4)
DBC_PATH = Path(__file__).resolve().parents[2] / "dbc" / "steering.dbc"

PERIOD_MS = 20                 # 제어 주기 = 상태 메시지 주기 (EPS-08)
PERIOD_S = PERIOD_MS / 1000

ANGLE_RAW_PER_DEG = 10         # 각도 raw 10 = 1도 (DBC의 factor 0.1)
SPEED_RAW_PER_KPH = 100        # 차속 raw 100 = 1km/h (DBC의 factor 0.01)

MAX_RATE_DEG_PER_S = 100       # 운전대가 움직이는 최대 속도 (EPS-06)
# 한 주기에 움직일 수 있는 최대 각도(raw). 100도/초 × 20ms = 2도 = raw 20
MAX_STEP_RAW = MAX_RATE_DEG_PER_S * ANGLE_RAW_PER_DEG * PERIOD_MS // 1000


# ── 상태 ──────────────────────────────────────────────────────────────
@dataclass
class Request:
    """ADS·ESC에게서 마지막으로 받은 값(raw). 새 메시지가 오면 덮어쓴다."""
    steer_enable: int = 0           # ADS_STEER_CMD.STEER_ENABLE
    steer_angle_req_raw: int = 0    # ADS_STEER_CMD.STEER_ANGLE_REQ (0.1도 단위)
    vehicle_speed_raw: int = 0      # ESC_VEHICLE_SPEED.VEHICLE_SPEED (0.01km/h 단위, EPS-10: 저장만)


@dataclass
class EpsState:
    """EPS 내부 상태(raw). 상태 메시지로 내보내는 값들. 초기값이 곧 EPS-01."""
    active: int = 0            # EPS_ACTIVE
    angle_cmd_raw: int = 0     # EPS_ANGLE_CMD (목표각, 0.1도 단위)
    angle_act_raw: int = 0     # EPS_ANGLE_ACT (현재각, 0.1도 단위)
    counter: int = 0           # EPS_COUNTER


# ── 계산 ──────────────────────────────────────────────────────────────
def step(state: EpsState, request: Request) -> None:
    """한 주기(20ms) 동안의 판단. state를 고친다. 각도는 모두 raw(0.1도 단위) 정수다.

    EPS-02 STEER_ENABLE이 1이면 제어 중 (active = 1)
    EPS-03 STEER_ENABLE이 0이면 제어 중이 아님 (active = 0)
    EPS-04 제어 중: 목표각 = STEER_ANGLE_REQ
    EPS-05 제어 중이 아님: 목표각 = 0
    EPS-06 제어 중: 현재각을 목표각 쪽으로 최대 MAX_STEP_RAW만큼 이동, 차이가 더 작으면 목표각에 맞춤
    EPS-07 제어 중이 아님: 현재각 유지
    """
    # EPS-02, EPS-03: 제어 여부는 ADS의 STEER_ENABLE을 그대로 따른다
    state.active = 1 if request.steer_enable == 1 else 0

    if state.active:
        # EPS-04: 목표각 = 요청각
        state.angle_cmd_raw = request.steer_angle_req_raw

        # EPS-06: 현재각을 목표각 쪽으로 한 주기에 최대 MAX_STEP_RAW(2도)만큼 움직인다
        diff = state.angle_cmd_raw - state.angle_act_raw
        if abs(diff) <= MAX_STEP_RAW:
            state.angle_act_raw = state.angle_cmd_raw      # 남은 차이가 작으면 목표각에 맞춘다
        elif diff > 0:
            state.angle_act_raw += MAX_STEP_RAW            # 목표가 더 크면(왼쪽) 2도 증가
        else:
            state.angle_act_raw -= MAX_STEP_RAW            # 목표가 더 작으면(오른쪽) 2도 감소
    else:
        # EPS-07: 현재각은 그대로 둔다 (아무것도 하지 않음)
        # EPS-05: 받아들인 목표가 없으므로 목표각은 0 (의미 없는 값. 유효 여부는 active로 판단)
        state.angle_cmd_raw = 0


def deg(angle_raw: int) -> float:
    """화면 출력용: 각도 raw → 도."""
    return angle_raw / ANGLE_RAW_PER_DEG


# ── 버스 입출력 ──────────────────────────────────────────────────────
def main() -> None:
    db = cantools.database.load_file(DBC_PATH)
    cmd_msg = db.get_message_by_name("ADS_STEER_CMD")
    speed_msg = db.get_message_by_name("ESC_VEHICLE_SPEED")
    status_msg = db.get_message_by_name("EPS_STEER_STATUS")

    request = Request()
    state = EpsState()

    def on_message(msg: can.Message) -> None:
        """받은 메시지를 raw 값으로 해석해 최신 요청으로 저장한다. 모르는 ID는 무시한다."""
        if msg.arbitration_id == cmd_msg.frame_id:
            values = cmd_msg.decode(msg.data, scaling=False)   # scaling=False: factor를 적용하지 않은 raw
            request.steer_enable = values["STEER_ENABLE"]
            request.steer_angle_req_raw = values["STEER_ANGLE_REQ"]
        elif msg.arbitration_id == speed_msg.frame_id:
            request.vehicle_speed_raw = speed_msg.decode(msg.data, scaling=False)["VEHICLE_SPEED"]

    def send_status() -> None:
        """현재 상태를 EPS_STEER_STATUS로 보내고 카운터를 올린다 (EPS-08, EPS-09)."""
        data = status_msg.encode({
            "EPS_ACTIVE": state.active,
            "EPS_CMD_TIMEOUT": 0,   # 6단계에서 사용
            "EPS_FAULT": 0,         # 6단계에서 사용
            "EPS_ANGLE_CMD": state.angle_cmd_raw,
            "EPS_ANGLE_ACT": state.angle_act_raw,
            "EPS_COUNTER": state.counter,
        }, scaling=False)
        bus.send(can.Message(arbitration_id=status_msg.frame_id, data=data, is_extended_id=False))
        state.counter = (state.counter + 1) % 16

    with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
        print(f"EPS 시작 (주기 {PERIOD_MS}ms, 최대 {MAX_RATE_DEG_PER_S}도/초). Ctrl+C로 종료")
        last_shown = None
        next_tick = time.monotonic()

        try:
            while True:
                next_tick += PERIOD_S

                # 1. 받기: 다음 주기 시각까지 오는 메시지를 모두 처리한다
                while (remaining := next_tick - time.monotonic()) > 0:
                    msg = bus.recv(timeout=remaining)
                    if msg is None:
                        break
                    on_message(msg)

                # 2. 계산
                step(state, request)

                # 3. 보내기
                send_status()

                # 요청이나 상태가 바뀌었을 때만 한 줄 출력 (자세한 관찰은 cantools monitor로)
                shown = (request.steer_enable, request.steer_angle_req_raw, request.vehicle_speed_raw,
                         state.active, state.angle_cmd_raw, state.angle_act_raw == state.angle_cmd_raw)
                if shown != last_shown:
                    print(f"active={state.active}  목표각={deg(state.angle_cmd_raw):7.1f}  현재각={deg(state.angle_act_raw):7.1f}"
                          f"  (요청: enable={request.steer_enable}, 각도={deg(request.steer_angle_req_raw):.1f},"
                          f" 차속={request.vehicle_speed_raw / SPEED_RAW_PER_KPH:.1f})")
                    last_shown = shown
        except KeyboardInterrupt:
            print("\nEPS 종료")


if __name__ == "__main__":
    main()
