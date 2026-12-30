const menu = document.querySelector(".article-nav details");
const list = menu.querySelector(".toc");
const desktop = matchMedia("(min-width: 1100px)");
const links = [...menu.querySelectorAll("a")];
const headings = links.map(link => document.getElementById(decodeURIComponent(link.hash.slice(1))));
let active;

function updateSection() {
  const atEnd = window.scrollY + innerHeight >= document.documentElement.scrollHeight - 2;
  const next = headings.findIndex(heading => heading.getBoundingClientRect().top > 90);
  const target = atEnd && links.find((link, i) => link.hash === location.hash &&
    headings[i].getBoundingClientRect().top >= 0 && headings[i].getBoundingClientRect().top < innerHeight);
  const current = target || (atEnd || next === -1 ? links.at(-1) : links[Math.max(0, next - 1)]);
  if (current === active) return;
  active?.removeAttribute("aria-current");
  active = current;
  active.setAttribute("aria-current", "location");
  revealCurrent();
}

function revealCurrent() {
  if (!menu.open || !active) return;
  const linkRect = active.getBoundingClientRect();
  const bounds = list.getBoundingClientRect();
  if (linkRect.top < bounds.top || linkRect.bottom > bounds.bottom) {
    list.scrollTop += linkRect.top - bounds.top - bounds.height / 2;
  }
}

menu.open = desktop.matches;
menu.addEventListener("toggle", revealCurrent);
desktop.addEventListener("change", () => { menu.open = desktop.matches; });
menu.addEventListener("click", event => {
  if (!desktop.matches && event.target.closest("a")) menu.open = false;
});
menu.addEventListener("keydown", event => {
  if (event.key === "Escape") {
    menu.open = false;
    menu.querySelector("summary").focus();
  }
});
window.addEventListener("scroll", updateSection, { passive: true });
window.addEventListener("hashchange", updateSection);
window.addEventListener("resize", updateSection);
window.addEventListener("load", updateSection);
updateSection();
