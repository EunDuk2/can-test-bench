"""1단계 — 가상 버스에서 메시지를 받아 ID와 바이트를 출력한다.

실행: uv run python lab1/playground/receive.py   (send.py보다 먼저 실행한다)
"""

import can

# channel은 멀티캐스트 그룹 주소다. send.py와 같은 주소를 써야 같은 버스에 붙는다.
# python-can의 기본값은 IPv6 주소인데 이 맥에서는 버스가 열리지 않아서,
# python-can이 정해 둔 IPv4 기본 주소를 직접 지정한다. port는 기본값(43113)을 쓴다.
CHANNEL = "239.74.163.2"

with can.Bus(interface="udp_multicast", channel=CHANNEL) as bus:
    print("기다리는 중... (Ctrl+C로 종료)")
    try:
        while True:
            msg = bus.recv()  # timeout을 주지 않았으므로 메시지가 올 때까지 기다린다
            print(f"받음: ID=0x{msg.arbitration_id:03X}  DLC={msg.dlc}  데이터={msg.data.hex(' ')}")
    except KeyboardInterrupt:
        print("\n종료")
