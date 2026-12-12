// Tema claro/escuro. Carregado no <head> (sem módulo) para aplicar o tema antes de desenhar a página.
(function () {
  const KEY = "cantae.theme";
  const root = document.documentElement;
  const get = () => (root.dataset.theme === "dark" ? "dark" : "light");
  root.dataset.theme = localStorage.getItem(KEY) === "dark" ? "dark" : "light";

  function label(btn) {
    const dark = get() === "dark";
    btn.textContent = dark ? "☀" : "☾";
    btn.title = dark ? "Mudar para o tema claro" : "Mudar para o tema escuro";
    btn.setAttribute("aria-label", btn.title);
  }

  document.addEventListener("DOMContentLoaded", () => {
    const header = document.querySelector("header.top");
    if (!header) return;
    const btn = document.createElement("button");
    btn.className = "theme-toggle";
    btn.type = "button";
    label(btn);
    btn.onclick = () => {
      root.dataset.theme = get() === "dark" ? "light" : "dark";
      localStorage.setItem(KEY, root.dataset.theme);
      label(btn);
    };
    const right = document.createElement("div");
    right.className = "row";
    const nav = header.querySelector("nav");
    header.appendChild(right);
    if (nav) right.appendChild(nav);
    right.appendChild(btn);
  });
})();
