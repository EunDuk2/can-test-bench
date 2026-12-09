# ecu_sim

실습 ①의 시험 대상인 제어기 프로그램을 두는 곳.

- 두는 것: 조향 제어기 `eps.py` — `ADS_STEER_CMD`·`ESC_VEHICLE_SPEED`를 받아 `EPS_STEER_STATUS`를 20ms마다 보낸다. 규칙은 [`docs/eps-spec.md`](../../docs/eps-spec.md)
- 두지 않는 것: 시험 프로그램(5단계, 별도 폴더), 손으로 명령을 넣는 도구(`lab1/playground/send_cmd.py`)

## 실행

터미널 세 개를 연다 (저장소 최상위 폴더에서).

```bash
# 터미널 1 — 제어기
uv run python lab1/ecu_sim/eps.py

# 터미널 2 — 버스 관찰 (메시지마다 최신 값을 덮어쓰는 화면, q로 종료)
uv run python -m cantools monitor -i udp_multicast -c 239.74.163.2 dbc/steering.dbc

# 터미널 3 — ADS·ESC 흉내. 실행 중에 "1 30", "1 -45 60", "0" 처럼 입력하면 값이 바뀐다
uv run python lab1/playground/send_cmd.py --enable 1 --angle 30 --speed 20
```

## 구조

20ms마다 받기 → 계산(`step()`) → 보내기를 반복한다.

각도와 차속은 버스에 실리는 raw 정수 그대로 계산한다(cantools의 `scaling=False`). 각도 raw 1 = 0.1도(30.0도 = 300), 차속 raw 1 = 0.01km/h. 소수 계산의 오차가 없어 값을 정확히 비교할 수 있다. 화면 출력만 도·km/h로 바꾼다.
 `step()`이 규칙 EPS-02 ~ EPS-07을 구현하는 곳이다.
