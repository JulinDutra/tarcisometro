// Gráficos em SVG puro com d3-scale/d3-shape. Regras: um eixo, marcas finas,
// grade discreta, texto nunca na cor da série, dica de valor via textContent
// e uma tabela com os mesmos números em cada figura.
import { scaleBand, scaleLinear } from "d3-scale";
import { line as d3line } from "d3-shape";
import { max as d3max } from "d3-array";

const NS = "http://www.w3.org/2000/svg";

type Attrs = Record<string, string | number>;

export function svgEl<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Attrs = {}, parent?: Element): SVGElementTagNameMap[K] {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, String(v));
  if (parent) parent.appendChild(el);
  return el;
}

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, text?: string, parent?: Element): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}

/* ------------------------------------------------------------------ dica */
export interface LinhaDica { rotulo: string; valor: string; cor?: string }

const tip = () => document.getElementById("tooltip") as HTMLDivElement;

export function mostrarDica(x: number, y: number, titulo: string, linhas: LinhaDica[]): void {
  const t = tip();
  t.replaceChildren();
  el("span", { class: "tt-titulo" }, titulo, t);
  for (const l of linhas) {
    const row = el("span", { class: "tt-linha" }, undefined, t);
    if (l.cor) { const k = el("span", { class: "tt-chave" }, undefined, row); k.style.background = l.cor; }
    el("span", {}, l.rotulo ? `${l.rotulo}:` : "", row);
    el("strong", {}, l.valor, row);
  }
  t.hidden = false;
  const r = t.getBoundingClientRect();
  let left = x + 14;
  let top = y - r.height - 10;
  if (left + r.width > window.innerWidth - 8) left = x - r.width - 14;
  if (top < 8) top = y + 16;
  t.style.left = `${Math.max(8, left)}px`;
  t.style.top = `${top}px`;
}

export function esconderDica(): void { tip().hidden = true; }

/* ------------------------------------------------------------------ figura */
export interface Tabela { cabecalho: string[]; linhas: (string | number)[][] }

export interface Figura {
  fig: HTMLElement;
  area: HTMLDivElement;
  legenda: HTMLDivElement;
}

export function figura(parent: Element, titulo: string, sub: string, tabela: Tabela, rodape?: string): Figura {
  const fig = el("figure", { class: "grafico" }, undefined, parent);
  const cap = el("figcaption", {}, undefined, fig);
  el("span", { class: "grafico-titulo" }, titulo, cap);
  if (sub) el("span", { class: "grafico-sub" }, sub, cap);
  const legenda = el("div", { class: "legenda" }, undefined, fig);
  const area = el("div", { class: "grafico-area" }, undefined, fig);
  if (rodape) el("p", { class: "rodape-grafico" }, rodape, fig);
  const det = el("details", {}, undefined, fig);
  el("summary", {}, "Ver tabela", det);
  const tb = el("table", { class: "tabela" }, undefined, det);
  const thead = el("thead", {}, undefined, tb);
  const trh = el("tr", {}, undefined, thead);
  for (const h of tabela.cabecalho) el("th", { scope: "col" }, h, trh);
  const tbody = el("tbody", {}, undefined, tb);
  for (const linha of tabela.linhas) {
    const tr = el("tr", {}, undefined, tbody);
    linha.forEach((c, i) => el(i === 0 ? "th" : "td", i === 0 ? { scope: "row" } : {}, String(c), tr));
  }
  return { fig, area, legenda };
}

export function chaveLegenda(legenda: HTMLElement, rotulo: string, cor: string, bloco = false): void {
  const item = el("span", {}, undefined, legenda);
  const k = el("span", { class: bloco ? "chave bloco" : "chave" }, undefined, item);
  k.style.background = cor;
  item.append(rotulo);
}

/** Desenha de novo quando a largura muda. */
function responsivo(area: HTMLElement, desenhar: (largura: number) => void): void {
  let ultima = 0;
  const ro = new ResizeObserver((entries) => {
    const w = Math.round(entries[0].contentRect.width);
    if (w > 0 && w !== ultima) { ultima = w; desenhar(w); }
  });
  ro.observe(area);
}

