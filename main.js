// Mobile menu
(function () {
  const btn = document.getElementById("menu-btn");
  const menu = document.getElementById("mobile-menu");
  if (btn && menu) {
    btn.addEventListener("click", () => {
      const open = menu.classList.toggle("hidden") === false;
      btn.setAttribute("aria-expanded", String(open));
    });
  }

  // Figure lightbox
  const box = document.getElementById("lightbox");
  if (box) {
    const img = box.querySelector("img");
    const cap = box.querySelector("p");
    const closeBtn = box.querySelector("button");
    const open = (src, alt, caption) => {
      img.src = src; img.alt = alt || ""; cap.textContent = caption || "";
      box.classList.remove("hidden"); box.classList.add("flex"); closeBtn.focus();
    };
    const close = () => { box.classList.add("hidden"); box.classList.remove("flex"); };
    document.querySelectorAll("[data-zoom]").forEach((b) => {
      b.addEventListener("click", () => {
        const i = b.querySelector("img");
        open(i.src, i.alt, b.dataset.caption);
      });
    });
    box.addEventListener("click", (e) => { if (e.target === box || e.target === closeBtn) close(); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") close(); });
  }

  // "On this page" highlight
  const links = [...document.querySelectorAll("[data-toc] .toc-link")];
  if (links.length && "IntersectionObserver" in window) {
    const byId = new Map(links.map((a) => [a.getAttribute("href").slice(1), a]));
    const obs = new IntersectionObserver((entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) {
          links.forEach((a) => a.classList.remove("is-active"));
          const a = byId.get(en.target.id);
          if (a) a.classList.add("is-active");
        }
      });
    }, { rootMargin: "-25% 0px -65% 0px" });
    byId.forEach((_, id) => { const s = document.getElementById(id); if (s) obs.observe(s); });
  }
})();
