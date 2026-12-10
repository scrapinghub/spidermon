import pytest

pytest.importorskip("scrapy")

from spidermon import MonitorSuite
from spidermon.contrib.scrapy.monitors import (
    SPIDERMON_MAX_REQUESTS_PER_ITEM,
    SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE,
    SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES,
    PeriodicRequestsPerItemMonitorSuite,
    RequestsPerItemCloseMonitor,
    RequestsPerItemMonitor,
    SpiderCloseMonitorSuite,
)
from spidermon.contrib.scrapy.runners import SpiderMonitorRunner

LIMIT = SPIDERMON_MAX_REQUESTS_PER_ITEM
AT_CLOSE = SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE
BREACHES = SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES


def run_check(data, monitor):
    """Run one check, like one periodic execution, and return its result."""
    runner = SpiderMonitorRunner(spider=data["spider"])
    runner.run(MonitorSuite(monitors=[monitor]), **data)
    return runner.result.monitor_results[0]


def make_checker(make_data, settings, monitor=RequestsPerItemMonitor):
    data = make_data(settings)
    data.pop("runner")
    return data, lambda: run_check(data, monitor)


def set_stats(data, requests=None, items=None):
    if requests is not None:
        data["stats"]["downloader/request_count"] = requests
    if items is not None:
        data["stats"]["item_scraped_count"] = items


# Periodic monitor


def test_periodic_fails_after_default_four_consecutive_breaches(make_data):
    data, check = make_checker(make_data, {LIMIT: 1})
    set_stats(data, requests=30, items=10)
    for _ in range(3):
        assert check().error is None
    error = check().error
    assert "Too many requests per item (3.00, 30 requests for 10 items" in error
    assert "the maximum is 1" in error
    assert "in 4 consecutive checks, the limit is 4" in error


def test_periodic_keeps_failing_after_the_limit(make_data):
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: 2})
    set_stats(data, requests=30, items=10)
    results = [check().error for _ in range(4)]
    assert results[0] is None
    assert all(results[1:])


def test_periodic_breaches_reset_when_ratio_recovers(make_data):
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: 3})
    set_stats(data, requests=30, items=10)
    assert check().error is None
    assert check().error is None
    set_stats(data, requests=30, items=30)  # back under the limit
    assert check().error is None
    set_stats(data, requests=60, items=20)  # over again, counting restarts
    assert check().error is None
    assert check().error is None
    assert check().error is not None


def test_periodic_custom_breaches(make_data):
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: 2})
    set_stats(data, requests=30, items=10)
    assert check().error is None
    assert check().error is not None


@pytest.mark.parametrize("breaches", [1, 0, -3])
def test_periodic_single_breach_fails_immediately(make_data, breaches):
    """One breach is enough, and values below 1 are treated as 1."""
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: breaches})
    set_stats(data, requests=30, items=10)
    assert check().error is not None


def test_periodic_passes_at_and_under_limit(make_data):
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: 1})
    set_stats(data, requests=10, items=10)
    assert check().error is None
    set_stats(data, requests=5, items=10)
    assert check().error is None


def test_periodic_fractional_limit(make_data):
    data, check = make_checker(make_data, {LIMIT: 1.5, BREACHES: 1})
    set_stats(data, requests=15, items=10)
    assert check().error is None
    set_stats(data, requests=16, items=10)
    assert check().error is not None


def test_periodic_requests_and_no_items_counts_as_breach(make_data):
    data, check = make_checker(make_data, {LIMIT: 5, BREACHES: 1})
    set_stats(data, requests=20)
    assert "20 requests for 0 items" in check().error


def test_periodic_passes_without_requests(make_data):
    data, check = make_checker(make_data, {LIMIT: 1, BREACHES: 1})
    set_stats(data, requests=0)
    assert check().error is None


@pytest.mark.parametrize("settings", [{}, {LIMIT: 0}, {LIMIT: -1}])
def test_periodic_disabled(make_data, settings):
    """Disabled by default, and by a non-positive limit."""
    data, check = make_checker(make_data, {**settings, BREACHES: 1})
    set_stats(data, requests=99999, items=1)
    assert check().error is None


# Spider close monitor


def test_close_fails_over_limit(make_data):
    data, check = make_checker(
        make_data, {AT_CLOSE: 2}, monitor=RequestsPerItemCloseMonitor
    )
    set_stats(data, requests=30, items=10)
    error = check().error
    assert "Too many requests per item (3.00, 30 requests for 10 items" in error
    assert "the maximum is 2" in error


def test_close_passes_at_and_under_limit(make_data):
    data, check = make_checker(
        make_data, {AT_CLOSE: 2}, monitor=RequestsPerItemCloseMonitor
    )
    set_stats(data, requests=20, items=10)
    assert check().error is None
    set_stats(data, requests=5, items=10)
    assert check().error is None


def test_close_fails_with_requests_and_no_items(make_data):
    data, check = make_checker(
        make_data, {AT_CLOSE: 5}, monitor=RequestsPerItemCloseMonitor
    )
    set_stats(data, requests=20)
    assert "20 requests for 0 items" in check().error


def test_close_passes_without_requests(make_data):
    data, check = make_checker(
        make_data, {AT_CLOSE: 1}, monitor=RequestsPerItemCloseMonitor
    )
    set_stats(data, requests=0)
    assert check().error is None


@pytest.mark.parametrize("settings", [{}, {AT_CLOSE: 0}, {AT_CLOSE: -1}])
def test_close_disabled(make_data, settings):
    data, check = make_checker(make_data, settings, monitor=RequestsPerItemCloseMonitor)
    set_stats(data, requests=99999, items=1)
    assert check().error is None


def test_close_does_not_fall_back_to_the_periodic_setting(make_data):
    data, check = make_checker(
        make_data, {LIMIT: 1}, monitor=RequestsPerItemCloseMonitor
    )
    set_stats(data, requests=99999, items=1)
    assert check().error is None


def test_periodic_does_not_use_the_close_setting(make_data):
    data, check = make_checker(make_data, {AT_CLOSE: 1, BREACHES: 1})
    set_stats(data, requests=99999, items=1)
    assert check().error is None


# Suites


def test_periodic_suite_contains_monitor():
    assert PeriodicRequestsPerItemMonitorSuite.monitors == [RequestsPerItemMonitor]


def test_close_monitor_is_in_spider_close_suite():
    assert RequestsPerItemCloseMonitor in SpiderCloseMonitorSuite.monitors
    assert RequestsPerItemMonitor not in SpiderCloseMonitorSuite.monitors
