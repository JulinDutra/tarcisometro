// Carrossel tradicional: um cartaz por vez, setas nos lados e uma barra por cartaz embaixo.
// Troca sozinho a cada 8 s (a barra ativa é o relógio) e para quando a pessoa escolhe um cartaz.
// Fora da tela, a barra espera: quem chega ao capítulo vê o cartaz desde o começo.
import { el, secao } from "./dom";
import { carregarFoto } from "./fotos";

export interface Aba { id: string; nome: string }

const ARRASTO_MIN_PX = 50;

export function carrossel(raiz: HTMLElement, abas: Aba[]): void {
  const parte = (classe: string) => raiz.querySelector<HTMLElement>(`.${classe}`)!;
  const palco = parte("carrossel-palco"), pontos = parte("ci-pontos");
  const pausa = parte("ci-pausa"), ant = parte("ci-ant"), prox = parte("ci-prox");
  const slides = abas.map((c) => secao(c.id));
  const n = slides.length;
  let atual = 0, perto = false;
  pontos.replaceChildren();
  const parar = () => { raiz.classList.add("parado"); pausa.textContent = "Reproduzir"; palco.setAttribute("aria-live", "polite"); };
  const rodar = () => { raiz.classList.remove("parado"); pausa.textContent = "Pausar"; palco.setAttribute("aria-live", "off"); };
  const botoes = abas.map((c, i) => {
    const b = el("button", { type: "button", class: "ci-ponto", role: "tab", id: `aba-${c.id}`, "aria-controls": c.id }, undefined, pontos);
    el("span", { class: "ci-barra", "aria-hidden": "true" }, undefined, b);
    el("span", { class: "ci-nome" }, c.nome, b);
    slides[i].setAttribute("role", "tabpanel");
    slides[i].setAttribute("aria-roledescription", "cartaz");
    slides[i].setAttribute("aria-labelledby", b.id);
    b.addEventListener("click", () => { parar(); mostrar(i); });
    return b;
  });
  function mostrar(i: number, foco = false): void {
    atual = (i + n) % n;
    slides.forEach((s, j) => { s.classList.toggle("ativo", j === atual); s.toggleAttribute("inert", j !== atual); });
    botoes.forEach((b, j) => { b.setAttribute("aria-selected", String(j === atual)); b.tabIndex = j === atual ? 0 : -1; });
    if (perto) fotosEmVolta();
    if (foco) botoes[atual].focus();
  }
  pontos.addEventListener("keydown", (e) => {
    const passo = ({ ArrowRight: 1, ArrowLeft: -1 } as Record<string, number>)[e.key];
    if (passo) { e.preventDefault(); parar(); mostrar(atual + passo, true); }
    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); parar(); mostrar(e.key === "Home" ? 0 : n - 1, true); }
  });
  ant.addEventListener("click", () => { parar(); mostrar(atual - 1); });
  prox.addEventListener("click", () => { parar(); mostrar(atual + 1); });
  pausa.addEventListener("click", () => (raiz.classList.contains("parado") ? rodar() : parar()));
  pontos.addEventListener("animationend", (e) => { if (e.animationName === "enche") mostrar(atual + 1); });
  palco.addEventListener("focusin", parar);
  // arrastar para o lado no celular
  let x0: number | null = null, arrastou = false;
  palco.addEventListener("pointerdown", (e) => { x0 = e.pointerType === "mouse" ? null : e.clientX; arrastou = false; });
  palco.addEventListener("pointerup", (e) => {
    if (x0 === null) return;
    const dx = e.clientX - x0;
    x0 = null;
    if (Math.abs(dx) > ARRASTO_MIN_PX) { arrastou = true; parar(); mostrar(atual + (dx < 0 ? 1 : -1)); }
  });
  palco.addEventListener("click", (e) => { if (arrastou) { e.preventDefault(); e.stopPropagation(); arrastou = false; } }, true);
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) parar(); else rodar();
  for (const x of [ant, prox, parte("carrossel-controles")]) x.hidden = false;
  function fotosEmVolta(): void {
    carregarFoto(slides[atual].querySelector(".foto"));
    carregarFoto(slides[(atual + 1) % n].querySelector(".foto"));
  }
  new IntersectionObserver(([e]) => raiz.classList.toggle("fora", !e.isIntersecting)).observe(raiz);
  new IntersectionObserver(([e], obs) => { if (e.isIntersecting) { perto = true; fotosEmVolta(); obs.disconnect(); } }, { rootMargin: "700px 0px" }).observe(raiz);
  mostrar(0);
}