const cssVar = (nome: string) => getComputedStyle(document.documentElement).getPropertyValue(nome).trim();

/** Retângulo com cantos de 4 px só na ponta do dado (topo, em barras verticais). */
function colunaPath(x: number, y: number, w: number, h: number, r = 4): string {
  if (h <= 0) return "";
  const rr = Math.min(r, h, w / 2);
  return `M${x},${y + h}V${y + rr}Q${x},${y} ${x + rr},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h}Z`;
}
/** Barra horizontal com cantos só na ponta direita. */
function barraPath(x: number, y: number, w: number, h: number, r = 4): string {
  if (w <= 0) return "";
  const rr = Math.min(r, w, h / 2);
  return `M${x},${y}H${x + w - rr}Q${x + w},${y} ${x + w},${y + rr}V${y + h - rr}Q${x + w},${y + h} ${x + w - rr},${y + h}H${x}Z`;
}

function gradeY(svg: SVGSVGElement, y: (v: number) => number, ticks: number[], x0: number, x1: number, fmt: (v: number) => string): void {
  const g = svgEl("g", {}, svg);
  for (const t of ticks) {
    svgEl("line", { class: t === 0 ? "eixo-linha" : "grade", x1: x0, x2: x1, y1: y(t), y2: y(t) }, g);
    const tx = svgEl("text", { x: x0 - 6, y: y(t), "text-anchor": "end", "dominant-baseline": "middle" }, g);
    tx.textContent = fmt(t);
  }
}

/* ------------------------------------------------------------------ colunas */
export interface Coluna {
  rotulo: string;          // eixo
  valor: number | null;    // null = sem dado
  cor: string;             // CSS var ou cor
  titulo?: string;         // título da dica
  dica?: LinhaDica[];
  rotuloDireto?: string;   // valor escrito sobre a coluna (seletivo)
  opacidade?: number;
  contorno?: boolean;      // coluna vazada = período incompleto
}

export interface OpcoesColunas {
  altura?: number;
  fmt?: (v: number) => string;
  maxRotulos?: number;    // rótulos no eixo x (o resto some em telas estreitas)
  semDado?: string;       // texto da dica quando valor é null
  referencia?: { valor: number; rotulo: string };
  yMax?: number;          // escala comum entre gráficos pequenos
}

