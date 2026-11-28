try:  # Celery is optional for local runs (tasks execute eagerly)
    from .celery import app as celery_app  # noqa: F401

    __all__ = ("celery_app",)
except ImportError:  # pragma: no cover
    celery_app = None
