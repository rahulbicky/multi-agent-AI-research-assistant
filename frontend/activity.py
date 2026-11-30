"""
frontend/activity.py
====================
Real agent-activity model + rendering for the right intelligence rail.

Steps are built from actual LangGraph stream events (supervisor route, tool
calls, synthesis) — never fabricated. Each step carries a status and elapsed
seconds so the timeline reflects the real run.
"""

from __future__ import annotations

import html
import time
from dataclasses import dataclass, field
from typing import List


@dataclass
class ActivityStep:
    label: str
    detail: str = ""
    status: str = "done"  # done | running | error
    elapsed: float = 0.0

    def to_html(self) -> str:
        icon = {"done": "✓", "running": "●", "error": "✕"}.get(self.status, "•")
        detail = f'<div class="detail">{html.escape(self.detail)}</div>' if self.detail else ""
        time_str = f'<span class="time">{self.elapsed:.1f}s</span>' if self.elapsed else ""
        return (
            f'<div class="activity-step {html.escape(self.status)}">'
            f'<span class="dot">{icon}</span>'
            f'<div class="body"><div class="label">{html.escape(self.label)}</div>{detail}</div>'
            f"{time_str}</div>"
        )


def render_activity(steps: List[ActivityStep], running: bool = False, error: bool = False) -> str:
    """Render the Agent Activity card body (HTML string)."""
    if not steps:
        return (
            '<div style="font-size:12px;color:var(--text-secondary);padding:6px 2px;">'
            "Run a query to see live agent activity here.</div>"
        )
    if error:
        pill = '<span class="status-pill failed">Failed</span>'
    elif running:
        pill = '<span class="status-pill running">Running</span>'
    else:
        pill = '<span class="status-pill completed">Completed</span>'
    body = "".join(s.to_html() for s in steps)
    return (
        '<div class="rail-card">'
        f'<div class="rail-card-title"><span class="pulse"></span> Agent Activity {pill}</div>'
        f"{body}</div>"
    )


class ActivityLog:
    """Accumulates real steps during a single generation run."""

    def __init__(self) -> None:
        self.steps: List[ActivityStep] = []
        self._start = time.time()

    def add(self, label: str, detail: str = "", status: str = "done") -> None:
        self.steps.append(ActivityStep(label=label, detail=detail, status=status, elapsed=time.time() - self._start))

    def error(self, detail: str = "") -> None:
        self.steps.append(ActivityStep(label="Failed", detail=detail, status="error", elapsed=time.time() - self._start))