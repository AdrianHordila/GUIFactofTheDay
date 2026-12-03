"""Run periodic feed updates in a background thread."""

from threading import Event, Thread

DEFAULT_INTERVAL = 15 * 60


class FeedScheduler:
    """Fetch a selected domain repeatedly until a stop is requested."""

    def __init__(self, aggregator, domain, on_result,
                 interval=DEFAULT_INTERVAL):
        """Set the aggregator, domain, result callback and interval seconds.

        on_result receives each result on the background thread.
        """
        if interval <= 0:
            raise ValueError("Interval must be positive")
        self.aggregator = aggregator
        self.domain = domain
        self.on_result = on_result
        self.interval = interval
        self.stop_event = Event()
        self.thread = None

    def start(self):
        """Start the worker and return immediately; ignore repeated starts."""
        if self.thread is not None and self.thread.is_alive():
            return
        self.stop_event.clear()
        self.thread = Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        """Fetch immediately, then wait between updates until stopped."""
        while not self.stop_event.is_set():
            result = self.aggregator.fetch(self.domain)
            if not self.stop_event.is_set():
                self.on_result(result)
            if self.stop_event.wait(self.interval):
                break

    def stop(self):
        """Signal the worker to stop without waiting for a network request."""
        self.stop_event.set()
