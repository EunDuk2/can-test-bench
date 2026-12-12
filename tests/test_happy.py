"""해피 케이스 시험 — docs/eps-spec.md의 EPS-01 ~ EPS-13.

시험 케이스 번호(TC-xx)와 판정 기준 번호(CRIT-xx)는 시험 명세 기준.

판정은 check(단계, 항목, 측정값, 기준, 합격 여부)로 한다 (conftest.py). 불합격이면 그 자리에서 시험이 멈추고,
측정값은 합격이어도 기록되어 시험 결과 보고서에 실린다. 합격 여부를 주지 않은 줄은 참고용 기록이다.
"""

import pytest

from bench import (ACT_TOL_RAW, PERIOD_AVG_TOL_S, PERIOD_MAX_S, PERIOD_MIN_S, PERIOD_S, RESPONSE_TIME_S,
                   RX_GAP_LIMIT_S, STEP_LIMIT_RAW, act_matches, arrival_limit_s, raw_angle, raw_speed)


# ── 측정값을 글로 적는 도구 ──────────────────────────────────────────
def ms(seconds: float) -> str:
    return f"{seconds * 1000:.1f}ms"


def deg(angle_raw: int) -> str:
    return f"{angle_raw / 10:.1f}도"


def deg_range(angles_raw: list[int]) -> str:
    """현재각·목표각 여러 개를 '최소 ~ 최대'로. 모두 같으면 값 하나로."""
    low, high = min(angles_raw), max(angles_raw)
    return deg(low) if low == high else f"{deg(low)} ~ {deg(high)}"


def values(items: list[int]) -> str:
    """받은 값의 종류. 예: 전부 0이면 '0', 0과 1이 섞였으면 '0, 1'."""
    return ", ".join(str(v) for v in sorted(set(items)))


def elapsed(found, t0: float) -> str:
    """t0부터 그 메시지를 받기까지 걸린 시간. 제한 시간 안에 못 받았으면 그렇게 적는다."""
    return ms(found.t - t0) if found is not None else "제한 시간 안에 오지 않음"


# ── 여러 시험이 함께 쓰는 단계 ───────────────────────────────────────
def check_no_gap(check, step: int, observed) -> None:
    """CRIT-06: 관찰 구간 내내 상태 메시지가 30ms 넘게 끊기지 않는다."""
    check(step, "받은 상태 메시지 수", f"{len(observed.statuses)}개", "참고")
    check(step, "가장 긴 수신 끊김 (CRIT-06)", ms(observed.longest_gap_s), f"{ms(RX_GAP_LIMIT_S)} 이하",
          observed.longest_gap_s <= RX_GAP_LIMIT_S)


def max_step_raw(statuses) -> int:
    """CRIT-04: 카운터가 연속인 두 메시지 사이의 현재각 변화 중 가장 큰 값(raw)."""
    steps = [abs(after.angle_act_raw - before.angle_act_raw)
             for before, after in zip(statuses, statuses[1:])
             if after.counter == (before.counter + 1) % 16]
    return max(steps, default=0)


def arrive(bench, check, step: int, target_deg: float) -> int:
    """준비 단계: 제어를 켜고 현재각이 target_deg에 도착할 때까지 기다린다. 목표각(raw)을 돌려준다.

    CRIT-03의 제한 시간 안에 도착하지 않으면 불합격이고, 이후 단계를 진행하지 않는다.
    """
    target = raw_angle(target_deg)
    limit_s = arrival_limit_s(target)
    t0 = bench.set(enable=1, angle_raw=target)
    arrived = bench.wait_for(lambda s: act_matches(s.angle_act_raw, target), limit_s, since=t0)
    check(step, f"준비: 현재각 {target_deg}도 도착 시간 (CRIT-03)", elapsed(arrived, t0), f"{ms(limit_s)} 이하",
          arrived is not None)
    return target


