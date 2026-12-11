// Capítulos curtos (saúde, água e luz): a conta antes e depois, cartazes e fatos, tudo de servicos.json.
import { dado, trechos } from "../citacao";
import { el, secao } from "../dom";
import { FOTOS } from "../fotos";
import { nf } from "../formato";
import { bloco, capitulo, manchete, notas, placa } from "../pecas";
import type { CorCartaz, Papel } from "../pecas";
import type { Fonte, Foto, Ref, Trecho } from "../tipos";

interface ValorConta { valor: number; quando: string; fonte: Ref }
interface Conta { id: string; rotulo: string; recorte: string; antes: ValorConta; depois: ValorConta; legenda: Trecho[] }
interface CartazCap { cor: CorCartaz; foto: string; pre: string; num: [string, Ref]; pos: string; legenda: Trecho[] }
interface Fato { id: string; cor: string; pre: string; num: [string, Ref]; rotulo: string; legenda: Trecho[] }
export interface Servico { id: string; titulo: string; sub: string; papel: Papel; contas: Conta[]; cartazes: CartazCap[]; fatos: Fato[]; notas: string[]; fontes: Fonte[] }

const brl = (v: number) => `R$ ${nf(v, Number.isInteger(v) ? 0 : 2)}`;

export function capServico(s: Servico): void {
  if (!document.getElementById(s.id)) return;
  const corpo = capitulo(s.id, `titulo-${s.id}`, s.titulo, s.sub, s.papel);
  secao(s.id).hidden = false;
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
  for (const m of s.cartazes) manchete(corpo, { cor: m.cor, foto: (FOTOS as Record<string, Foto>)[m.foto], pre: m.pre, num: m.num, pos: m.pos, legenda: m.legenda });
  if (s.fatos.length) {
    const lista = el("ul", { class: "placar-lista fatos" }, undefined, corpo);
    for (const f of s.fatos) placa(lista, { id: `${s.id}-${f.id}`, cor: f.cor, pre: f.pre || undefined, num: f.num, rotulo: f.rotulo, legenda: f.legenda });
    lista.style.setProperty("--placas", String(s.fatos.length));
  }
  notas(bloco(corpo), "Como contamos", s.notas, s.fontes);
}
