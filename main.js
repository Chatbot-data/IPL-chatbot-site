// Mobile menu toggle
(function () {
  const btn = document.getElementById("menu-btn");
  const menu = document.getElementById("mobile-menu");
  if (btn && menu) {
    btn.addEventListener("click", () => {
      const open = menu.classList.toggle("hidden") === false;
      btn.setAttribute("aria-expanded", String(open));
    });
  }
})();

// Figure lightbox: click any figure to view it full size
(function () {
  const box = document.getElementById("lightbox");
  if (!box) return;
  const img = box.querySelector("img");
  const cap = box.querySelector("p");
  let lastFocus = null;

  function open(src, alt, caption) {
    lastFocus = document.activeElement;
    img.src = src;
    img.alt = alt;
    cap.textContent = caption || "";
    box.classList.remove("hidden");
    box.classList.add("flex");
    document.body.style.overflow = "hidden";
    box.querySelector("button").focus();
  }
  function close() {
    box.classList.add("hidden");
    box.classList.remove("flex");
    document.body.style.overflow = "";
    if (lastFocus) lastFocus.focus();
  }

  document.querySelectorAll("[data-zoom]").forEach((el) => {
    el.addEventListener("click", () => {
      const i = el.querySelector("img");
      open(i.src, i.alt, el.dataset.caption);
    });
  });
  box.addEventListener("click", (e) => {
    if (e.target === box || e.target.closest("button")) close();
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !box.classList.contains("hidden")) close();
  });
})();

// Highlight the in-page table of contents entry for the section in view
(function () {
  const links = document.querySelectorAll("[data-toc] a");
  if (!links.length || !("IntersectionObserver" in window)) return;
  const map = new Map();
  links.forEach((a) => {
    const s = document.querySelector(a.getAttribute("href"));
    if (s) map.set(s, a);
  });
  const obs = new IntersectionObserver(
    (entries) => {
      entries.forEach((en) => {
        if (en.isIntersecting) {
          links.forEach((l) => l.classList.remove("bg-slate-100", "text-slate-900", "font-semibold"));
          map.get(en.target).classList.add("bg-slate-100", "text-slate-900", "font-semibold");
        }
      });
    },
    { rootMargin: "-30% 0px -60% 0px" }
  );
  map.forEach((_, s) => obs.observe(s));
})();
