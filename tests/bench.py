"""시험 도구 — 시험기(ADS·ESC 역할 + 판정용 기록)와 공통 판정 기준.

시험 항목(test_*.py)은 이 파일의 Bench를 써서 메시지를 넣고, 받은 상태 메시지를 판정한다.
각도·차속은 제어기와 같이 raw 정수로 다룬다 (각도 raw 1 = 0.1도, 차속 raw 1 = 0.01km/h).
"""

import threading
import time
from dataclasses import dataclass
from pathlib import Path

import can
import cantools

ROOT = Path(__file__).resolve().parents[1]
DBC_PATH = ROOT / "dbc" / "steering.dbc"

# ── 버스 설정 (실습 ③에서는 여기만 바꾼다) ────────────────────────────
BUS_CONFIG = {"interface": "udp_multicast", "channel": "239.74.163.2"}

# ── 공통 판정 기준 (시험 명세의 CRIT-01 ~ CRIT-07) ────────────────────
# 목표각은 raw 정수라 == 로 정확히 비교한다. 현재각은 act_matches()로 판정한다
ACT_TOL_RAW = 1                  # CRIT-01 현재각의 허용 오차 ± 0.1도 (EPS-13)
PERIOD_S = 0.020                 # 모든 메시지의 주기 (DBC의 GenMsgCycleTime)
RESPONSE_TIME_S = 0.040          # CRIT-02 응답 시간 (EPS-11)
ARRIVAL_MARGIN_S = 0.060         # CRIT-03 현재각 도착 여유 (응답 시간 40ms + 한 주기 20ms)
MAX_STEP_RAW = 20                # 한 주기 최대 이동량 2도 (EPS-06). CRIT-03의 제한 시간 계산에 쓴다
STEP_LIMIT_RAW = MAX_STEP_RAW + 2 * ACT_TOL_RAW   # CRIT-04 이웃한 두 현재각의 차이 한계 2.2도 (양 끝의 허용 오차 포함)
PERIOD_AVG_TOL_S = 0.001         # CRIT-05 1초 평균 간격 20 ± 1ms (EPS-12)
PERIOD_MIN_S, PERIOD_MAX_S = 0.010, 0.030   # CRIT-05 각 간격 10 ~ 30ms (EPS-12)
RX_GAP_LIMIT_S = PERIOD_MAX_S    # CRIT-06 수신 끊김 없음: 30ms 넘게 조용하면 끊긴 것 (EPS-12)


def raw_angle(deg: float) -> int:
    """도 → 각도 raw (0.1도 단위). 시험 항목에서 사람이 읽기 쉬운 값으로 쓰기 위한 변환."""
    return round(deg * 10)


def raw_speed(kph: float) -> int:
    """km/h → 차속 raw (0.01km/h 단위)."""
    return round(kph * 100)


def act_matches(act_raw: int, target_raw: int) -> bool:
    """CRIT-01: 현재각이 기대한 각도와 허용 오차 안에서 일치하는가."""
    return abs(act_raw - target_raw) <= ACT_TOL_RAW


