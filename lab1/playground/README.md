# playground

실습 ① 1·3단계의 맛보기 프로그램을 두는 곳. 가상 버스에서 메시지가 한 바퀴 도는 것을 눈으로 확인하는 용도다.

- 두는 것: 송수신을 확인하는 최소 프로그램
- 두지 않는 것: 제어기 프로그램, 시험 프로그램 (각각 별도 폴더에 둔다)

## 실행

저장소 최상위 폴더에서 터미널 두 개를 연다. 받는 쪽을 먼저 실행한다 (버스가 메시지를 보관하지 않으므로, 먼저 보낸 메시지는 사라진다).

```bash
# 터미널 1
uv run python lab1/playground/receive.py

# 터미널 2
uv run python lab1/playground/send.py
```

| 파일 | 하는 일 |
|---|---|
| `receive.py` | 버스를 열고, 받은 메시지의 ID와 바이트를 출력한다. Ctrl+C로 종료 |
| `send.py` | 버스를 열고, 메시지 하나(ID `0x123`, 바이트 4개)를 보낸다 |
| `receive_values.py` | (3단계) 받은 메시지를 `dbc/steering.dbc`로 해석해 바이트와 시그널 값을 함께 출력한다. DBC에 없는 ID는 바이트만 |
| `send_values.py` | (3단계) `ADS_STEER_CMD`의 시그널 값 4세트를 DBC로 바이트로 바꿔 보낸다 |

| `send_cmd.py` | (4단계) `ADS`·`ESC` 흉내. 조향 명령과 차속을 20ms마다 계속 보낸다. 실행 중에 `enable 각도 차속`을 입력하면 값이 바뀐다. 실행 방법은 `lab1/ecu_sim/README.md` |

3단계도 실행 방법은 같다. `receive_values.py`를 먼저 띄우고 `send_values.py`를 실행한다. 보낸 값과 받은 값이 같으면 된다.
