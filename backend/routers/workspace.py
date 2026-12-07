"""Workspace router — structured research tools executed through the LangGraph."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from agents.deep_research import run_deep_research
from backend.deps import get_user_id, get_workspace_id
from backend.schemas import WorkspaceRunRequest
from core import memory, research_store
from core.graph import chatbot

logger = logging.getLogger("backend.workspace")
router = APIRouter(prefix="/api/workspace", tags=["workspace"])

WORKSPACE_TOOLS = [
    {"id": "Deep Research", "icon": "🔭", "desc": "Multi-agent Planner → Academic/Web/RAG Collector → Critical Synthesis → Verification pipeline.", "placeholder": "e.g., Current architectures for Agentic RAG with hierarchical verification in 2025-2026", "prompt_tpl": "Perform deep research on: {topic}. Include core mechanisms, latest advances, trade-offs, and key citations."},
    {"id": "Paper Analysis", "icon": "🔬", "desc": "18-point structured extraction + simple explanation, methodology steps, equations, interview Qs & revision notes.", "placeholder": "Paste paper title, arXiv URL, or abstract summary to analyze...", "prompt_tpl": "Provide a rigorous 18-point Paper Analysis for: {topic}. Cover: Title, Authors, Year, Abstract, Problem, Objectives, Motivation, Literature Background, Proposed Methodology (step-by-step), Model Architecture, Datasets, Experimental Setup, Metrics, Results, Contributions, Advantages, Limitations, and Future Directions. Also add: Simple-Language Explanation, Revision Notes, and 5 Interview Questions. Clearly separate explicit paper facts from AI interpretation and never invent results."},
    {"id": "Paper Comparison", "icon": "⚖️", "desc": "Multi-paper comparison matrix across problem, architecture, datasets, metrics, results, limitations & progression.", "placeholder": "Enter primary paper / model / method...", "prompt_tpl": "Compare ({topic}) and ({secondary}) across: Research Problem, Objectives, Methodology, Model Architecture, Datasets, Evaluation Metrics, Experimental Results, Compute Requirements (if reported), Contributions, Limitations, and Future Directions. Output a Comparison Table, Similarities, Differences, Strengths/Weaknesses, Research Progression, and Conclusion with references."},
    {"id": "Research Gap Finder", "icon": "🧩", "desc": "Distinguish explicitly reported limitations, repeated cross-paper bottlenecks, and AI-inferred research opportunities.", "placeholder": "e.g., Evaluation reliability of multi-agent tool-calling workflows", "prompt_tpl": "Identify 5 Research Gaps in: {topic}. Clearly separate: (A) Explicitly Reported Limitations, (B) Repeated Cross-Paper Bottlenecks, and (C) AI-Inferred Research Opportunities. For each gap give: Title, Description, Supporting Evidence/Sources, Why It Matters, Research Question, Possible Methodology, Potential Datasets, Challenges, and Contributions."},
    {"id": "Literature Review", "icon": "📖", "desc": "11-section academic literature review with thematic taxonomy, trends, and APA/IEEE references.", "placeholder": "e.g., Retrieval-Augmented Generation from Naive RAG to GraphRAG", "prompt_tpl": "Write an 11-section academic Literature Review on: {topic}: 1. Introduction, 2. Background, 3. Related Work, 4. Thematic Classification, 5. Approach Comparison, 6. Research Trends, 7. Methodological Differences, 8. Limitations, 9. Research Gaps, 10. Conclusion, 11. References (include both APA and IEEE formatted citations; mark any unverified bibliographic detail as incomplete)."},
    {"id": "Research Idea Generator", "icon": "💡", "desc": "Generate testable research hypotheses, novel architectures, ablations, and baselines.", "placeholder": "e.g., Low-latency multimodal verification agents on edge GPUs", "prompt_tpl": "Propose 3 testable, novel Research Ideas in: {topic}. For each idea define: Research Question, Proposed Mechanism, Baselines, Datasets, and Expected Ablation Outcomes."},
    {"id": "Methodology Analyzer", "icon": "🧪", "desc": "Audit experimental methodology, confounding variables, benchmark validity, and reproducibility.", "placeholder": "Paste proposed methodology, uploaded paper title, or experimental setup...", "prompt_tpl": "Critically analyze the Research Methodology for: {topic}. Evaluate experimental controls, metric validity, statistical rigor, potential biases, and reproducibility checklist."},
    {"id": "Research Report Generator", "icon": "📑", "desc": "Compile an executive technical research report ready to save to Library and export as .PDF / .MD / .DOCX.", "placeholder": "e.g., Sovereign AI Compute & Small Language Model Economics in India", "prompt_tpl": "Produce a publication-grade technical Research Report on: {topic}. Structure with Title, Executive Summary, Research Objectives, Methodology, Key Findings, Detailed Analysis, Comparison Tables, Limitations, Conclusion, and References."},
]

_TOOL_BY_ID = {t["id"]: t for t in WORKSPACE_TOOLS}


@router.get("/tools")
async def tools():
    return {"tools": WORKSPACE_TOOLS}


def _build_prompt(req: WorkspaceRunRequest) -> str:
    tool = _TOOL_BY_ID.get(req.tool_id)
    template = tool["prompt_tpl"] if tool else "{topic}"
    prompt = template.format(topic=req.topic or "(unspecified topic)", secondary=req.secondary_topic or "(unspecified)")
    if req.use_documents:
        prompt += "\n\nUse the documents uploaded in this conversation as primary context and cite them."
    return prompt


@router.post("/run")
async def run_tool(req: WorkspaceRunRequest, user_id: str = Depends(get_user_id), workspace_id: str = Depends(get_workspace_id)):
    prompt = _build_prompt(req)
    thread_id = f"ws_{workspace_id}"
    extra_meta: dict = {}

    if req.tool_id == "Deep Research":
        try:
            dr = await run_in_threadpool(run_deep_research, req.topic or prompt, user_id, thread_id, req.use_documents)
            content = dr.get("content") or "No deep research output generated."
            agent = "DeepResearch"
            extra_meta = {"sources": dr.get("sources", []), "verification": dr.get("verification", ""), "sub_questions": dr.get("sub_questions", [])}
        except Exception as exc:  # noqa: BLE001
            logger.exception("Deep Research pipeline failed")
            content, agent = f"⚠️ Deep Research failed: {exc}", "DeepResearch"
    else:
        def invoke() -> tuple[str, str]:
            cfg = memory.make_config(user_id, thread_id)
            result = chatbot.invoke(
                {"messages": [HumanMessage(content=prompt)], "user_id": user_id, "thread_id": thread_id, "next_agent": None, "agent_name": None, "documents": None},
                config=cfg,
            )
            agent_name = "General"
            for msg in reversed(result.get("messages", [])):
                if isinstance(msg, AIMessage) and msg.content:
                    try:
                        agent_name = chatbot.get_state(config=cfg).values.get("agent_name", agent_name) or agent_name
                    except Exception:  # noqa: BLE001
                        pass
                    return str(msg.content).strip(), agent_name
            return "No response returned by agent.", agent_name

        try:
            content, agent = await run_in_threadpool(invoke)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Workspace run failed")
            content, agent = f"⚠️ Workspace run failed: {exc}", "General"

    report_id = None
    title = f"{req.tool_id}: {req.topic}"[:120] if req.topic else req.tool_id
    if req.save_report and content and not content.startswith("⚠️"):
        report_id = await run_in_threadpool(
            research_store.save_research_report, title, req.tool_id, content, prompt, extra_meta.get("sources", []), workspace_id
        )
    await run_in_threadpool(research_store.log_activity, "workspace_run", title, req.tool_id, "workspace", workspace_id)

    return {"content": content, "agent": agent, "report_id": report_id, "title": title, **extra_meta}


# ── Research Projects CRUD ───────────────────────────────────────────────────
class ProjectCreateRequest(BaseModel):
    name: str
    topic: str = ""
    description: str = ""


class ProjectRenameRequest(BaseModel):
    name: str


@router.get("/projects")
async def list_projects(workspace_id: str = Depends(get_workspace_id)):
    projects = await run_in_threadpool(research_store.list_research_projects, workspace_id)
    return {"projects": projects}


@router.post("/projects")
async def create_project(req: ProjectCreateRequest, workspace_id: str = Depends(get_workspace_id)):
    proj = await run_in_threadpool(research_store.create_research_project, req.name, req.topic, req.description, workspace_id)
    return {"project": proj}


@router.patch("/projects/{project_id}")
async def rename_project(project_id: str, req: ProjectRenameRequest, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.rename_research_project, project_id, req.name, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True}


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str, workspace_id: str = Depends(get_workspace_id)):
    ok = await run_in_threadpool(research_store.delete_research_project, project_id, workspace_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"ok": True}