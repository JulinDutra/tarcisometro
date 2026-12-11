// Placar do mandato: quem pagou a conta desde a posse. Primeira linha: mortes e desastres.
// Segunda linha: crimes registrados no estado.
import { dado, trechos } from "../citacao";
import { el, secao } from "../dom";
import { ateDia, dataBR, emLista, inicialMaiuscula, MESES_LONGOS, nf, plural } from "../formato";
import { detectorDeMudanca, irPara } from "../pecas";
import type { Placar, PlacarVivo, Ref, Trecho } from "../tipos";

interface Placa { id: string; cor: string; pre?: string; num: [string, Ref | string]; rotulo: string; legenda: Trecho[] }

function placa(lista: Element, p: Placa): void {
  const li = el("li", { class: `placa ${p.cor}`, id: `placa-${p.id}` }, undefined, lista);
  const n = el("p", { class: "placa-num" }, undefined, li);
  if (p.pre) el("span", { class: "placa-pre" }, `${p.pre} `, n);
  const [valor, alvo] = p.num;
  if (typeof alvo === "string") irPara(alvo, el("a", { class: "dado", href: alvo }, valor, n));
  else dado(valor, alvo, n);
  el("p", { class: "placa-rotulo" }, p.rotulo, li);
  if (p.legenda.length) trechos(el("p", { class: "placa-legenda" }, undefined, li), p.legenda);
}

/** "Em 2025, foram N, X% a mais que em 2019, antes da pandemia." */
function contraAntesDaPandemia(ano: number, n: number, refAno: number, refN: number, fonte: Ref, tantos: "tantas" | "tantos"): Trecho[] {
  const dif = Math.round((n / refN - 1) * 100);
  const fim: Trecho[] = dif === 0
    ? [`, ${tantos} quanto em ${refAno}, antes da pandemia.`]
    : [", ", [`${Math.abs(dif)}%`, fonte], ` a ${dif > 0 ? "mais" : "menos"} que em ${refAno}, antes da pandemia.`];
  return [`Em ${ano}, foram `, [nf(n), fonte], ...fim];
}

/** Lista com o número de placas no CSS; lista vazia sai da página. */
function fecharLista(lista: HTMLElement): void {
  if (lista.children.length) lista.style.setProperty("--placas", String(lista.children.length));
  else lista.remove();
}

/** O placar lento (resumo.json) chega uma vez; o vivo (plantao.json), a cada atualização. */
export class PlacarDoMandato {
  private lento: Placar | null = null;
  private readonly mudou = detectorDeMudanca();

  desenhar(lento: Placar | undefined, vivo: PlacarVivo | undefined): void {
    if (lento) this.lento = lento;
    const P = this.lento;
    if (!this.mudou([P, vivo ?? null])) return;
    const sec = secao("placar");
    sec.replaceChildren();
    if (!P) { sec.hidden = true; return; }
    el("h2", { class: "placar-titulo", id: "titulo-placar" }, `Quem pagou a conta desde que Tarcísio assumiu, em 1º de janeiro de ${P.desde.slice(0, 4)}`, sec);
    const lista = el("ul", { class: "placar-lista" }, undefined, sec);
    mortesEDesastres(lista, P, vivo);
    lista.style.setProperty("--placas", String(lista.children.length));
    const crimes = el("ul", { class: "placar-lista placar-crimes" }, undefined, sec);
    crimesNoEstado(crimes, P);
    fecharLista(crimes);
    sec.hidden = false;
  }
}