def arrival_limit_s(move_raw: int) -> float:
    """CRIT-03: 현재각이 move_raw만큼 움직여 도착하기까지의 제한 시간."""
    cycles = -(-abs(move_raw) // MAX_STEP_RAW)      # 올림 나눗셈
    return cycles * PERIOD_S + ARRIVAL_MARGIN_S


@dataclass(frozen=True)
class Status:
    """받은 EPS_STEER_STATUS 하나. t는 받은 시각(time.monotonic), 나머지는 raw 값."""
    t: float
    active: int
    cmd_timeout: int
    fault: int
    angle_cmd_raw: int
    angle_act_raw: int
    counter: int


@dataclass(frozen=True)
class Observation:
    """observe()의 결과. 관찰 구간에 받은 상태 메시지와, 그 구간에서 가장 길게 조용했던 시간."""
    statuses: list[Status]
    longest_gap_s: float      # CRIT-06 판정용. 구간 시작 → 첫 메시지, 마지막 메시지 → 구간 끝도 포함


class Bench:
    """시험기. 버스에 붙어 상태 메시지를 기록하고, 요청하면 ADS·ESC 메시지를 주기적으로 보낸다."""

    def __init__(self) -> None:
        db = cantools.database.load_file(DBC_PATH)
        self._cmd = db.get_message_by_name("ADS_STEER_CMD")
        self._speed = db.get_message_by_name("ESC_VEHICLE_SPEED")
        self._status = db.get_message_by_name("EPS_STEER_STATUS")
        self._bus = can.Bus(**BUS_CONFIG)

        self._lock = threading.Lock()
        self._statuses: list[Status] = []
        self._values = {"enable": 0, "angle_raw": 0, "speed_raw": 0}
        self._counter = 0
        self._changed = threading.Event()     # 값이 바뀌어 아직 전송되지 않았음
        self._sent_change_at: float | None = None

        self._running = True
        self._sending = False
        self._rx = threading.Thread(target=self._rx_loop, daemon=True)
        self._tx = threading.Thread(target=self._tx_loop, daemon=True)
        self._rx.start()
        self._tx.start()

    # ── 받기: EPS_STEER_STATUS를 받은 시각과 함께 모두 기록 (PRE-02) ──
    def _rx_loop(self) -> None:
        while self._running:
            msg = self._bus.recv(timeout=0.05)
            if msg is None or msg.arbitration_id != self._status.frame_id:
                continue
            t = time.monotonic()
            v = self._status.decode(msg.data, scaling=False)
            status = Status(t, v["EPS_ACTIVE"], v["EPS_CMD_TIMEOUT"], v["EPS_FAULT"],
                            v["EPS_ANGLE_CMD"], v["EPS_ANGLE_ACT"], v["EPS_COUNTER"])
            with self._lock:
                self._statuses.append(status)

    # ── 보내기: ADS_STEER_CMD와 ESC_VEHICLE_SPEED를 20ms마다 (PRE-03) ──
    def _tx_loop(self) -> None:
        next_tick = time.monotonic()
        while self._running:
            if self._sending:
                with self._lock:
                    values = dict(self._values)
                    changed = self._changed.is_set()
                self._bus.send(can.Message(
                    arbitration_id=self._cmd.frame_id, is_extended_id=False,
                    data=self._cmd.encode({"STEER_ENABLE": values["enable"],
                                           "STEER_ANGLE_REQ": values["angle_raw"],
                                           "CMD_COUNTER": self._counter}, scaling=False)))
                sent_at = time.monotonic()
                self._bus.send(can.Message(
                    arbitration_id=self._speed.frame_id, is_extended_id=False,
                    data=self._speed.encode({"VEHICLE_SPEED": values["speed_raw"]}, scaling=False)))
                self._counter = (self._counter + 1) % 16
                if changed:
                    with self._lock:
                        self._sent_change_at = sent_at
                        self._changed.clear()
            next_tick += PERIOD_S
            time.sleep(max(0.0, next_tick - time.monotonic()))

    # ── 시험 항목이 쓰는 기능 ─────────────────────────────────────────
    def start_sending(self) -> None:
        """기본값(STEER_ENABLE 0, 각도 0, 차속 0)으로 주기 전송을 시작한다 (PRE-03)."""
        self._sending = True

    def set(self, *, enable: int | None = None, angle_raw: int | None = None,
            speed_raw: int | None = None) -> float:
        """보내는 값을 바꾼다. 말하지 않은 시그널은 직전 값을 유지한다.

        돌려주는 값 t0: 바뀐 값이 실린 첫 메시지를 보낸 시각.
        """
        assert self._sending, "start_sending()을 먼저 불러야 한다"
        with self._lock:
            if enable is not None:
                self._values["enable"] = enable
            if angle_raw is not None:
                self._values["angle_raw"] = angle_raw
            if speed_raw is not None:
                self._values["speed_raw"] = speed_raw
            self._sent_change_at = None
            self._changed.set()
        while self._changed.is_set():            # 다음 전송 주기에 실제로 나갈 때까지 기다린다
            time.sleep(0.001)
        with self._lock:
            return self._sent_change_at

    def observe(self, duration_s: float) -> Observation:
        """지금부터 duration_s 동안 받은 상태 메시지와, 가장 길게 조용했던 시간을 돌려준다."""
        start = time.monotonic()
        time.sleep(duration_s)
        end = time.monotonic()
        with self._lock:
            statuses = [s for s in self._statuses if start <= s.t <= end]
        times = [start] + [s.t for s in statuses] + [end]      # 아무것도 못 받으면 구간 전체가 조용한 시간
        longest_gap_s = max(b - a for a, b in zip(times, times[1:]))
        return Observation(statuses, longest_gap_s)

    def wait_for(self, condition, timeout_s: float, since: float | None = None) -> Status | None:
        """since 이후에 받은 상태 메시지 중 condition을 만족하는 첫 메시지를 돌려준다.

        since부터 timeout_s 안에 나오지 않으면 None. since를 주지 않으면 지금부터.
        """
        since = time.monotonic() if since is None else since
        deadline = since + timeout_s
        checked = 0
        while True:
            with self._lock:
                new = self._statuses[checked:]
                checked = len(self._statuses)
            for s in new:
                if since <= s.t <= deadline and condition(s):
                    return s
            if time.monotonic() > deadline + PERIOD_S:   # 마감 직전에 받은 것까지 확인하고 끝낸다
                return None
            time.sleep(0.002)

    def since(self, t: float) -> list[Status]:
        """t 이후에 받은 상태 메시지 전부."""
        with self._lock:
            return [s for s in self._statuses if s.t >= t]

    def close(self) -> None:
        """전송을 멈추고 버스에서 빠진다 (POST-01)."""
        self._sending = False
        self._running = False
        self._rx.join(timeout=1)
        self._tx.join(timeout=1)
        self._bus.shutdown()
