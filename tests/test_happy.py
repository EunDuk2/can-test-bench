"""해피 케이스 시험 — docs/eps-spec.md의 EPS-01 ~ EPS-13.

시험 케이스 번호(TC-xx)와 판정 기준 번호(CRIT-xx)는 시험 명세 기준.
"""

import pytest

from bench import (ACT_TOL_RAW, PERIOD_AVG_TOL_S, PERIOD_MAX_S, PERIOD_MIN_S, PERIOD_S, RESPONSE_TIME_S,
                   RX_GAP_LIMIT_S, STEP_LIMIT_RAW, act_matches, arrival_limit_s, raw_angle, raw_speed)


def arrive(bench, target_deg: float) -> int:
    """준비 단계: 제어를 켜고 현재각이 target_deg에 도착할 때까지 기다린다. 목표각(raw)을 돌려준다.

    CRIT-03의 제한 시간 안에 도착하지 않으면 불합격이고, 이후 단계를 진행하지 않는다.
    """
    target = raw_angle(target_deg)
    t0 = bench.set(enable=1, angle_raw=target)
    arrived = bench.wait_for(lambda s: act_matches(s.angle_act_raw, target), arrival_limit_s(target), since=t0)
    assert arrived is not None, f"준비 단계: 현재각이 {target_deg}도에 도착하지 않았다"
    return target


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


def test_tc04_control_start(bench_tx):
    """TC-04 제어 시작과 목표각 (EPS-02, EPS-04, EPS-11).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    target = raw_angle(50.0)

    # 1단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 50.0도로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 1, EPS_ANGLE_CMD = 50.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 1 and s.angle_cmd_raw == target,
                               RESPONSE_TIME_S, since=t0)
    assert status is not None, f"40ms 안에 반영되지 않았다. t0 이후 받은 것: {bench_tx.since(t0)}"


@pytest.mark.parametrize("target_deg", [50.0, -50.0], ids=["a_left", "b_right"])
def test_tc05_follow_target(bench_tx, target_deg):
    """TC-05a·b 목표각 따라가기 (EPS-06). a = 왼쪽(+50도), b = 오른쪽(-50도).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    target = raw_angle(target_deg)
    direction = 1 if target > 0 else -1          # 움직이는 방향 (+ = 왼쪽)

    # 1단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 목표각으로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-03: 제한 시간(50도 = 25주기 500ms + 60ms) 안에 현재각이 목표각에 도착한다 (도착 = CRIT-01을 만족)
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target),
                                arrival_limit_s(target), since=t0)
    assert arrived is not None, f"제한 시간 안에 도착하지 않았다. 마지막 현재각 raw {bench_tx.since(t0)[-1].angle_act_raw}"

    # CRIT-04: 이동하는 동안, 카운터가 연속인 두 메시지 사이에서 현재각의 변화가 2.2도 이하
    moving = [s for s in bench_tx.since(t0) if s.t <= arrived.t]
    for before, after in zip(moving, moving[1:]):
        if after.counter == (before.counter + 1) % 16:
            moved = abs(after.angle_act_raw - before.angle_act_raw)
            assert moved <= STEP_LIMIT_RAW, f"한 주기에 raw {moved} 움직였다"

    # 2단계: 도착한 뒤 0.5초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(0.5)

    # CRIT-06: 수신 끊김 없음
    assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

    # CRIT-01, CRIT-07: 관찰 구간 내내 현재각 = 목표각
    for s in observed.statuses:
        assert act_matches(s.angle_act_raw, target), f"현재각 raw {s.angle_act_raw}"

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 목표각을 허용 오차보다 더 지나치지 않는다 (한계는 CRIT-01)
    for s in bench_tx.since(t0):
        assert direction * (s.angle_act_raw - target) <= ACT_TOL_RAW, f"목표각을 넘어갔다: 현재각 raw {s.angle_act_raw}"


def test_tc06_last_piece(bench_tx):
    """TC-06 마지막 조각 (EPS-06): 남은 차이가 2도보다 작으면 2도를 채우지 않고 목표각에 맞춘다.

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 50.0도에 도착할 때까지 기다린다
    arrive(bench_tx, 50.0)

    # 2단계: STEER_ANGLE_REQ = 50.7도로 바꾼다 (STEER_ENABLE = 1 유지). t0 = 바꾼 첫 메시지를 보낸 시각
    target = raw_angle(50.7)
    t0 = bench_tx.set(angle_raw=target)

    # t0부터 60ms(응답 시간 40ms + 한 주기 20ms) 안에 현재각이 50.7도가 된다 (CRIT-01을 만족하는 첫 메시지)
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target),
                                RESPONSE_TIME_S + PERIOD_S, since=t0)
    assert arrived is not None, f"60ms 안에 50.7도가 되지 않았다. t0 이후 받은 것: {bench_tx.since(t0)}"

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 50.8도 이하 (한계는 CRIT-01)
    bench_tx.observe(0.1)                         # 도착한 뒤 몇 주기 더 지켜본다
    for s in bench_tx.since(t0):
        assert s.angle_act_raw - target <= ACT_TOL_RAW, f"목표각을 넘어갔다: 현재각 raw {s.angle_act_raw}"


def test_tc07_control_stop(bench_tx):
    """TC-07 제어 종료 (EPS-03, EPS-05, EPS-07, EPS-11).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    held = arrive(bench_tx, 30.0)

    # 2단계: STEER_ENABLE = 0으로 바꾼다 (STEER_ANGLE_REQ = 30.0도 유지). t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=0)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 0, EPS_ANGLE_CMD = 0.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 0 and s.angle_cmd_raw == 0, RESPONSE_TIME_S, since=t0)
    assert status is not None, f"40ms 안에 반영되지 않았다. t0 이후 받은 것: {bench_tx.since(t0)}"

    # 3단계: 이어서 1초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(1.0)

    # CRIT-06: 수신 끊김 없음
    assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

    # CRIT-07: 관찰 구간 내내 제어 중이 아니고, 목표각 0, 현재각은 30.0도 그대로 (CRIT-01)
    for s in observed.statuses:
        assert s.active == 0
        assert s.angle_cmd_raw == 0
        assert act_matches(s.angle_act_raw, held), f"현재각 raw {s.angle_act_raw}"


