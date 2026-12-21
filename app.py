import html
from urllib.parse import urlparse

import streamlit as st

from src.pipelines.pipeline import research_pipeline

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def as_text(value) -> str:
    """Agent messages can be plain strings or lists of content blocks."""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(
            block.get("text", "") if isinstance(block, dict) else str(block)
            for block in value
        )
    return str(value or "")


def domain_of(url: str) -> str:
    netloc = urlparse(url).netloc
    return netloc[4:] if netloc.startswith("www.") else netloc or url


def esc(text) -> str:
    return html.escape(str(text or ""))


# ---------------------------------------------------------------------------
# Page setup & styling
# ---------------------------------------------------------------------------

st.set_page_config(page_title="Research Studio · Multi-Agent", page_icon="✦", layout="wide")

st.markdown(
    """
<style>
:root {
    --accent: #F2A93B;        /* amber */
    --accent-dark: #D98E1F;
    --accent-2: #E9D8B4;      /* sand */
    --card: rgba(255,255,255,0.035);
    --border: rgba(255,255,255,0.08);
    --muted: #A3A09A;
    --ink: #ECEAE6;
}
.block-container { padding-top: 2.2rem; max-width: 1180px; }
header[data-testid="stHeader"] { background: transparent; }

/* Clicking/tapping empty space focuses Streamlit's page containers, and the
   browser draws a focus box around them. Hide it on the containers only;
   inputs and buttons keep their own focus styles. */
[data-testid="stMain"]:focus, [data-testid="stMain"]:focus-visible,
[data-testid="stSidebar"]:focus, [data-testid="stSidebar"]:focus-visible,
[data-testid="stAppViewContainer"]:focus, [data-testid="stAppViewContainer"]:focus-visible,
[data-testid="stMainBlockContainer"]:focus, [data-testid="stMainBlockContainer"]:focus-visible
{ outline: none !important; box-shadow: none !important; }

/* Hero */
.hero { padding: 2.2rem 2.4rem; border-radius: 22px; border: 1px solid var(--border);
        background:
          radial-gradient(1200px 300px at 0% 0%, rgba(242,169,59,0.16), transparent 60%),
          radial-gradient(800px 260px at 100% 100%, rgba(233,216,180,0.07), transparent 60%),
          var(--card);
        margin-bottom: 1.6rem; }
.hero .badge { display:inline-block; font-size: .72rem; letter-spacing: .14em; text-transform: uppercase;
        color: var(--accent); border: 1px solid rgba(242,169,59,.35); padding: .28rem .7rem;
        border-radius: 999px; background: rgba(242,169,59,.08); }
.hero h1 { font-size: 2.6rem; line-height: 1.1; margin: .9rem 0 .5rem; font-weight: 750;
        background: linear-gradient(90deg, #FFFFFF 0%, #F5DDB0 50%, #F2A93B 100%);
        -webkit-background-clip: text; background-clip: text; color: transparent; }
.hero p { color: var(--muted); font-size: 1.05rem; margin: 0; max-width: 720px; }
.pipeline { display:flex; gap:.5rem; flex-wrap:wrap; margin-top:1.2rem; }
.pipeline span { font-size:.82rem; color:#D8D4CC; padding:.35rem .75rem; border-radius:10px;
        background: rgba(255,255,255,.05); border:1px solid var(--border); }
.pipeline i { color: var(--muted); font-style: normal; align-self:center; }

/* Inputs */
div[data-testid="stForm"] { border: 1px solid var(--border); border-radius: 18px;
        background: var(--card); padding: 1.2rem 1.4rem; }
div[data-testid="stTextInput"] input { font-size: 1.02rem; padding: .8rem 1rem; border-radius: 12px; }
div[data-testid="stFormSubmitButton"] button, div[data-testid="stDownloadButton"] button {
        border-radius: 12px; font-weight: 600; padding: .62rem 1.2rem;
        background: linear-gradient(135deg, var(--accent), var(--accent-dark)); border: none; color: #1A1408; }
div[data-testid="stFormSubmitButton"] button:hover, div[data-testid="stDownloadButton"] button:hover {
        filter: brightness(1.08); color: #1A1408; }

/* Tabs */
.stTabs [data-baseweb="tab-list"] { gap: .4rem; border-bottom: 1px solid var(--border); }
.stTabs [data-baseweb="tab"] { padding: .6rem 1rem; border-radius: 10px 10px 0 0; }

/* Source cards */
.src { display:block; text-decoration:none !important; background: var(--card);
        border:1px solid var(--border); border-radius:14px; padding: .95rem 1.1rem; margin-bottom:.7rem;
        transition: border-color .15s, transform .15s, background .15s; }
.src:hover { border-color: rgba(242,169,59,.55); transform: translateY(-1px);
        background: rgba(242,169,59,.05); }
.src .top { display:flex; align-items:center; gap:.6rem; margin-bottom:.35rem; }
.src .num { font-size:.72rem; color: var(--accent); font-weight:700; min-width:1.4rem; }
.src .domain { font-size:.75rem; color: var(--accent-2); background: rgba(233,216,180,.07);
        border:1px solid rgba(233,216,180,.22); padding:.1rem .5rem; border-radius:999px; }
.src .tag { margin-left:auto; font-size:.72rem; padding:.12rem .55rem; border-radius:999px; }
.src .tag.ok { color:#86D9A8; background:rgba(134,217,168,.08); border:1px solid rgba(134,217,168,.3); }
.src .tag.fail { color:#F4A3A3; background:rgba(244,163,163,.08); border:1px solid rgba(244,163,163,.3); }
.src .title { color: var(--ink); font-weight:600; font-size:.98rem; }
.src .snippet { color: var(--muted); font-size:.86rem; margin-top:.25rem; line-height:1.45; }
.src .url { color:#7F7B74; font-size:.76rem; margin-top:.35rem; word-break: break-all; }
.section-label { font-size:.78rem; letter-spacing:.12em; text-transform:uppercase; color: var(--muted);
        margin: .4rem 0 .8rem; }
.query { display:inline-block; font-size:.82rem; color:#D8D4CC; background:rgba(255,255,255,.05);
        border:1px solid var(--border); border-radius:999px; padding:.25rem .75rem; margin:0 .4rem .4rem 0; }
.footer { color:#6B6862; font-size:.8rem; text-align:center; margin-top:2.5rem; }
</style>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

with st.sidebar:
    st.markdown("### ✦ Research Studio")
    st.caption("Four AI agents work in sequence to research any topic.")
    st.markdown(
        """
1. **Search agent**: queries the web with Tavily
2. **Reader agent**: scrapes the most relevant page
3. **Writer**: drafts a structured report
4. **Critic**: scores and reviews the report
"""
    )
    st.divider()
    st.caption("Powered by Gemini 2.5 Flash · Tavily · LangChain")
    if st.session_state.get("result") and st.button("Clear results", use_container_width=True):
        st.session_state.pop("result", None)
        st.rerun()

# ---------------------------------------------------------------------------
# Hero
# ---------------------------------------------------------------------------

st.markdown(
    """
<div class="hero">
  <span class="badge">Multi-agent research</span>
  <h1>Research anything,<br/>with sources you can check.</h1>
  <p>Enter a topic. The agents search the web, read the best source, write a report and critique it,
     and you see every URL they used.</p>
  <div class="pipeline">
    <span>🔍 Search</span><i>→</i><span>📖 Read</span><i>→</i><span>✍️ Write</span><i>→</i><span>🧐 Critique</span>
  </div>
</div>
""",
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

with st.form("research_form", border=False):
    col_input, col_button = st.columns([5, 1], vertical_alignment="bottom")
    with col_input:
        topic = st.text_input(
            "Research topic",
            placeholder="e.g. The impact of AI on the job market in 2026",
            label_visibility="collapsed",
        )
    with col_button:
        submitted = st.form_submit_button("Research ✦", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Run with live progress
# ---------------------------------------------------------------------------

if submitted:
    if not topic.strip():
        st.warning("Please enter a topic.")
    else:
        with st.status("Starting research…", expanded=True) as status:
            done_text = {
                1: "Search agent found sources",
                2: "Reader agent scraped the content",
                3: "Writer drafted the report",
                4: "Critic reviewed the report",
            }
            current = {"line": None, "step": None}

            def mark_done():
                if current["line"] is not None:
                    current["line"].write(f"✅ {done_text[current['step']]}")

            def show_step(step: int, message: str):
                # Mark the previous step as done, then show only the step now running.
                mark_done()
                status.update(label=f"Step {step}/4 · {message}")
                current["line"] = st.empty()
                current["line"].write(f"⏳ {message}")
                current["step"] = step

            try:
                st.session_state["result"] = research_pipeline(topic.strip(), on_step=show_step)
                st.session_state["topic"] = topic.strip()
                mark_done()
                status.update(label="Research complete", state="complete", expanded=False)
            except Exception as exc:
                status.update(label="Research failed", state="error")
                st.error(f"Something went wrong: {exc}")

# ---------------------------------------------------------------------------
# Results
# ---------------------------------------------------------------------------

result = st.session_state.get("result")
if result:
    sources = result.get("sources") or []
    visited = result.get("visited_pages") or []
    queries = [q for q in result.get("search_queries") or [] if q]
    unique_urls = {s["url"] for s in sources} | {p["url"] for p in visited}

    st.subheader(f"Results: {st.session_state.get('topic', '')}")
    tab_report, tab_feedback, tab_sources, tab_search, tab_scraped = st.tabs(
        ["📄 Report", "🧐 Critic feedback", f"🔗 Sources ({len(unique_urls)})",
         "🔍 Search results", "📰 Scraped content"]
    )

    with tab_report:
        report = as_text(result.get("report"))
        st.markdown(report)
        st.download_button(
            "Download report (.md)",
            data=report,
            file_name="research_report.md",
            mime="text/markdown",
        )

    with tab_feedback:
        st.markdown(as_text(result.get("feedback")))

    with tab_sources:
        def card(i, url, title, snippet="", tag=""):
            return (
                f'<a class="src" href="{esc(url)}" target="_blank" rel="noopener noreferrer">'
                f'<div class="top"><span class="num">{i:02d}</span>'
                f'<span class="domain">{esc(domain_of(url))}</span>{tag}</div>'
                f'<div class="title">{esc(title)}</div>'
                + (f'<div class="snippet">{esc(snippet)}</div>' if snippet else "")
                + f'<div class="url">{esc(url)}</div></a>'
            )

        st.markdown('<div class="section-label">Pages the reader agent opened</div>', unsafe_allow_html=True)
        if visited:
            cards = []
            for i, page in enumerate(visited, 1):
                if page["ok"]:
                    tag = f'<span class="tag ok">✓ Read · {page["chars"]:,} chars</span>'
                    note = ""
                else:
                    tag = '<span class="tag fail">✕ Failed</span>'
                    note = page.get("error", "")
                title = next((s["title"] for s in sources if s["url"] == page["url"]), page["url"])
                cards.append(card(i, page["url"], title, note, tag))
            st.markdown("".join(cards), unsafe_allow_html=True)
        else:
            st.caption("The reader agent did not open any pages.")

        st.markdown('<div class="section-label">Search results found by the search agent</div>', unsafe_allow_html=True)
        if queries:
            st.markdown(
                "".join(f'<span class="query">🔍 {esc(q)}</span>' for q in queries),
                unsafe_allow_html=True,
            )
        if sources:
            st.markdown(
                "".join(card(i, s["url"], s["title"], s.get("snippet", "")) for i, s in enumerate(sources, 1)),
                unsafe_allow_html=True,
            )
        else:
            st.caption("No search results were returned.")

    with tab_search:
        st.markdown(as_text(result.get("search_results")))

    with tab_scraped:
        st.markdown(as_text(result.get("scraped_content")))

st.markdown('<div class="footer">Research Studio · AI-generated content. Verify important facts using the sources above.</div>',
            unsafe_allow_html=True)
