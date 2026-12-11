// Canetadas: as decisões de Tarcísio e da base dele na Alesp, com filtro e busca.
import { comDados, fontesDoAto, refAto } from "../citacao";
import { el, link } from "../dom";
import { dataBR, inicialMaiuscula, mesBR, nf } from "../formato";
import { bloco, capitulo, notas } from "../pecas";
import type { Ato, Atos, Numero } from "../tipos";

function carimbosDoAto(a: Ato): string[] {
  const out: string[] = [];
  if (a.tipo === "privatizacao" || a.tipo === "concessao") out.push(a.tipo_rotulo);
  if (a.tipo === "reajuste_tarifa") out.push("Reajuste");
  if (/justi/i.test(a.status)) out.push("Na Justiça");
  if (/revogad/i.test(a.status)) out.push("Revogado");
  if (/suspens/i.test(a.status)) out.push("Suspenso");
  return out;
}

const situacao = (s: string) => inicialMaiuscula(s).replace(/Justica/g, "Justiça").replace(/concluido/g, "concluído");

/** "12,5%", "R$ 4 bilhões" ou "300 famílias". */
function valorComUnidade(n: Numero): string {
  const num = nf(n.valor, n.valor % 1 ? 1 : 0);
  const resto = n.unidade.replace(/^R\$\s*/, "");
  if (n.unidade === "%") return `${num}%`;
  if (n.unidade.startsWith("R$")) return `R$ ${num}${resto ? ` ${resto}` : ""}`;
  return `${num} ${n.unidade}`;
}

/** Sem acento e em minúsculas, para a busca achar "decisao" em "decisão". */
const norm = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

export function capAtos(a: Atos): void {
  const corpo = capitulo("atos", "titulo-atos", "Canetadas", "Privatizações, operações policiais, despejos, cortes e reajustes de Tarcísio e da sua base na Alesp desde 2023.", "papel");

  const filtros = el("div", { class: "filtros", role: "group", "aria-label": "Filtrar decisões" }, undefined, corpo);
  let categoria = "";
  let busca = "";
  const botoes: HTMLButtonElement[] = [];
  const botao = (rotulo: string, valor: string) => {
    const b = el("button", { type: "button", "aria-pressed": valor === "" ? "true" : "false", ...(valor ? { class: `ed-${valor}` } : {}) }, rotulo, filtros);
    b.addEventListener("click", () => { categoria = valor; botoes.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); desenhar(); });
    botoes.push(b);
  };
  botao(`Todas (${a.itens.length})`, "");
  for (const c of a.por_categoria) botao(`${c.rotulo} (${c.atos})`, c.categoria);
  const inp = el("input", { type: "search", placeholder: "Buscar nas decisões", "aria-label": "Buscar nas decisões" }, undefined, filtros);
  inp.addEventListener("input", () => { busca = inp.value.trim().toLowerCase(); desenhar(); });

  const lista = el("div", { "aria-live": "polite" }, undefined, corpo);
  const itens = [...a.itens].sort((x, y) => y.data.localeCompare(x.data));

  function desenhar(): void {
    lista.replaceChildren();
    const q = norm(busca);
    const vis = itens.filter((i) => (!categoria || i.categoria === categoria) && (!q || norm(`${i.titulo} ${i.resumo} ${i.impacto}`).includes(q)));
    if (!vis.length) { el("p", { class: "vazio" }, "Nenhuma decisão com esse filtro. Limpe a busca ou escolha outra área.", lista); return; }
    let anoAtual = "";
    let grupo: HTMLElement = lista;
    for (const i of vis) {
      const ano = i.data.slice(0, 4);
      if (ano !== anoAtual) {
        anoAtual = ano;
        const g = el("div", { class: "ano-grupo" }, undefined, lista);
        el("h3", {}, ano, g);
        grupo = el("div", { class: "ano-itens" }, undefined, g);
      }
      ato(grupo, i);
    }
  }
  desenhar();
  if (a.notas.length) notas(bloco(corpo), "Como escolhemos", a.notas);
}

function ato(grupo: HTMLElement, i: Ato): void {
  const d = el("details", { class: "ato", id: `ato-${i.id}` }, undefined, grupo);
  const s = el("summary", {}, undefined, d);
  el("time", { datetime: i.data }, mesBR(i.data, i.data_precisao), s);
  const cat = el("span", { class: `categoria ed-${i.categoria}` }, undefined, s);
  el("span", { class: "tag" }, i.categoria_rotulo, cat);
  cat.append(i.tipo_rotulo.toLowerCase());
  el("span", { class: "ato-titulo" }, i.titulo, s);
  const cs = el("span", { class: "carimbos" }, undefined, s);
  for (const c of carimbosDoAto(i)) el("span", { class: "carimbo" }, c, cs);
  const corpoAto = el("div", { class: "ato-corpo" }, undefined, d);
  const daqui = fontesDoAto(i);
  comDados(el("p", {}, undefined, corpoAto), i.resumo, daqui);
  if (i.impacto) { el("h4", {}, "O que mudou", corpoAto); comDados(el("p", {}, undefined, corpoAto), i.impacto, daqui); }
  if (i.numeros.length) {
    el("h4", {}, "Números", corpoAto);
    const ul = el("ul", {}, undefined, corpoAto);
    for (const n of i.numeros) link(n.fonte_url, valorComUnidade(n), el("li", {}, `${n.rotulo}: `, ul));
  }
  if (i.contraponto) {
    el("h4", {}, "A versão oficial", corpoAto);
    const p = el("p", { class: "contraponto" }, undefined, corpoAto);
    comDados(p, i.contraponto, i.contraponto_url ? refAto(i, i.contraponto_url) : daqui);
    if (i.contraponto_url) { p.append(" "); link(i.contraponto_url, "Fonte", p); }
  }
  if (i.status) { el("h4", {}, "Situação", corpoAto); el("p", {}, situacao(i.status), corpoAto); }
  el("h4", {}, "Fontes", corpoAto);
  const uf = el("ul", {}, undefined, corpoAto);
  for (const f of i.fontes) {
    const li = el("li", {}, undefined, uf);
    link(f.url, `${f.veiculo}${f.titulo ? `: ${f.titulo}` : ""}`, li);
    if (f.publicado) li.append(` (${dataBR(f.publicado)})`);
  }
  if (i.confianca === "media") el("p", { class: "confianca-media" }, "As fontes não confirmam todos os detalhes.", corpoAto);
}
