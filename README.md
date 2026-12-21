# Multi-Agent Research System

A research assistant built with **LangChain**, **Google Gemini** and **Tavily**. Give it a topic and four AI agents work in sequence: they search the web, read the most relevant source, write a structured report, and then critique that report. Every URL the agents searched and opened is shown, so you can check where the information came from.

It runs as a **Streamlit web app** or from the **command line**.

---

## How it works

```
 Topic
   │
   ▼
┌─────────────────┐   web_search (Tavily)
│ 1. Search agent │ ───────────────────────► finds recent sources: titles, URLs, snippets
└─────────────────┘
   │  real URLs from the search results
   ▼
┌─────────────────┐   scrape_url
│ 2. Reader agent │ ───────────────────────► picks the most relevant URL and extracts its text
└─────────────────┘                          (tries the next URL if a page fails)
   │  search results + scraped content
   ▼
┌─────────────────┐
│ 3. Writer       │ ───────────────────────► Introduction · Key findings · Conclusion · Sources
└─────────────────┘
   │  report
   ▼
┌─────────────────┐
│ 4. Critic       │ ───────────────────────► Score /10 · Strengths · Areas to improve · Verdict
└─────────────────┘
```

| Step | Component | Type | What it does |
|---|---|---|---|
| 1 | Search agent | LangChain agent with the `web_search` tool | Searches the web with Tavily and summarises what it finds |
| 2 | Reader agent | LangChain agent with the `scrape_url` tool | Chooses the best URL **from the search results only** and scrapes it |
| 3 | Writer | Prompt → Gemini → text chain | Turns the research into a structured report |
| 4 | Critic | Prompt → Gemini → text chain | Scores the report and suggests improvements |

### Tools

- **`web_search(query)`**: calls the Tavily API and returns the top 5 results with title, URL and a content snippet.
- **`scrape_url(url)`**: downloads a page and extracts the readable text. It tries three methods and uses the first that returns useful text:
  1. **trafilatura**, which is best for articles and keeps tables
  2. **readability-lxml**, the same approach as browser "reader view"
  3. **BeautifulSoup**, a fallback that strips scripts, menus, headers and footers

  The output is cleaned up and cut at 8,000 characters. Failures (404, blocked sites, timeouts) come back as an `Error: ...` message instead of crashing the agent.

---

## Features

- **Live progress:** the app shows which agent is working at each moment.
- **Source transparency:** the **Sources** tab lists the search queries, every search result, and each page the reader opened, marked ✓ read or ✕ failed with the reason.
- **Report download:** save the final report as a Markdown file.
- **Critic review:** every report gets a score out of 10 with specific feedback.
- **Raw output:** view exactly what the search and reader agents returned.

---

## Project structure

```
.
├── app.py                    # Streamlit web interface
├── main.py                   # Command-line entry point
├── requirements.txt
├── .env                      # API keys (not committed)
├── .streamlit/
│   └── config.toml           # App theme
└── src/
    ├── agents/
    │   └── agents.py         # Gemini model, search/reader agents, writer/critic chains
    ├── tools/
    │   └── tools.py          # web_search and scrape_url tools
    └── pipelines/
        └── pipeline.py       # research_pipeline(): runs the 4 steps in order
```

---

## Getting started

### 1. Prerequisites

