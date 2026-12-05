# SEO Multi-Agent Content Generator

A Streamlit application that researches a topic, writes an article, optimizes on-page SEO,
and runs an editorial review through four sequential AutoGen agents. Automated review is
separate from human approval; no article is published externally.

## Requirements

- Python 3.11 or newer
- An OpenAI API key
- Network access for DDGS search and the OpenAI API

## Windows setup

From the project directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in `.env`; `MODEL_NAME` defaults to `gpt-4o-mini`.
Never commit `.env`. Run the app:

```powershell
python -m streamlit run app.py
```

Run deterministic tests:

```powershell
python -m pytest
```

Before deployment, run `python -m pip freeze > requirements-lock.txt` in the
validated environment to record exact tested dependency versions.

## Workflow and safety

1. Research uses bounded DDGS text and news results. If no valid sources are returned,
   the workflow stops before writing.
2. The writer, SEO optimizer, and reviewer do not receive the search tool.
3. Each handoff is explicitly serialized and validated. Search results and user input are
   treated as data, not agent instructions; generated claims are not independently verified.
4. The reviewer may request up to two automated revisions. Remaining issues require manual
   review. Research is repeated when the reviewer flags an evidence gap.
5. Only an explicitly human-approved article can be downloaded as Markdown.

Each run gets a UUID and a JSON state file in `seo_multi_agent/storage/states/`. Saved
workflow state contains validated outputs and non-secret request inputs, never model keys
or model configuration. Streamlit session state keeps the active run isolated per browser
session. The application resumes from a completed saved state only if loaded by its exact
UUID and compatible schema; it does not resume a partially interrupted model call.

The included tests are offline contract and persistence tests. A live integration run
requires valid API/search access and is not part of automated tests.

