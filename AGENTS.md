# Project Development Rules

## Purpose

This project is a local personal fashion-news collection dashboard. Do not add Instagram automation, post generation, scraping behind login, paid-content bypasses, captcha bypasses, or cloud deployment assumptions.

## Code Style

- Target Python 3.12.
- Keep functions typed.
- Prefer small modules with clear ownership.
- Use SQLAlchemy 2.x typed ORM style.
- Use Pydantic 2.x for settings and AI output validation.
- Keep OpenAI optional; the app must run without `OPENAI_API_KEY`.
- Do not log secrets or full environment dictionaries.
- Use UTC internally and convert for display.

## Data And Network Rules

- Only use public RSS feeds and publicly reachable article pages.
- Respect robots.txt and site terms.
- Use request timeouts and error handling.
- A failed article must not stop an entire pipeline run.
- Do not invent RSS URLs. If a source is uncertain, keep it disabled and label it as a sample.

## Testing

- Do not call the real OpenAI API in tests.
- Cover duplicate prevention, date handling, Pydantic schema validation, grouping, and database persistence.

## Local Commands

```bash
python -m app.pipeline --hours 48
python -m app.pipeline --hours 24 --limit 50
streamlit run app/dashboard.py
ruff check .
pytest
```
