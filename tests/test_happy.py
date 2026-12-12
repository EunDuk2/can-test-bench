"""해피 케이스 시험 — docs/eps-spec.md의 EPS-01 ~ EPS-13.

시험 케이스 번호(TC-xx)와 판정 기준 번호(CRIT-xx)는 시험 명세 기준.
"""

from bench import PERIOD_AVG_TOL_S, PERIOD_MAX_S, PERIOD_MIN_S, PERIOD_S, RX_GAP_LIMIT_S, act_matches


def test_tc01_initial_state(bench):
    """TC-01 시작 상태 (EPS-01).

    사전 조건: PRE-01, PRE-02. 시험기는 아무것도 보내지 않는다.
    """
    # 1단계: 0.5초 동안 EPS_STEER_STATUS를 받는다
    observed = bench.observe(0.5)
    statuses = observed.statuses

    # CRIT-06: 수신 끊김 없음 (아무것도 못 받거나 중간에 끊긴 채 합격하는 일을 막는다)
    assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

    # CRIT-07: 받은 모든 메시지에서 성립. EPS_COUNTER는 판정하지 않는다
    for s in statuses:
        assert s.active == 0
        assert s.cmd_timeout == 0
        assert s.fault == 0
        assert s.angle_cmd_raw == 0
        assert act_matches(s.angle_act_raw, 0), f"현재각 raw {s.angle_act_raw}"    # CRIT-01


def test_tc02_status_period(bench_tx):
    """TC-02 상태 메시지 주기 (EPS-08, EPS-12).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 1초 동안 EPS_STEER_STATUS를 받고, 받은 시각을 기록한다
    observed = bench_tx.observe(1.0)
    statuses = observed.statuses

    # CRIT-06: 수신 끊김 없음
    assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

    # 이웃한 두 메시지를 받은 시각의 차이 = 간격
    intervals = [b.t - a.t for a, b in zip(statuses, statuses[1:])]
    average = sum(intervals) / len(intervals)

    # CRIT-05 (EPS-12): 1초 동안의 간격 평균이 20 ± 1ms
    assert abs(average - PERIOD_S) <= PERIOD_AVG_TOL_S, f"간격 평균 {average * 1000:.2f}ms"

    # CRIT-05 (EPS-12): 각 간격이 10 ~ 30ms. 한 번이라도 벗어나면 불합격
    for interval in intervals:
        assert PERIOD_MIN_S <= interval <= PERIOD_MAX_S, (
            f"간격 {interval * 1000:.2f}ms (최소 {min(intervals) * 1000:.2f}, 최대 {max(intervals) * 1000:.2f})")


def test_tc03_counter(bench_tx):
    """TC-03 카운터 (EPS-09).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 1초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(1.0)
    statuses = observed.statuses

    # CRIT-06: 수신 끊김 없음
    assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

    # 받은 모든 연속한 두 메시지에서: 카운터 = (직전 카운터 + 1)을 16으로 나눈 나머지
    for before, after in zip(statuses, statuses[1:]):
        assert after.counter == (before.counter + 1) % 16, f"카운터 {before.counter} 다음에 {after.counter}"
