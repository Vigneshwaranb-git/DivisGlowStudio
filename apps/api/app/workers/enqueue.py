import logging

log = logging.getLogger(__name__)


def enqueue_instagram_sync() -> bool:
    """Queue a sync on the worker. False if the broker is unreachable."""
    try:
        from app.workers.tasks import instagram_sync

        instagram_sync.apply_async(retry=False, connection_timeout=2)
        return True
    except Exception as exc:  # noqa: BLE001 - any broker failure means "not queued"
        log.warning("could not enqueue instagram sync: %s", exc)
        return False
