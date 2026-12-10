import datetime
import json
import math
import os
from typing import ClassVar

from spidermon import Monitor, monitors
from spidermon.contrib.monitors.mixins.stats import StatsMonitorMixin
from spidermon.exceptions import NotConfigured
from spidermon.utils.settings import getdictorlist
from spidermon.utils.zyte import Client

from .base import BaseScrapyMonitor, BaseStatMonitor

SPIDERMON_EXPECTED_FINISH_REASONS = "SPIDERMON_EXPECTED_FINISH_REASONS"
SPIDERMON_UNWANTED_HTTP_CODES = "SPIDERMON_UNWANTED_HTTP_CODES"
SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT = "SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT"
SPIDERMON_MAX_EXECUTION_TIME = "SPIDERMON_MAX_EXECUTION_TIME"
SPIDERMON_MAX_RETRIES = "SPIDERMON_MAX_RETRIES"
SPIDERMON_MIN_SUCCESSFUL_REQUESTS = "SPIDERMON_MIN_SUCCESSFUL_REQUESTS"
SPIDERMON_MAX_REQUESTS_ALLOWED = "SPIDERMON_MAX_REQUESTS_ALLOWED"
SPIDERMON_MAX_REQUESTS_PER_ITEM = "SPIDERMON_MAX_REQUESTS_PER_ITEM"
SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE = "SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE"
SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES = "SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES"
REQUESTS_PER_ITEM_BREACHES_STAT = "spidermon_requests_per_item/consecutive_breaches"
SPIDERMON_JOBS_COMPARISON = "SPIDERMON_JOBS_COMPARISON"
SPIDERMON_JOBS_COMPARISON_STATES = "SPIDERMON_JOBS_COMPARISON_STATES"
SPIDERMON_JOBS_COMPARISON_TAGS = "SPIDERMON_JOBS_COMPARISON_TAGS"
SPIDERMON_JOBS_COMPARISON_CLOSE_REASONS = "SPIDERMON_JOBS_COMPARISON_CLOSE_REASONS"
SPIDERMON_JOBS_COMPARISON_THRESHOLD = "SPIDERMON_JOBS_COMPARISON_THRESHOLD"
SPIDERMON_JOBS_COMPARISON_ARGUMENTS = "SPIDERMON_JOBS_COMPARISON_ARGUMENTS"
SPIDERMON_JOBS_COMPARISON_ARGUMENTS_ENABLED = (
    "SPIDERMON_JOBS_COMPARISON_ARGUMENTS_ENABLED"
)
SPIDERMON_ITEM_COUNT_INCREASE = "SPIDERMON_ITEM_COUNT_INCREASE"
SPIDERMON_FIELD_COVERAGE_TOLERANCE = "SPIDERMON_FIELD_COVERAGE_TOLERANCE"
SPIDERMON_MAX_FEED_EXPORT_FAILURES = "SPIDERMON_MAX_FEED_EXPORT_FAILURES"


@monitors.name("Extracted Items Monitor")
class ItemCountMonitor(BaseStatMonitor):
    """Check if spider extracted the minimum number of items.

    You can configure it using ``SPIDERMON_MIN_ITEMS`` setting.
    There's **NO** default value for this setting, if you try to use this
    monitor without setting it, it'll raise a ``NotConfigured`` exception.
    """

    stat_name = "item_scraped_count"
    threshold_setting = "SPIDERMON_MIN_ITEMS"
    assert_type = ">="


@monitors.name("Critical Count Monitor")
class CriticalCountMonitor(BaseStatMonitor):
    """Check for critical errors in the spider log.

    You can configure it using ``SPIDERMON_MAX_CRITICALS`` setting.
    There's **NO** default value for this setting, if you try to use this
    monitor without setting it, it'll raise a ``NotConfigured`` exception.

    If the job doesn't have any critical error, the monitor will be skipped.
    """

    stat_name = "log_count/CRITICAL"
    threshold_setting = "SPIDERMON_MAX_CRITICALS"
    assert_type = "<="
    fail_if_stat_missing = False