# ── 시험 케이스 ──────────────────────────────────────────────────────
def test_tc01_initial_state(bench, check):
    """TC-01 시작 상태 (EPS-01).

    사전 조건: PRE-01, PRE-02. 시험기는 아무것도 보내지 않는다.
    """
    # 1단계: 0.5초 동안 EPS_STEER_STATUS를 받는다
    observed = bench.observe(0.5)
    statuses = observed.statuses
    check_no_gap(check, 1, observed)

    # CRIT-07: 받은 모든 메시지에서 성립. EPS_COUNTER는 판정하지 않는다
    check(1, "EPS_ACTIVE", values([s.active for s in statuses]), "0", all(s.active == 0 for s in statuses))
    check(1, "EPS_CMD_TIMEOUT", values([s.cmd_timeout for s in statuses]), "0",
          all(s.cmd_timeout == 0 for s in statuses))
    check(1, "EPS_FAULT", values([s.fault for s in statuses]), "0", all(s.fault == 0 for s in statuses))
    check(1, "목표각 EPS_ANGLE_CMD", deg_range([s.angle_cmd_raw for s in statuses]), "0.0도",
          all(s.angle_cmd_raw == 0 for s in statuses))
    check(1, "현재각 EPS_ANGLE_ACT (CRIT-01)", deg_range([s.angle_act_raw for s in statuses]), "0.0도 ± 0.1도",
          all(act_matches(s.angle_act_raw, 0) for s in statuses))


def test_tc02_status_period(bench_tx, check):
    """TC-02 상태 메시지 주기 (EPS-08, EPS-12).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 1초 동안 EPS_STEER_STATUS를 받고, 받은 시각을 기록한다
    observed = bench_tx.observe(1.0)
    statuses = observed.statuses
    check_no_gap(check, 1, observed)

    # 이웃한 두 메시지를 받은 시각의 차이 = 간격
    intervals = [b.t - a.t for a, b in zip(statuses, statuses[1:])]
    average = sum(intervals) / len(intervals)

    # CRIT-05 (EPS-12): 1초 동안의 간격 평균이 20 ± 1ms, 각 간격이 10 ~ 30ms
    check(1, "간격 평균 (CRIT-05)", f"{average * 1000:.2f}ms", "20 ± 1ms",
          abs(average - PERIOD_S) <= PERIOD_AVG_TOL_S)
    check(1, "간격 최소 (CRIT-05)", f"{min(intervals) * 1000:.2f}ms", f"{ms(PERIOD_MIN_S)} 이상",
          min(intervals) >= PERIOD_MIN_S)
    check(1, "간격 최대 (CRIT-05)", f"{max(intervals) * 1000:.2f}ms", f"{ms(PERIOD_MAX_S)} 이하",
          max(intervals) <= PERIOD_MAX_S)


def test_tc03_counter(bench_tx, check):
    """TC-03 카운터 (EPS-09).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 1초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(1.0)
    statuses = observed.statuses
    check_no_gap(check, 1, observed)

    # 받은 모든 연속한 두 메시지에서: 카운터 = (직전 카운터 + 1)을 16으로 나눈 나머지
    wrong = [(before.counter, after.counter) for before, after in zip(statuses, statuses[1:])
             if after.counter != (before.counter + 1) % 16]
    check(1, "카운터가 직전 + 1이 아닌 곳", f"{len(wrong)}곳" + (f" (처음: {wrong[0][0]} 다음 {wrong[0][1]})" if wrong else ""),
          "0곳", not wrong)
    check(1, "받은 카운터 값의 종류", f"{len({s.counter for s in statuses})}가지", "참고 (0 ~ 15면 16가지)")


