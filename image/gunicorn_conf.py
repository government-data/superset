# Gunicorn's settings for Superset (compose.yml's `superset`): the worker
# processes follow the machine's CPUs. Each process runs one Python
# interpreter, so its threads share one CPU (the GIL): with a fixed 2
# processes BI topped out near 200 % CPU, about 8 chart queries a second
# with 50 people, whatever Trino had (load test of 2026-12-09). Half the
# CPUs this container may use (the master runs the platform beside it), 2
# at least and 8 at most; SUPERSET_WORKERS sets another number.
import os


def _workers() -> int:
    wanted = os.environ.get("SUPERSET_WORKERS", "").strip()
    if wanted:
        return max(1, int(wanted))
    try:
        cpus = len(os.sched_getaffinity(0))
    except AttributeError:
        cpus = os.cpu_count() or 2
    return max(2, min(cpus // 2, 8))


workers = _workers()
threads = 8
worker_class = "gthread"
