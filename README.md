# IPL Data-Query Chatbot

MSc Computer Science project by **Mahanandi Reddy** (University of East London, 2026).

A chatbot that answers **any question about IPL cricket 2008–2024** in plain English, using the real ball-by-ball data (1,095 matches, 260,920 deliveries). A question engine turns the question into one SQL query, a parser-based validator checks it, and a read-only SQLite database answers it. Every answer comes from the data, not from a model's memory.

Two question engines, same safety layers:
- **Built-in engine** (`nlq.py`, default, no API key): understands players (including nicknames like Virat, MSD, SKY and small typos), teams and their old names, grounds, seasons, and about 30 statistics: runs, wickets, sixes, strike rate, economy, averages, centuries, fastest fifties and centuries, best figures, catches, stumpings, titles, head to head, toss, run chases and more. It asks which player you mean when a name is ambiguous, and explains what it can't answer.
- **A real language model** (OpenAI or Anthropic) when an API key is set, for wording the built-in engine doesn't cover.

This repository contains **both** parts of the project:

| Part | Where | What it is |
|---|---|---|
| The chatbot program | [`ipl_chatbot/`](ipl_chatbot/) | 9 Python modules, the test data generator, 36 automated tests and the evaluation script |
| The project website | the HTML files in the root | 8 pages built with Tailwind CSS, published with GitHub Pages |

**Live website:** https://chatbot-data.github.io/IPL-chatbot-site/
**Live demo (runs the real code in your browser):** https://chatbot-data.github.io/IPL-chatbot-site/demo.html

## What you can do on the website

| Page | What you can do |
|---|---|
| **Live Demo** (`demo.html`) | Ask any IPL question, run all 51 tests (`pytest -v`), run the evaluations, try the safety layers with your own SQL, switch to the test data and read the log. It runs the actual files in `ipl_chatbot/` on the real data with Pyodide (Python in the browser), so there is nothing to install. Visitors with an OpenAI or Anthropic key can also switch the engine to a real language model. |
| **Code** (`code.html`) | Read every source file in full, or download the whole project as `ipl_chatbot.zip`. |
| Home, Design, Build, Testing & Results, Journey, Run & About | The project report: architecture, each module, test evidence, evaluation and reflection. |

## Run the chatbot on your computer

Needs Python 3.10 or newer.

```bash
git clone https://github.com/Chatbot-data/IPL-chatbot-site.git
cd IPL-chatbot-site/ipl_chatbot
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python load_data.py                  # build ipl.db from the real data and print the quality report
pytest -v                            # 51 tests
python evaluate.py                   # 30 questions on the real data, checked against oracle SQL
python evaluate.py --fixture         # the report's 12 questions on the synthetic test data
streamlit run app.py                 # chat interface at http://localhost:8501
```

To use a real language model instead of the built-in engine:

```bash
export LLM_PROVIDER=openai           # or anthropic
export OPENAI_API_KEY=...            # or ANTHROPIC_API_KEY; never put keys in the code
export LLM_MODEL=...                 # model name for your provider
```

## Repository structure

```
├── index.html, architecture.html, build.html, testing.html,
│   demo.html, code.html, journey.html, about.html      website pages
├── assets/img/           figures from the project report
├── assets/js/main.js     menu, figure viewer, "On this page" highlight
├── assets/js/demo.js     Live Demo: loads Pyodide and runs ipl_chatbot/
├── assets/js/web_bridge.py  small helper that calls the project from the page
├── assets/js/code.js     Code page viewer
├── src/input.css         Tailwind source
├── dist/output.css       compiled Tailwind CSS (committed, so Pages needs no build)
├── tailwind.config.js, package.json
├── ipl_chatbot/          THE CHATBOT PROGRAM (see its README)
├── ipl_chatbot.zip       download of ipl_chatbot/
├── .github/workflows/tests.yml   runs the 36 tests on every push
└── .nojekyll             tells GitHub Pages to serve files as they are
```

## Changing the styles

```bash
npm install
npm run dev      # rebuild dist/output.css while editing
npm run build    # minified build before you push
```

## Data and evidence

`ipl_chatbot/data/` holds the Kaggle "IPL Complete Dataset (2008–2024)", built from Cricsheet ball-by-ball data (see `ipl_chatbot/data/README.md`). The tests also use a small synthetic dataset (fictional teams) so every pipeline test has a known answer, and the real-data tests compare each answer with a hand-written SQL query.

The report's original evidence (36 tests, 11/12) came from the fixed-pattern DemoClient, which is still included (`LLM_PROVIDER=demo`). The current version adds the built-in question engine and the real data: 51 tests pass, and the evaluation scores 30/30 on real data and 12/12 on the test data. These evaluation questions were used while building the engine, so they show it works, not that every possible wording is understood.

---
Mahanandi Reddy · MSc Computer Science · University of East London · 2026
