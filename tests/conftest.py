"""pytest가 시험마다 준비해 주는 것 (fixture).

시험 함수의 인자 이름으로 고른다.
  bench     : 제어기를 새로 띄우고(PRE-01) 시험기가 상태 메시지를 기록 중(PRE-02). 아무것도 보내지 않는다
  bench_tx  : 위에 더해 시험기가 기본값으로 주기 전송 중(PRE-03)
시험이 끝나면 시험기를 멈추고 제어기를 종료한다(POST-01).
"""

import signal
import subprocess
import sys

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