@monitors.name("Error Count Monitor")
class ErrorCountMonitor(BaseStatMonitor):
    """Check for errors in the spider log.

    You can configure it using ``SPIDERMON_MAX_ERRORS`` setting.
    There's **NO** default value for this setting, if you try to use this
    monitor without setting it, it'll raise a ``NotConfigured`` exception.

    If the job doesn't have any error, the monitor will be skipped.
    """

    stat_name = "log_count/ERROR"
    threshold_setting = "SPIDERMON_MAX_ERRORS"
    assert_type = "<="
    fail_if_stat_missing = False


@monitors.name("Warning Count Monitor")
class WarningCountMonitor(BaseStatMonitor):
    """Check for warnings in the spider log.

    You can configure it using ``SPIDERMON_MAX_WARNINGS`` setting.
    There's **NO** default value for this setting, if you try to use this
    monitor without setting it, it'll raise a ``NotConfigured`` exception.

    If the job doesn't have any warning, the monitor will be skipped.
    """

    stat_name = "log_count/WARNING"
    threshold_setting = "SPIDERMON_MAX_WARNINGS"
    assert_type = "<="
    fail_if_stat_missing = False


@monitors.name("Finish Reason Monitor")
class FinishReasonMonitor(BaseScrapyMonitor):
    """Check if a job has a expected finish reason.

    You can configure the expected reason with the
    ``SPIDERMON_EXPECTED_FINISH_REASONS``, it should be an ``iterable`` of
    valid finish reasons.

    The default value of this settings is: ``['finished', ]``.
    """

    @monitors.name("Should have the expected finished reason(s)")
    def test_should_finish_with_expected_reason(self):
        expected_reasons = self.crawler.settings.getlist(
            SPIDERMON_EXPECTED_FINISH_REASONS,
            ("finished",),
        )
        finished_reason = self.stats.get("finish_reason")
        msg = f'Finished with "{finished_reason}" the expected reasons are {expected_reasons}'
        self.assertTrue(finished_reason in expected_reasons, msg=msg)


@monitors.name("Unwanted HTTP codes monitor")
class UnwantedHTTPCodesMonitor(BaseScrapyMonitor):
    """Check for maximum number of unwanted HTTP codes.

    You can configure it using ``SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT`` setting
    or ``SPIDERMON_UNWANTED_HTTP_CODES`` setting

    This monitor fails if during the spider execution, we receive
    more than the number of ``SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT``
    setting for at least one of the HTTP Status Codes in the list defined in
    ``SPIDERMON_UNWANTED_HTTP_CODES`` setting.

    Default values are:

    .. highlight:: python
    .. code-block:: python

        SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT = 10
        SPIDERMON_UNWANTED_HTTP_CODES = [400, 407, 429, 500, 502, 503, 504, 523, 540, 541]

    ``SPIDERMON_UNWANTED_HTTP_CODES`` can also be a dictionary with the HTTP Status Code
    as key and the maximum number of accepted responses with that code.

    With the following setting, the monitor will fail if more than 100 responses are
    404 errors or at least one 500 error:

    .. highlight:: python
    .. code-block:: python

        SPIDERMON_UNWANTED_HTTP_CODES = {
            400: 100,
            500: 0,
        }

    Furthermore, instead of being a numeric value, the code accepts a dictionary which can
    contain any of two keys: ``max_count`` and ``max_percentage``. The former refers to an
    absolute value and works the same way as setting an integer value. The latter refers
    to a max_percentage of the total number of requests the spider made. If both are set, the
    monitor will fail if any of the conditions are met. If none are set, it will default to
    ``DEFAULT_UNWANTED_HTTP_CODES_MAX_COUNT``.

    With the following setting, the monitor will fail if it has at least one 500 error or
    if there are more than ``min(100, 0.5 * total requests)`` 400 responses.

    .. highlight:: python
    .. code-block:: python

        SPIDERMON_UNWANTED_HTTP_CODES = {
            400: {"max_count": 100, "max_percentage": 0.5},
            500: 0,
        }

    """

    DEFAULT_UNWANTED_HTTP_CODES_MAX_COUNT = 10
    DEFAULT_UNWANTED_HTTP_CODES: ClassVar[list[int]] = [
        400,
        407,
        429,
        500,
        502,
        503,
        504,
        523,
        540,
        541,
    ]

    @monitors.name("Should not hit the limit of unwanted http status")
    def test_check_unwanted_http_codes(self):
        unwanted_http_codes = getdictorlist(
            self.crawler,
            SPIDERMON_UNWANTED_HTTP_CODES,
            self.DEFAULT_UNWANTED_HTTP_CODES,
        )

        errors_max_count = self.crawler.settings.getint(
            SPIDERMON_UNWANTED_HTTP_CODES_MAX_COUNT,
            self.DEFAULT_UNWANTED_HTTP_CODES_MAX_COUNT,
        )

        if not isinstance(unwanted_http_codes, dict):
            unwanted_http_codes = dict.fromkeys(unwanted_http_codes, errors_max_count)

        requests = self.stats.get("downloader/request_count", 0)
        for code_key, max_errors_orig in unwanted_http_codes.items():
            code = int(code_key)
            max_errors = max_errors_orig
            count = self.stats.get(f"downloader/response_status_count/{code}", 0)

            percentage_trigger = False

            if isinstance(max_errors, dict):
                absolute_max_errors = max_errors.get("max_count")
                percentual_max_errors = max_errors.get("max_percentage")

                # if the user passed an empty dict, use the default count
                if not absolute_max_errors and not percentual_max_errors:
                    max_errors = self.DEFAULT_UNWANTED_HTTP_CODES_MAX_COUNT

                else:
                    # calculate the max errors based on percentage
                    # if there's no percentage set, take the number
                    # of requests as this is the same as disabling the check
                    calculated_percentage_errors = int(
                        percentual_max_errors * requests
                        if percentual_max_errors
                        else requests,
                    )

                    # takes the minimum of the two values.
                    # if no absolute max errors were set, take the number
                    # of requests as this effectively disables this check
                    max_errors = min(
                        absolute_max_errors or requests,
                        calculated_percentage_errors,
                    )

                    # if the max errors were defined by the percentage, remember it
                    # so we can properly format the error message.
                    percentage_trigger = max_errors == calculated_percentage_errors

            stat_message = (
                f"This exceeds the limit of {max_errors} ({percentual_max_errors * 100}% of {requests} total requests)"
                if percentage_trigger
                else f"This exceeds the limit of {max_errors}"
            )

            msg = f"Found {count} Responses with status code={code} - " + stat_message
            self.assertTrue(count <= max_errors, msg=msg)


