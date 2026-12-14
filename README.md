# IPL Data-Query Chatbot

MSc Computer Science project by **Mahanandi Reddy** (University of East London, 2026).

A chatbot that answers **any question about IPL cricket 2008–2024** in plain English, using the real ball-by-ball data (1,095 matches, 260,920 deliveries). A question engine turns the question into one SQL query, a parser-based validator checks it, and a read-only SQLite database answers it. Every answer comes from the data, not from a model's memory.

Two question engines, same safety layers:
- **Built-in engine** (`nlq.py`, default, no API key): understands players (including nicknames like Virat, MSD, SKY and small typos), teams and their old names, grounds, seasons, and about 30 statistics: runs, wickets, sixes, strike rate, economy, averages, centuries, fastest fifties and centuries, best figures, catches, stumpings, titles, head to head, toss, run chases and more. It asks which player you mean when a name is ambiguous, and explains what it can't answer.
- **A real language model** (OpenAI or Anthropic) when an API key is set, for wording the built-in engine doesn't cover.

This repository contains **both** parts of the project:

| Part | Where | What it is |
|---|---|---|
| The chatbot program | the `.py` files, `matches.csv`, `deliveries.csv.gz` | 10 Python modules, the real IPL data, the test data generator, 51 automated tests and the evaluation script |
| The project website | the `.html` files, `output.css`, `*.js`, `fig-*.png` | 8 pages built with Tailwind CSS, published with GitHub Pages |

Every file sits in the top folder (no sub-folders), so the repository can be updated with GitHub's **Add file → Upload files** page.

**Live website:** https://chatbot-data.github.io/IPL-chatbot-site/
**Live demo (runs the real code in your browser):** https://chatbot-data.github.io/IPL-chatbot-site/demo.html

## What you can do on the website

| Page | What you can do |
|---|---|
| **Live Demo** (`demo.html`) | Ask any IPL question, run all 51 tests (`pytest -v`), run the evaluations, try the safety layers with your own SQL, switch to the test data and read the log. It runs the actual `.py` files of this repository on the real data with Pyodide (Python in the browser), so there is nothing to install. Visitors with an OpenAI or Anthropic key can also switch the engine to a real language model. |
| **Code** (`code.html`) | Read every source file in full, or download the whole project as `ipl_chatbot.zip`. |
| Home, Design, Build, Testing & Results, Journey, Run & About | The project report: architecture, each module, test evidence, evaluation and reflection. |

## Run the chatbot on your computer

Needs Python 3.10 or newer.

```bash
git clone https://github.com/Chatbot-data/IPL-chatbot-site.git
cd IPL-chatbot-site
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python load_data.py                  # build ipl.db from the real data and print the quality report
pytest -v                            # 51 tests
python evaluate.py                   # 30 questions on the real data, checked against oracle SQL
python evaluate.py --fixture         # the report's 12 questions on the synthetic test data
streamlit run app.py                 # chat interface at http://localhost:8501
```

Or download `ipl_chatbot.zip` (just the program) from the website's Code page.

To use a real language model instead of the built-in engine:

```bash
export LLM_PROVIDER=openai           # or anthropic
export OPENAI_API_KEY=...            # or ANTHROPIC_API_KEY; never put keys in the code
export LLM_MODEL=...                 # model name for your provider
```

## Files

| Program | Job |
|---|---|
| `config.py` | Paths, dataset seasons, safety limits, engine settings |
| `load_data.py` | Cleans `matches.csv` and `deliveries.csv.gz`, prints a quality report, builds `ipl.db` |
| `database.py` | Read-only SQLite connection with an authorizer, timeout and row limit |
| `validator.py` | Parses generated SQL with sqlglot: one statement, SELECT only, allowed tables |
| `nlq.py` | Built-in question engine: players, teams, grounds, seasons, ~30 statistics → SQL |
| `llm.py` | Prompt template, built-in / OpenAI / Anthropic clients, the fixed-pattern DemoClient |
| `formatter.py` | Builds the answer only from the returned rows |
| `chatbot.py` | The pipeline: scope check → SQL → validation → read-only query → answer |
| `app.py` | Streamlit chat interface |
| `evaluate.py` | Fixed evaluation sets checked against hand-written oracle queries |
| `generate_fixture.py` | Synthetic test data (written to `fixture/`) |
| `conftest.py`, `test_*.py` | 51 automated tests |
| `DATA.md` | Where the data comes from and how it is cleaned |

| Website | Job |
|---|---|
| `index.html` … `about.html`, `demo.html`, `code.html` | The 8 pages |
| `input.css` → `output.css` | Tailwind source and compiled CSS (`npm install`, then `npm run build`) |
| `main.js` | Menu, figure viewer, "On this page" highlight |
| `demo.js`, `web_bridge.py` | Live Demo: loads Pyodide and runs the project's `.py` files |
| `ipl.db.gz` | Ready-built database for the Live Demo's fast start (made by `load_data.py`) |
| `code.js` | Code page viewer |
| `fig-*.png` | Figures from the report |

## Data and evidence

`matches.csv` and `deliveries.csv.gz` are the Kaggle "IPL Complete Dataset (2008–2024)", built from Cricsheet ball-by-ball data (see `DATA.md`). The tests also use a small synthetic dataset (fictional teams), so every pipeline test has a known answer. The real-data tests compare each answer with a hand-written SQL query.

The report's original evidence (36 tests, 11/12) came from the fixed-pattern DemoClient, which is still included (`LLM_PROVIDER=demo`). The current version adds the built-in question engine and the real data: 51 tests pass, and the evaluation scores 30/30 on real data and 12/12 on the test data. These evaluation questions were used while building the engine, so they show it works, not that every possible wording is understood.

---
Mahanandi Reddy · MSc Computer Science · University of East London · 2026
