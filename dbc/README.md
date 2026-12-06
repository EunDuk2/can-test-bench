# dbc

제어기 프로그램과 시험 프로그램이 함께 읽는 DBC 파일을 두는 곳. 실습 ①(가상 버스)과 실습 ③(실물 버스)에서 같은 파일을 쓴다.

- 두는 것: 직접 정한 제어기의 DBC
- 두지 않는 것: 외부에서 받은 DBC(`references/`에 둔다, 커밋하지 않음), 강의 자료의 예시를 옮긴 DBC
- 만드는 도구: Vector CANdb++ Editor (맥 안의 Windows 가상 머신에서 `Z:\dbc\`에 저장)
- 파일·메시지·시그널 이름은 영문으로, 경로에 한글·공백 없이

## 확인

저장소 최상위 폴더에서:

```bash
uv run python -m cantools dump dbc/<파일>.dbc
```