def test_tc04_control_start(bench_tx, check):
    """TC-04 제어 시작과 목표각 (EPS-02, EPS-04, EPS-11).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    target = raw_angle(50.0)

    # 1단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 50.0도로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 1, EPS_ANGLE_CMD = 50.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 1 and s.angle_cmd_raw == target, RESPONSE_TIME_S, since=t0)
    check(1, "응답 시간: EPS_ACTIVE = 1, 목표각 50.0도 (CRIT-02)", elapsed(status, t0), f"{ms(RESPONSE_TIME_S)} 이하",
          status is not None)


@pytest.mark.parametrize("target_deg", [50.0, -50.0], ids=["a", "b"])
def test_tc05_follow_target(bench_tx, check, target_deg):
    """TC-05a·b 목표각 따라가기 (EPS-06). a = 왼쪽(+50도), b = 오른쪽(-50도).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    target = raw_angle(target_deg)
    direction = 1 if target > 0 else -1          # 움직이는 방향 (+ = 왼쪽)

    # 1단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 목표각으로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-03: 제한 시간(50도 = 25주기 500ms + 60ms) 안에 현재각이 목표각에 도착한다 (도착 = CRIT-01을 만족)
    limit_s = arrival_limit_s(target)
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target), limit_s, since=t0)
    check(1, "현재각 도착 시간 (CRIT-03)", elapsed(arrived, t0), f"{ms(limit_s)} 이하", arrived is not None)

    # CRIT-04: 이동하는 동안, 카운터가 연속인 두 메시지 사이에서 현재각의 변화가 2.2도 이하
    step_max = max_step_raw([s for s in bench_tx.since(t0) if s.t <= arrived.t])
    check(1, "한 주기 최대 이동량 (CRIT-04)", deg(step_max), f"{deg(STEP_LIMIT_RAW)} 이하", step_max <= STEP_LIMIT_RAW)

    # 2단계: 도착한 뒤 0.5초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(0.5)
    check_no_gap(check, 2, observed)

    # CRIT-01, CRIT-07: 관찰 구간 내내 현재각 = 목표각
    acts = [s.angle_act_raw for s in observed.statuses]
    check(2, "도착한 뒤의 현재각 (CRIT-01, CRIT-07)", deg_range(acts), f"{deg(target)} ± {deg(ACT_TOL_RAW)}",
          all(act_matches(a, target) for a in acts))

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 목표각을 허용 오차보다 더 지나치지 않는다 (한계는 CRIT-01)
    farthest = direction * max(direction * s.angle_act_raw for s in bench_tx.since(t0))
    check(2, "가장 멀리 간 현재각 (넘어가지 않음)", deg(farthest),
          f"{deg(target + direction * ACT_TOL_RAW)} {'이하' if direction > 0 else '이상'}",
          direction * (farthest - target) <= ACT_TOL_RAW)


