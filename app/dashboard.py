"""Streamlit dashboard for Fashion Radar."""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from datetime import date, datetime, time, timedelta

import streamlit as st
from sqlalchemy import func, select

from app.config import get_settings, load_sources, load_watchlist, save_watchlist
from app.database.models import Article, NewsGroup, NewsGroupArticle
from app.database.repository import get_articles, set_user_state
from app.database.session import init_db, session_scope
from app.processors.trend_signals import build_trend_signals
from app.processors.trends import extract_trend_terms
from app.schemas import ArticleCategory, UserStateValue
from app.services.pipeline_runner import run_pipeline
from app.utils.dates import ensure_utc, format_datetime, utc_now

st.set_page_config(page_title="Fashion Radar", page_icon="FR", layout="wide")

AUTO_UPDATE_INTERVAL = timedelta(hours=12)


def main() -> None:
    init_db()
    settings = get_settings()
    _inject_styles()
    st.title("Fashion Radar")
    _update_controls(settings.default_fetch_hours, settings.max_articles_per_run)
    _maybe_auto_update(settings.default_fetch_hours, settings.max_articles_per_run)
    _render_auto_update_message()

    with session_scope() as session:
        articles = get_articles(session)
        group_counts = _group_counts(session)

    filtered = _sidebar_filters(articles)
    tabs = st.tabs(
        [
            "전체 뉴스",
            "신상 발매",
            "컬렉션",
            "콜라보",
            "트렌드",
            "브랜드별",
            "관심 뉴스",
            "저장한 뉴스",
            "설정",
        ]
    )
    with tabs[0]:
        _render_article_list(filtered, group_counts, settings.app_timezone, "all-news")
    with tabs[1]:
        releases = _category_articles(filtered, ArticleCategory.RELEASE)
        _render_article_list(
            releases,
            group_counts,
            settings.app_timezone,
            "releases",
            release_mode=True,
        )
    with tabs[2]:
        collections = _category_articles(filtered, ArticleCategory.COLLECTION)
        _render_article_list(collections, group_counts, settings.app_timezone, "collections")
    with tabs[3]:
        collaborations = _category_articles(filtered, ArticleCategory.COLLABORATION)
        _render_article_list(collaborations, group_counts, settings.app_timezone, "collabs")
    with tabs[4]:
        _trend_page(filtered)
    with tabs[5]:
        _brand_page(filtered, group_counts, settings.app_timezone)
    with tabs[6]:
        _watchlist_page(filtered, group_counts, settings.app_timezone)
    with tabs[7]:
        saved = [
            article
            for article in filtered
            if article.user_state and article.user_state.state == UserStateValue.SAVED.value
        ]
        _render_article_list(saved, group_counts, settings.app_timezone, "saved")
    with tabs[8]:
        _settings_page(articles)


def _sidebar_filters(articles: list[Article]) -> list[Article]:
    st.sidebar.header("필터")
    today = utc_now().date()
    start, end = st.sidebar.date_input(
        "날짜 범위",
        value=(today - timedelta(days=14), today),
    )
    if isinstance(start, date) and isinstance(end, date):
        start_dt = datetime.combine(start, time.min).astimezone()
        end_dt = datetime.combine(end, time.max).astimezone()
    else:
        start_dt = None
        end_dt = None

    categories = [category.value for category in ArticleCategory]
    selected_categories = st.sidebar.multiselect("카테고리", categories, default=categories)
    brand_options = sorted(
        {brand for article in articles for brand in _article_brand_names(article)}
    )
    selected_brands = st.sidebar.multiselect("브랜드", brand_options)
    source_options = sorted({article.source.name for article in articles if article.source})
    selected_sources = st.sidebar.multiselect("출처", source_options)
    official_only = st.sidebar.checkbox("공식 발표만")
    release_only = st.sidebar.checkbox("발매일 있는 뉴스만")
    states = [state.value for state in UserStateValue]
    selected_states = st.sidebar.multiselect("상태", states)

    result: list[Article] = []
    for article in articles:
        local_date = _article_datetime(article)
        if start_dt and end_dt and local_date and not (
            start_dt <= local_date.astimezone() <= end_dt
        ):
            continue
        if selected_categories and article.category not in selected_categories:
            continue
        article_brands = _article_brand_names(article)
        if selected_brands and not (set(selected_brands) & set(article_brands)):
            continue
        if selected_sources and article.source.name not in selected_sources:
            continue
        if official_only and not article.is_official:
            continue
        if release_only and not article.release_date:
            continue
        state = article.user_state.state if article.user_state else UserStateValue.NEW.value
        if selected_states and state not in selected_states:
            continue
        result.append(article)
    return result


