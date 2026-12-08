from threading import Condition, Event, Thread

DEFAULT_INTERVAL = 15 * 60


class FeedScheduler:

    def __init__(self, aggregator, domain, on_result,
                 interval=DEFAULT_INTERVAL):
        if interval <= 0:
            raise ValueError("Interval must be positive")
        self.aggregator = aggregator
        self.domain = domain
        self.on_result = on_result
        self.interval = interval
        self.stop_event = Event()
        self.condition = Condition()
        self.revision = 0
        self.force = False
        self.thread = None

    def start(self):
        with self.condition:
            if self.thread is not None and self.thread.is_alive():
                return
            self.stop_event.clear()
            self.thread = Thread(target=self._run, daemon=True)
            self.thread.start()

    def request_refresh(self, domain=None, interval=None, force=True):
        if interval is not None and interval <= 0:
            raise ValueError("Interval must be positive")
        with self.condition:
            if domain is not None:
                self.domain = domain
            if interval is not None:
                self.interval = interval
            self.force = force
            self.revision += 1
            self.condition.notify_all()
            return self.revision

    def _run(self):
        while not self.stop_event.is_set():
            with self.condition:
                domain = self.domain
                revision = self.revision
                force = self.force
                self.force = False

            if force:
                result = self.aggregator.fetch(domain, force=True)
            else:
                result = self.aggregator.fetch(domain)

            with self.condition:
                if self.stop_event.is_set():
                    break
                if revision != self.revision:
                    continue
                self.on_result(result)
                self.condition.wait_for(
                    lambda: self.stop_event.is_set()
                    or revision != self.revision,
                    timeout=self.interval,
                )

    def stop(self):
        with self.condition:
            self.stop_event.set()
            self.condition.notify_all()
