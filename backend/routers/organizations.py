"""Organizations Intelligence router — tracks NASA, ISRO, ESA, AI labs & universities."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query
from starlette.concurrency import run_in_threadpool

from core import organizations

router = APIRouter(prefix="/api/organizations", tags=["organizations"])


@router.get("")
async def list_organizations(
    group: str = Query(default=""),
    q: str = Query(default=""),
    force: bool = Query(default=False),
):
    data = await run_in_threadpool(organizations.get_organizations_feed, force, False)
    items = data.get("items", [])
    if group and group.lower() != "all":
        items = [o for o in items if (o.get("group") or "").lower() == group.lower()]
    if q.strip():
        ql = q.strip().lower()
        items = [
            o for o in items
            if ql in (o.get("name") or "").lower()
            or any(ql in (it.get("title") or "").lower() for it in o.get("items", []))
        ]
    return {**data, "items": items}


@router.post("/refresh")
async def refresh_organizations():
    data = await run_in_threadpool(organizations.get_organizations_feed, True, True)
    return {"ok": True, "feed": data}


@router.get("/{org_id}")
async def organization_detail(org_id: str):
    detail = await run_in_threadpool(organizations.get_organization_detail, org_id)
    if not detail:
        raise HTTPException(status_code=404, detail=f"Unknown organization '{org_id}'")
    return detail