def _render_article_list(
    articles: list[Article],
    group_counts: dict[int, int],
    timezone_name: str,
    key_prefix: str,
    release_mode: bool = False,
) -> None:
    if not articles:
        st.info("표시할 뉴스가 없습니다.")
        return
    sort_label = st.radio(
        "정렬",
        ["최신순", "수집순"],
        horizontal=True,
        key=f"{key_prefix}-sort",
    )
    if sort_label == "수집순":
        articles = sorted(articles, key=_article_datetime, reverse=True)

    for article in articles:
        with st.container(border=True):
            cols = st.columns([1, 3])
            with cols[0]:
                if article.image_url:
                    st.image(article.image_url, use_container_width=True)
                st.caption(article.source.name if article.source else "출처 미확인")
            with cols[1]:
                st.markdown(f"### {_clean_text(article.headline_ko or article.original_title)}")
                st.markdown(
                    "<div class='meta-line'>"
                    f"<span>{_escape(article.category)}</span>"
                    f"<span>작성 {format_datetime(article.published_at, timezone_name)}</span>"
                    f"<span>수집 {format_datetime(article.collected_at, timezone_name)}</span>"
                    "</div>",
                    unsafe_allow_html=True,
                )
                _render_brand_pills(_article_brand_names(article))
                if release_mode or article.release_date:
                    st.markdown(
                        "<div class='release-line'>"
                        f"발매일 {_escape(article.release_date or '미공개')} · "
                        f"가격 {_escape(_price_text(article))} · "
                        f"판매처 {_escape(_json_list(article.retailers))}"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                st.markdown(
                    f"<div class='summary-text'>{_escape(_article_summary(article))}</div>",
                    unsafe_allow_html=True,
                )
                details = [
                    f"관련 기사 {group_counts.get(article.id, 1)}개",
                    "공식 발표" if article.is_official else "공식 여부 미확인",
                ]
                if article.unverified_information:
                    details.append(f"미확인: {_json_list(article.unverified_information)}")
                st.markdown(
                    f"<div class='detail-line'>{_escape(' · '.join(details))}</div>",
                    unsafe_allow_html=True,
                )
                link_cols = st.columns([1, 1, 2])
                link_cols[0].link_button("원문", article.original_url)
                if article.official_source_url:
                    link_cols[1].link_button("공식 출처", article.official_source_url)
                _state_control(
                    article.id,
                    article.user_state.state if article.user_state else None,
                    key_prefix,
                )


def _category_articles(
    articles: list[Article],
    category: ArticleCategory,
) -> list[Article]:
    return [article for article in articles if article.category == category.value]


def _trend_page(articles: list[Article]) -> None:
    if not articles:
        st.info("트렌드를 계산할 뉴스가 없습니다.")
        return

    window_days = st.slider("분석 기간", min_value=7, max_value=60, value=30, step=7)
    cutoff = utc_now() - timedelta(days=window_days)
    recent_articles = [
        article
        for article in articles
        if _article_datetime(article) >= cutoff
    ]
    if not recent_articles:
        st.info("선택한 기간 안에 수집된 뉴스가 없습니다.")
        return

    st.caption(f"최근 {window_days}일 기준 · {len(recent_articles)}건 분석")
    metric_cols = st.columns(4)
    metric_cols[0].metric("분석 기사", len(recent_articles))
    metric_cols[1].metric("브랜드", len(_brand_counter(recent_articles)))
    metric_cols[2].metric("신상 발매", _category_count(recent_articles, ArticleCategory.RELEASE))
    metric_cols[3].metric("콜라보", _category_count(recent_articles, ArticleCategory.COLLABORATION))

    left, right = st.columns(2)
    with left:
        st.markdown("#### 많이 언급된 브랜드")
        _render_counter_table(_brand_counter(recent_articles), "브랜드")
    with right:
        st.markdown("#### 카테고리 비중")
        _render_counter_table(Counter(article.category for article in recent_articles), "카테고리")

    trend_counters = _trend_counters(recent_articles)
    st.markdown("#### 키워드 동향")
    keyword_cols = st.columns(3)
    for index, (group, counter) in enumerate(trend_counters.items()):
        with keyword_cols[index % len(keyword_cols)]:
            st.markdown(f"##### {group}")
            _render_counter_table(counter, "키워드", limit=8)

    st.markdown("#### 복수 출처 트렌드 후보")
    signals = build_trend_signals(articles, window_days)
    if signals:
        st.dataframe(
            [
                {
                    "항목": signal.term,
                    "점수": signal.score,
                    "현재 언급": signal.mentions,
                    "이전 언급": signal.previous_mentions,
                    "상승분": signal.growth,
                    "출처 수": signal.source_count,
                    "출처 타입": ", ".join(signal.source_types),
                }
                for signal in signals
            ],
            hide_index=True,
            use_container_width=True,
        )
    else:
        st.caption("복수 출처로 확인할 만큼 충분한 데이터가 아직 없습니다.")

    rising = _rising_terms(articles, window_days)
    st.markdown("#### 최근 상승 신호")
    if rising:
        _render_counter_table(rising, "항목", limit=10)
    else:
        st.caption("비교할 만큼 충분한 이전 기간 데이터가 아직 없습니다.")


def _brand_page(
    articles: list[Article],
    group_counts: dict[int, int],
    timezone_name: str,
) -> None:
    brand_counts = Counter(
        brand for article in articles for brand in _article_brand_names(article)
    )
    if not brand_counts:
        st.info(
            "브랜드가 추출된 뉴스가 없습니다. "
            "먼저 뉴스 수집 또는 기존 기사 재분류를 실행해 주세요."
        )
        return

    brand_options = [brand for brand, _ in brand_counts.most_common()]
    selected = st.selectbox(
        "브랜드",
        brand_options,
        format_func=lambda brand: f"{brand} ({brand_counts[brand]}건)",
        key="brand-page-select",
    )
    selected_articles = [
        article for article in articles if selected in _article_brand_names(article)
    ]
    category_counts = Counter(article.category for article in selected_articles)
    metric_cols = st.columns(min(4, max(1, len(category_counts))))
    for index, (category, count) in enumerate(category_counts.most_common()):
        metric_cols[index % len(metric_cols)].metric(category, count)

    st.markdown(f"#### {selected} 뉴스")
    _render_article_list(
        selected_articles,
        group_counts,
        timezone_name,
        key_prefix=f"brand-{_slug_key(selected)}",
    )


def _watchlist_page(
    articles: list[Article],
    group_counts: dict[int, int],
    timezone_name: str,
) -> None:
    watchlist = load_watchlist()
    if not watchlist:
        st.info("관심 브랜드가 아직 없습니다. 설정 탭에서 관심 브랜드를 먼저 등록해 주세요.")
        return

    selected_brands = st.multiselect(
        "관심 브랜드",
        watchlist,
        default=watchlist,
        key="watchlist-page-brand-filter",
    )
    if not selected_brands:
        st.info("표시할 관심 브랜드를 선택해 주세요.")
        return

    watched_keys = {brand.casefold() for brand in selected_brands}
    watched = [
        article
        for article in articles
        if {brand.casefold() for brand in _article_brand_names(article)} & watched_keys
    ]
    st.caption(f"선택한 관심 브랜드: {', '.join(selected_brands)}")
    _render_article_list(watched, group_counts, timezone_name, "watchlist")


def _brand_counter(articles: list[Article]) -> Counter[str]:
    return Counter(brand for article in articles for brand in _article_brand_names(article))


def _category_count(articles: list[Article], category: ArticleCategory) -> int:
    return sum(1 for article in articles if article.category == category.value)


def _trend_counters(articles: list[Article]) -> dict[str, Counter[str]]:
    counters: dict[str, Counter[str]] = {}
    for article in articles:
        text = " ".join(
            [
                article.original_title,
                article.headline_ko or "",
                article.original_summary or "",
                article.summary_ko or "",
                article.body_text or "",
            ]
        )
        for group, terms in extract_trend_terms(text).items():
            counters.setdefault(group, Counter()).update(terms)
    return counters


def _rising_terms(articles: list[Article], window_days: int) -> Counter[str]:
    now = utc_now()
    current_cutoff = now - timedelta(days=window_days)
    previous_cutoff = now - timedelta(days=window_days * 2)
    current_articles: list[Article] = []
    previous_articles: list[Article] = []
    for article in articles:
        article_date = _article_datetime(article)
        if article_date >= current_cutoff:
            current_articles.append(article)
        elif previous_cutoff <= article_date < current_cutoff:
            previous_articles.append(article)

    current = _combined_trend_counter(current_articles)
    previous = _combined_trend_counter(previous_articles)
    rising = Counter()
    for term, count in current.items():
        score = count - previous.get(term, 0)
        if score > 0:
            rising[term] = score
    return rising


def _combined_trend_counter(articles: list[Article]) -> Counter[str]:
    counter = _brand_counter(articles)
    for group_counter in _trend_counters(articles).values():
        counter.update(group_counter)
    return counter


def _render_counter_table(counter: Counter[str], label: str, limit: int = 10) -> None:
    if not counter:
        st.caption("표시할 항목이 없습니다.")
        return
    rows = [{label: name, "건수": count} for name, count in counter.most_common(limit)]
    st.dataframe(rows, hide_index=True, use_container_width=True)


def _state_control(article_id: int, current_state: str | None, key_prefix: str) -> None:
    state_values = [state.value for state in UserStateValue]
    current = current_state or UserStateValue.NEW.value
    selected = st.selectbox(
        "상태",
        state_values,
        index=state_values.index(current),
        key=f"{key_prefix}-state-{article_id}",
        label_visibility="collapsed",
    )
    if selected != current:
        with session_scope() as session:
            set_user_state(session, article_id, UserStateValue(selected))
        st.rerun()


def _settings_page(articles: list[Article]) -> None:
    settings = get_settings()
    st.subheader("수집")
    cols = st.columns(3)
    hours = cols[0].number_input("최근 시간", min_value=1, value=settings.default_fetch_hours)
    limit = cols[1].number_input("최대 기사 수", min_value=1, value=settings.max_articles_per_run)
    if cols[2].button(
        "뉴스 수집 실행",
        use_container_width=True,
        disabled=st.session_state.get("running", False),
    ):
        _run_update(int(hours), int(limit), rerun=False)

    st.subheader("뉴스 출처")
    for source in load_sources():
        status = "사용" if source.enabled else "비활성"
        st.write(f"{source.name} · {source.type} · {status} · {source.feed_url}")

    _watchlist_settings(articles)

    st.subheader("OpenAI")
    st.write("사용 여부:", "사용 가능" if settings.openai_enabled else "미사용 또는 API 키 없음")
    st.caption("OPENAI_API_KEY 값은 화면이나 로그에 표시하지 않습니다.")


def _watchlist_settings(articles: list[Article]) -> None:
    st.subheader("관심 브랜드 설정")
    watchlist = load_watchlist()
    article_brands = sorted(
        {brand for article in articles for brand in _article_brand_names(article)}
    )
    selected_from_news = st.multiselect(
        "수집된 브랜드에서 선택",
        article_brands,
        default=[brand for brand in watchlist if brand in article_brands],
        key="watchlist-brand-picker",
    )
    edited = st.text_area(
        "직접 입력",
        "\n".join(watchlist),
        height=140,
        help="한 줄에 브랜드 하나씩 입력하면 됩니다.",
        key="watchlist-brand-text",
    )
    if st.button("관심 브랜드 저장", key="watchlist-save"):
        manual_brands = [line.strip() for line in edited.splitlines()]
        save_watchlist(manual_brands + selected_from_news)
        st.success("관심 브랜드를 저장했습니다.")


def _update_controls(default_hours: int, default_limit: int) -> None:
    with st.sidebar.expander("새 소식 업데이트", expanded=True):
        hours = st.number_input(
            "최근 시간",
            min_value=1,
            value=default_hours,
            key="sidebar-update-hours",
        )
        limit = st.number_input(
            "최대 기사 수",
            min_value=1,
            value=default_limit,
            key="sidebar-update-limit",
        )
        if st.button(
            "업데이트 실행",
            use_container_width=True,
            disabled=st.session_state.get("running", False),
        ):
            _run_update(int(hours), int(limit), rerun=True)


def _run_update(hours: int, limit: int, rerun: bool) -> None:
    st.session_state["running"] = True
    try:
        with st.spinner("새 소식을 수집하는 중입니다."):
            result = run_pipeline(hours=hours, limit=limit)
        st.success(
            f"수집 {result.collected}건, 저장 {result.saved}건, "
            f"중복 {result.skipped}건, 실패 {result.failed}건"
        )
    finally:
        st.session_state["running"] = False
    if rerun:
        st.rerun()


def _maybe_auto_update(default_hours: int, default_limit: int) -> None:
    if st.session_state.get("startup_auto_update_checked"):
        return
    st.session_state["startup_auto_update_checked"] = True

    with session_scope() as session:
        last_collected = ensure_utc(session.scalar(select(func.max(Article.collected_at))))

    if last_collected and utc_now() - last_collected < AUTO_UPDATE_INTERVAL:
        return

    st.session_state["running"] = True
    try:
        with st.spinner("마지막 업데이트가 오래되어 새 소식을 자동으로 확인하는 중입니다."):
            result = run_pipeline(hours=default_hours, limit=default_limit)
        st.session_state["startup_auto_update_message"] = (
            f"자동 업데이트 완료: 저장 {result.saved}건, 중복 {result.skipped}건",
        )
    except Exception as exc:  # noqa: BLE001
        st.session_state["startup_auto_update_message"] = (
            f"자동 업데이트를 완료하지 못했습니다: {exc}"
        )
    finally:
        st.session_state["running"] = False
    st.rerun()


def _render_auto_update_message() -> None:
    message = st.session_state.pop("startup_auto_update_message", "")
    if not message:
        return
    if message.startswith("자동 업데이트 완료"):
        st.sidebar.success(message)
    else:
        st.sidebar.warning(message)


def _article_brand_names(article: Article) -> list[str]:
    return sorted({relation.brand.name for relation in article.brands if relation.brand})


def _article_datetime(article: Article) -> datetime:
    return ensure_utc(article.published_at or article.collected_at) or utc_now()


def _json_list(value: str | None) -> str:
    if not value:
        return "-"
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return value
    if isinstance(parsed, list):
        return ", ".join(str(item) for item in parsed) or "-"
    return str(parsed)


def _price_text(article: Article) -> str:
    if not article.price:
        return "미공개"
    return f"{article.price} {article.currency or ''}".strip()


def _article_summary(article: Article) -> str:
    summary = _clean_text(article.summary_ko or article.original_summary)
    if not summary:
        return "요약 정보가 없습니다."
    return summary


def _render_brand_pills(brands: list[str]) -> None:
    if not brands:
        st.markdown("<div class='brand-row muted'>브랜드 정보 없음</div>", unsafe_allow_html=True)
        return
    pills = "".join(f"<span class='brand-pill'>{_escape(brand)}</span>" for brand in brands)
    st.markdown(f"<div class='brand-row'>{pills}</div>", unsafe_allow_html=True)


def _clean_text(value: str | None) -> str:
    text = html.unescape(value or "")
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _escape(value: str | None) -> str:
    return html.escape(_clean_text(value), quote=True)


def _slug_key(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9_-]+", "-", value).strip("-").lower() or "unknown"


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        div[data-testid="stVerticalBlockBorderWrapper"] {
            border-color: #e5e7eb;
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
        }
        .meta-line {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin: -4px 0 10px;
            color: #64748b;
            font-size: 0.84rem;
        }
        .meta-line span {
            border: 1px solid #e5e7eb;
            border-radius: 999px;
            padding: 2px 8px;
            background: #f8fafc;
        }
        .brand-row {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            margin: 4px 0 10px;
        }
        .brand-row.muted {
            color: #94a3b8;
            font-size: 0.88rem;
        }
        .brand-pill {
            display: inline-flex;
            align-items: center;
            border-radius: 999px;
            padding: 3px 9px;
            background: #111827;
            color: #ffffff;
            font-size: 0.82rem;
            font-weight: 600;
        }
        .summary-text {
            color: #334155;
            line-height: 1.6;
            margin: 8px 0 10px;
        }
        .release-line {
            color: #475569;
            font-size: 0.9rem;
            margin: 4px 0 8px;
        }
        .detail-line {
            color: #64748b;
            font-size: 0.82rem;
            margin: 8px 0;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _group_counts(session) -> dict[int, int]:
    rows = session.execute(
        select(NewsGroupArticle.article_id, NewsGroup.article_count)
        .join(NewsGroup, NewsGroup.id == NewsGroupArticle.group_id)
        .group_by(NewsGroupArticle.article_id, NewsGroup.article_count)
    )
    return {article_id: count for article_id, count in rows}


if __name__ == "__main__":
    main()