export function colunas(area: HTMLElement, dados: Coluna[], op: OpcoesColunas = {}): void {
  const fmt = op.fmt ?? ((v: number) => v.toLocaleString("pt-BR"));
  responsivo(area, (W) => {
    area.replaceChildren();
    const H = op.altura ?? 260;
    const m = { t: 22, r: 8, b: 26, l: 40 };
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, area);
    const vmax = d3max(dados, (d) => d.valor ?? 0) ?? 1;
    const top = Math.max(vmax, op.referencia?.valor ?? 0, op.yMax ?? 0);
    const y = scaleLinear().domain([0, top]).nice(4).range([H - m.b, m.t]);
    const x = scaleBand<string>().domain(dados.map((d) => d.rotulo)).range([m.l, W - m.r]).paddingInner(0.3).paddingOuter(0.15);
    gradeY(svg, y, y.ticks(4), m.l, W - m.r, fmt);

    const bw = Math.min(24, x.bandwidth());
    const passo = Math.max(1, Math.ceil(dados.length / Math.max(2, Math.floor((W - m.l) / 46))));
    const maxR = op.maxRotulos ?? dados.length;
    const passoR = Math.max(passo, Math.ceil(dados.length / maxR));

    if (op.referencia) {
      const ry = y(op.referencia.valor);
      svgEl("line", { x1: m.l, x2: W - m.r, y1: ry, y2: ry, stroke: cssVar("--ink-2"), "stroke-width": 1, "stroke-dasharray": "4 3" }, svg);
      const t = svgEl("text", { x: W - m.r, y: ry - 5, "text-anchor": "end", class: "rotulo-direto" }, svg);
      t.textContent = op.referencia.rotulo;
    }

    dados.forEach((d, i) => {
      const cx = (x(d.rotulo) ?? 0) + x.bandwidth() / 2;
      if ((dados.length - 1 - i) % passoR === 0) {
        const t = svgEl("text", { x: cx, y: H - m.b + 16, "text-anchor": "middle" }, svg);
        t.textContent = d.rotulo;
      }
      if (d.valor !== null) {
        const p = d.contorno
          ? svgEl("path", { d: colunaPath(cx - bw / 2 + 0.75, y(d.valor) + 0.75, bw - 1.5, y(0) - y(d.valor) - 0.75), fill: "none", stroke: d.cor, "stroke-width": 1.5, "stroke-dasharray": "3 2", class: "marca" }, svg)
          : svgEl("path", { d: colunaPath(cx - bw / 2, y(d.valor), bw, y(0) - y(d.valor)), fill: d.cor, class: "marca" }, svg);
        if (d.opacidade !== undefined) p.setAttribute("fill-opacity", String(d.opacidade));
        if (d.rotuloDireto) {
          const t = svgEl("text", { x: cx, y: y(d.valor) - 6, "text-anchor": "middle", class: "rotulo-direto" }, svg);
          t.textContent = d.rotuloDireto;
        }
      }
      // alvo de interação maior que a marca
      const alvo = svgEl("rect", { x: x(d.rotulo) ?? 0, y: m.t, width: x.step(), height: H - m.t - m.b, class: "alvo", tabindex: 0 }, svg);
      const linhas = d.dica ?? (d.valor === null ? [{ rotulo: "", valor: op.semDado ?? "sem dado" }] : [{ rotulo: "", valor: fmt(d.valor) }]);
      const mostrar = (ev: MouseEvent | FocusEvent) => {
        const r = (ev.target as Element).getBoundingClientRect();
        const px = ev instanceof MouseEvent ? ev.clientX : r.left + r.width / 2;
        const py = ev instanceof MouseEvent ? ev.clientY : r.top + 20;
        mostrarDica(px, py, d.titulo ?? d.rotulo, linhas);
      };
      alvo.addEventListener("mousemove", mostrar);
      alvo.addEventListener("focus", mostrar);
      alvo.addEventListener("mouseleave", esconderDica);
      alvo.addEventListener("blur", esconderDica);
    });
  });
}

/* ------------------------------------------------------------------ barras horizontais */
export interface Barra { rotulo: string; valor: number; cor: string }

export function barrasH(area: HTMLElement, dados: Barra[], fmt: (v: number) => string = (v) => v.toLocaleString("pt-BR")): void {
  responsivo(area, (W) => {
    area.replaceChildren();
    const linha = 30;
    const H = dados.length * linha + 6;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, area);
    const rotW = Math.min(170, W * 0.42);
    const x = scaleLinear().domain([0, d3max(dados, (d) => d.valor) ?? 1]).range([rotW, W - 40]);
    dados.forEach((d, i) => {
      const y0 = i * linha + 4;
      const t = svgEl("text", { x: rotW - 10, y: y0 + linha / 2 - 3, "text-anchor": "end", "dominant-baseline": "middle", class: "rotulo-direto" }, svg);
      t.style.fontWeight = "400";
      t.textContent = d.rotulo;
      svgEl("path", { d: barraPath(rotW, y0 + 3, x(d.valor) - rotW, 16), fill: d.cor, class: "marca" }, svg);
      const v = svgEl("text", { x: x(d.valor) + 6, y: y0 + linha / 2 - 3, "dominant-baseline": "middle" }, svg);
      v.textContent = fmt(d.valor);
    });
    svgEl("line", { class: "eixo-linha", x1: rotW, x2: rotW, y1: 0, y2: H }, svg);
  });
}

/* ------------------------------------------------------------------ linhas com régua */
export interface Serie { id: string; nome: string; cor: string; valores: (number | null)[]; rotuloFinal?: string }

