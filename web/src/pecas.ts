// Peças de página que os capítulos repetem: faixa, bloco, notas, cartaz e legenda dos governos.
import { carrossel } from "./carrossel";
import { chaveLegenda } from "./charts";
import { dado, trechos } from "./citacao";
import { cor, el, link, secao } from "./dom";
import { fotoDoCapitulo, fotoFundo } from "./fotos";
import { nf } from "./formato";
import type { Fonte, Foto, Ref, Trecho } from "./tipos";

/* ------------------------------------------------------------------ capítulo */
export type Papel = "amarelo" | "rosa" | "papel" | "";

/** Limpa a seção, põe a faixa com título (e foto, se houver) e devolve o corpo. */
export function capitulo(id: string, tituloId: string, titulo: string, sub: string, papel: Papel): HTMLElement {
  const sec = secao(id);
  sec.replaceChildren();
  const faixa = el("header", { class: `cap-faixa ${papel || "nua"}` }, undefined, sec);
  el("h2", { id: tituloId }, titulo, faixa);
  if (sub) el("p", { class: "cap-sub" }, sub, faixa);
  const foto = fotoDoCapitulo(id);
  if (foto) fotoFundo(faixa, foto);
  return el("div", { class: "cap-corpo" }, undefined, sec);
}

/** Coluna da grade de 12: s4 a s8. Sem largura, ocupa a linha toda. */
export const bloco = (parent: Element, span?: 4 | 5 | 6 | 7 | 8) => el("div", span ? { class: `s${span}` } : {}, undefined, parent);

export function notas(parent: Element, titulo: string, itens: string[], fontes: Fonte[] = []): void {
  if (!itens.length && !fontes.length) return;
  const box = el("div", { class: "notas" }, undefined, parent);
  el("p", { class: "notas-titulo" }, titulo, box);
  for (const n of itens) el("p", {}, n, box);
  if (fontes.length) {
    const p = el("p", {}, "Fontes: ", box);
    fontes.forEach((f, i) => { if (i) p.append(". "); link(f.url, f.veiculo || f.titulo || f.url, p); });
    p.append(".");
  }
}

/** Link interno que abre o item de destino; se ele não estiver na página, vai para o capítulo. */
export function irPara(href: string, a: HTMLAnchorElement): void {
  a.addEventListener("click", (e) => {
    const alvo = document.getElementById(href.slice(1));
    if (alvo instanceof HTMLDetailsElement) alvo.open = true;
    if (!alvo || alvo.hidden) { e.preventDefault(); location.hash = href.startsWith("#ato-") ? "#atos" : "#trilhos"; }
  });
}

/* ------------------------------------------------------------------ placa: número com rótulo e legenda */
/** Número de uma placa: com fonte (Ref) ou link para um item da página (#id), com a fonte escrita no hover. */
export interface Placa { id: string; cor: string; pre?: string; num: [string, Ref | string]; fonte?: string; rotulo: string; legenda: Trecho[]; variacoes?: Variacao[] }
/** Quanto o número da placa mudou, em %, contra o mesmo trecho de outro período ("sobre 2025"). */
export interface Variacao { pct: number; sobre: string; fonte: Ref }

export function placa(lista: Element, p: Placa): void {
  const li = el("li", { class: `placa ${p.cor}`, id: `placa-${p.id}` }, undefined, lista);
  const topo = p.variacoes?.length ? el("div", { class: "placa-topo" }, undefined, li) : li;
  const n = el("p", { class: "placa-num" }, undefined, topo);
  if (p.pre) el("span", { class: "placa-pre" }, `${p.pre} `, n);
  const [valor, alvo] = p.num;
  if (typeof alvo === "string") {
    const a = el("a", { class: "dado", href: alvo }, valor, n);
    if (p.fonte) el("span", { class: "dado-fonte" }, `Fonte: ${p.fonte}`, a);
    irPara(alvo, a);
  } else dado(valor, alvo, n);
  if (p.variacoes?.length) {
    const ul = el("ul", { class: "placa-var" }, undefined, topo);
    for (const v of p.variacoes) {
      const pct = Math.round(v.pct);
      const item = el("li", { class: pct > 0 ? "alta" : pct < 0 ? "queda" : "igual" }, undefined, ul);
      el("span", { class: "placa-seta", "aria-hidden": "true" }, pct > 0 ? "▲" : pct < 0 ? "▼" : "=", item);
      dado(`${pct > 0 ? "+" : pct < 0 ? "−" : ""}${nf(Math.abs(pct))}%`, v.fonte, item);
      item.append(` ${v.sobre}`);
    }
  }
  el("p", { class: "placa-rotulo" }, p.rotulo, li);
  if (p.legenda.length) trechos(el("p", { class: "placa-legenda" }, undefined, li), p.legenda);
}

