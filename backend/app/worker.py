"""Dedicated background worker (ENT-05): `WORKER_MODE=all python -m app.worker`. Runs every loop under the leader lock,
so it can sit next to API replicas that run with WORKER_MODE=off."""
import signal, threading
from . import jobs

def main():
    stop = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stop.set()); signal.signal(signal.SIGINT, lambda *_: stop.set())
    from . import logsafe; logsafe.install()      # the API does this when it starts; the worker writes logs too
    from .main import start_loops
    from .server_bridge import bridge; bridge.start()
    from .after_restore import when_ready
    jobs.MODE = "all"; when_ready(stop, start_loops)
    stop.wait()

if __name__ == "__main__": main()