@monitors.name("Feed Export Monitor")
class FeedExportMonitor(BaseScrapyMonitor):
    """Check if any feed export failed.

    You can configure the maximum number of failed feed exports allowed with
    the ``SPIDERMON_MAX_FEED_EXPORT_FAILURES`` setting. Defaults to ``0``.

    This relies on the ``feedexport/failed_count/<storage>`` stats that
    Scrapy sets for each configured feed storage.
    """

    @monitors.name("Should not exceed the maximum number of failed feed exports")
    def test_should_not_have_failed_feed_exports(self):
        max_failures = self.crawler.settings.getint(
            SPIDERMON_MAX_FEED_EXPORT_FAILURES,
            0,
        )
        failures = sum(
            count
            for key, count in self.data.stats.items()
            if key.startswith("feedexport/failed_count/")
        )
        self.assertLessEqual(
            failures,
            max_failures,
            msg=f"Found {failures} failed feed export(s), the limit is {max_failures}",
        )


@monitors.name("Downloader Exceptions monitor")
class DownloaderExceptionMonitor(BaseStatMonitor):
    """This monitor checks if the amount of downloader
    exceptions (timeouts, rejected connections, etc.) is
    lesser or equal to a specified threshold.

    This amount is provided by ``downloader/exception_count``
    value of your job statistics. If the value is not available
    in the statistics (i.e., no exception was raised), the monitor
    will be skipped.

    Configure the threshold using the ``SPIDERMON_MAX_DOWNLOADER_EXCEPTIONS``
    setting. There's **NO** default value for this setting.
    If you try to use this monitor without a value specified, a
    ``NotConfigured`` exception will be raised.
    """

    stat_name = "downloader/exception_count"
    threshold_setting = "SPIDERMON_MAX_DOWNLOADER_EXCEPTIONS"
    assert_type = "<="
    fail_if_stat_missing = False


