# Fashion Radar

Fashion Radar is a local personal dashboard for collecting public fashion news, grouping related articles, and reviewing concise Korean summaries. It is not an Instagram posting or caption-writing tool.

## Features

- Collects recent articles from public RSS feeds and optional public-news API sources in `config/sources.yaml`.
- Extracts article body text and lead images from public pages when available.
- Prevents duplicate saves by normalized URL and content hash.
- Groups related coverage into news groups with title, brand, date, and official-source heuristics.
- Optionally uses OpenAI Structured Outputs or Gemini JSON output with Pydantic validation.
- Runs without an OpenAI API key by storing RSS summaries as AI-pending fallback data.
- Stores data in local SQLite.
- Provides a Streamlit dashboard for all news, releases, collections, collaborations, trend signals, watched brands, saved news, filters, user state, and settings.
- Provides an in-app update button for collecting fresh news without leaving the dashboard.

## Install

```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -e ".[dev]"
```

## Environment

Create `.env` from `.env.example`.

```env
OPENAI_API_KEY=
OPENAI_MODEL=gpt-4.1-mini
AI_PROVIDER=none
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash-lite
DATABASE_URL=sqlite:///storage/fashion_news.db
APP_TIMEZONE=Asia/Seoul
DEFAULT_FETCH_HOURS=48
MAX_ARTICLES_PER_RUN=100
USE_OPENAI=false
```

Leave API keys blank and keep `USE_OPENAI=false` for free local RSS collection without AI summaries.

On Windows, open the local API-key settings file with:

```powershell
.\setup_api_key.bat
```

Paste your OpenAI API key after `OPENAI_API_KEY=` and save the file.

For Gemini API, run:

```powershell
.\setup_gemini_key.bat
```

Then paste your Gemini API key in the prompt. The app will switch to `AI_PROVIDER=gemini`.

## Run

Collect recent news:

```bash
python -m app.pipeline --hours 48
python -m app.pipeline --hours 24 --limit 50
```

Open the dashboard:

```bash
streamlit run app/dashboard.py
```

Open the dashboard as a desktop window:

```bash
python -m app.desktop
```

On Windows, after dependencies are installed, you can also run:

```powershell
.\run.bat
```

To open the desktop window without showing the command prompt, double-click:

```powershell
.\run_hidden.vbs
```

Collect recent news with:

```powershell
.\collect.bat
```

Apply local rule-based categories to already stored articles:

```powershell
.\classify_existing.bat
```

## Configuration

- `config/sources.yaml`: public RSS sources plus the optional GDELT public-news signal source. The disabled brand source is a placeholder that should be replaced with a verified public brand newsroom feed.
- `config/watchlist.yaml`: watched brands shown in the dashboard and editable from the settings tab.

## Test And Lint

```bash
ruff check .
pytest
```

## Current Limits

- Grouping is heuristic and may need tuning after real data accumulates.
- Some sites may block article-page extraction or provide limited RSS summaries.
- AI classification depends on `OPENAI_API_KEY` or `GEMINI_API_KEY`; the app still runs with rule-based fallback when AI is disabled.
- Trend analysis combines rule-based terms with source diversity and previous-period growth, and depends on the articles currently collected in the local database.

## Next Trend Features

- Tag frequency over time.
- Brand-by-tag heatmaps.
- Release calendar by category and brand.
- Collaboration network graph.
- Seasonality tracking for materials, silhouettes, and colors.
