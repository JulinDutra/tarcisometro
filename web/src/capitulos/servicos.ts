// Capítulos curtos (saúde, água e luz...): o carrossel com o cartaz e os fatos, a conta antes e depois, tudo de servicos.json.
import { dado, trechos } from "../citacao";
import { el, secao, svgEl } from "../dom";
import { chaveLegenda, esconderDica, figura, mostrarDica } from "../charts";
import { FOTOS } from "../fotos";
import { nf } from "../formato";
import { bloco, capitulo, carrosselDoCapitulo, notas } from "../pecas";
import type { CorCartaz, Papel } from "../pecas";
import type { Fonte, Foto, Ref, Trecho } from "../tipos";

interface ValorConta { valor: number; quando: string; fonte: Ref }
interface Conta { id: string; rotulo: string; recorte: string; antes: ValorConta; depois: ValorConta; legenda: Trecho[] }
interface CartazCap { nome: string; cor: CorCartaz; foto: string; pre: string; num: [string, Ref]; pos: string; legenda: Trecho[] }
interface Fato { id: string; nome: string; foto: string; pre: string; num: [string, Ref]; rotulo: string; legenda: Trecho[] }
interface CidadeMapa { ibge: number; nome: string; valor: number; base: number }
interface Mapa { titulo: string; sub: string; rotulo: string; rotulo_base: string; faixas: number[]; cidades: CidadeMapa[] }
export interface Servico { id: string; titulo: string; sub: string; papel: Papel; contas: Conta[]; cartazes: CartazCap[]; fatos: Fato[]; mapa: Mapa | null; notas: string[]; fontes: Fonte[] }
interface Malha { largura: number; altura: number; municipios: Record<string, string> }

// do mais claro ao mais escuro, uma cor por faixa
const AZUIS = ["#8fd0f5", "#3d9be0", "#1d64b0", "#0d3570"];

const brl = (v: number) => `R$ ${nf(v, Number.isInteger(v) ? 0 : 2)}`;

export function capServico(s: Servico): void {
  if (!document.getElementById(s.id)) return;
  const corpo = capitulo(s.id, `titulo-${s.id}`, s.titulo, s.sub, s.papel);
  secao(s.id).hidden = false;
  // o cartaz do capítulo e os fatos, um por vez, na cor do cartaz
  const foto = (k: string) => (FOTOS as Record<string, Foto>)[k];
  const cor = s.cartazes[0]?.cor ?? "papel";
  carrosselDoCapitulo(corpo, s.id, s.titulo, [
    ...s.cartazes.map((m) => ({ nome: m.nome, cor: m.cor, foto: foto(m.foto), pre: m.pre, num: m.num, pos: m.pos, legenda: m.legenda })),
    ...s.fatos.map((f) => ({ nome: f.nome, cor, foto: foto(f.foto), pre: f.pre, num: f.num, pos: f.rotulo, legenda: f.legenda })),
  ]);
  if (s.mapa) void mapaCidades(bloco(corpo), s.mapa);
  // a mesma casa, o mesmo consumo: a conta antes e depois
  if (s.contas.length) {
    const ul = el("ul", { class: "contas" }, undefined, corpo);
    for (const c of s.contas) {
      const li = el("li", { class: `conta conta-${c.id}` }, undefined, ul);
      el("h3", { class: "conta-rotulo" }, c.rotulo, li);
      el("p", { class: "conta-recorte" }, c.recorte, li);
      const v = el("div", { class: "conta-valores" }, undefined, li);
      for (const [k, x] of [["antes", c.antes], ["depois", c.depois]] as const) {
        const p = el("p", { class: `conta-${k}` }, undefined, v);
        el("span", { class: "conta-quando" }, x.quando, p);
        dado(brl(x.valor), x.fonte, p);
      }
      if (c.legenda.length) trechos(el("p", { class: "conta-legenda" }, undefined, li), c.legenda);
    }
  }
  notas(bloco(corpo), "Como contamos", s.notas, s.fontes);
}

/** Municípios do estado; as cidades da lista pintadas pela faixa, com o número ao passar o mouse. */
async function mapaCidades(alvo: HTMLElement, m: Mapa): Promise<void> {
  let malha: Malha;
  try {
    const r = await fetch(`${import.meta.env.BASE_URL}geo/sp-municipios.json`);
    if (!r.ok) throw new Error(String(r.status));
    malha = (await r.json()) as Malha;
  } catch { alvo.remove(); return; }
  const fc = figura(alvo, m.titulo, m.sub, {
    cabecalho: ["Cidade", m.rotulo, m.rotulo_base], linhas: m.cidades.map((c) => [c.nome, nf(c.valor), nf(c.base)]),
  });
  el("span", {}, `${m.rotulo}:`, fc.legenda);
  const faixa = (v: number) => m.faixas.filter((f) => v >= f).length - 1;
  m.faixas.forEach((f, i) => {
    const prox = m.faixas[i + 1];
    const rot = prox === undefined ? `${nf(f)} ou mais` : prox - f === 1 ? nf(f) : `${nf(f)} a ${nf(prox - 1)}`;
    chaveLegenda(fc.legenda, rot, AZUIS[i], true);
  });
  fc.fig.classList.add("mapa");
  const svg = svgEl("svg", { viewBox: `0 0 ${malha.largura} ${malha.altura}`, role: "img", "aria-label": m.titulo }, fc.area);
  const pintadas = new Map(m.cidades.map((c) => [String(c.ibge), c]));
  for (const [cod, d] of Object.entries(malha.municipios)) if (!pintadas.has(cod)) svgEl("path", { d, class: "municipio" }, svg);
  for (const [cod, c] of pintadas) {
    const d = malha.municipios[cod];
    if (!d) continue;
    const p = svgEl("path", { d, class: "municipio pintado" }, svg);
    p.style.fill = AZUIS[faixa(c.valor)];
    const dica = (ev: MouseEvent) => mostrarDica(ev.clientX, ev.clientY, c.nome, [{ rotulo: m.rotulo, valor: nf(c.valor) }, { rotulo: m.rotulo_base, valor: nf(c.base) }]);
    p.addEventListener("mouseenter", (ev) => { if (svg.lastElementChild !== p) svg.append(p); dica(ev); });
    p.addEventListener("mousemove", dica);
    p.addEventListener("click", dica);
    p.addEventListener("mouseleave", esconderDica);
  }
}
