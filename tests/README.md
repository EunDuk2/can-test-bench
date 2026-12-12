# tests

조향 제어기(`EPS`)를 버스에 나온 메시지만 보고 자동으로 판정하는 시험 프로그램. 실습 ①(가상 버스)과 실습 ③(실물 버스)에서 같이 쓴다.

- 두는 것: 시험 도구와 시험 항목
- 두지 않는 것: 제어기 프로그램(`lab1/ecu_sim/`), 손으로 명령을 넣는 도구(`lab1/playground/`)
- 기준: 규칙은 [`docs/eps-spec.md`](../docs/eps-spec.md)의 `EPS-xx`. 시험 함수 이름과 주석에 시험 케이스 번호(`TC-xx`)와 규칙 번호를 적는다

## 실행

저장소 최상위 폴더에서. 제어기는 시험이 알아서 띄우고 끈다 (따로 켜 둘 필요 없음).

```bash
uv run pytest -v
```

## 파일

| 파일 | 내용 |
|---|---|
| `bench.py` | 시험 도구. 시험기 `Bench`(상태 메시지 기록, ADS·ESC 메시지 주기 전송, 값 바꾸기, 기다리기, 관찰하기)와 공통 판정 기준 설정값 |
| `conftest.py` | pytest fixture. `bench`(제어기를 새로 띄우고 기록 중), `bench_tx`(거기에 기본값 주기 전송 중), `check`(판정 하나를 기록하고 불합격이면 시험을 멈춤). `--report-json` 옵션으로 실행 결과를 파일에 남긴다 |
| `test_happy.py` | 해피 케이스 시험 항목 |

## 시험 명세 (엑셀)

`spec/eps-test-spec.xlsx` — 시험 케이스를 사람이 읽는 문서로 정리한 것. 시트: 표지 / 공통 조건(사전 조건 PRE, 사후 조건 POST, 판정 기준 CRIT) / 시험 케이스(단계별 동작·기대 결과·판정 기준) / 추적성(규칙 → 시험 케이스) / 시험 결과(한 번의 전체 실행에 대한 보고서).

- 엑셀을 직접 고치지 않는다. 내용은 `spec/make_spec.py` 안에 있고, 스크립트를 고친 뒤 다시 만든다 (git에서 바뀐 내용을 볼 수 있게)
- 시험 케이스를 추가·수정하면 스크립트의 시험 케이스, 추적성 표, 개정 이력을 함께 고친다
- "시험 결과" 시트는 `spec/run-result.json`으로 채운다. 이 파일은 아래처럼 시험을 돌릴 때 만들어지며, 시험 케이스별 합격 여부와 `check()`로 기록한 측정값이 들어 있다. 보고서를 새로 내려면 시험을 다시 돌린 뒤 엑셀을 다시 만든다

```bash
uv run pytest --report-json tests/spec/run-result.json
```

```bash
# 저장소 최상위 폴더에서. 뒤의 세 값은 표지에 적히는 시험 대상·사양·DBC의 커밋
uv run --no-project --with openpyxl python tests/spec/make_spec.py tests/spec/eps-test-spec.xlsx \
  $(git log -1 --format=%h -- lab1/ecu_sim/eps.py) \
  $(git log -1 --format=%h -- docs/eps-spec.md) \
  $(git log -1 --format=%h -- dbc/steering.dbc)
```