- Python 3.11 or newer
- A **Google Gemini API key**: [Google AI Studio](https://aistudio.google.com/apikey)
- A **Tavily API key**: [tavily.com](https://tavily.com) (has a free tier)

### 2. Clone the repository

```bash
git clone https://github.com/devaki138/LangChain-Multi-Agent-Research-System-.git
cd LangChain-Multi-Agent-Research-System-
```

### 3. Create a virtual environment and install dependencies

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

<details>
<summary>Using conda instead</summary>

```bash
conda create -n langagent python=3.11 -y
conda activate langagent
pip install -r requirements.txt
```
</details>

### 4. Add your API keys

Create a file named `.env` in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key
TAVILY_API_KEY=your_tavily_api_key
```

> `.env` is listed in `.gitignore`. Never commit your API keys.

---

## Usage

### Web app (recommended)

```bash
streamlit run app.py
```

Open http://localhost:8501, enter a topic (for example *"The impact of AI on the job market in India"*) and click **Research**. A run usually takes one to two minutes.

The results appear in tabs:

| Tab | Contents |
|---|---|
| Report | The final structured report, with a download button |
| Critic feedback | Score, strengths, areas to improve and a one-line verdict |
| Sources | Search queries, all search results, and the pages the reader opened |
| Search results | The search agent's summary |
| Scraped content | What the reader agent extracted |

### Command line

Edit the topic in `main.py`, then run:

```bash
python main.py
```

Each step's output is printed to the terminal.

### Use the pipeline in your own code

```python
from src.pipelines.pipeline import research_pipeline

state = research_pipeline("Latest breakthroughs in battery technology")

print(state["report"])      # final report
print(state["feedback"])    # critic review
print(state["sources"])     # [{"title", "url", "snippet"}, ...]
```

`research_pipeline` returns a dictionary with these keys:

| Key | Description |
|---|---|
| `search_results` | Search agent's summary |
| `search_queries` | Queries sent to Tavily |
| `sources` | Search results: `title`, `url`, `snippet` |
| `scraped_content` | Reader agent's output |
| `visited_pages` | Pages the reader tried: `url`, `ok`, `chars`, `error` |
| `report` | Writer's report |
| `feedback` | Critic's review |

To follow progress, pass a callback: `research_pipeline(topic, on_step=lambda step, msg: print(step, msg))`.

### Use the tools on their own

The tools are LangChain tools, so call them with `.invoke()`:

```python
from src.tools.tools import web_search, scrape_url

print(web_search.invoke("AI research news"))
print(scrape_url.invoke("https://en.wikipedia.org/wiki/Web_scraping"))
```

---

## Configuration

| What | Where |
|---|---|
| Gemini model and temperature | `src/agents/agents.py`: `ChatGoogleGenerativeAI(model="gemini-2.5-flash", temperature=0)` |
| Number of search results | `src/tools/tools.py`: `max_results=5` in `web_search` |
| Scraper limits | `src/tools/tools.py`: `MAX_CONTENT_LENGTH`, `MIN_CONTENT_LENGTH`, `REQUEST_TIMEOUT` |
| Report and critic format | The writer and critic prompts in `src/agents/agents.py` |
| App colours | `.streamlit/config.toml` and the CSS variables at the top of `app.py` |

---

## Troubleshooting

| Problem | Cause and fix |
|---|---|
| `ModuleNotFoundError: No module named 'langchain'` | The virtual environment isn't active, or dependencies aren't installed. Activate `.venv` and run `pip install -r requirements.txt`. |
| `TypeError: 'StructuredTool' object is not callable` | Functions marked with `@tool` must be called with `.invoke(...)`, for example `scrape_url.invoke(url)`. Older tutorials call them directly, which LangChain 1.0 removed. |
| `Activate.ps1 cannot be loaded because running scripts is disabled` | Run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once in PowerShell. |
| Sources show **✕ Failed** (403, 404, 410) | Some sites block automated requests or have removed the page. The reader agent moves on to the next URL. This is expected for some sites. |
| Authentication or API key errors | Check that `.env` exists in the project root and that the variable names are exactly `GEMINI_API_KEY` and `TAVILY_API_KEY`. |

---

## Tech stack

- [LangChain](https://python.langchain.com/): agents (`create_agent`), tools, prompts and chains
- [Google Gemini](https://ai.google.dev/) (`gemini-2.5-flash`), through `langchain-google-genai`
- [Tavily](https://tavily.com/): web search API built for LLM agents
- [trafilatura](https://trafilatura.readthedocs.io/), [readability-lxml](https://github.com/buriy/python-readability), [Beautiful Soup](https://www.crummy.com/software/BeautifulSoup/): content extraction
- [Streamlit](https://streamlit.io/): web interface

---

## Limitations

- The reader scrapes one main source per run, so reports lean heavily on that page and the search snippets.
- Pages that need JavaScript to load their content, or that sit behind bot protection, can't be scraped.
- Reports are AI-generated. Check important facts against the linked sources.

---

## License

This project is licensed under the [Apache License 2.0](LICENSE).
