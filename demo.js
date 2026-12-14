// Live demo: runs the real Python project (the .py files in this repository) in the browser with Pyodide.
// Nothing is sent to a server: Python, pandas, SQLite and pytest run inside this tab.

const PYODIDE_VERSION = "314.0.8";
const params = new URLSearchParams(location.search);
const INDEX_URLS = params.get("pyodide")
  ? [params.get("pyodide")]
  : [`https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`,
     `https://cdn.jsdelivr.net/npm/pyodide@${PYODIDE_VERSION}/`];
const SQLGLOT = "sqlglot==30.40.0";
const PROJECT = "/home/pyodide/ipl_chatbot";
const FILES = [
  "config.py", "load_data.py", "database.py", "validator.py", "nlq.py", "llm.py", "formatter.py",
  "chatbot.py", "evaluate.py", "app.py", "pytest.ini", "requirements.txt",
  "generate_fixture.py", "matches.csv", "conftest.py", "test_validator.py",
  "test_database.py", "test_pipeline.py", "test_real_data.py",
];
const BINARY_FILES = ["deliveries.csv.gz", "ipl.db.gz"];
let heavyLoaded = false;

// pandas and pytest are only needed to rebuild the database or run the tests,
// so they are installed the first time one of those buttons is pressed.
async function ensureHeavy(outId) {
  if (heavyLoaded) return;
  if (outId) out(outId, "Installing pandas and pytest in this tab (first time only, about 10-20 seconds)...");
  await new Promise((r) => setTimeout(r, 30));
  await py.loadPackage(["pandas", "pytest"]);
  heavyLoaded = true;
}

const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
let py = null;
let busy = false;

// ---------------------------------------------------------------- status
function setStage(id, state, note) {
  const li = document.querySelector(`[data-stage="${id}"]`);
  if (!li) return;
  const icon = li.querySelector("[data-icon]");
  icon.className = "grid h-6 w-6 flex-none place-items-center rounded-full text-xs font-bold " + ({
    wait: "bg-slate-200 text-slate-500",
    run: "bg-sky-100 text-sky-700 animate-pulse",
    done: "bg-emerald-100 text-emerald-700",
    fail: "bg-rose-100 text-rose-700",
  })[state];
  icon.textContent = { wait: "·", run: "…", done: "✓", fail: "!" }[state];
  if (note !== undefined) li.querySelector("[data-note]").textContent = note;
}

function setReady(ready) {
  $$("[data-needs-python]").forEach((b) => (b.disabled = !ready || busy));
  $("#chat-input").disabled = !ready;
  $("#ready-banner").classList.toggle("hidden", !ready);
}

function out(id, text) {
  const el = document.getElementById(id);
  el.textContent = text;
  el.classList.remove("hidden");
  el.scrollTop = 0;
}

async function withBusy(fn) {
  if (busy) return;
  busy = true;
  setReady(true);
  try { await fn(); } finally { busy = false; setReady(true); }
}

// ---------------------------------------------------------------- boot
async function loadPyodideFrom(urls) {
  let lastErr;
  for (const url of urls) {
    try {
      const mod = await import(url + "pyodide.mjs");
      return await mod.loadPyodide({ indexURL: url });
    } catch (e) { lastErr = e; }
  }
  throw lastErr;
}

