from pathlib import Path
from unittest.mock import AsyncMock, patch

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


def test_empty_topic_is_rejected_without_running_workflow() -> None:
    with patch(
        "seo_multi_agent.workflows.seo_workflow.SEOWorkflow.run",
        new=AsyncMock(),
    ) as run:
        app = AppTest.from_file(str(ROOT / "app.py")).run()
        app.form_submit_button[0].click().run()

    assert not app.exception
    assert run.call_count == 0
    assert any("Enter a topic" in element.value for element in app.error)