@monitors.name("Retry Count monitor")
class RetryCountMonitor(BaseScrapyMonitor):
    """Check if any requests have reached the maximum amount of retries
    and the crawler had to drop those requests.

    You can configure it using the ``SPIDERMON_MAX_RETRIES`` setting.
    The default is ``-1`` which disables the monitor.
    """

    @monitors.name(
        "Should not hit the limit of requests that reached the maximum retry amount",
    )
    def test_maximum_retries(self):
        max_reached = self.stats.get("retry/max_reached", 0)
        threshold = self.crawler.settings.getint(SPIDERMON_MAX_RETRIES, -1)
        if threshold < 0:
            return
        msg = f"Too many requests ({max_reached}) reached the maximum retry amount"
        self.assertLessEqual(max_reached, threshold, msg=msg)


@monitors.name("Successful Requests monitor")
class SuccessfulRequestsMonitor(BaseScrapyMonitor):
    """Check the amount of successful requests.

    You can configure it using the ``SPIDERMON_MIN_SUCCESSFUL_REQUESTS`` setting.
    """

    @monitors.name("Should have at least the minimum number of successful requests")
    def test_minimum_successful_requests(self):
        requests = self.stats.get("downloader/response_status_count/200", 0)
        threshold = self.crawler.settings.getint(SPIDERMON_MIN_SUCCESSFUL_REQUESTS, 0)
        msg = f"Too few ({requests}) successful requests"
        self.assertGreaterEqual(requests, threshold, msg=msg)


@monitors.name("Total Requests monitor")
class TotalRequestsMonitor(BaseScrapyMonitor):
    """Check the total amount of requests.

    You can configure it using the ``SPIDERMON_MAX_REQUESTS_ALLOWED`` setting.
    The default is ``-1`` which disables the monitor.
    """

    @monitors.name("Should not hit the total limit of requests")
    def test_request_count_exceeded_limit(self):
        requests = self.stats.get("downloader/request_count", 0)
        threshold = self.crawler.settings.getint(SPIDERMON_MAX_REQUESTS_ALLOWED, -1)
        if threshold < 0:
            return
        msg = f"Too many ({requests}) requests"
        self.assertLessEqual(requests, threshold, msg=msg)


def _requests_per_item(stats):
    """Return ``(requests, items, ratio)``, or ``None`` if no request was made.

    A spider that made requests but scraped no items counts as ``requests``
    requests per item.
    """
    requests = stats.get("downloader/request_count", 0)
    if not requests:
        return None
    items = stats.get("item_scraped_count", 0)
    return requests, items, requests / max(items, 1)


@monitors.name("Requests Per Item Monitor")
class RequestsPerItemMonitor(BaseScrapyMonitor):
    """Check that the spider does not make too many requests per scraped item
    during the crawl.

    It is meant to run periodically (see
    :class:`.suites.PeriodicRequestsPerItemMonitorSuite`), for example to close
    the spider on a retry loop while the job is still running.

    You can configure it using these settings:

    * ``SPIDERMON_MAX_REQUESTS_PER_ITEM``: the check is over the limit if
      ``downloader/request_count`` divided by ``item_scraped_count`` is greater
      than this value. For example, ``1`` allows at most one request per item.
      A spider that made requests but has scraped no items yet counts as
      ``request_count`` requests per item. The default is unset, which disables
      the monitor. A value of ``0`` or lower also disables it.

    * ``SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES``: the monitor only fails once
      the check has been over the limit this many times *in a row*. Going back
      under the limit resets the count. The default is ``4``.

    .. note::
        Early in a crawl, requests for listing pages may be made before any
        item is scraped. Use a long enough interval, or enough breaches, to
        avoid false failures.
    """

    @monitors.name("Should not exceed the maximum requests per item")
    def test_requests_per_item(self):
        threshold = self.crawler.settings.getfloat(SPIDERMON_MAX_REQUESTS_PER_ITEM, 0)
        if threshold <= 0:
            return
        max_breaches = max(
            self.crawler.settings.getint(SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES, 4),
            1,
        )
        stats = self.crawler.stats
        current = _requests_per_item(self.stats)
        if current is None or current[2] <= threshold:
            stats.set_value(REQUESTS_PER_ITEM_BREACHES_STAT, 0)
            return
        requests, items, ratio = current
        breaches = stats.get_value(REQUESTS_PER_ITEM_BREACHES_STAT, 0) + 1
        stats.set_value(REQUESTS_PER_ITEM_BREACHES_STAT, breaches)
        msg = (
            f"Too many requests per item ({ratio:.2f}, {requests} requests for "
            f"{items} items, the maximum is {threshold:g}) in {breaches} "
            f"consecutive checks, the limit is {max_breaches}"
        )
        self.assertLess(breaches, max_breaches, msg=msg)