async function boot() {
  try {
    setStage("python", "run");
    py = await loadPyodideFrom(INDEX_URLS);
    setStage("python", "done", `Python ${py.runPython("import sys; sys.version.split()[0]")} (WebAssembly)`);

    setStage("packages", "run");
    await py.loadPackage(["micropip"]);
    const micropip = py.pyimport("micropip");
    try { await micropip.install(SQLGLOT); } catch { await micropip.install("sqlglot"); }
    setStage("packages", "done", "sqlglot and sqlite3 (pandas and pytest load later, only if needed)");

    setStage("files", "run");
    for (const f of FILES) {
      const res = await fetch(f, { cache: "no-cache" });
      if (!res.ok) throw new Error(`Could not download ${f} (${res.status}). Check that it was uploaded to the repository.`);
      const path = `${PROJECT}/${f}`;
      py.FS.mkdirTree(PROJECT);
      py.FS.writeFile(path, await res.text());
    }
    for (const f of BINARY_FILES) {
      const res = await fetch(f);
      if (!res.ok) throw new Error(`Could not download ${f} (${res.status}). Check that it was uploaded to the repository.`);
      py.FS.writeFile(`${PROJECT}/${f}`, new Uint8Array(await res.arrayBuffer()));
    }
    setStage("files", "done", `${FILES.length + BINARY_FILES.length} files, including the real IPL data`);

    await py.runPythonAsync(await (await fetch("web_bridge.py", { cache: "no-cache" })).text());

    setStage("setup", "run");
    out("out-load", py.globals.get("unpack_database")());
    setStage("setup", "done", "1,095 matches and 260,920 deliveries ready");
    setReady(true);
  } catch (e) {
    console.error(e);
    $$('[data-stage] [data-icon]').forEach((i) => { if (i.textContent === "…") i.parentElement && setStage(i.closest("[data-stage]").dataset.stage, "fail"); });
    $("#boot-error").textContent = "The demo could not start: " + (e.message || e) +
      ". Check your internet connection and reload. The project can always be run locally (see Run & About).";
    $("#boot-error").classList.remove("hidden");
  }
}

// ---------------------------------------------------------------- chat
const STATUS_STYLE = {
  answered: "bg-emerald-100 text-emerald-800", empty: "bg-slate-200 text-slate-700",
  clarify: "bg-amber-100 text-amber-800", unsupported: "bg-amber-100 text-amber-800",
  rejected: "bg-rose-100 text-rose-800", error: "bg-rose-100 text-rose-800",
};
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
const md = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, "<strong class='text-slate-900'>$1</strong>");

function bubble(html, who) {
  const wrap = document.createElement("div");
  wrap.className = who === "user" ? "flex justify-end" : "flex gap-3";
  wrap.innerHTML = who === "user"
    ? `<div class="max-w-[85%] rounded-2xl rounded-br-md bg-pitch-900 px-4 py-2.5 text-sm text-white">${html}</div>`
    : `<span class="grid h-8 w-8 flex-none place-items-center rounded-lg bg-accent font-mono text-xs font-bold text-pitch-950">Q</span>
       <div class="min-w-0 flex-1 rounded-2xl rounded-tl-md border border-slate-200 bg-white px-4 py-3 text-sm leading-6 text-slate-700 shadow-sm">${html}</div>`;
  $("#chat-log").appendChild(wrap);
  $("#chat-log").scrollTop = $("#chat-log").scrollHeight;
}

