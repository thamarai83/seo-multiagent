"""Streamlit interface for the SEO multi-agent article workflow."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import streamlit as st
from dotenv import load_dotenv

from seo_multi_agent.config.model_config import ConfigurationError
from seo_multi_agent.workflows.seo_workflow import (
    SEOWorkflow,
    WorkflowRequest,
    load_saved_state,
)

ROOT = Path(__file__).resolve().parent
STATE_DIR = ROOT / "seo_multi_agent" / "storage" / "states"

load_dotenv(ROOT / ".env")
st.set_page_config(page_title="SEO article studio", layout="wide")

st.session_state.setdefault("workflow_result", None)
st.session_state.setdefault("workflow_running", False)
st.session_state.setdefault("progress_events", [])

st.title("SEO article studio")
st.caption("Research, write, optimize, and review an evidence-based article.")

with st.expander("Restore a saved run"):
    saved_run_id = st.text_input("Run ID")
    if st.button("Load saved run", disabled=not saved_run_id.strip()):
        try:
            st.session_state.workflow_result = load_saved_state(STATE_DIR, saved_run_id.strip())
            st.success("Compatible saved run loaded.")
            st.rerun()
        except (OSError, ValueError, json.JSONDecodeError):
            st.error("Could not load that saved run. Check the run ID and state compatibility.")


def _persist_current() -> None:
    result = st.session_state.workflow_result
    if not result:
        return
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    path = STATE_DIR / f"{result['run_id']}.json"
    temporary_path = path.with_suffix(".tmp")
    temporary_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(path)


def _run(request: WorkflowRequest) -> None:
    st.session_state.workflow_running = True
    st.session_state.workflow_result = None
    st.session_state.progress_events = []
    status = st.status("Preparing workflow…", expanded=True)

    def on_progress(stage: str, state: str) -> None:
        st.session_state.progress_events.append((stage, state))
        status.write(f"{stage.title()}: {state}")

    try:
        workflow = SEOWorkflow(state_dir=STATE_DIR, progress_callback=on_progress)
        st.session_state.workflow_result = asyncio.run(workflow.run(request))
    except ConfigurationError as exc:
        st.error(str(exc))
    except Exception as exc:
        result = getattr(locals().get("workflow"), "state", None)
        if result:
            st.session_state.workflow_result = result
            _persist_current()
        else:
            st.error(f"Workflow stopped ({type(exc).__name__}).")
    finally:
        st.session_state.workflow_running = False
        succeeded = bool(
            st.session_state.workflow_result
            and st.session_state.workflow_result.get("status")
            in {"awaiting_human_approval", "manual_review_required"}
        )
        status.update(
            label="Workflow finished" if succeeded else "Workflow stopped",
            state="complete" if succeeded else "error",
            expanded=False,
        )


with st.form("article_request"):
    topic = st.text_input("Topic *", placeholder="e.g., AI automation testing")
    col1, col2 = st.columns(2)
    with col1:
        audience = st.text_input("Audience", value="General readers")
        language = st.text_input("Language", value="English")
        tone = st.segmented_control(
            "Tone",
            ["Professional", "Conversational", "Technical", "Friendly"],
            default="Professional",
            required=True,
        )
    with col2:
        content_type = st.segmented_control(
            "Content type",
            ["Blog article", "How-to guide", "Explainer", "Comparison"],
            default="Blog article",
            required=True,
        )
        target_length = st.number_input(
            "Target word count", min_value=250, max_value=5000, value=1000, step=100
        )
        region = st.text_input("Region (optional)", placeholder="e.g., United States")
    generate = st.form_submit_button(
        "Generate article",
        type="primary",
        disabled=st.session_state.workflow_running,
    )

if generate:
    if not topic.strip():
        st.error("Enter a topic before generating an article.")
    else:
        _run(
            WorkflowRequest(
                topic=topic,
                audience=audience,
                language=language,
                tone=tone,
                content_type=content_type,
                target_length=int(target_length),
                region=region,
            )
        )

result: dict[str, Any] | None = st.session_state.workflow_result
if result:
    st.caption(
        f"Run `{result['run_id']}` · Status: **{result['status'].replace('_', ' ').title()}** "
        f"· Automated revisions: {result.get('revision_count', 0)}"
    )
    tabs = st.tabs(["Research", "Draft", "SEO", "Review", "Final Article"])

    with tabs[0]:
        research = result.get("research")
        if research:
            st.subheader(research["selected_angle"])
            st.write(research["rationale"])
            st.markdown("**Findings**")
            for finding in research["findings"]:
                st.markdown(f"- {finding}")
            st.markdown("**Keywords**")
            st.write(
                "Primary:", ", ".join(research["primary_keywords"]),
                "| Secondary:", ", ".join(research["secondary_keywords"]),
            )
            st.markdown("**Sources**")
            for source in research["sources"]:
                date = f" ({source['date']})" if source.get("date") else ""
                st.markdown(f"- [{source['title']}]({source['url']}){date} — {source['summary']}")
        else:
            st.info("Research has not completed.")

    with tabs[1]:
        st.markdown(result.get("draft") or "No draft is available.")

    with tabs[2]:
        seo = result.get("seo")
        if seo:
            st.write(f"**SEO title:** {seo['seo_title']} ({len(seo['seo_title'])} chars)")
            st.write(
                f"**Meta description:** {seo['meta_description']} "
                f"({len(seo['meta_description'])} chars)"
            )
            st.write(f"**URL slug:** `{seo['slug']}`")
            st.write("**Keywords:**", ", ".join(seo["keywords"]))
            if seo["internal_link_suggestions"]:
                st.write("**Internal-link suggestions:**")
                for suggestion in seo["internal_link_suggestions"]:
                    st.markdown(f"- {suggestion}")
        else:
            st.info("SEO optimization has not completed.")

    with tabs[3]:
        review = result.get("review")
        if review:
            st.write(f"**Automated review:** {review['decision']}")
            if review.get("feedback"):
                st.markdown("**Feedback**")
                for item in review["feedback"]:
                    st.markdown(f"- {item}")
            if review.get("research_needed"):
                st.warning("The automated reviewer identified a need for renewed research.")
        else:
            st.info("Editorial review has not completed.")

        if result.get("status") in {"awaiting_human_approval", "manual_review_required"}:
            st.divider()
            if result.get("status") == "manual_review_required":
                st.warning("Review the remaining editorial issues manually before approving.")
            st.markdown(
                "**Human decision** — automated approval does not publish or approve the article."
            )
            with st.container(horizontal=True):
                if st.button("Approve article", type="primary"):
                    result["human_approval"] = "approved"
                    result["status"] = "approved"
                    result["updated_at"] = datetime.now(timezone.utc).isoformat()
                    _persist_current()
                    st.rerun()
                if st.button("Reject article"):
                    result["human_approval"] = "rejected"
                    result["status"] = "rejected"
                    _persist_current()
                    st.rerun()

    with tabs[4]:
        if result.get("final_article"):
            st.markdown(result["final_article"])
            if result.get("human_approval") == "approved":
                st.download_button(
                    "Download approved article (.md)",
                    data=result["final_article"],
                    file_name=f"{result['seo']['slug'] or 'article'}.md",
                    mime="text/markdown",
                )
            else:
                st.info("Markdown download is available after human approval.")
        else:
            st.info("The final article will appear here after editorial review.")

    with st.expander("Export research and metadata as JSON"):
        export = {
            "run_id": result["run_id"],
            "research": result.get("research"),
            "seo": result.get("seo"),
            "review": result.get("review"),
        }
        st.download_button(
            "Download workflow data (.json)",
            data=json.dumps(export, ensure_ascii=False, indent=2),
            file_name=f"{result['run_id']}-research-metadata.json",
            mime="application/json",
        )

    if result.get("status") == "manual_review_required":
        st.warning("Automated revision limit reached. This article requires manual review.")
    if result.get("status") == "error":
        st.error(result.get("error", "Workflow stopped."))

    st.divider()
    with st.form("request_revision"):
        revision_feedback = st.text_area(
            "Request a revision",
            placeholder="Describe what should change. The workflow will research and review a new version.",
        )
        request_revision = st.form_submit_button(
            "Request revision",
            disabled=st.session_state.workflow_running,
        )
    if request_revision:
        if not revision_feedback.strip():
            st.error("Enter feedback before requesting a revision.")
        else:
            _run(
                WorkflowRequest(
                    topic=result["request"]["topic"],
                    audience=result["request"]["audience"],
                    language=result["request"]["language"],
                    tone=result["request"]["tone"],
                    content_type=result["request"]["content_type"],
                    target_length=result["request"]["target_length"],
                    region=result["request"].get("region", ""),
                    revision_feedback=revision_feedback.strip(),
                )
            )

