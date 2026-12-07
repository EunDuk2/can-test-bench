# lab1 — 실습 ① 가상 CAN 위 미니 SIL

실습 ①에서 만드는 코드와 실행 결과를 두는 곳. 계획과 완료 기준은 [`docs/lab1-plan.md`](../docs/lab1-plan.md), 진행 상황은 [`docs/status.md`](../docs/status.md).

- 두는 것: 실습 ①의 프로그램, 단계별 실행 결과(캡처)
- 두지 않는 것: 실습 ③과 함께 쓰는 것(DBC, 시험 프로그램), ESP32 펌웨어

| 경로 | 내용 |
|---|---|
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