def test_tc06_last_piece(bench_tx, check):
    """TC-06 마지막 조각 (EPS-06): 남은 차이가 2도보다 작으면 2도를 채우지 않고 목표각에 맞춘다.

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 50.0도에 도착할 때까지 기다린다
    arrive(bench_tx, check, 1, 50.0)

    # 2단계: STEER_ANGLE_REQ = 50.7도로 바꾼다 (STEER_ENABLE = 1 유지). t0 = 바꾼 첫 메시지를 보낸 시각
    target = raw_angle(50.7)
    t0 = bench_tx.set(angle_raw=target)

    # t0부터 60ms(응답 시간 40ms + 한 주기 20ms) 안에 현재각이 50.7도가 된다 (CRIT-01을 만족하는 첫 메시지)
    limit_s = RESPONSE_TIME_S + PERIOD_S
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target), limit_s, since=t0)
    check(2, "현재각 50.7도 도착 시간", elapsed(arrived, t0), f"{ms(limit_s)} 이하", arrived is not None)

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 50.8도 이하 (한계는 CRIT-01)
    bench_tx.observe(0.1)                         # 도착한 뒤 몇 주기 더 지켜본다
    highest = max(s.angle_act_raw for s in bench_tx.since(t0))
    check(2, "가장 큰 현재각 (넘어가지 않음)", deg(highest), f"{deg(target + ACT_TOL_RAW)} 이하",
          highest - target <= ACT_TOL_RAW)


def test_tc07_control_stop(bench_tx, check):
    """TC-07 제어 종료 (EPS-03, EPS-05, EPS-07, EPS-11).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    held = arrive(bench_tx, check, 1, 30.0)

    # 2단계: STEER_ENABLE = 0으로 바꾼다 (STEER_ANGLE_REQ = 30.0도 유지). t0 = 바꾼 첫 메시지를 보낸 시각
    t0 = bench_tx.set(enable=0)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 0, EPS_ANGLE_CMD = 0.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 0 and s.angle_cmd_raw == 0, RESPONSE_TIME_S, since=t0)
    check(2, "응답 시간: EPS_ACTIVE = 0, 목표각 0.0도 (CRIT-02)", elapsed(status, t0), f"{ms(RESPONSE_TIME_S)} 이하",
          status is not None)

    # 3단계: 이어서 1초 동안 EPS_STEER_STATUS를 받는다
    observed = bench_tx.observe(1.0)
    statuses = observed.statuses
    check_no_gap(check, 3, observed)

    # CRIT-07: 관찰 구간 내내 제어 중이 아니고, 목표각 0, 현재각은 30.0도 그대로 (CRIT-01)
    check(3, "EPS_ACTIVE", values([s.active for s in statuses]), "0", all(s.active == 0 for s in statuses))
    check(3, "목표각 EPS_ANGLE_CMD", deg_range([s.angle_cmd_raw for s in statuses]), "0.0도",
          all(s.angle_cmd_raw == 0 for s in statuses))
    check(3, "현재각 EPS_ANGLE_ACT (CRIT-01)", deg_range([s.angle_act_raw for s in statuses]),
          f"{deg(held)} ± {deg(ACT_TOL_RAW)}", all(act_matches(s.angle_act_raw, held) for s in statuses))


