import json
import asyncio
from pathlib import Path

import pytest

from seo_multi_agent.models import ContractError, ResearchBrief, ReviewResult
from seo_multi_agent.agents.research_agent import create_research_agent
from seo_multi_agent.agents.reviewer_agent import create_reviewer_agent
from seo_multi_agent.agents.seo_agent import create_seo_agent
from seo_multi_agent.agents.writer_agent import create_writer_agent
from seo_multi_agent.tools.search_tool import search_tool
from autogen_ext.models.openai import OpenAIChatCompletionClient
from seo_multi_agent.workflows.seo_workflow import (
    SEOWorkflow,
    WorkflowRequest,
    load_saved_state,
    parse_agent_json,
)


def valid_research() -> dict:
    return {
        "selected_angle": "Evidence-led overview",
        "rationale": "Current sources provide useful context.",
        "findings": ["The source describes the topic."],
        "sources": [
            {
                "title": "Source",
                "url": "https://example.com/article",
                "summary": "A relevant summary.",
                "date": "2026-01-01",
            }
        ],
        "primary_keywords": ["topic"],
        "secondary_keywords": ["guide"],
        "search_intent": "Informational",
        "audience_questions": ["What is it?"],
        "candidate_subtopics": ["Overview", "Use cases", "Limitations"],
    }


def test_empty_topic_is_rejected_before_model_setup(tmp_path: Path) -> None:
    workflow = SEOWorkflow(state_dir=tmp_path)
    with pytest.raises(ValueError, match="Topic"):
        import asyncio

        asyncio.run(workflow.run(WorkflowRequest(topic="  ")))
    assert not list(tmp_path.glob("*.json"))


def test_research_requires_valid_source_url() -> None:
    research = valid_research()
    research["sources"][0]["url"] = "javascript:alert(1)"
    with pytest.raises(ContractError, match="HTTP or HTTPS"):
        ResearchBrief.from_dict(research)


def test_research_requires_three_to_five_subtopics() -> None:
    research = valid_research()
    research["candidate_subtopics"] = ["Only one"]
    with pytest.raises(ContractError, match="at least 3"):
        ResearchBrief.from_dict(research)


def test_research_fails_closed_without_sources() -> None:
    research = valid_research()
    research["sources"] = []
    with pytest.raises(ContractError, match="no verifiable source"):
        ResearchBrief.from_dict(research)


def test_parse_agent_json_handles_fence_and_rejects_non_object() -> None:
    assert parse_agent_json('```json\n{"ok": true}\n```') == {"ok": True}
    with pytest.raises(ContractError):
        parse_agent_json('{"ok": true} trailing text')
    with pytest.raises(ContractError):
        parse_agent_json('["not", "an object"]')


def test_review_contract_requires_known_decision() -> None:
    with pytest.raises(ContractError, match="decision"):
        ReviewResult.from_dict(
            {"decision": "MAYBE", "feedback": [], "article": "A", "research_needed": False}
        )


def test_revision_review_requires_actionable_feedback() -> None:
    with pytest.raises(ContractError, match="actionable feedback"):
        ReviewResult.from_dict(
            {
                "decision": "NEEDS_REVISION",
                "feedback": [],
                "article": "A",
                "research_needed": False,
            }
        )


def test_saved_state_is_bound_to_uuid_and_schema(tmp_path: Path) -> None:
    run_id = "f84c6b6d-793a-4a2d-b508-4b018f5605fc"
    state = {"schema_version": 1, "run_id": run_id, "status": "approved"}
    (tmp_path / f"{run_id}.json").write_text(json.dumps(state), encoding="utf-8")
    assert load_saved_state(tmp_path, run_id)["status"] == "approved"
    with pytest.raises(ValueError, match="Invalid run ID"):
        load_saved_state(tmp_path, "..\\other")


def test_saved_state_rejects_secret_fields(tmp_path: Path) -> None:
    run_id = "f84c6b6d-793a-4a2d-b508-4b018f5605fc"
    state = {"schema_version": 1, "run_id": run_id, "OPENAI_API_KEY": "not-a-real-key"}
    (tmp_path / f"{run_id}.json").write_text(json.dumps(state), encoding="utf-8")
    with pytest.raises(ValueError, match="prohibited configuration"):
        load_saved_state(tmp_path, run_id)