export interface OpcoesLinhas {
  altura?: number;
  fmt?: (v: number) => string;
  referencia?: { valor: number; rotulo: string; noFim?: boolean };
  faixa?: { de: number; ate: number; rotulo: string }; // índices em xRotulos
  maxRotulos?: number;
  destaques?: { serie: string; i: number; texto: string }[];
  yMin?: number;
}

export function linhas(area: HTMLElement, xRotulos: string[], series: Serie[], op: OpcoesLinhas = {}): void {
  const fmt = op.fmt ?? ((v: number) => v.toLocaleString("pt-BR"));
  responsivo(area, (W) => {
    area.replaceChildren();
    const H = op.altura ?? 280;
    const finais = series.map((s) => s.rotuloFinal).filter((r): r is string => Boolean(r));
    const duasLinhas = finais.length > 0 && W < 520;
    // largura aproximada do texto a 13 px em negrito
    const larguraTexto = (t: string) => t.length * 7.6 + 14;
    const maiorFinal = Math.max(0, ...finais.flatMap((r) => (duasLinhas ? r.split(": ") : [r])).map(larguraTexto));
    const m = { t: 22, r: finais.length ? Math.min(W * 0.36, Math.max(56, maiorFinal)) : 14, b: 26, l: 40 };
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, area);
    const todos = series.flatMap((s) => s.valores.filter((v): v is number => v !== null));
    if (op.referencia) todos.push(op.referencia.valor);
    const vmin = op.yMin ?? Math.min(0, ...todos);
    const y = scaleLinear().domain([vmin, Math.max(...todos)]).nice(4).range([H - m.b, m.t]);
    const x = scaleLinear().domain([0, xRotulos.length - 1]).range([m.l + 6, W - m.r]);

    if (op.faixa) {
      const x0 = x(op.faixa.de) - (x(1) - x(0)) / 2;
      const x1 = Math.min(W - m.r + 4, x(op.faixa.ate) + (x(1) - x(0)) / 2);
      svgEl("rect", { x: x0, y: m.t - 14, width: x1 - x0, height: H - m.b - m.t + 14, fill: cssVar("--lavagem") }, svg);
      const t = svgEl("text", { x: x0 + 6, y: m.t - 3 }, svg);
      t.textContent = op.faixa.rotulo;
    }
    gradeY(svg, y, y.ticks(4), m.l, W - m.r, fmt);

    if (op.referencia) {
      const ry = y(op.referencia.valor);
      svgEl("line", { x1: m.l, x2: W - m.r, y1: ry, y2: ry, stroke: cssVar("--ink-2"), "stroke-width": 1, "stroke-dasharray": "4 3" }, svg);
      if (op.referencia.rotulo) {
        const fim = op.referencia.noFim;
        const t = svgEl("text", { x: fim ? W - m.r : m.l + 4, y: ry - 5, "text-anchor": fim ? "end" : "start" }, svg);
        t.textContent = op.referencia.rotulo;
      }
    }

    const maxR = op.maxRotulos ?? Math.max(2, Math.floor((W - m.l - m.r) / 52));
    const passo = Math.max(1, Math.ceil(xRotulos.length / maxR));
    xRotulos.forEach((r, i) => {
      if (i % passo !== 0 && i !== xRotulos.length - 1) return;
      if (i !== xRotulos.length - 1 && xRotulos.length - 1 - i < passo * 0.6) return;
      const t = svgEl("text", { x: x(i), y: H - m.b + 16, "text-anchor": "middle" }, svg);
      t.textContent = r;
    });

    for (const s of series) {
      const gen = d3line<number | null>().defined((v) => v !== null).x((_, i) => x(i)).y((v) => y(v as number));
      svgEl("path", { d: gen(s.valores) ?? "", fill: "none", stroke: s.cor, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }, svg);
      if (s.rotuloFinal) {
        let i = s.valores.length - 1;
        while (i > 0 && s.valores[i] === null) i--;
        const v = s.valores[i] as number;
        svgEl("circle", { cx: x(i), cy: y(v), r: 4, fill: s.cor, stroke: cssVar("--surface"), "stroke-width": 2 }, svg);
        const t = svgEl("text", { x: x(i) + 9, y: y(v), "dominant-baseline": "middle", class: "rotulo-direto" }, svg);
        const partes = s.rotuloFinal.split(": ");
        if (duasLinhas && partes.length === 2) {
          t.setAttribute("dominant-baseline", "auto");
          svgEl("tspan", { x: x(i) + 9, dy: "-0.15em" }, t).textContent = partes[0];
          svgEl("tspan", { x: x(i) + 9, dy: "1.15em" }, t).textContent = partes[1];
        } else t.textContent = s.rotuloFinal;
      }
    }
    for (const d of op.destaques ?? []) {
      const s = series.find((z) => z.id === d.serie);
      const v = s?.valores[d.i];
      if (!s || v === null || v === undefined) continue;
      svgEl("circle", { cx: x(d.i), cy: y(v), r: 4, fill: s.cor, stroke: cssVar("--surface"), "stroke-width": 2 }, svg);
      const ancora = x(d.i) > W * 0.7 ? "end" : "start";
      const t = svgEl("text", { x: x(d.i) + (ancora === "end" ? -8 : 8), y: y(v) - 8, "text-anchor": ancora, class: "rotulo-direto" }, svg);
      t.textContent = d.texto;
    }

    // régua vertical + dica com todas as séries
    const regua = svgEl("line", { y1: m.t, y2: H - m.b, stroke: cssVar("--ink-2"), "stroke-width": 1, visibility: "hidden" }, svg);
    const pontos = series.map((s) => svgEl("circle", { r: 4, fill: s.cor, stroke: cssVar("--surface"), "stroke-width": 2, visibility: "hidden" }, svg));
    const alvo = svgEl("rect", { x: m.l, y: m.t, width: W - m.l - m.r + 6, height: H - m.t - m.b, class: "alvo", tabindex: 0 }, svg);
    let focoI = xRotulos.length - 1;
    const marcar = (i: number, cx: number, cy: number) => {
      const px = x(i);
      regua.setAttribute("x1", String(px)); regua.setAttribute("x2", String(px));
      regua.setAttribute("visibility", "visible");
      series.forEach((s, k) => {
        const v = s.valores[i];
        if (v === null) { pontos[k].setAttribute("visibility", "hidden"); return; }
        pontos[k].setAttribute("cx", String(px)); pontos[k].setAttribute("cy", String(y(v)));
        pontos[k].setAttribute("visibility", "visible");
      });
      mostrarDica(cx, cy, xRotulos[i], series.map((s) => ({ rotulo: s.nome, valor: s.valores[i] === null ? "sem dado" : fmt(s.valores[i] as number), cor: s.cor })));
    };
    const limpar = () => { regua.setAttribute("visibility", "hidden"); pontos.forEach((p) => p.setAttribute("visibility", "hidden")); esconderDica(); };
    alvo.addEventListener("mousemove", (ev) => {
      const r = svg.getBoundingClientRect();
      const sx = ((ev.clientX - r.left) / r.width) * W;
      const i = Math.max(0, Math.min(xRotulos.length - 1, Math.round(x.invert(sx))));
      marcar(i, ev.clientX, ev.clientY);
    });
    alvo.addEventListener("mouseleave", limpar);
    alvo.addEventListener("blur", limpar);
    alvo.addEventListener("keydown", (ev) => {
      if (ev.key !== "ArrowLeft" && ev.key !== "ArrowRight") return;
      ev.preventDefault();
      focoI = Math.max(0, Math.min(xRotulos.length - 1, focoI + (ev.key === "ArrowRight" ? 1 : -1)));
      const r = svg.getBoundingClientRect();
      marcar(focoI, r.left + (x(focoI) / W) * r.width, r.top + 30);
    });
    alvo.addEventListener("focus", () => {
      const r = svg.getBoundingClientRect();
      marcar(focoI, r.left + (x(focoI) / W) * r.width, r.top + 30);
    });
  });
}
