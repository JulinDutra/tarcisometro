// Os últimos 7 dias: uma coluna por dia, com filtro por assunto e por linha.
import { CELULAR_MQ, el, link, secao } from "../dom";
import { diaSP, hora, MESES, nf, ponto, quando, SEMANA } from "../formato";
import { nomeLinha, selo } from "../linhas";
import { capitulo } from "../pecas";
import type { Ocorrencia, Plantao } from "../tipos";

type Tema = "tudo" | "trilhos" | "chuva";

const TEMAS: [Tema, string, string][] = [
  ["tudo", "Tudo", ""],
  ["trilhos", "Trens e metrô", "ed-trilhos"],
  ["chuva", "Chuva e alagamentos", "ed-chuva"],
];
/** Itens visíveis por dia antes do botão "Mais". */
const LIMITE = 5;

/** O filtro escolhido sobrevive às atualizações do plantão. */
export class Semana {
  private tema: Tema = "tudo";
  private linha = "";
  /** Só esta seção ouve a troca de largura, e o onchange tem um dono só: redesenhar troca o ouvinte. */
  private readonly estreito = window.matchMedia(CELULAR_MQ);

  desenhar(p: Plantao | null): void {
    const sec = secao("semana");
    if (!p) { sec.hidden = true; return; }
    const corpo = capitulo("semana", "titulo-semana", "Os últimos 7 dias", "Trem, metrô e chuva na semana de quem trabalha.", "");
    sec.hidden = false;
    this.montar(el("div", { id: "semana-box" }, undefined, corpo), p);
  }

  private visivel(o: Ocorrencia): boolean {
    if (this.tema === "chuva") return o.dominio !== "trilhos";
    if (this.tema === "trilhos") return o.dominio === "trilhos" && (!this.linha || o.linhas.includes(this.linha));
    return true;
  }

  private montar(box: HTMLElement, p: Plantao): void {
    const dias = Array.from({ length: 7 }, (_, k) => diaSP(6 - k));
    const naSemana = p.ocorrencias.filter((o) => dias.includes(o.momento.slice(0, 10)));
    const deTrilhos = naSemana.filter((o) => o.dominio === "trilhos");
    const linhasSem = [...new Set(deTrilhos.flatMap((o) => o.linhas))].sort((a, b) => Number(a) - Number(b));
    if (!linhasSem.includes(this.linha)) this.linha = "";

    const filtros = el("div", { class: "filtros", role: "group", "aria-label": "Filtrar os últimos 7 dias" }, undefined, box);
    const botoes = TEMAS.map(([v, rotulo, ed]) => {
      const b = el("button", ed ? { type: "button", class: ed } : { type: "button" }, rotulo, filtros);
      b.addEventListener("click", () => { this.tema = v; if (v !== "trilhos") this.linha = ""; sel.value = this.linha; grade(); });
      return b;
    });
    const sel = el("select", { "aria-label": "Linha" }, undefined, filtros);
    el("option", { value: "" }, "Todas as linhas", sel);
    for (const l of linhasSem) el("option", { value: l }, nomeLinha(l), sel);
    sel.value = this.linha;
    sel.addEventListener("change", () => { this.linha = sel.value; if (this.linha) this.tema = "trilhos"; grade(); });

    const area = el("div", { class: "semana" }, undefined, box);
    el("p", { class: "semana-nota" }, `Fontes: empresas que operam as linhas, Defesa Civil e imprensa. Atualizado ${ponto(quando(p.atualizado))}`, box);

    const grade = (): void => {
      TEMAS.forEach(([v], i) => botoes[i].setAttribute("aria-pressed", String(this.tema === v)));
      area.replaceChildren();
      const contaChuva = this.tema === "chuva";
      for (const [k, dia] of dias.entries()) {
        const itens = p.ocorrencias
          .filter((o) => o.momento.slice(0, 10) === dia && this.visivel(o))
          .sort((a, b) => (a.dominio === b.dominio ? a.momento.localeCompare(b.momento) : a.dominio === "trilhos" ? -1 : 1));
        const contadas = itens.filter((o) => (contaChuva ? o.confirmada && o.dominio !== "trilhos" : o.conta === true)).length;
        this.coluna(area, dia, k, dias.length, itens, contadas, contaChuva);
      }
    };
    grade();
    this.estreito.onchange = grade;
  }

  private coluna(area: HTMLElement, dia: string, k: number, total: number, itens: Ocorrencia[], contadas: number, contaChuva: boolean): void {
    const hoje = k === total - 1;
    const col = el("details", { class: hoje ? "semana-dia hoje" : "semana-dia" }, undefined, area);
    col.open = !this.estreito.matches || k >= total - 2;
    const cab = el("summary", { class: "semana-cab" }, undefined, col);
    cab.addEventListener("click", (e) => { if (!this.estreito.matches) e.preventDefault(); });
    const wd = new Date(`${dia}T12:00:00Z`).getUTCDay();
    const [, m, d] = dia.split("-").map(Number);
    el("span", { class: "semana-data" }, hoje ? "Hoje" : `${SEMANA[wd]} ${d} ${MESES[m - 1]}`, cab);
    const n = el("span", {}, undefined, cab);
    // dia sem registro não é dia sem falha: nunca mostrar zero
    el("span", { class: "semana-n" }, contadas ? nf(contadas) : "—", n);
    el("span", { class: "semana-rot" }, contaChuva ? (contadas === 1 ? "ocorrência" : "ocorrências") : (contadas === 1 ? "falha" : "falhas"), n);
    const ul = el("ul", {}, undefined, col);
    itens.forEach((o, i) => ocorrencia(ul, o, i >= LIMITE));
    if (itens.length > LIMITE) {
      const resto = itens.length - LIMITE;
      const b = el("button", { type: "button", class: "oc-mais" }, `Mais ${resto}`, col);
      b.addEventListener("click", () => { ul.querySelectorAll<HTMLElement>("li[hidden]").forEach((x) => (x.hidden = false)); b.remove(); });
    }
  }
}

function ocorrencia(ul: Element, o: Ocorrencia, escondida: boolean): void {
  const li = el("li", { class: o.dominio === "trilhos" ? "oc" : "oc chuva" }, undefined, ul);
  if (escondida) li.hidden = true;
  const det = el("details", {}, undefined, li);
  const sm = el("summary", {}, undefined, det);
  const topo = el("span", { class: "oc-topo" }, undefined, sm);
  o.linhas.forEach((l) => selo(l, topo));
  if (hora(o.momento)) el("time", { datetime: o.momento }, hora(o.momento), topo);
  if (o.dominio !== "trilhos") el("span", { class: "tag-chuva" }, "Chuva", topo);
  else if (o.tipo === "acidente") el("span", { class: "oc-aberta" }, "acidente", topo);
  if (!o.confirmada) el("span", { class: "oc-aberta" }, "só uma fonte", topo);
  el("span", { class: "oc-titulo" }, o.titulo, sm);
  const unicas = o.fontes.filter((f, j) => o.fontes.findIndex((g) => g.veiculo === f.veiculo) === j);
  const fts = el("p", { class: "oc-fontes" }, unicas.length === 1 ? "Fonte: " : "Fontes: ", det);
  unicas.forEach((f, j) => { if (j) fts.append(", "); link(f.url, f.veiculo, fts); });
}
