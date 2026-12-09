# lab1 — 실습 ① 가상 CAN 위 미니 SIL

실습 ①에서 만드는 코드와 실행 결과를 두는 곳. 계획과 완료 기준은 [`docs/lab1-plan.md`](../docs/lab1-plan.md), 진행 상황은 [`docs/status.md`](../docs/status.md).

- 두는 것: 실습 ①의 프로그램, 단계별 실행 결과(캡처)
- 두지 않는 것: 실습 ③과 함께 쓰는 것(DBC, 시험 프로그램), ESP32 펌웨어

| 경로 | 내용 |
|---|---|
| `ecu_sim/` | 시험 대상인 조향 제어기 `eps.py` (4단계~) |
| `playground/` | 1·3단계의 맛보기 프로그램. 가상 버스에서 메시지가 오가는 것을 확인한다 |
| `results/` | 단계별 실행 결과 캡처. 파일 이름은 `step<번호>-<내용>.png` |

모든 명령은 저장소 최상위 폴더에서 실행한다.

## 단계별 결과

### 1단계 — 가상 버스 확인

한쪽 터미널에서 보낸 ID(`0x123`)와 바이트(`11 22 33 44`)가 다른 터미널에 그대로 찍힌다.

![1단계 실행 결과](results/step1-bus-check.png)

캡처는 프로그램이 `playground/`에 있을 때 찍은 것이다. 지금 경로는 `lab1/playground/`다.

### 2단계 — DBC 만들기

맥 안의 Windows 가상 머신에서 CANdb++ Editor로 [`dbc/steering.dbc`](../dbc/steering.dbc)를 만들었다. 노드 3개(`ADS`, `EPS`, `ESC`), 메시지 3개, 시그널 10개. 아래는 시그널 목록 화면이다 (`ESC_VEHICLE_SPEED`의 `VEHICLE_SPEED`는 이 화면에서 가려져 있다).

![2단계 CANdb++ 시그널 목록](results/step2-candb-signals.png)

cantools로 읽으면 오류 없이 메시지 3개와 주기 20ms가 나오고, 시그널마다 최솟값·최댓값을 넣었다가 다시 해석하면 같은 값으로 돌아온다.

```bash
uv run python -m cantools dump dbc/steering.dbc
```

### 3단계 — 번역 붙이기

`dbc/steering.dbc`로 시그널 값을 바이트로 바꿔 보내고(`send_values.py`), 받은 바이트를 다시 값으로 바꿔 출력한다(`receive_values.py`). 보낸 값 4세트(음수 각도, 소수 한 자리, 최댓값, 끄기)가 반대편에서 같은 값으로 나온다.

![3단계 실행 결과](results/step3-translate.png)

예: `{'STEER_ENABLE': 1, 'STEER_ANGLE_REQ': 401.1, 'CMD_COUNTER': 1}` → `01 ab 0f 01`

| 바이트 | 값 | 읽는 법 |
|---|---|---|
| 0 | `01` | 비트 0 = `STEER_ENABLE` = 1 |
| 1~2 | `ab 0f` | Intel이라 뒤집어 `0x0FAB` = 4011, × 0.1 = 401.1 (`STEER_ANGLE_REQ`) |
| 3 | `01` | 아래 4비트 = `CMD_COUNTER` = 1 |

### 4단계 — 제어기 만들기

조향 제어기 `ecu_sim/eps.py`를 [`docs/eps-spec.md`](../docs/eps-spec.md)의 규칙 EPS-01 ~ EPS-10(해피 케이스)대로 만들었다. 20ms마다 받기 → 계산(`step()`) → 상태 메시지 보내기를 반복한다.

터미널 세 개로 확인했다. 왼쪽부터 제어기, 버스 관찰(`cantools monitor`), 명령 입력(`playground/send_cmd.py`). 명령을 30 → 100 → 0 → 400도로 바꿀 때마다 제어기의 목표각이 바로 바뀌고, 현재각이 주기마다 2도씩(초당 100도) 따라가 도착한다.

![4단계 실행 결과](results/step4-eps-control.png)

| 확인한 규칙 | 결과 |
|---|---|
| EPS-01 시작 상태 | 제어 안 함, 목표각·현재각 0 |
| EPS-02·04 켜기와 목표각 | `STEER_ENABLE` = 1을 받은 주기부터 제어 중, 목표각 = 요청각 |
| EPS-06 따라가기 | 주기마다 정확히 2도씩 이동, 남은 차이가 2도보다 작으면 목표각에 맞춤 |
| EPS-03·05·07 끄기 | 제어 안 함, 목표각 = 0(12/9에 규칙 변경, 캡처 당시에는 현재각과 같게 함), 현재각은 그 자리 유지 |
| EPS-08·09 상태 메시지 | 3초간 150개, 간격 평균 20.00ms(18.15 ~ 21.30), 카운터 0~15 끊김 없음 |
