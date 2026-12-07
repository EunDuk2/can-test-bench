"""3단계 — 시그널 값을 DBC로 바이트로 바꿔 가상 버스로 보낸다.

실행: uv run python lab1/playground/send_values.py   (receive_values.py를 먼저 띄워 둔다)
"""

import time
from pathlib import Path

import can
import cantools

CHANNEL = "239.74.163.2"  # 1단계와 같은 멀티캐스트 그룹 주소 (IPv4)
DBC_PATH = Path(__file__).resolve().parents[2] / "dbc" / "steering.dbc"

db = cantools.database.load_file(DBC_PATH)
cmd = db.get_message_by_name("ADS_STEER_CMD")

# 보낼 값들. 음수 각도, 소수 한 자리, 최댓값, 카운터 증가를 한 번씩 확인한다
samples = [
    {"STEER_ENABLE": 1, "STEER_ANGLE_REQ": -12.5, "CMD_COUNTER": 0},
    {"STEER_ENABLE": 1, "STEER_ANGLE_REQ": 401.1, "CMD_COUNTER": 1},
    {"STEER_ENABLE": 1, "STEER_ANGLE_REQ": 500.0, "CMD_COUNTER": 2},
    {"STEER_ENABLE": 0, "STEER_ANGLE_REQ": 0.0, "CMD_COUNTER": 3},
]

with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
    for values in samples:
        # 시그널 값 → 바이트. 범위를 벗어난 값이면 여기서 오류가 난다 (DBC의 최소·최댓값 검사)
        data = cmd.encode(values)

        msg = can.Message(
            arbitration_id=cmd.frame_id,  # ID는 DBC에서 가져온다 (0x110)
            data=data,
            is_extended_id=False,
        )
        bus.send(msg)
        print(f"보냄: {values}  →  {cmd.name} (0x{cmd.frame_id:03X})  {data.hex(' ')}")
        time.sleep(0.1)  # 받는 쪽 출력이 섞이지 않게 조금씩 띄운다
