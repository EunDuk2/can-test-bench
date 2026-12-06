"""1단계 — 가상 버스로 메시지 하나를 보낸다.

실행: uv run python lab1/playground/send.py   (receive.py를 먼저 띄워 둔다)
"""

import can

# receive.py와 같은 멀티캐스트 그룹 주소 (IPv4). 이유는 receive.py의 주석 참고.
CHANNEL = "239.74.163.2"

with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
    msg = can.Message(
        arbitration_id=0x123,            # 메시지 ID
        data=[0x11, 0x22, 0x33, 0x44],   # 데이터 바이트 (최대 8개)
        is_extended_id=False,            # 11비트 표준 ID
    )
    bus.send(msg)
    print(f"보냄: ID=0x{msg.arbitration_id:03X}  DLC={msg.dlc}  데이터={msg.data.hex(' ')}")
