"""`task` decorator: Celery shared_task when Celery is installed, otherwise a tiny inline shim.
With CELERY_TASK_ALWAYS_EAGER (default locally) everything runs inline anyway."""
try:
    from celery import shared_task as _shared_task

    def task(*args, **kwargs):
        return _shared_task(*args, **kwargs)

except ImportError:  # pragma: no cover
    def task(*dargs, **dkwargs):
        def wrap(fn):
            fn.delay = fn
            fn.apply_async = lambda args=(), kwargs=None, **_: fn(*args, **(kwargs or {}))
            return fn

        if dargs and callable(dargs[0]):
            return wrap(dargs[0])
        return wrap
