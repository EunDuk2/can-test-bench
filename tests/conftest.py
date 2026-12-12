"""pytest가 시험마다 준비해 주는 것 (fixture).

시험 함수의 인자 이름으로 고른다.
  bench     : 제어기를 새로 띄우고(PRE-01) 시험기가 상태 메시지를 기록 중(PRE-02). 아무것도 보내지 않는다
  bench_tx  : 위에 더해 시험기가 기본값으로 주기 전송 중(PRE-03)
  check     : 판정 하나를 기록하는 함수. 불합격이면 시험을 멈춘다
시험이 끝나면 시험기를 멈추고 제어기를 종료한다(POST-01).

--report-json <파일>을 주면, 이번 실행의 결과와 측정값을 그 파일에 남긴다 (시험 결과 보고서의 재료).
"""

import datetime
import json
import platform
import signal
import subprocess
import sys
import time
from importlib.metadata import version

import pytest

from bench import ROOT, Bench

EPS_SCRIPT = ROOT / "lab1" / "ecu_sim" / "eps.py"
STARTUP_TIMEOUT_S = 10.0


@pytest.fixture
def bench():
    tester = Bench()                                   # 제어기보다 먼저 듣기 시작한다
    eps = subprocess.Popen([sys.executable, str(EPS_SCRIPT)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    try:
        first = tester.wait_for(lambda s: True, STARTUP_TIMEOUT_S)   # 첫 상태 메시지 = 제어기 준비됨
        if first is None:
            eps.kill()
            pytest.fail(f"제어기가 {STARTUP_TIMEOUT_S}초 안에 상태 메시지를 보내지 않았다:\n{eps.stderr.read()}")
        yield tester
    finally:
        tester.close()
        if eps.poll() is None:
            eps.send_signal(signal.SIGINT)             # Ctrl+C와 같은 종료
            try:
                eps.wait(timeout=3)
            except subprocess.TimeoutExpired:
                eps.kill()


@pytest.fixture
def bench_tx(bench):
    bench.start_sending()
    bench.observe(0.1)                                 # 기본 전송이 몇 주기 돈 뒤에 시험을 시작한다
    return bench


# ── 판정 기록과 시험 결과 파일 ───────────────────────────────────────
@pytest.fixture
def check(request):
    """check(단계, 항목, 측정값, 기준, 합격 여부): 판정 하나를 기록하고, 불합격이면 시험을 멈춘다.

    합격 여부를 주지 않으면 판정 없이 참고용으로만 기록한다.
    """
    records = []
    request.node.user_properties.append(("checks", records))

    def _check(step: int, item: str, value: str, limit: str, ok: bool | None = None) -> None:
        records.append({"step": step, "item": item, "value": value, "limit": limit, "ok": ok})
        if ok is False:
            pytest.fail(f"{step}단계 {item}: {value} (기준: {limit})", pytrace=False)

    return _check


def pytest_addoption(parser):
    parser.addoption("--report-json", default=None, help="이번 실행의 결과와 측정값을 남길 JSON 파일")


def pytest_sessionstart(session):
    session.config._run = {"started": datetime.datetime.now().isoformat(timespec="seconds"),
                           "t0": time.monotonic(), "cases": []}


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    # 시험 본문의 결과를 모은다. 준비(fixture)에서 실패한 경우도 불합격으로 남긴다
    if report.when == "call" or (report.when == "setup" and report.failed):
        item.config._run["cases"].append({
            "test": item.name,
            "title": (item.function.__doc__ or item.name).strip().splitlines()[0],
            "outcome": report.outcome,                          # passed / failed
            "duration_s": round(report.duration, 2),
            "checks": dict(report.user_properties).get("checks", []),
            "message": str(report.longrepr) if report.failed else "",
        })


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True).stdout.strip()


def pytest_sessionfinish(session):
    path = session.config.getoption("--report-json")
    if not path:
        return
    run = session.config._run
    result = {
        "started": run["started"],
        "duration_s": round(time.monotonic() - run["t0"], 1),
        "commit": _git("log", "-1", "--format=%h"),
        "uncommitted_changes": bool(_git("status", "--porcelain")),
        "environment": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}, "
                       f"python-can {version('python-can')}, cantools {version('cantools')}, pytest {version('pytest')}",
        "cases": run["cases"],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)
