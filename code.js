// Code page: shows any project file from this repository with line numbers and simple highlighting.
(function () {
  const esc = (s) => s.replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" })[c]);

  function highlight(line, file) {
    if (!file.endsWith(".py")) return esc(line);
    // split off a trailing comment that is not inside a string (good enough for this project)
    let code = line, comment = "";
    let inS = null;
    for (let i = 0; i < line.length; i++) {
      const c = line[i];
      if (inS) { if (c === "\\") i++; else if (c === inS) inS = null; }
      else if (c === '"' || c === "'") inS = c;
      else if (c === "#") { code = line.slice(0, i); comment = line.slice(i); break; }
    }
    const TOKEN = /("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')|\b(def|class|return|if|elif|else|for|while|in|not|and|or|import|from|as|with|try|except|finally|raise|lambda|yield|pass|None|True|False|is|global|async|await|break|continue)\b|\b(\d+(?:\.\d+)?)\b/g;
    let html = "", last = 0, m;
    while ((m = TOKEN.exec(code))) {
      html += esc(code.slice(last, m.index));
      const cls = m[1] ? "text-emerald-300" : m[2] ? "text-sky-300" : "text-amber-300";
      html += `<span class="${cls}">${esc(m[0])}</span>`;
      last = m.index + m[0].length;
    }
    html += esc(code.slice(last));
    return html + (comment ? `<span class="text-slate-500">${esc(comment)}</span>` : "");
  }

  const tabs = [...document.querySelectorAll("[data-file]")];
  const body = document.getElementById("code-body");
  let current = "";

  async function show(file) {
    tabs.forEach((t) => t.classList.toggle("is-active", t.dataset.file === file));
    document.getElementById("file-name").textContent = file;
    document.getElementById("file-desc").textContent = (window.FILE_DESCRIPTIONS || {})[file] || "";
    document.getElementById("raw-link").href = file;
    body.innerHTML = '<tr><td class="p-5 text-slate-400">Loading...</td></tr>';
    try {
      const res = await fetch(file, { cache: "no-cache" });
      if (!res.ok) throw new Error(res.status);
      current = await res.text();
      const lines = current.replace(/\n$/, "").split("\n");
      document.getElementById("file-desc").textContent += ` · ${lines.length} lines`;
      body.innerHTML = lines.map((l, i) =>
        `<tr><td class="select-none border-r border-white/10 px-3 text-right align-top text-slate-500">${i + 1}</td>` +
        `<td class="whitespace-pre px-4 text-slate-200">${highlight(l, file) || " "}</td></tr>`).join("");
    } catch (e) {
      body.innerHTML = `<tr><td class="p-5 text-rose-300">Could not load ${esc(file)} (${e.message}). Open this page from the website, not from a file on disk.</td></tr>`;
    }
    if (location.hash.slice(1) !== file) history.replaceState(null, "", "#" + file);
  }

  tabs.forEach((t) => t.addEventListener("click", () => show(t.dataset.file)));
  document.getElementById("copy-btn").addEventListener("click", async (e) => {
    try { await navigator.clipboard.writeText(current); e.target.textContent = "Copied"; }
    catch { e.target.textContent = "Copy failed"; }
    setTimeout(() => (e.target.textContent = "Copy"), 1500);
  });
  const start = decodeURIComponent(location.hash.slice(1));
  show(tabs.some((t) => t.dataset.file === start) ? start : "chatbot.py");
})();
