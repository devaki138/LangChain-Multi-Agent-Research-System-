import re

from src.agents.agents import (
    build_search_agent,
    build_reader_agent,
    writer_chain,
    critic_chain,
)


def _text(content) -> str:
    """Message content can be a string or a list of content blocks."""
    if isinstance(content, list):
        return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)
    return str(content or "")


def extract_search_activity(messages):
    """Return (queries, sources) from the search agent's web_search tool calls."""
    queries, sources, seen = [], [], set()
    for msg in messages:
        for call in getattr(msg, "tool_calls", None) or []:
            if call.get("name") == "web_search":
                queries.append(call.get("args", {}).get("query", ""))
        if getattr(msg, "type", "") == "tool" and getattr(msg, "name", "") == "web_search":
            for block in _text(msg.content).split("\n\n---\n\n"):
                title = re.search(r"^Title: (.*)$", block, re.M)
                url = re.search(r"^URL: (\S+)", block, re.M)
                snippet = re.search(r"^Content: (.*)", block, re.M | re.S)
                if url and url.group(1) not in seen:
                    seen.add(url.group(1))
                    sources.append({
                        "title": title.group(1).strip() if title else url.group(1),
                        "url": url.group(1),
                        "snippet": snippet.group(1).strip()[:300] if snippet else "",
                    })
    return queries, sources


def extract_visited_pages(messages):
    """Return the pages the reader agent scraped, with success/failure."""
    calls = {}
    for msg in messages:
        for call in getattr(msg, "tool_calls", None) or []:
            if call.get("name") == "scrape_url":
                calls[call.get("id")] = call.get("args", {}).get("url", "")
    pages = []
    for msg in messages:
        if getattr(msg, "type", "") == "tool" and getattr(msg, "name", "") == "scrape_url":
            content = _text(msg.content)
            ok = not content.startswith("Error:")
            pages.append({
                "url": calls.get(getattr(msg, "tool_call_id", None), ""),
                "ok": ok,
                "chars": len(content) if ok else 0,
                "error": "" if ok else content[len("Error:"):].strip()[:200],
            })
    return pages



def research_pipeline(topic: str, on_step=None) -> dict:
    """Run the research pipeline.

    on_step: optional callback called as on_step(step_number, message) when each
    step starts, so a UI (like the Streamlit app) can show live progress.
    """
    def notify(step: int, message: str):
        if on_step:
            on_step(step, message)

    state = {}
    notify(1, "Search agent is working ...")
    print("\n" + "=" * 50)
    print("step 1 - search agent is working ...")
    print("=" * 50)

    search_agent = build_search_agent()
    search_result = search_agent.invoke(
        {
            "messages": [
                (
                    "user",
                    f"Find recent, reliable and detailed information about: {topic}",
                )
            ]
        }
    )
    # Gemini returns content as a list of blocks, so convert it to plain text.
    state["search_results"] = _text(search_result["messages"][-1].content)
    state["search_queries"], state["sources"] = extract_search_activity(search_result["messages"])

    # Give the reader the real URLs found by web_search, so it doesn't guess URLs.
    if state["sources"]:
        sources_for_reader = "\n\n".join(
            f"{i}. {s['title']}\n   URL: {s['url']}\n   {s['snippet'][:200]}"
            for i, s in enumerate(state["sources"], 1)
        )
    else:
        sources_for_reader = state["search_results"][:2000]
    print("\n search result", state["search_results"])

    # step 2 - reader agent
    notify(2, "Reader agent is scraping top resources ...")
    print("\n" + "=" * 50)
    print("step 2 - reader agent is scraping top resources ...")
    print("=" * 50)

    reader_agent = build_reader_agent()
    reader_result = reader_agent.invoke(
        {
            "messages": [
                (
                    "user",
                    f"Based on the following search results about '{topic}', "
                    f"pick the most relevant URL and scrape it for deeper content. "
                    f"Only use URLs from this list. Do not make up URLs. "
                    f"If scraping fails, try the next most relevant URL from the list.\n\n"
                    f"Search Results:\n{sources_for_reader}",
                )
            ]
        }
    )

    state["scraped_content"] = _text(reader_result["messages"][-1].content)
    state["visited_pages"] = extract_visited_pages(reader_result["messages"])
    print("\nscraped content: \n", state["scraped_content"])

    # step 3 - writer chain
    notify(3, "Writer is drafting the report ...")
    print("\n" + "=" * 50)
    print("step 3 - Writer is drafting the report ...")
    print("=" * 50)

    research_combined = (
        f"SEARCH RESULTS : \n {state['search_results']} \n\n"
        f"DETAILED SCRAPED CONTENT : \n {state['scraped_content']}"
    )

    state["report"] = writer_chain.invoke({
        "topic": topic,
        "research": research_combined
    })

    print("\n Final Report\n", state["report"])

    # step 4 - critic report
    notify(4, "Critic is reviewing the report ...")
    print("\n" + "=" * 50)
    print("step 4 - critic is reviewing the report ")
    print("=" * 50)

    state["feedback"] = critic_chain.invoke({
        "report": state["report"]
    })

    print("\n critic report \n", state["feedback"])

    return state