def test_tc08_ignore_request_when_off(bench_tx):
    """TC-08 꺼져 있을 때 요청각 무시 (EPS-03, EPS-05, EPS-07).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 요청각 50.0도 / 2단계: 요청각 -30.0도. 둘 다 STEER_ENABLE = 0을 유지한다
    for request_deg in (50.0, -30.0):
        bench_tx.set(angle_raw=raw_angle(request_deg))

        # 0.5초 동안 EPS_STEER_STATUS를 받는다
        observed = bench_tx.observe(0.5)

        # CRIT-06: 수신 끊김 없음
        assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

        # CRIT-07: 관찰 구간 내내 제어 중이 아니고, 목표각 0, 현재각 0 (CRIT-01)
        for s in observed.statuses:
            assert s.active == 0, f"요청각 {request_deg}도에서 제어 중이 됐다"
            assert s.angle_cmd_raw == 0, f"요청각 {request_deg}도에서 목표각 raw {s.angle_cmd_raw}"
            assert act_matches(s.angle_act_raw, 0), f"요청각 {request_deg}도에서 현재각 raw {s.angle_act_raw}"


def test_tc09_restart_control(bench_tx):
    """TC-09 다시 켜기 (EPS-02, EPS-04, EPS-06, EPS-11): 껐다 켜면 유지되던 현재각에서 새 목표각으로 따라간다.

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    held = arrive(bench_tx, 30.0)

    # 2단계(준비): STEER_ENABLE = 0으로 바꾼다. CRIT-02: 40ms 안에 EPS_ACTIVE = 0
    t0 = bench_tx.set(enable=0)
    status = bench_tx.wait_for(lambda s: s.active == 0, RESPONSE_TIME_S, since=t0)
    assert status is not None, "준비 단계: 40ms 안에 제어가 꺼지지 않았다"

    # 3단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 10.0도로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    target = raw_angle(10.0)
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 1, EPS_ANGLE_CMD = 10.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 1 and s.angle_cmd_raw == target, RESPONSE_TIME_S, since=t0)
    assert status is not None, f"40ms 안에 반영되지 않았다. t0 이후 받은 것: {bench_tx.since(t0)}"

    # 4단계: 현재각이 30.0도에서 10.0도로 도착할 때까지 기다린다 (t0는 3단계의 값)
    # CRIT-03: 제한 시간(20도 = 10주기 200ms + 60ms) 안에 도착한다
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target),
                                arrival_limit_s(held - target), since=t0)
    assert arrived is not None, f"제한 시간 안에 도착하지 않았다. 마지막 현재각 raw {bench_tx.since(t0)[-1].angle_act_raw}"

    # CRIT-04: 이동하는 동안, 카운터가 연속인 두 메시지 사이에서 현재각의 변화가 2.2도 이하
    moving = [s for s in bench_tx.since(t0) if s.t <= arrived.t]
    for before, after in zip(moving, moving[1:]):
        if after.counter == (before.counter + 1) % 16:
            moved = abs(after.angle_act_raw - before.angle_act_raw)
            assert moved <= STEP_LIMIT_RAW, f"한 주기에 raw {moved} 움직였다"

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 9.9도 이상 (한계는 CRIT-01)
    bench_tx.observe(0.1)                         # 도착한 뒤 몇 주기 더 지켜본다
    for s in bench_tx.since(t0):
        assert target - s.angle_act_raw <= ACT_TOL_RAW, f"목표각을 넘어갔다: 현재각 raw {s.angle_act_raw}"


def test_tc10_speed_has_no_effect(bench_tx):
    """TC-10 차속은 영향 없음 (EPS-10).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    target = arrive(bench_tx, 30.0)

    # 2단계: 차속 100.00km/h / 3단계: 차속 0.00km/h
    for speed_kph in (100.0, 0.0):
        bench_tx.set(speed_raw=raw_speed(speed_kph))

        # 0.5초 동안 EPS_STEER_STATUS를 받는다
        observed = bench_tx.observe(0.5)

        # CRIT-06: 수신 끊김 없음
        assert observed.longest_gap_s <= RX_GAP_LIMIT_S, f"상태 메시지가 {observed.longest_gap_s * 1000:.1f}ms 동안 끊겼다"

        # CRIT-07: 관찰 구간 내내 제어 중이고, 목표각 30.0도, 현재각 30.0도 (CRIT-01)
        for s in observed.statuses:
            assert s.active == 1, f"차속 {speed_kph}km/h에서 제어가 풀렸다"
            assert s.angle_cmd_raw == target, f"차속 {speed_kph}km/h에서 목표각 raw {s.angle_cmd_raw}"
            assert act_matches(s.angle_act_raw, target), f"차속 {speed_kph}km/h에서 현재각 raw {s.angle_act_raw}"
