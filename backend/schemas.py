"""Pydantic request/response schemas shared across routers."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ── Chat ─────────────────────────────────────────────────────────────────────
AgentMode = Literal["auto", "research", "rag", "coding", "general"]


class ChatTurnRequest(BaseModel):
    thread_id: str = Field(..., description="Conversation / thread id")
    message: str = Field(..., description="User message to send")
    mode: AgentMode = Field(default="auto", description="Optional tool/agent override")


class RegenerateRequest(BaseModel):
    thread_id: str
    mode: AgentMode = Field(default="auto")


class EditMessageRequest(BaseModel):
    thread_id: str
    user_message_index: int = Field(..., ge=0, description="0-based human message index")
    message: str
    mode: AgentMode = Field(default="auto")


class StopRequest(BaseModel):
    thread_id: str


class FeedbackRequest(BaseModel):
    thread_id: str
    message_index: int = Field(..., ge=0)
    feedback: Literal["like", "dislike", "none"]


# ── Conversations ────────────────────────────────────────────────────────────
class RenameThreadRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=120)


# ── Doubt ────────────────────────────────────────────────────────────────────
class DoubtAnswerRequest(BaseModel):
    thread_id: str
    message_index: int = Field(..., ge=0)
    original_prompt: str = ""
    original_response: str = ""
    query: str


class ContextualFloatRequest(BaseModel):
    query: str
    page_id: str = "home"
    page_title: str = "Home"
    item_title: str = ""
    item_type: str = ""
    item_content: str = ""
    item_url: str = ""
    float_thread_id: str = ""
    history: list[dict[str, str]] = Field(default_factory=list)


# ── Workspace ────────────────────────────────────────────────────────────────
class WorkspaceRunRequest(BaseModel):
    tool_id: str
    topic: str = ""
    secondary_topic: str = ""
    use_documents: bool = False
    paper_title: str = ""
    paper_url: str = ""
    save_report: bool = True


class SaveNoteRequest(BaseModel):
    title: str
    content: str
    tags: str = ""
    linked_url: str = ""
    linked_source_title: str = ""
    folder: str = "General"
    pinned: bool = False
    note_id: str | None = None


class AppendNoteRequest(BaseModel):
    snippet: str
    source_url: str = ""
    source_title: str = ""


class NoteAIRequest(BaseModel):
    action: str = Field(default="summarize", pattern="^(summarize|qa)$")
    question: str = ""


# ── Library ──────────────────────────────────────────────────────────────────
class SaveLibraryItemRequest(BaseModel):
    item: dict[str, Any]
    item_type: str = "paper"
    notes: str = ""


class UpdateNoteRequest(BaseModel):
    notes: str = ""


class FollowTopicsRequest(BaseModel):
    topics: list[str]


# ── Settings ─────────────────────────────────────────────────────────────────
class SetSettingRequest(BaseModel):
    key: str
    value: str


class DigestRequest(BaseModel):
    papers: list[dict[str, Any]] = Field(default_factory=list)
    news: list[dict[str, Any]] = Field(default_factory=list)
    india: list[dict[str, Any]] = Field(default_factory=list)