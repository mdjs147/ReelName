"""Bound connections and work separately. Only the dispatcher touches parser state."""
import queue
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from http.server import HTTPServer
from socketserver import ThreadingMixIn


class Busy(Exception):
    pass


class Server(ThreadingMixIn, HTTPServer):
    request_queue_size = 128
    daemon_threads = True

    def __init__(self, *args):
        super().__init__(*args)
        self.pool = ThreadPoolExecutor(48, "http")
        self.slots = threading.BoundedSemaphore(48)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            try:
                request.settimeout(0.1)
                request.sendall(b"HTTP/1.0 503 Service Unavailable\r\nRetry-After: 1\r\nContent-Length: 0\r\n\r\n")
            except OSError:
                pass
            finally:
                self.shutdown_request(request)
            return
        try:
            self.pool.submit(self.process_request_thread, request, address).add_done_callback(self._release)
        except BaseException:
            self.slots.release()
            raise

    def _release(self, future):
        self.slots.release()

    def server_close(self):
        super().server_close()
        if hasattr(self, "pool"):
            self.pool.shutdown()


class Dispatcher:
    """Combine only already waiting work. Keep per-request validation, order and error isolation."""
    def __init__(self, parser):
        self.parser = parser
        self.pending = queue.Queue(maxsize=40)
        self.owner = threading.Thread(target=self._run, name="inference", daemon=True)
        self.owner.start()

    def many(self, rows):
        answer = Future()
        try:
            self.pending.put_nowait((rows, answer))
        except queue.Full:
            raise Busy() from None
        return answer.result()

    def _deliver(self, jobs):
        try:
            inputs = [row for rows, _ in jobs for row in rows]
            result = self.parser.many(inputs)
            if len(result) != len(inputs):
                raise ValueError("Incorrect result count")
        except Exception as error:
            if len(jobs) == 1:
                jobs[0][1].set_exception(error)
            else:
                for job in jobs:
                    self._deliver([job])
            return
        start = 0
        for rows, answer in jobs:
            end = start + len(rows)
            answer.set_result(result[start:end])
            start = end

    def _run(self):
        deferred = None
        while True:
            first = deferred or self.pending.get()
            deferred = None
            jobs = [first]
            size = len(first[0])
            while size < 16:
                try:
                    job = self.pending.get_nowait()
                except queue.Empty:
                    break
                if size + len(job[0]) > 16:
                    deferred = job
                    break
                jobs.append(job)
                size += len(job[0])
            self._deliver(jobs)
            for _ in jobs:
                self.pending.task_done()
