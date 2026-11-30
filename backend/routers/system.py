"""System router — health/info, quick stats, settings, notifications, activities."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from starlette.concurrency import run_in_threadpool

from backend import __version__
from backend.deps import get_user_id, get_workspace_id
from backend.schemas import FollowTopicsRequest, SetSettingRequest
from core import memory, research_store
from core.config import settings

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/info")
async def system_info():
    mcp_status = "disabled"
    mcp_count = 0
    try:
        from tools.mcp_tools import load_mcp_tools

        tools = await run_in_threadpool(load_mcp_tools)
        mcp_count = len(tools)
        mcp_status = "connected" if tools else ("enabled" if settings.mcp_enabled else "disabled")
    except Exception:  # noqa: BLE001
        mcp_status = "unavailable"

    return {
        "version": __version__,
        "model": settings.groq_model,
        "embedding_model": settings.embedding_model,
        "mcp": {"status": mcp_status, "tools": mcp_count, "url": settings.mcp_server_url},
        "refresh": {
            "research_hours": settings.research_feed_refresh_hours,
            "news_hours": settings.global_news_refresh_hours,
            "india_hours": settings.india_ai_refresh_hours,
        },
        "has_groq_key": bool(settings.groq_api_key),
    }


@router.get("/stats")
async def stats(workspace_id: str = Depends(get_workspace_id)):
    data = await run_in_threadpool(research_store.get_quick_stats, None, 0, workspace_id)
    return data


@router.get("/settings/{key}")
async def get_setting(key: str, user_id: str = Depends(get_user_id)):
    value = await run_in_threadpool(memory.get_user_setting, user_id, key, "")
    return {"key": key, "value": value}


@router.post("/settings")
async def set_setting(req: SetSettingRequest, user_id: str = Depends(get_user_id)):
    await run_in_threadpool(memory.set_user_setting, user_id, req.key, req.value)
    return {"ok": True}


@router.get("/notifications")
async def notifications(unread_only: bool = False):
    items = await run_in_threadpool(research_store.list_notifications, 20, unread_only)
    unread = await run_in_threadpool(research_store.count_unread_notifications)
    return {"notifications": items, "unread": unread}


@router.post("/notifications/read")
async def mark_read():
    await run_in_threadpool(research_store.mark_notifications_read)
    return {"ok": True}


@router.get("/activities")
async def activities(limit: int = 40, workspace_id: str = Depends(get_workspace_id)):
    items = await run_in_threadpool(research_store.list_recent_activities, None, workspace_id, limit)
    return {"activities": items}


@router.get("/followed-topics")
async def followed_topics(workspace_id: str = Depends(get_workspace_id)):
    topics = await run_in_threadpool(research_store.get_followed_topics, workspace_id)
    return {"topics": topics}


@router.post("/followed-topics")
async def set_followed_topics(req: FollowTopicsRequest, workspace_id: str = Depends(get_workspace_id)):
    await run_in_threadpool(research_store.set_followed_topics, req.topics, workspace_id)
    return {"ok": True, "topics": req.topics}