function mortesEDesastres(lista: HTMLElement, P: Placar, vivo: PlacarVivo | undefined): void {
  placa(lista, { id: "policia", cor: "rosa", num: [nf(P.policia.total), P.policia.fonte],
    rotulo: `pessoas mortas pela polícia no estado, ${ateDia(P.policia.ate)}`,
    legenda: ["Por policiais militares e civis, em serviço ou de folga."] });

  const q = P.policiais;
  if (q) placa(lista, { id: "policiais", cor: "rosa", num: [nf(q.total), q.fonte],
    rotulo: `policiais mortos no estado, ${ateDia(q.ate)}`,
    legenda: q.media_mandato !== null && q.anos_mandato
      ? ["Em serviço ou de folga. Em média, ", [nf(q.media_mandato, 0), q.fonte], ` por ano de ${q.anos_mandato[0]} a ${q.anos_mandato[1]}, contra `,
         [nf(q.media_base, 0), q.fonte], ` de ${q.base[0]} a ${q.base[1]}.`]
      : ["Em serviço ou de folga."] });

  const t = P.transito;
  if (t) placa(lista, { id: "transito", cor: "tinta", num: [nf(t.total), t.fonte],
    rotulo: `mortes no trânsito no estado, ${ateDia(t.ate)}`,
    legenda: contraAntesDaPandemia(t.ultimo_ano, t.ultimo_ano_obitos, t.ref_ano, t.ref_obitos, t.fonte, "tantas") });

  const a = vivo?.alagamentos;
  if (a?.completo && a.total !== undefined && a.dias !== undefined) {
    const pior = a.pior ? { url: a.pior.url, nome: a.fonte.nome } : null;
    placa(lista, { id: "alagamentos", cor: "azul", num: [nf(a.total), a.fonte],
      rotulo: "pontos de alagamento na capital, até agora",
      legenda: [`Em ${plural(a.dias, "dia", "dias")} diferentes.`,
        ...(a.pior && pior ? [" O pior foi ", [dataBR(a.pior.data), pior] as Trecho, ", com ", [plural(a.pior.pontos, "ponto", "pontos"), pior] as Trecho, "."] : []),
        ...(a.hoje ? [` Hoje: ${plural(a.hoje, "ponto", "pontos")} até agora.`] : [])] });
  }

  const r = vivo?.trilhos;
  if (r) {
    const tipos = emLista(([[r.descarrilamentos, "descarrilamento", "descarrilamentos"], [r.incendios, "incêndio", "incêndios"],
      [r.colisoes, "colisão", "colisões"], [r.vitimas, "caso com feridos ou mortos", "casos com feridos ou mortos"]] as [number, string, string][])
      .filter(([n]) => n > 0).map(([n, um, varios]) => plural(n, um, varios)));
    placa(lista, { id: "trilhos", cor: "amarelo", pre: "Pelo menos", num: [nf(r.total), "#incidentes-trilhos"],
      rotulo: "acidentes em trens e metrô",
      legenda: [`${inicialMaiuscula(tipos)}.`] });
  }
}

function crimesNoEstado(crimes: HTMLElement, P: Placar): void {
  const f = P.feminicidios;
  if (f) placa(crimes, { id: "feminicidios", cor: "tinta", num: [nf(f.total), f.fonte],
    rotulo: `mulheres vítimas de feminicídio no estado, ${ateDia(f.ate)}`,
    legenda: [`Em ${f.ultimo_ano}, foram `, [nf(f.ultimo_ano_n), f.fonte],
      f.maior_da_serie ? `, o maior número desde ${f.serie_desde}, quando a SSP começou a contar feminicídios.` : "."] });

  const e = P.estupros;
  if (e) placa(crimes, { id: "estupros", cor: "tinta", num: [nf(e.total), e.fonte],
    rotulo: `estupros denunciados à polícia no estado, ${ateDia(e.ate)}`,
    legenda: ["Em ", [`${nf(Math.round((e.vulneravel / e.total) * 100))}%`, e.fonte],
      " dos casos, foi estupro de vulnerável: vítima com menos de 14 anos ou sem condição de resistir."] });

  const ra = P.imprensa?.racismo;
  if (ra) placa(crimes, { id: "racismo", cor: "tinta", num: [nf(ra.valor), ra.fonte],
    rotulo: `casos de racismo denunciados à polícia no estado em ${ra.periodo_inicio.slice(0, 4)}`,
    legenda: [...(ra.extras.injuria_racial ? ["E mais ", [nf(ra.extras.injuria_racial), ra.fonte] as Trecho, " de injúria racial, pelas contas do Anuário Brasileiro de Segurança Pública. "] : []),
      "Em números absolutos, é o estado com mais casos no país."] });

  const lg = P.imprensa?.lgbtfobia;
  if (lg) {
    const [a0, a1] = [lg.periodo_inicio.slice(0, 4), lg.periodo_fim.slice(0, 4)];
    const ateMes = `${MESES_LONGOS[Number(lg.publicado.slice(5, 7)) - 1]} de ${lg.publicado.slice(0, 4)}`;
    placa(crimes, { id: "lgbtfobia", cor: "tinta", num: [nf(lg.valor), lg.fonte],
      rotulo: `crimes contra pessoas LGBT denunciados à polícia no estado ${a0 === a1 ? `em ${a0}` : `em ${a0} e ${a1}`}`,
      legenda: ["Contagem da SSP, informada ao Metrópoles.",
        ...(lg.extras.inqueritos_decradi ? [` De ${a0} a ${ateMes}, a delegacia de crimes de intolerância da polícia de Tarcísio abriu `,
          [`${nf(lg.extras.inqueritos_decradi)} inquéritos`, lg.fonte] as Trecho, " por homotransfobia."] : [])] });
  }

  const ro = P.roubos;
  if (ro) placa(crimes, { id: "roubos", cor: "tinta", num: [nf(ro.total), ro.fonte],
    rotulo: `roubos denunciados à polícia no estado, ${ateDia(ro.ate)}`,
    legenda: contraAntesDaPandemia(ro.ultimo_ano, ro.ultimo_ano_n, ro.ref_ano, ro.ref_n, ro.fonte, "tantos") });
}