@monitors.name("Requests Per Item Close Monitor")
class RequestsPerItemCloseMonitor(BaseScrapyMonitor):
    """Check the final number of requests per scraped item when the spider closes.

    You can configure it using the ``SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE``
    setting: the monitor fails if ``downloader/request_count`` divided by
    ``item_scraped_count`` is greater than that value. This is separate from
    ``SPIDERMON_MAX_REQUESTS_PER_ITEM``, which is used by
    :class:`RequestsPerItemMonitor`, so the final limit can be stricter than
    the one used to close a running spider. A spider that made requests but
    scraped no items counts as ``request_count`` requests per item.

    The default is unset, which disables the monitor. A value of ``0`` or lower
    also disables it.
    """

    @monitors.name("Should not exceed the maximum requests per item at close")
    def test_requests_per_item_at_close(self):
        threshold = self.crawler.settings.getfloat(
            SPIDERMON_MAX_REQUESTS_PER_ITEM_AT_CLOSE,
            0,
        )
        if threshold <= 0:
            return
        current = _requests_per_item(self.stats)
        if current is None:
            return
        requests, items, ratio = current
        msg = (
            f"Too many requests per item ({ratio:.2f}, {requests} requests for "
            f"{items} items, the maximum is {threshold:g})"
        )
        self.assertLessEqual(ratio, threshold, msg=msg)


@monitors.name("Item Validation Monitor")
class ItemValidationMonitor(BaseStatMonitor):
    """This monitor checks if the amount of validation errors
    is lesser or equal to a specified threshold.

    This amount is provided by ``spidermon/validation/fields/errors``
    value of your job statistics. If the value is not available
    in the statistics (i.e., no validation errors), the monitor
    will be skipped.

    .. warning::

       You need to enable item validation in your project so
       this monitor can be used.

    Configure the threshold using the ``SPIDERMON_MAX_ITEM_VALIDATION_ERRORS``
    setting. There's **NO** default value for this setting.
    If you try to use this monitor without a value specified, a
    ``NotConfigured`` exception will be raised.
    """

    stat_name = "spidermon/validation/fields/errors"
    threshold_setting = "SPIDERMON_MAX_ITEM_VALIDATION_ERRORS"
    assert_type = "<="
    fail_if_stat_missing = False