/* ------------------------------------------------------------------ governos nos gráficos */
/** Ano da posse de Tarcísio: dele em diante, a cor do governo dele. */
export const ANO_POSSE = 2023;

export const corDoGoverno = (ano: number) => cor(ano >= ANO_POSSE ? "--marca-enfase" : "--marca-apagada");

export function legendaGovernos(legenda: HTMLElement): void {
  chaveLegenda(legenda, "Governos anteriores", cor("--marca-apagada"), true);
  chaveLegenda(legenda, "Governo Tarcísio", cor("--marca-enfase"), true);
}

/* ------------------------------------------------------------------ cartazes */
export type CorCartaz = "amarelo" | "rosa" | "papel" | "laranja" | "azul";

/** Número grande com frase antes, frase depois e legenda. */
export interface Manchete { cor: CorCartaz; foto?: Foto; pre: string; num: [string, Ref]; pos: string; legenda: Trecho[] }

/** Manchete que vira cartaz do carrossel, com foto, carimbo e link para o capítulo. */
export interface Cartaz extends Manchete { id: string; nome: string; etiqueta: string; foto: Foto; carimbo: string; mais: [string, string] }

/** Cartaz do carrossel de um capítulo: sempre com foto, e com o nome que vai na barra embaixo. */
export interface Slide extends Manchete { nome: string; foto: Foto }

function numeroGrande(f: Element, m: Manchete): void {
  if (m.pre) el("p", { class: "cc-pre" }, m.pre, f);
  const n = el("p", { class: "cc-numero" }, undefined, f);
  n.style.setProperty("--chars", String(Math.max(2, m.num[0].length)));
  dado(m.num[0], m.num[1], n);
  el("p", { class: "cc-pos" }, m.pos, f);
  trechos(el("p", { class: "cc-legenda" }, undefined, f), m.legenda);
}

export function manchete(parent: Element, m: Manchete): HTMLElement {
  const f = el("div", { class: `cartaz manchete ${m.cor}` }, undefined, parent);
  numeroGrande(f, m);
  if (m.foto) fotoFundo(f, m.foto);
  return f;
}

/** Abre o capítulo com os cartazes dele num carrossel igual ao da capa. Um cartaz só fica parado. */
export function carrosselDoCapitulo(corpo: Element, id: string, titulo: string, slides: Slide[]): void {
  if (slides.length < 2) { slides.forEach((s) => manchete(corpo, s)); return; }
  const raiz = el("div", { class: "carrossel", role: "region", "aria-roledescription": "carrossel", "aria-label": titulo }, undefined, corpo);
  const palco = el("div", { class: "carrossel-palco", "aria-live": "polite" }, undefined, raiz);
  const abas = slides.map((s, i) => {
    // texto comprido embaixo do número vai em letra menor, para o número mandar no cartaz
    const longo = s.pos.length > 70 ? " pos-longo" : "";
    const f = el("div", { class: `cartaz slide ${s.cor}${longo}`, id: `${id}-cartaz-${i + 1}` }, undefined, palco);
    numeroGrande(f, s);
    fotoFundo(f, s.foto);
    return { id: f.id, nome: s.nome };
  });
  el("button", { type: "button", class: "ci-seta ci-ant", "aria-label": "Cartaz anterior" }, "←", raiz);
  el("button", { type: "button", class: "ci-seta ci-prox", "aria-label": "Próximo cartaz" }, "→", raiz);
  const controles = el("div", { class: "carrossel-controles" }, undefined, raiz);
  el("div", { class: "ci-pontos", role: "tablist", "aria-label": "Cartazes" }, undefined, controles);
  el("button", { type: "button", class: "ci-pausa" }, "Pausar", controles);
  carrossel(raiz, abas);
}

export function cartazSlide(palco: Element, c: Cartaz): void {
  document.getElementById(c.id)?.remove();
  const f = el("div", { class: `cartaz slide ${c.cor}`, id: c.id }, undefined, palco);
  el("p", { class: "etiqueta" }, c.etiqueta, f);
  numeroGrande(f, c);
  el("p", { class: "carimbo" }, c.carimbo, f);
  const a = el("a", { href: c.mais[1] }, c.mais[0], el("p", { class: "cc-mais" }, undefined, f));
  irPara(c.mais[1], a);
  fotoFundo(f, c.foto);
}

/* ------------------------------------------------------------------ redesenho */
/** Lembra o último estado desenhado. Devolve true só quando o estado muda. */
export function detectorDeMudanca(): (estado: unknown) => boolean {
  let ultimo = "";
  return (estado) => {
    const chave = JSON.stringify(estado);
    if (chave === ultimo) return false;
    ultimo = chave;
    return true;
  };
}
