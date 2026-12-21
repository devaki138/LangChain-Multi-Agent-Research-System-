from langchain.tools import tool
import requests
from dotenv import load_dotenv
import os
import re
from tavily import TavilyClient
from rich import print
from bs4 import BeautifulSoup
from readability import Document
import trafilatura

load_dotenv()

tavily = TavilyClient(api_key=os.getenv("TAVILY_API_KEY"))


@tool
def web_search(query: str) -> str:
    """Search the web for recent and reliable information on a topic.
    Returns titles, URLs and short content snippets of the top results."""
    try:
        results = tavily.search(query=query, max_results=5)
    except Exception as exc:
        return f"Error: web search failed: {exc}"

    items = results.get("results", [])
    if not items:
        return "No results found."

    formatted = []
    for item in items:
        snippet = (item.get("content") or "").strip()[:500]
        formatted.append(
            f"Title: {item.get('title', 'Untitled')}\n"
            f"URL: {item.get('url', '')}\n"
            f"Content: {snippet}"
        )
    return "\n\n---\n\n".join(formatted)


# ---------------------------------------------------------------------------
# Web scraping
# ---------------------------------------------------------------------------

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
}
REQUEST_TIMEOUT = 15  # seconds
MIN_CONTENT_LENGTH = 200  # shorter results are treated as failed extractions
MAX_CONTENT_LENGTH = 8000  # keep output small enough for an LLM context


def _fetch_html(url: str) -> str:
    """Download a page's HTML, falling back to trafilatura's fetcher."""
    try:
        response = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type and "xml" not in content_type:
            raise ValueError(f"Unsupported content type: {content_type or 'unknown'}")
        response.encoding = response.apparent_encoding or response.encoding
        return response.text
    except ValueError:
        raise
    except Exception:
        html = trafilatura.fetch_url(url)
        if not html:
            raise
        return html


def _extract_trafilatura(html: str, url: str) -> str:
    return (
        trafilatura.extract(
            html,
            url=url,
            include_comments=False,
            include_tables=True,
            favor_recall=True,
        )
        or ""
    )


def _extract_readability(html: str, url: str) -> str:
    doc = Document(html, url=url)
    soup = BeautifulSoup(doc.summary(), "lxml")
    title = doc.short_title()
    text = soup.get_text(separator="\n", strip=True)
    return f"{title}\n\n{text}" if title else text


def _extract_beautifulsoup(html: str, url: str) -> str:
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(
        [
            "script",
            "style",
            "noscript",
            "nav",
            "header",
            "footer",
            "aside",
            "form",
            "iframe",
            "svg",
        ]
    ):
        tag.decompose()
    main = soup.find("article") or soup.find("main") or soup.body or soup
    title = soup.title.get_text(strip=True) if soup.title else ""
    text = main.get_text(separator="\n", strip=True)
    return f"{title}\n\n{text}" if title else text


def _clean_text(text: str) -> str:
    """Collapse whitespace and drop very short noise lines."""
    lines = [re.sub(r"\s+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if len(line) > 2]
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


EXTRACTORS = [
    ("trafilatura", _extract_trafilatura),
    ("readability", _extract_readability),
    ("beautifulsoup", _extract_beautifulsoup),
]


@tool
def scrape_url(url: str) -> str:
    """Scrape a web page and return its main readable text content.

    Use this to read the full content of a URL (for example one returned by
    web_search). Tries several extraction strategies and returns the first
    one that yields meaningful text. Output is truncated to keep it concise.
    """
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    try:
        html = _fetch_html(url)
    except Exception as exc:
        return f"Error: could not fetch {url}: {exc}"

    best = ""
    errors = []
    for name, extractor in EXTRACTORS:
        try:
            text = _clean_text(extractor(html, url))
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            continue
        if len(text) >= MIN_CONTENT_LENGTH:
            best = text
            break
        if len(text) > len(best):
            best = text  # keep the longest partial result as a fallback

    if not best:
        detail = "; ".join(errors) if errors else "no readable text found"
        return f"Error: could not extract content from {url} ({detail})"

    if len(best) > MAX_CONTENT_LENGTH:
        best = best[:MAX_CONTENT_LENGTH].rsplit(" ", 1)[0] + "\n\n[content truncated]"

    return f"Source: {url}\n\n{best}"