@monitors.name("Field Coverage Monitor")
class FieldCoverageMonitor(BaseScrapyMonitor):
    """Validate if field coverage rules are met.

    To use this monitor you need to enable the ``SPIDERMON_ADD_FIELD_COVERAGE``
    setting, which will add information about field coverage to your spider
    statistics.

    To define your field coverage rules create a dictionary containing the
    expected coverage for each field you want to monitor.

    As an example, if the items you are returning from your spider are Python dictionaries
    with the following format:

    .. code-block:: python

        {
            "field_1": "some_value",
            "field_2": "some_value",
            "field_3": {
                "field_3_1": "some_value",
                "field_3_2": "some_value",
            },
        }

    A set of rules may be defined as follows:

    .. code-block:: python

        # project/settings.py
        SPIDERMON_FIELD_COVERAGE_RULES = {
            "dict/field_1": 0.4,  # Expected 40% coverage for field_1
            "dict/field_2": 1.0,  # Expected 100% coverage for field_2
            "dict/field_3": 0.8,  # Expected 80% coverage for parent field_3
            "dict/field_3/field_3_1": 0.5,  # Expected 50% coverage for nested field_3_1
        }

    You are not obligated to set rules for every field, just for the ones in which you are interested.
    Also, you can monitor nested fields if available in your returned items.

    If a field returned by your spider is a list of dicts (or objects) and you want to check their
    coverage, that is also possible. You need to set the ``SPIDERMON_LIST_FIELDS_COVERAGE_LEVELS``
    setting. This value represents for how many levels inside the list the coverage will be computed
    (if the objects inside the list also have fields that are objects/lists).
    The coverage for list fields is computed in two ways: with
    respect to the total items scraped (these values can be greater than 1) and with respect to the
    total of items in the list. The stats are in the following form:

    .. code-block:: python

        {
            "spidermon_field_coverage/dict/field2/_items/nested_field1": "some_value",
            "spidermon_field_coverage/dict/field2/nested_field1": "other_value",
        }

    The stat containing `_items` means it is calculated based on the total list items, while the
    other, based on the total number of scraped items.

    If the objects in the list also contain another list field, that coverage is also computed in
    both ways, with the total list items considered for the `_items` stat that of the innermost list.

    In case you have a job without items scraped, and you want to skip this test, you have to enable the
    ``SPIDERMON_FIELD_COVERAGE_SKIP_IF_NO_ITEM`` setting to avoid the field coverage monitor error.

    .. warning::

       Rules for nested fields will be validated against the total number of items returned.

       For the example below, rule for ``dict/field_3/field_3_1`` will validate if 50%
       of **all** items returned contains ``field_3_1``, not just the ones that contain
       parent ``field_3``.

    .. note::
       If you are returning an item type other than a dictionary, replace `dict` by the
       class name of the item you are returning.

       Considering you have an item defined as:

       .. code-block:: python

           class MyCustomItem(scrapy.Item):
               field_1 = scrapy.Field()
               field_2 = scrapy.Field()

       You must define the field coverage rules as follows:

       .. code-block:: python

           SPIDERMON_FIELD_COVERAGE_RULES = {
               "MyCustomItem/field_1": 0.4,
               "MyCustomItem/field_2": 1.0,
           }

    You can also configure a tolerance setting to handle small decimal precision differences
    in field coverage calculations. This is useful to avoid false alarms when coverage values
    are very close to the expected threshold due to floating-point precision issues (e.g.,
    49.999% vs 50.0%).

    Use the ``SPIDERMON_FIELD_COVERAGE_TOLERANCE`` setting to define the absolute tolerance
    as a small float value (default: 0, no tolerance). The tolerance is used with Python's
    ``math.isclose()`` function to determine if the actual coverage is "close enough" to
    the expected coverage.

    .. note::
       This setting is intended for handling decimal precision issues, not for creating
       margins or error bars. If you want to allow larger variations in coverage, consider
       adjusting the coverage thresholds directly in ``SPIDERMON_FIELD_COVERAGE_RULES``
       instead of using this tolerance setting.

    .. code-block:: python

        SPIDERMON_FIELD_COVERAGE_TOLERANCE = 0.001  # Allow 0.1% difference for precision

    """

    def run(self, result):
        add_field_coverage_set = self.crawler.settings.getbool(
            "SPIDERMON_ADD_FIELD_COVERAGE",
            False,
        )
        if not add_field_coverage_set:
            raise NotConfigured(
                "To enable field coverage monitor, set SPIDERMON_ADD_FIELD_COVERAGE=True in your project settings",
            )

        return super().run(result)

    def test_check_if_field_coverage_rules_are_met(self):
        skip_no_items = self.crawler.settings.getbool(
            "SPIDERMON_FIELD_COVERAGE_SKIP_IF_NO_ITEM",
            False,
        )
        items_scraped = self.data.stats.get("item_scraped_count", 0)
        if skip_no_items and int(items_scraped) == 0:
            self.skipTest("No items were scraped.")

        tolerance = self.crawler.settings.getfloat(
            SPIDERMON_FIELD_COVERAGE_TOLERANCE, 0
        )
        # Note: math.isclose() will raise ValueError if tolerance is negative

        failures = []
        field_coverage_rules = self.crawler.settings.getdict(
            "SPIDERMON_FIELD_COVERAGE_RULES",
        )
        for field, expected_coverage in field_coverage_rules.items():
            actual_coverage = self.data.stats.get(
                f"spidermon_field_coverage/{field}",
                0,
            )
            if actual_coverage > expected_coverage or math.isclose(
                actual_coverage, expected_coverage, abs_tol=tolerance
            ):
                continue
            failures.append(
                f"{field} (expected {expected_coverage}, got {actual_coverage}, "
                f"tolerance: {tolerance})",
            )

        msg = "\nThe following items did not meet field coverage rules:\n{}".format(
            "\n".join(failures),
        )
        self.assertTrue(len(failures) == 0, msg=msg)


