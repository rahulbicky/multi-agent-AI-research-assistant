"""Regression tests for Phase 3: Model Fallback, Collaboration, Bounded Loops & Refined Verification."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import MagicMock

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.graph import END

from core.llm import FallbackChatModel, get_model_candidates, invoke_with_fallback
from core.verification import check_numerical_grounding, is_non_assertive_statement


def test_automatic_groq_model_fallback(monkeypatch):
    """When primary model hits 429/tool_use_failed, invoke_with_fallback switches to next compatible Groq model."""
    import core.llm as llm_mod

    monkeypatch.setattr(llm_mod.settings, "groq_model", "openai/gpt-oss-20b")
    monkeypatch.setattr(llm_mod.settings, "groq_fallback_models", "openai/gpt-oss-120b,qwen/qwen3.8-27b")

    tried = []

    def fake_build(*, temperature=0.2, model=None, max_retries=2):
        def _invoke(msgs):
            tried.append(model)
            if model == "openai/gpt-oss-20b":
                raise RuntimeError("Error 429: rate_limit_exceeded")
            return AIMessage(content="Fallback succeeded")
        return SimpleNamespace(invoke=_invoke)

    monkeypatch.setattr(llm_mod, "build_chat_groq", fake_build)
    resp, used_model = invoke_with_fallback([HumanMessage(content="hi")], rate_limit_backoff_s=0.0)
    assert used_model == "openai/gpt-oss-120b"
    assert resp.content == "Fallback succeeded"
    assert tried == ["openai/gpt-oss-20b", "openai/gpt-oss-120b"]


def test_quotations_and_rejected_stats_not_counted_as_asserted_facts():
    quote = 'According to one blog, "MoE achieves 0% communication overhead"'
    rejected = "Benchmarks rejected the 99.4% accuracy claim as false."
    assert is_non_assertive_statement(quote) is True
    assert is_non_assertive_statement(rejected) is True
    assert check_numerical_grounding(quote, "MoE has communication overhead.")["unsupported_numbers"] == []
    assert check_numerical_grounding(rejected, "MoE has communication overhead.")["unsupported_numbers"] == []


def test_supervisor_fast_path_greeting_and_collaborative_route():
    import agents.supervisor as sup

    # Simple greeting must bypass router LLM completely
    out = sup.supervisor_node({"messages": [HumanMessage(content="Hello!")], "user_id": "u1", "thread_id": "t1"})
    assert out["next_agent"] == "general"

    # Explicit collaborative mode override honored
    out_collab = sup.supervisor_node({
        "messages": [HumanMessage(content="Analyze doc and write code")],
        "preferred_agent": "collaborative",
    })
    assert out_collab["next_agent"] == "collaborative"


def test_bounded_tool_loop_exits_to_end():
    from core.graph import MAX_TOOL_LOOPS_PER_TURN, _agent_tools_condition

    cond = _agent_tools_condition("general_tools")
    msgs = [HumanMessage(content="search")]
    for i in range(MAX_TOOL_LOOPS_PER_TURN):
        msgs.append(AIMessage(content="", tool_calls=[{"id": f"c{i}", "name": "calculator", "args": {"expression": "1+1"}}]))
        msgs.append(ToolMessage(content="2", tool_call_id=f"c{i}"))
    # One more tool call after MAX_TOOL_LOOPS_PER_TURN must exit to END
    msgs.append(AIMessage(content="", tool_calls=[{"id": "c_over", "name": "calculator", "args": {"expression": "2+2"}}]))
    assert cond({"messages": msgs}) == END


def test_collaborative_research_combines_rag_web_and_coding(tmp_path, monkeypatch):
    import agents.collaborative_agent as collab
    import tools.tools as tools_mod

    monkeypatch.setattr(tools_mod.settings, "vector_store_dir", str(tmp_path / "vs"))
    tools_mod._RETRIEVERS.clear()
    tools_mod._RETRIEVER_META.clear()
    tools_mod.ingest_document(b"Orion-7B uses 32,768 context and RoPE base 500,000.", "u_col", "t_col", "orion.txt")

    monkeypatch.setattr(
        collab,
        "search_web",
        lambda q, intent="auto", max_results=4: {
            "results": [{"url": "https://arxiv.org/abs/2104.09864", "title": "RoFormer", "snippet": "RoPE encodes relative positions."}]
        },
    )
    fake_llm = SimpleNamespace(
        invoke=lambda msgs: AIMessage(
            content=(
                "Orion-7B uses a 32,768 context window and RoPE base 500,000 [orion.txt]. "
                "RoPE encodes relative positions (https://arxiv.org/abs/2104.09864).\n"
                "```python\ndef rope_freqs(dim=128, base=500000):\n    return [base ** (-2 * i / dim) for i in range(dim // 2)]\n```"
            )
        )
    )
    res = collab.run_collaborative_research(
        "Explain Orion-7B RoPE and write Python code for RoPE frequencies.",
        user_id="u_col",
        thread_id="t_col",
        include_code=True,
        llm=fake_llm,
    )
    assert "RAG" in res["agents_used"]
    assert "Research" in res["agents_used"]
    assert "Coding" in res["agents_used"]
    assert "Verifier" in res["agents_used"]
    assert "32,768" in res["content"]
    assert "def rope_freqs" in res["content"]
