"""Unit tests cho Bonus B1: StickyRouter (canary sticky theo session)."""

from lab.canary import StickyRouter


def _find_session_in_bucket_range(router: StickyRouter, lo: int, hi: int) -> str:
    for i in range(10000):
        sid = f"ticket-{i}"
        if lo <= router.bucket(sid) < hi:
            return sid
    raise AssertionError(f"Không tìm thấy session trong khoảng bucket [{lo}, {hi})")


def test_sticky_assignment_survives_canary_ramp_up():
    """Tăng tỉ lệ canary 5% -> 25% -> 50% không được làm đổi bundle của session đang mở."""
    router = StickyRouter()
    router.set_percent(5)

    # Session có bucket trong [10, 20): ở 5% được gán stable, nhưng nếu bốc thăm lại ở 25%/50% sẽ bị đổi sang canary.
    sid_mid = _find_session_in_bucket_range(router, 10, 20)
    assert router.assign(sid_mid) == "stable"

    router.set_percent(25)
    assert router.assign(sid_mid) == "stable"

    router.set_percent(50)
    assert router.assign(sid_mid) == "stable"

    # Session mới cùng dải bucket khi mở ở 50% sẽ vào canary.
    sid_new = _find_session_in_bucket_range(router, 20, 45)
    assert router.assign(sid_new) == "canary"


def test_abort_routes_new_sessions_to_stable_and_returns_sorted_canary_sessions():
    """Khi abort, canary_percent về 0, session mới đi stable, session canary cũ giữ nguyên để drain."""
    router = StickyRouter()
    router.set_percent(50)

    c1 = _find_session_in_bucket_range(router, 0, 10)
    c2 = _find_session_in_bucket_range(router, 10, 20)
    s1 = _find_session_in_bucket_range(router, 60, 80)

    assert router.assign(c2) == "canary"
    assert router.assign(c1) == "canary"
    assert router.assign(s1) == "stable"

    to_drain = router.abort()
    assert router.aborted is True
    assert router.canary_percent == 0
    assert to_drain == sorted([c1, c2])

    # Session đang mở vẫn giữ cohort cũ sau abort
    assert router.assign(c1) == "canary"
    assert router.assign(s1) == "stable"

    # Session mới kể cả có bucket nhỏ vẫn phải đi stable
    c_new = _find_session_in_bucket_range(router, 0, 5)
    if c_new in router.assignments:
        router.end_session(c_new)
    assert router.assign(c_new) == "stable"