def test_only_research_agent_receives_search_tool() -> None:
    client = OpenAIChatCompletionClient(model="gpt-4o-mini", api_key="test-key")
    try:
        agents = [
            create_research_agent(client, search_tool),
            create_writer_agent(client),
            create_seo_agent(client),
            create_reviewer_agent(client),
        ]
        assert [len(agent._tools) for agent in agents] == [1, 0, 0, 0]
        assert agents[0]._reflect_on_tool_use is True
        assert all(agent._reflect_on_tool_use is False for agent in agents[1:])
    finally:
        asyncio.run(client.close())


class MockWorkflow(SEOWorkflow):
    def __init__(self, state_dir: Path, responses: list[tuple[str, dict]]) -> None:
        super().__init__(state_dir=state_dir)
        self.responses = iter(responses)
        self.roles: list[str] = []
        self.tasks: list[str] = []

    def _make_agents(self) -> None:
        self._api_key = ""

    async def _run_agent(self, role: str, task: str) -> dict:
        self.roles.append(role)
        self.tasks.append(task)
        expected_role, response = next(self.responses)
        assert role == expected_role
        return response


def seo_result() -> dict:
    return {
        "article": "# Article\n\nSupported content.",
        "seo_title": "An Evidence-Led Article Title",
        "meta_description": "A concise description based on the provided research.",
        "slug": "evidence-led-article",
        "keywords": ["topic"],
        "internal_link_suggestions": [],
    }


def review(decision: str, *, feedback: list[str] | None = None) -> dict:
    return {
        "decision": decision,
        "feedback": feedback or [],
        "article": "# Article\n\nSupported content.",
        "research_needed": False,
    }


def test_workflow_handoff_order_and_revision_feedback(tmp_path: Path) -> None:
    workflow = MockWorkflow(
        tmp_path,
        [
            ("research", valid_research()),
            ("writer", {"article": "# Draft"}),
            ("seo", seo_result()),
            ("reviewer", review("NEEDS_REVISION", feedback=["Clarify the introduction."])),
            ("writer", {"article": "# Revised"}),
            ("seo", seo_result()),
            ("reviewer", review("APPROVED")),
        ],
    )
    result = asyncio.run(workflow.run(WorkflowRequest(topic="A topic")))
    assert workflow.roles == [
        "research",
        "writer",
        "seo",
        "reviewer",
        "writer",
        "seo",
        "reviewer",
    ]
    assert "Clarify the introduction." in workflow.tasks[4]
    assert result["revision_count"] == 1
    assert result["status"] == "awaiting_human_approval"


def test_research_contract_failure_prevents_writer(tmp_path: Path) -> None:
    invalid_research = valid_research()
    invalid_research["sources"] = []
    workflow = MockWorkflow(tmp_path, [("research", invalid_research)])
    with pytest.raises(ContractError):
        asyncio.run(workflow.run(WorkflowRequest(topic="A topic")))
    assert workflow.roles == ["research"]
    assert workflow.state["status"] == "error"


def test_revision_limit_returns_manual_review_status(tmp_path: Path) -> None:
    workflow = MockWorkflow(
        tmp_path,
        [
            ("research", valid_research()),
            ("writer", {"article": "# Draft 1"}),
            ("seo", seo_result()),
            ("reviewer", review("NEEDS_REVISION", feedback=["Revise 1."])),
            ("writer", {"article": "# Draft 2"}),
            ("seo", seo_result()),
            ("reviewer", review("NEEDS_REVISION", feedback=["Revise 2."])),
            ("writer", {"article": "# Draft 3"}),
            ("seo", seo_result()),
            ("reviewer", review("NEEDS_REVISION", feedback=["Revise 3."])),
        ],
    )
    result = asyncio.run(workflow.run(WorkflowRequest(topic="A topic")))
    assert result["revision_count"] == 2
    assert result["status"] == "manual_review_required"

