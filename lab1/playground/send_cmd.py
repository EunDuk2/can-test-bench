"""4단계 — ADS·ESC 흉내. 조향 명령과 차속을 20ms마다 계속 보낸다.

실행: uv run python lab1/playground/send_cmd.py --enable 1 --angle 30 --speed 20

실행 중에 값을 바꾸려면 아래 형식으로 입력하고 Enter:
  1 30        → STEER_ENABLE=1, STEER_ANGLE_REQ=30
  1 -45 60    → 위와 같고 차속 60km/h
  0           → STEER_ENABLE=0 (각도·차속은 그대로)
종료: Ctrl+C
"""

import argparse
import threading
import time
from pathlib import Path

import can
import cantools

CHANNEL = "239.74.163.2"
DBC_PATH = Path(__file__).resolve().parents[2] / "dbc" / "steering.dbc"
PERIOD_S = 0.020  # DBC의 GenMsgCycleTime과 같은 20ms

parser = argparse.ArgumentParser(description="ADS 조향 명령과 ESC 차속을 주기적으로 보낸다")
parser.add_argument("--enable", type=int, default=0, choices=[0, 1])
parser.add_argument("--angle", type=float, default=0.0, help="목표 조향각(도), + = 왼쪽")
parser.add_argument("--speed", type=float, default=0.0, help="차속(km/h)")
args = parser.parse_args()

db = cantools.database.load_file(DBC_PATH)
cmd_msg = db.get_message_by_name("ADS_STEER_CMD")
speed_msg = db.get_message_by_name("ESC_VEHICLE_SPEED")

values = {"enable": args.enable, "angle": args.angle, "speed": args.speed}
lock = threading.Lock()


def read_input() -> None:
    """키보드 입력으로 보낼 값을 바꾼다 (보내기와 따로 돌도록 별도 스레드)."""
    while True:
        try:
            parts = input().split()
        except EOFError:
            return
        try:
            with lock:
                if len(parts) >= 1:
                    values["enable"] = int(parts[0])
                if len(parts) >= 2:
                    values["angle"] = float(parts[1])
                if len(parts) >= 3:
                    values["speed"] = float(parts[2])
                print(f"→ 변경: enable={values['enable']}, 각도={values['angle']}, 차속={values['speed']}")
        except ValueError:
            print("형식: enable [각도] [차속]   예) 1 30 / 1 -45 60 / 0")


threading.Thread(target=read_input, daemon=True).start()

with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
    print(f"보내는 중: enable={values['enable']}, 각도={values['angle']}, 차속={values['speed']} (Ctrl+C로 종료)")
    counter = 0
    next_tick = time.monotonic()
    try:
        while True:
            with lock:
                enable, angle, speed = values["enable"], values["angle"], values["speed"]

            bus.send(can.Message(
                arbitration_id=cmd_msg.frame_id,
                data=cmd_msg.encode({"STEER_ENABLE": enable, "STEER_ANGLE_REQ": angle, "CMD_COUNTER": counter}),
                is_extended_id=False,
            ))
            bus.send(can.Message(
                arbitration_id=speed_msg.frame_id,
                data=speed_msg.encode({"VEHICLE_SPEED": speed}),
                is_extended_id=False,
            ))
            counter = (counter + 1) % 16

            next_tick += PERIOD_S
            time.sleep(max(0.0, next_tick - time.monotonic()))
    except KeyboardInterrupt:
        print("\n종료")
