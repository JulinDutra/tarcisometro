// Menu fixo: aparece quando o topo sai da tela e marca a seção que está sendo lida.
import { el, secao } from "./dom";

/** Faixa do meio da tela que decide qual seção está sendo lida. */
const FAIXA_DE_LEITURA = { rootMargin: "-40% 0px -55% 0px" };

export function barraFixa(): void {
  const topo = document.querySelector<HTMLElement>(".topo");
  const nav = topo?.querySelector("nav");
  if (!topo || !nav || !("IntersectionObserver" in window)) return;
  const barra = el("div", { class: "barra" }, undefined, document.body);
  const marca = el("a", { href: "#", class: "barra-marca" }, "Tarcisômetro", barra);
  marca.addEventListener("click", (e) => { e.preventDefault(); window.scrollTo({ top: 0 }); });
  const nav2 = nav.cloneNode(true) as HTMLElement;
  nav2.setAttribute("aria-label", "Seções, atalho");
  barra.append(nav2);
  const ver = (v: boolean) => { barra.classList.toggle("visivel", v); barra.toggleAttribute("inert", !v); };
  ver(false);
  new IntersectionObserver(([e]) => ver(!e.isIntersecting && e.boundingClientRect.top < 0)).observe(topo);
  const links = [...document.querySelectorAll<HTMLAnchorElement>(".topo nav a, .barra nav a")];
  const marcar = (id: string) => {
    for (const a of links) {
      const sim = a.getAttribute("href") === `#${id}`;
      if (sim) a.setAttribute("aria-current", "location"); else a.removeAttribute("aria-current");
      if (sim && a.closest(".barra")) nav2.scrollTo({ left: Math.max(0, a.offsetLeft - 24) });
    }
  };
  const obs = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) marcar(e.target.id); }), FAIXA_DE_LEITURA);
  for (const a of nav.querySelectorAll("a")) { const sec = document.getElementById(a.getAttribute("href")!.slice(1)); if (sec) obs.observe(sec); }
  new IntersectionObserver(([e]) => { if (e.isIntersecting) marcar(""); }, FAIXA_DE_LEITURA).observe(secao("conteudo").firstElementChild!);
}
