"""3단계 — 가상 버스에서 메시지를 받아, DBC로 해석한 시그널 값을 출력한다.

실행: uv run python lab1/playground/receive_values.py   (send_values.py보다 먼저 실행한다)
"""

from pathlib import Path

import can
import cantools

CHANNEL = "239.74.163.2"  # 1단계와 같은 멀티캐스트 그룹 주소 (IPv4)

# 저장소 최상위의 dbc/steering.dbc. 어디서 실행하든 이 파일 기준으로 찾는다.
DBC_PATH = Path(__file__).resolve().parents[2] / "dbc" / "steering.dbc"

db = cantools.database.load_file(DBC_PATH)

with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
    print(f"DBC: {DBC_PATH.name} (메시지 {len(db.messages)}개)")
    print("기다리는 중... (Ctrl+C로 종료)")
    try:
        while True:
            msg = bus.recv()

            # DBC에 없는 ID는 해석할 수 없으니 바이트만 보여 준다
            try:
                message_def = db.get_message_by_frame_id(msg.arbitration_id)
            except KeyError:
                print(f"받음: ID=0x{msg.arbitration_id:03X}  {msg.data.hex(' ')}  (DBC에 없는 ID)")
                continue

            # 바이트 → 시그널 값 (DBC의 비트 위치, 바이트 순서, factor·offset을 적용)
            values = message_def.decode(msg.data)
            print(f"받음: {message_def.name} (0x{msg.arbitration_id:03X})  {msg.data.hex(' ')}  →  {values}")
    except KeyboardInterrupt:
        print("\n종료")
