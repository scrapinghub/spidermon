from typing import ClassVar

from spidermon import MonitorSuite

from .monitors import (
    DownloaderExceptionMonitor,
    ErrorCountMonitor,
    FieldCoverageMonitor,
    FinishReasonMonitor,
    ItemCountMonitor,
    ItemValidationMonitor,
    PeriodicExecutionTimeMonitor,
    PeriodicItemCountMonitor,
    RequestsPerItemCloseMonitor,
    RequestsPerItemMonitor,
    RetryCountMonitor,
    SuccessfulRequestsMonitor,
    TotalRequestsMonitor,
    UnwantedHTTPCodesMonitor,
    WarningCountMonitor,
)


class SpiderCloseMonitorSuite(MonitorSuite):
    """Spider close monitor suite.

    This monitor suite implements the following monitors:

    * :class:`.monitors.ItemCountMonitor`
    * :class:`.monitors.ItemValidationMonitor`
    * :class:`.monitors.ErrorCountMonitor`
    * :class:`.monitors.WarningCountMonitor`
    * :class:`.monitors.FinishReasonMonitor`
    * :class:`.monitors.UnwantedHTTPCodesMonitor`
    * :class:`.monitors.FieldCoverageMonitor`
    * :class:`.monitors.RetryCountMonitor`
    * :class:`.monitors.DownloaderExceptionMonitor`
    * :class:`.monitors.SuccessfulRequestsMonitor`
    * :class:`.monitors.TotalRequestsMonitor`
    * :class:`.monitors.RequestsPerItemCloseMonitor`

    You can easily enable this monitor *after* enabling Spidermon::

        SPIDERMON_SPIDER_CLOSE_MONITORS = (
            'spidermon.contrib.scrapy.monitors.SpiderCloseMonitorSuite',
        )
    """

    monitors: ClassVar[list[type]] = [
        ItemCountMonitor,
        ItemValidationMonitor,
        ErrorCountMonitor,
        WarningCountMonitor,
        FinishReasonMonitor,
        UnwantedHTTPCodesMonitor,
        FieldCoverageMonitor,
        RetryCountMonitor,
        DownloaderExceptionMonitor,
        SuccessfulRequestsMonitor,
        TotalRequestsMonitor,
        RequestsPerItemCloseMonitor,
    ]


class PeriodicMonitorSuite(MonitorSuite):
    """Periodic monitor suite.

    This Monitor Suite implements the following monitors:

    * :class:`.monitors.PeriodicExecutionTimeMonitor`

    You can easily enable this monitor *after* enabling Spidermon::

            SPIDERMON_PERIODIC_MONITORS = {
                'spidermon.contrib.scrapy.monitors.PeriodicMonitorSuite': # check time in seconds,
            }
    """

    monitors: ClassVar[list[type]] = [PeriodicExecutionTimeMonitor]


class PeriodicItemCountMonitorSuite(MonitorSuite):
    """Periodic item count monitor suite.

    This Monitor Suite implements the following monitors:

    * :class:`.monitors.PeriodicExecutionTimeMonitor`

    You can easily enable this monitor *after* enabling Spidermon::

            SPIDERMON_PERIODIC_MONITORS = {
                'spidermon.contrib.scrapy.monitors.PeriodicItemCountMonitorSuite': # check time in seconds,
            }
    """

    monitors: ClassVar[list[type]] = [PeriodicItemCountMonitor]


class PeriodicRequestsPerItemMonitorSuite(MonitorSuite):
    """Periodic requests per item monitor suite.

    This Monitor Suite implements the following monitors:

    * :class:`.monitors.RequestsPerItemMonitor`

    It does nothing unless ``SPIDERMON_MAX_REQUESTS_PER_ITEM`` is set, and it
    only fails after ``SPIDERMON_REQUESTS_PER_ITEM_MAX_BREACHES`` (default
    ``4``) consecutive checks over the limit. You can easily enable this
    monitor *after* enabling Spidermon::

            SPIDERMON_MAX_REQUESTS_PER_ITEM = 1
            SPIDERMON_PERIODIC_MONITORS = {
                'spidermon.contrib.scrapy.monitors.PeriodicRequestsPerItemMonitorSuite': # check time in seconds,
            }
    """

    monitors: ClassVar[list[type]] = [RequestsPerItemMonitor]
