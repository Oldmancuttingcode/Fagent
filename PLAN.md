# Fashion Radar MVP Plan

## Scope

Fashion Radar is a local, personal dashboard for collecting public fashion news, grouping duplicate coverage, and summarizing structured fashion metadata in Korean. It does not create Instagram posts, captions, or automated social publishing.

The MVP includes:

- RSS collection from configured public sources.
- Article extraction for title, URL, source, timestamps, summary, body text, and lead image.
- URL and content-hash duplicate prevention.
- Event-level news grouping with title similarity, brands, dates, and official source hints.
- Optional OpenAI structured extraction with Pydantic validation and cache reuse.
- SQLite persistence through SQLAlchemy 2.x.
- Streamlit pages for all news, releases, collaborations, watched brands, saved news, and settings.
- User states: new, read, saved, excluded, content done.
- Tests for schema validation, duplicate helpers, grouping, dates, and database persistence.

## Data Flow

1. Load `.env`, `config/sources.yaml`, and `config/watchlist.yaml`.
2. Initialize SQLite tables if needed.
3. Fetch enabled RSS feeds for the requested time window.
4. For each feed entry:
   - Normalize URL.
   - Parse timestamps.
   - Fetch article HTML when possible.
   - Extract body text and lead image with `trafilatura` and BeautifulSoup fallbacks.
   - Compute a content hash.
5. Skip existing URLs or content hashes.
6. Run OpenAI structured extraction if enabled and configured.
   - Reuse `ai_cache` by content hash.
   - If unavailable, save the RSS summary as fallback and mark the article as AI pending.
7. Save article, brands, trend tags, and processing logs.
8. Match the article to a news group or create a new group.
9. Display grouped news and user states in Streamlit.

## Database Tables

- `sources`: configured RSS/media/brand sources.
- `articles`: collected article records and extracted structured fields.
- `news_groups`: event-level grouping metadata.
- `news_group_articles`: many-to-many relation between groups and articles.
- `brands`: normalized brand names.
- `article_brands`: many-to-many relation between articles and brands.
- `trend_tags`: normalized trend tags by type.
- `article_trend_tags`: many-to-many relation between articles and trend tags.
- `user_states`: persistent per-article state.
- `processing_logs`: collection, extraction, AI, and grouping logs.
- `ai_cache`: OpenAI structured output cached by content hash.

All internal datetimes are stored as UTC-aware values. The dashboard renders them in `Asia/Seoul` by default.

## Implementation Order

1. Create project docs and local development rules.
2. Add package structure, settings, and pyproject configuration.
3. Implement SQLAlchemy models and session helpers.
4. Implement RSS collection and article extraction.
5. Implement duplicate detection and grouping.
6. Implement OpenAI structured output service with fallback behavior.
7. Implement repository layer and CLI pipeline.
8. Implement Streamlit dashboard.
9. Add sample configuration and README.
10. Add tests and run `ruff check .` and `pytest`.

## Current MVP Limits

- Grouping is heuristic, not a full semantic event detector.
- Public web extraction depends on each site allowing fetches and exposing readable HTML.
- OpenAI classification is optional and skipped when no API key is provided.
- Trend analysis charts are intentionally deferred; tags are stored now for future analytics.
