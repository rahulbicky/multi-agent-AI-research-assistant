"""India AI Discovery router — official government initiatives vs private sector."""

from __future__ import annotations

from fastapi import APIRouter, Query
from starlette.concurrency import run_in_threadpool

from core import discovery

router = APIRouter(prefix="/api/india", tags=["india"])


@router.get("/filters")
async def filters():
    return {"filters": discovery.INDIA_DISCOVERY_FILTERS}


@router.get("/ecosystem")
async def ecosystem():
    items = await run_in_threadpool(discovery.get_india_ai_ecosystem)
    return {"items": items, "source": "official"}


@router.get("/updates")
async def updates(force: bool = Query(default=False)):
    data = await run_in_threadpool(discovery.get_india_ai_updates, force, False)
    return data