def test_tc08_ignore_request_when_off(bench_tx, check):
    """TC-08 꺼져 있을 때 요청각 무시 (EPS-03, EPS-05, EPS-07).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계: 요청각 50.0도 / 2단계: 요청각 -30.0도. 둘 다 STEER_ENABLE = 0을 유지한다
    for step, request_deg in ((1, 50.0), (2, -30.0)):
        bench_tx.set(angle_raw=raw_angle(request_deg))

        # 0.5초 동안 EPS_STEER_STATUS를 받는다
        observed = bench_tx.observe(0.5)
        statuses = observed.statuses
        check_no_gap(check, step, observed)

        # CRIT-07: 관찰 구간 내내 제어 중이 아니고, 목표각 0, 현재각 0 (CRIT-01)
        check(step, f"요청각 {request_deg}도일 때 EPS_ACTIVE", values([s.active for s in statuses]), "0",
              all(s.active == 0 for s in statuses))
        check(step, f"요청각 {request_deg}도일 때 목표각", deg_range([s.angle_cmd_raw for s in statuses]), "0.0도",
              all(s.angle_cmd_raw == 0 for s in statuses))
        check(step, f"요청각 {request_deg}도일 때 현재각 (CRIT-01)", deg_range([s.angle_act_raw for s in statuses]),
              "0.0도 ± 0.1도", all(act_matches(s.angle_act_raw, 0) for s in statuses))


def test_tc09_restart_control(bench_tx, check):
    """TC-09 다시 켜기 (EPS-02, EPS-04, EPS-06, EPS-11): 껐다 켜면 유지되던 현재각에서 새 목표각으로 따라간다.

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    held = arrive(bench_tx, check, 1, 30.0)

    # 2단계(준비): STEER_ENABLE = 0으로 바꾼다. CRIT-02: 40ms 안에 EPS_ACTIVE = 0
    t0 = bench_tx.set(enable=0)
    status = bench_tx.wait_for(lambda s: s.active == 0, RESPONSE_TIME_S, since=t0)
    check(2, "준비: 응답 시간 EPS_ACTIVE = 0 (CRIT-02)", elapsed(status, t0), f"{ms(RESPONSE_TIME_S)} 이하",
          status is not None)

    # 3단계: STEER_ENABLE = 1, STEER_ANGLE_REQ = 10.0도로 바꾼다. t0 = 바꾼 첫 메시지를 보낸 시각
    target = raw_angle(10.0)
    t0 = bench_tx.set(enable=1, angle_raw=target)

    # CRIT-02: t0부터 40ms 안에 EPS_ACTIVE = 1, EPS_ANGLE_CMD = 10.0도인 상태 메시지가 온다
    status = bench_tx.wait_for(lambda s: s.active == 1 and s.angle_cmd_raw == target, RESPONSE_TIME_S, since=t0)
    check(3, "응답 시간: EPS_ACTIVE = 1, 목표각 10.0도 (CRIT-02)", elapsed(status, t0), f"{ms(RESPONSE_TIME_S)} 이하",
          status is not None)

    # 4단계: 현재각이 30.0도에서 10.0도로 도착할 때까지 기다린다 (t0는 3단계의 값)
    # CRIT-03: 제한 시간(20도 = 10주기 200ms + 60ms) 안에 도착한다
    limit_s = arrival_limit_s(held - target)
    arrived = bench_tx.wait_for(lambda s: act_matches(s.angle_act_raw, target), limit_s, since=t0)
    check(4, "현재각 30.0도 → 10.0도 도착 시간 (CRIT-03)", elapsed(arrived, t0), f"{ms(limit_s)} 이하",
          arrived is not None)

    # CRIT-04: 이동하는 동안, 카운터가 연속인 두 메시지 사이에서 현재각의 변화가 2.2도 이하
    step_max = max_step_raw([s for s in bench_tx.since(t0) if s.t <= arrived.t])
    check(4, "한 주기 최대 이동량 (CRIT-04)", deg(step_max), f"{deg(STEP_LIMIT_RAW)} 이하", step_max <= STEP_LIMIT_RAW)

    # 넘어가지 않음: t0 이후 받은 모든 현재각이 9.9도 이상 (한계는 CRIT-01)
    bench_tx.observe(0.1)                         # 도착한 뒤 몇 주기 더 지켜본다
    lowest = min(s.angle_act_raw for s in bench_tx.since(t0))
    check(4, "가장 작은 현재각 (넘어가지 않음)", deg(lowest), f"{deg(target - ACT_TOL_RAW)} 이상",
          target - lowest <= ACT_TOL_RAW)


def test_tc10_speed_has_no_effect(bench_tx, check):
    """TC-10 차속은 영향 없음 (EPS-10).

    사전 조건: PRE-01, PRE-02, PRE-03.
    """
    # 1단계(준비): 켜고 30.0도에 도착할 때까지 기다린다
    target = arrive(bench_tx, check, 1, 30.0)

    # 2단계: 차속 100.00km/h / 3단계: 차속 0.00km/h
    for step, speed_kph in ((2, 100.0), (3, 0.0)):
        bench_tx.set(speed_raw=raw_speed(speed_kph))

        # 0.5초 동안 EPS_STEER_STATUS를 받는다
        observed = bench_tx.observe(0.5)
        statuses = observed.statuses
        check_no_gap(check, step, observed)

        # CRIT-07: 관찰 구간 내내 제어 중이고, 목표각 30.0도, 현재각 30.0도 (CRIT-01)
        check(step, f"차속 {speed_kph:.0f}km/h일 때 EPS_ACTIVE", values([s.active for s in statuses]), "1",
              all(s.active == 1 for s in statuses))
        check(step, f"차속 {speed_kph:.0f}km/h일 때 목표각", deg_range([s.angle_cmd_raw for s in statuses]), deg(target),
              all(s.angle_cmd_raw == target for s in statuses))
        check(step, f"차속 {speed_kph:.0f}km/h일 때 현재각 (CRIT-01)", deg_range([s.angle_act_raw for s in statuses]),
              f"{deg(target)} ± {deg(ACT_TOL_RAW)}", all(act_matches(s.angle_act_raw, target) for s in statuses))