function renderResult(r) {
  let html = `<p>${md(r.message)}</p>`;
  if (r.rows.length > 1) {
    const shown = r.rows.slice(0, 50);
    html += `<div class="mt-3 overflow-x-auto rounded-xl border border-slate-200"><table class="data-table text-xs">
      <thead><tr>${r.columns.map((c) => `<th>${esc(c)}</th>`).join("")}</tr></thead>
      <tbody>${shown.map((row) => `<tr>${row.map((v) => `<td>${esc(v)}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
    if (r.rows.length > 50) html += `<p class="mt-1 text-xs text-slate-400">Showing 50 of ${r.rows.length} rows.</p>`;
  }
  if ($("#show-sql").checked && r.sql) html += `<pre class="code-block mt-3 whitespace-pre-wrap text-xs">${esc(r.sql)}</pre>`;
  html += `<p class="mt-3 flex items-center gap-2 text-xs text-slate-400"><span class="pill font-mono ${STATUS_STYLE[r.status] || ""}">${esc(r.status)}</span>${Number(r.elapsed).toFixed(3)} s</p>`;
  return html;
}

async function ask(q) {
  q = q.trim();
  if (!q || !py) return;
  $("#chat-input").value = "";
  bubble(esc(q), "user");
  await withBusy(async () => {
    const engine = $("#engine").value;
    const r = JSON.parse(py.globals.get("ask")(q, engine, $("#api-key").value.trim(), $("#api-model").value.trim()));
    bubble(renderResult(r), "bot");
  });
}

// ---------------------------------------------------------------- wire up
function wire() {
  $("#chat-form").addEventListener("submit", (e) => { e.preventDefault(); ask($("#chat-input").value); });
  $$("[data-ask]").forEach((b) => b.addEventListener("click", () => ask(b.dataset.ask)));
  $("#clear-chat").addEventListener("click", () => { $("#chat-log").innerHTML = ""; });
  $("#engine").addEventListener("change", () => {
    const e = $("#engine").value;
    $("#key-box").classList.toggle("hidden", e === "smart");
    $("#api-model").placeholder = e === "openai" ? "model name, e.g. gpt-4o-mini" : "model name, e.g. claude-haiku-5-5";
  });

  const call = (fn, ...args) => py.globals.get(fn)(...args);
  $("#btn-generate").addEventListener("click", () => withBusy(async () => {
    await ensureHeavy("out-load");
    out("out-load", call("run_script", "generate_fixture.py", "python generate_fixture.py") +
        "\n" + call("run_script", "load_data.py", "python load_data.py --fixture", ["--fixture"]));
    $("#data-badge").textContent = "Using: synthetic test data";
  }));
  $("#btn-load").addEventListener("click", () => withBusy(async () => {
    await ensureHeavy("out-load");
    out("out-load", "Loading 260,920 deliveries...");
    await new Promise((r) => setTimeout(r, 30));
    out("out-load", call("run_script", "load_data.py", "python load_data.py"));
    $("#data-badge").textContent = "Using: real IPL data 2008–2024";
  }));
  $("#btn-upload").addEventListener("click", () => withBusy(async () => {
    await ensureHeavy("out-load");
    const m = $("#file-matches").files[0], d = $("#file-deliveries").files[0];
    if (!m || !d) { out("out-load", "Choose both matches.csv and deliveries.csv first."); return; }
    out("out-load", "Reading your files...");
    py.FS.writeFile(`${PROJECT}/matches.csv`, new Uint8Array(await m.arrayBuffer()));
    py.FS.writeFile(`${PROJECT}/deliveries.csv`, new Uint8Array(await d.arrayBuffer()));
    await new Promise((r) => setTimeout(r, 30));
    out("out-load", call("run_script", "load_data.py", "python load_data.py   # your uploaded files"));
    $("#data-badge").textContent = "Using: your uploaded files";
  }));
  $("#btn-tests").addEventListener("click", () => withBusy(async () => {
    await ensureHeavy("out-tests");
    out("out-tests", "Running 51 tests (about 20–40 seconds: one test file loads the full real dataset)...");
    await new Promise((r) => setTimeout(r, 30));
    out("out-tests", call("run_tests"));
  }));
  $("#btn-eval").addEventListener("click", () => withBusy(async () => {
    out("out-eval", "Running the 30-question evaluation...");
    await new Promise((r) => setTimeout(r, 30));
    out("out-eval", call("run_script", "evaluate.py", "python evaluate.py"));
  }));
  $("#btn-eval-fixture").addEventListener("click", () => withBusy(async () => {
    await ensureHeavy("out-eval");
    out("out-eval", call("run_script", "evaluate.py", "python evaluate.py --fixture", ["--fixture"]));
  }));
  $("#btn-log").addEventListener("click", () => withBusy(async () => {
    out("out-log", call("read_log", 15));
  }));
  $("#btn-validate").addEventListener("click", () => withBusy(async () => {
    out("out-safety", call("check_validator", $("#sql-input").value));
  }));
  $("#btn-rawdb").addEventListener("click", () => withBusy(async () => {
    out("out-safety", call("check_database", $("#sql-input").value));
  }));
  $$("[data-sql]").forEach((b) => b.addEventListener("click", () => { $("#sql-input").value = b.dataset.sql; }));
}

wire();
setReady(false);
boot();