@monitors.name("Periodic execution time monitor")
class PeriodicExecutionTimeMonitor(Monitor, StatsMonitorMixin):
    """Check for runtime exceeding a target maximum runtime.

    You can configure the maximum runtime (in seconds) using
    ``SPIDERMON_MAX_EXECUTION_TIME`` as a project setting or spider attribute.
    """

    @monitors.name("Maximum execution time reached")
    def test_execution_time(self):
        crawler = self.data.get("crawler")
        max_execution_time = crawler.settings.getint(SPIDERMON_MAX_EXECUTION_TIME)
        if not max_execution_time:
            return

        start_time = self.data.stats.get("start_time")
        if not start_time:
            return

        if start_time.tzinfo:
            now = self.utc_now_with_timezone()
        else:
            now = datetime.datetime.utcnow()  # noqa: DTZ003 -- naive to match naive start_time

        duration = now - start_time

        msg = "The job has exceeded the maximum execution time"
        self.assertLess(duration.total_seconds(), max_execution_time, msg=msg)


@monitors.name("Jobs Comparison Monitor")
class ZyteJobsComparisonMonitor(BaseStatMonitor):
    """
    .. note::
       This monitor is useful when running jobs in
       `Zyte's Scrapy Cloud <https://www.zyte.com/scrapy-cloud/>`_.

    Check for a drop in scraped item count compared to previous jobs.

    You need to set the number of previous jobs to compare, using ``SPIDERMON_JOBS_COMPARISON``.
    The default is ``0`` which disables the monitor. We use the average of the scraped items count.

    You can configure which percentage of the previous item count is the minimum acceptable, by
    using the setting ``SPIDERMON_JOBS_COMPARISON_THRESHOLD``. We expect a float number between
    ``0.0`` (not inclusive) and with no upper limit (meaning we can check if itemcount is increasing
    at a certain rate). If not set, a NotConfigured error will be raised.

    You can filter which jobs to compare based on their states using the
    ``SPIDERMON_JOBS_COMPARISON_STATES`` setting. The default value is ``("finished",)``.

    You can also filter which jobs to compare based on their tags using the
    ``SPIDERMON_JOBS_COMPARISON_TAGS`` setting. Among the defined tags we consider only those
    that are also present in the current job.

    You can also filter which jobs to compare based on their close reason using the
    ``SPIDERMON_JOBS_COMPARISON_CLOSE_REASONS`` setting. The default value is ``()``,
    which doesn't filter any job based on close_reason. To only consider successfully finished jobs,
    use ``("finished", ) instead.``

    You can also filter which jobs to compare based on the job arguments using the
    ``SPIDERMON_JOBS_COMPARISON_ARGUMENTS`` setting. It will filter any job based on spider_args.
    The job that will have all the desired arguments will be processed.
    Example {"debug_url": "https://www.google.com"} or {"is_full_crawl": True}
    You can enable this filter by setting SPIDERMON_JOBS_COMPARISON_ARGUMENTS_ENABLED as True in the settings.
    Otherwise, this filter will not be applied
    """

    stat_name = "item_scraped_count"
    assert_type = ">="

    def run(self, result):
        if (
            SPIDERMON_JOBS_COMPARISON not in self.crawler.settings.attributes
            or self.crawler.settings.getint(SPIDERMON_JOBS_COMPARISON) <= 0
        ):
            raise NotConfigured(
                f"Configure SPIDERMON_JOBS_COMPARISON to your project "
                f"settings to use {self.monitor_name}.",
            )

        if (
            SPIDERMON_JOBS_COMPARISON_THRESHOLD not in self.crawler.settings.attributes
            or self.crawler.settings.getfloat(SPIDERMON_JOBS_COMPARISON_THRESHOLD) <= 0
        ):
            raise NotConfigured(
                f"Configure SPIDERMON_JOBS_COMPARISON_THRESHOLD to your project "
                f"settings to use {self.monitor_name}.",
            )

        return super().run(result)

    def _get_jobs(self, states, number_of_jobs):
        tags = self._get_tags_to_filter()
        close_reasons = self.crawler.settings.getlist(
            SPIDERMON_JOBS_COMPARISON_CLOSE_REASONS,
            (),
        )
        args = self._get_args_to_filter()
        args_enabled = self.crawler.settings.getbool(
            SPIDERMON_JOBS_COMPARISON_ARGUMENTS_ENABLED,
            False,
        )

        total_jobs = []
        start = 0
        client = Client(self.crawler.settings)
        MAX_API_COUNT = 1000

        while True:
            # API has a 1000 results limit
            count = min(number_of_jobs - len(total_jobs), MAX_API_COUNT)
            current_jobs = client.spider.jobs.list(
                start=start,
                state=states,
                count=count,
                has_tag=tags or None,
            )

            for job in current_jobs:
                if close_reasons and job.get("close_reason") not in close_reasons:
                    continue

                if args_enabled and not self._has_desired_args(job, args):
                    continue

                total_jobs.append(job)

            if len(current_jobs) < MAX_API_COUNT or len(total_jobs) >= number_of_jobs:
                # Stop paginating if results are less than 1000 (pagination not required)
                # or target jobs was reached - no more pagination required
                break

            start += len(current_jobs)

        return total_jobs

    def _get_tags_to_filter(self):
        """
        Return a list of tags with the intersection of the desired tags to filter and
        the ones from the current job.
        """
        desired_tags = self.crawler.settings.getlist(SPIDERMON_JOBS_COMPARISON_TAGS)
        if not desired_tags:
            return []

        current_tags = json.loads(os.environ.get("SHUB_JOB_DATA", "{}")).get("tags")
        if not current_tags:
            return []

        tags_to_filter = set(desired_tags) & set(current_tags)
        return sorted(tags_to_filter)

    def _get_args_to_filter(self):
        """Return a list of desired arguments to filter."""
        desired_args = self.crawler.settings.getdict(
            SPIDERMON_JOBS_COMPARISON_ARGUMENTS,
        )
        if not desired_args:
            return {}

        return desired_args

    def _has_desired_args(self, job, args):
        if not args and not job.get("spider_args"):
            return True
        if not args and job.get("spider_args"):
            return False

        job_args = job["spider_args"].keys()
        if not all(a in job_args for a in args):
            return False

        return args == job["spider_args"]

    def get_threshold(self):
        number_of_jobs = self.crawler.settings.getint(SPIDERMON_JOBS_COMPARISON)

        threshold = self.crawler.settings.getfloat(SPIDERMON_JOBS_COMPARISON_THRESHOLD)

        states = self.crawler.settings.getlist(
            SPIDERMON_JOBS_COMPARISON_STATES,
            ("finished",),
        )

        jobs = self._get_jobs(states, number_of_jobs)

        previous_count = sum(job.get("items", 0) for job in jobs) / len(jobs)

        return math.ceil(previous_count * threshold)


