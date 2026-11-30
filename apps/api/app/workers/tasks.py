"""Celery tasks. Each task is sync (Celery) and runs async code on its own event loop + engine."""

import asyncio
import logging

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.services import instagram as ig
from app.services.revalidate import revalidate
from app.services.storage import S3Storage, StorageNotConfiguredError
from app.workers.celery_app import celery_app

log = logging.getLogger(__name__)


async def run_instagram_sync() -> dict:
    # A fresh NullPool engine per run: asyncio.run() creates a new loop each time, and pooled
    # connections from a previous loop would break.
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            try:
                storage = S3Storage()
            except StorageNotConfiguredError:
                log.warning("instagram sync skipped: object storage not configured")
                return {"status": "storage_not_configured"}
            result = await ig.sync_posts(session, storage)
    finally:
        await engine.dispose()
    if result.created or result.pruned or result.updated:
        await revalidate("instagram")
    log.info("instagram sync: %s", result)
    return {
        "status": result.status,
        "created": result.created,
        "updated": result.updated,
        "pruned": result.pruned,
        "failed": result.failed,
    }


async def run_instagram_token_refresh() -> str:
    engine = create_async_engine(get_settings().database_url, poolclass=NullPool)
    try:
        async with async_sessionmaker(engine, expire_on_commit=False)() as session:
            outcome = await ig.refresh_token_if_needed(session)
    finally:
        await engine.dispose()
    log.info("instagram token refresh: %s", outcome)
    return outcome


@celery_app.task(name="instagram.sync")
def instagram_sync() -> dict:
    return asyncio.run(run_instagram_sync())


@celery_app.task(name="instagram.refresh_token")
def instagram_refresh_token() -> str:
    return asyncio.run(run_instagram_token_refresh())