@monitors.name("Periodic Item Count Increase Monitor")
class PeriodicItemCountMonitor(BaseStatMonitor):
    """Check for increase in item count.

    You can configure the threshold for increase using
    ``SPIDERMON_ITEM_COUNT_INCREASE`` as a project setting or spider attribute.
    Use int value to check for x new items every check or float value to check
    in percentage increase of items.
    """

    stat_name = "item_scraped_count"
    threshold_setting = "SPIDERMON_ITEM_COUNT_INCREASE"
    assert_type = ">="

    def run(self, result):
        if SPIDERMON_ITEM_COUNT_INCREASE not in self.crawler.settings.attributes:
            raise NotConfigured(
                f"Configure {SPIDERMON_ITEM_COUNT_INCREASE} to your project "
                f"settings to use {self.monitor_name}.",
            )

        return super().run(result)

    def get_threshold(self):
        crawler = self.data.crawler
        prev_item_scraped_count = self.stats.get("prev_item_scraped_count", 0)
        item_scraped_count = self.stats.get(self.stat_name, 0)
        crawler.stats.set_value("prev_item_scraped_count", item_scraped_count)
        threshold_increase = crawler.settings.get(self.threshold_setting)
        if isinstance(threshold_increase, int):
            return prev_item_scraped_count + threshold_increase
        if isinstance(threshold_increase, float):
            return prev_item_scraped_count + (
                prev_item_scraped_count * threshold_increase
            )
        return None
