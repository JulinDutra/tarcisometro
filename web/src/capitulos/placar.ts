// Placar do ano: quem pagou a conta no ano corrente do governo Tarcísio. Primeira linha: mortes e desastres.
// Segunda linha: crimes denunciados à polícia no estado.
import { el, secao } from "../dom";
import { ateDia, dataBR, emLista, hora, inicialMaiuscula, MESES, MESES_LONGOS, nf, plural } from "../formato";
import { detectorDeMudanca, placa, type Variacao } from "../pecas";
import type { NoAno, NumeroImprensa, Placar, PlacarVivo, Trecho } from "../tipos";

const mesDe = (iso: string) => MESES_LONGOS[Number(iso.slice(5, 7)) - 1];

/** A média do mesmo trecho antes de Tarcísio, o mesmo trecho do ano anterior e, se for o caso, desde quando
 *  nenhum ano teve tanto. "tantos" vem com o nome: "tantos estupros", "tantas mortes". */
function antes(r: NoAno, tantos: string, comAnterior = true): Trecho[] {
  const mes = mesDe(r.ate);
  const periodo = mes === "janeiro" ? "janeiro" : `janeiro a ${mes}`;
  const out: Trecho[] = [];
  if (r.antes_mandato !== null) out.push(`Antes de Tarcísio, de 2019 a 2022, a média de ${periodo} era de `, [nf(r.antes_mandato), r.fonte], ". ");
  if (comAnterior && r.anterior !== null) out.push(`No mesmo período de ${r.ano - 1}, foram `, [nf(r.anterior), r.fonte], ". ");
  if (r.maior_desde !== null) out.push(`Nenhum ano desde ${r.maior_desde} teve ${tantos} de ${periodo}.`);
  return out;
}

/** "jan. a set.": os meses que o número do ano cobre. */
const mesesAte = (iso: string) => (Number(iso.slice(5, 7)) === 1 ? "jan." : `jan. a ${MESES[Number(iso.slice(5, 7)) - 1]}`);

/** Todo número do placar conta um dano: só a alta, já arredondada, vai ao lado dele. */
const piorou = (vs: Variacao[]) => vs.filter((v) => Math.round(v.pct) > 0);

/** Quanto o trecho do ano mudou contra o mesmo trecho do ano anterior e contra a média dele de 2019 a 2022. */
function variacoes(r: NoAno, comMedia = true): Variacao[] {
  const out: Variacao[] = [];
  if (r.anterior) out.push({ pct: (r.total / r.anterior - 1) * 100, sobre: `sobre ${mesesAte(r.ate)} ${r.ano - 1}`, fonte: r.fonte });
  if (comMedia && r.antes_mandato) out.push({ pct: (r.total / r.antes_mandato - 1) * 100, sobre: "sobre a média de 2019 a 2022", fonte: r.fonte });
  return piorou(out);
}

const noAno = (r: { ano: number; ate: string }) => `em ${r.ano}, ${ateDia(r.ate)}`;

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
    const titulo = el("h2", { class: "placar-titulo", id: "titulo-placar" }, "Quem pagou a conta em ", sec);
    el("span", { class: "placar-ano" }, String(P.ano), titulo);
    titulo.append(", no governo Tarcísio");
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
  const pm = P.policia;
  if (pm) placa(lista, { id: "policia", variacoes: variacoes(pm), cor: "rosa", num: [nf(pm.total), pm.fonte],
    rotulo: `pessoas mortas pela polícia no estado ${noAno(pm)}`,
    legenda: ["Por policiais militares e civis, em serviço ou de folga. ", ...antes(pm, "tantas mortes pela polícia")] });

  const q = P.policiais;
  if (q) placa(lista, { id: "policiais", variacoes: variacoes(q), cor: "rosa", num: [nf(q.total), q.fonte],
    rotulo: `policiais mortos no estado ${noAno(q)}`,
    legenda: ["Em serviço ou de folga. ", ...antes(q, "tantos policiais mortos")] });

  const t = P.transito;
  if (t) placa(lista, { id: "transito", cor: "tinta", num: [nf(t.total), t.fonte],
    rotulo: t.completo ? `mortes no trânsito no estado em ${t.ano}` : `mortes no trânsito no estado ${noAno(t)}`,
    legenda: t.completo && t.ano_anterior_inteiro !== null ? [`Em ${t.ano - 1}, foram `, [nf(t.ano_anterior_inteiro), t.fonte], "."] : [] });

  const a = vivo?.alagamentos;
  if (a?.completo && a.total !== undefined && a.dias !== undefined && a.ano) {
    const pior = a.pior ? { url: a.pior.url, nome: a.fonte.nome } : null;
    placa(lista, { id: "alagamentos", cor: "azul", num: [nf(a.total), a.fonte],
      rotulo: `pontos de alagamento na capital em ${a.ano}${a.ate && vivo?.atualizado ? `, até ${dataBR(a.ate)}, às ${hora(vivo.atualizado)}` : ""}`,
      legenda: [`Em ${plural(a.dias, "dia", "dias")} diferentes.`,
        ...(a.pior && pior ? [" O pior foi ", [dataBR(a.pior.data), pior] as Trecho, ", com ", [plural(a.pior.pontos, "ponto", "pontos"), pior] as Trecho, "."] : []),
        ...(a.hoje ? [` Hoje: ${plural(a.hoje, "ponto", "pontos")}.`] : [])] });
  }

  const r = vivo?.trilhos;
  if (r?.ano) {
    const tipos = emLista(([[r.descarrilamentos, "descarrilamento", "descarrilamentos"], [r.incendios, "incêndio", "incêndios"],
      [r.colisoes, "colisão", "colisões"], [r.vitimas, "caso com feridos ou mortos", "casos com feridos ou mortos"]] as [number, string, string][])
      .filter(([n]) => n > 0).map(([n, um, varios]) => plural(n, um, varios)));
    const v = r.veiculos ?? [];
    const fonte = v.length ? (v.length > 4 ? `${v.slice(0, 3).join(", ")} e mais ${v.length - 3}` : emLista(v)) : undefined;
    placa(lista, { id: "trilhos", cor: "amarelo", pre: "Pelo menos", num: [nf(r.total), "#incidentes-trilhos"], fonte,
      rotulo: `acidentes nos trens e no metrô do estado em ${r.ano}`,
      legenda: [`${inicialMaiuscula(tipos)}.`] });
  }
}

function crimesNoEstado(crimes: HTMLElement, P: Placar): void {
  const f = P.feminicidios;
  // a SSP mudou a conta em 2023: a variação sobre 2019 a 2022 compararia contas diferentes
  if (f) placa(crimes, { id: "feminicidios", variacoes: variacoes(f, false), cor: "tinta", num: [nf(f.total), f.fonte],
    rotulo: `mulheres vítimas de feminicídio no estado ${noAno(f)}`,
    legenda: [...antes(f, "tantos feminicídios"), " Em 2023, a SSP mudou a forma de contar."] });

  const e = P.estupros;
  if (e) placa(crimes, { id: "estupros", variacoes: variacoes(e), cor: "tinta", num: [nf(e.total), e.fonte],
    rotulo: `estupros denunciados à polícia no estado ${noAno(e)}`,
    legenda: ["Em ", [`${nf(Math.round((e.vulneravel / e.total) * 100))}%`, e.fonte],
      " dos casos, foi estupro de vulnerável: vítima com menos de 14 anos ou sem condição de resistir.",
      " ", ...antes(e, "tantos estupros", false)] });

  const h = P.homicidios;
  if (h) placa(crimes, { id: "homicidios", variacoes: variacoes(h), cor: "tinta", num: [nf(h.total), h.fonte],
    rotulo: `pessoas assassinadas (homicídio doloso) no estado ${noAno(h)}`, legenda: antes(h, "tantos assassinatos") });

  const l = P.latrocinios;
  if (l) placa(crimes, { id: "latrocinios", variacoes: variacoes(l), cor: "tinta", num: [nf(l.total), l.fonte],
    rotulo: `pessoas mortas em assaltos no estado ${noAno(l)}`, legenda: antes(l, "tantas mortes em assaltos") });

  const ro = P.roubos;
  if (ro) placa(crimes, { id: "roubos", variacoes: variacoes(ro), cor: "tinta", num: [nf(ro.total), ro.fonte],
    rotulo: `roubos denunciados à polícia no estado ${noAno(ro)}`, legenda: antes(ro, "tantos roubos") });

  // números da imprensa só entram se forem do ano do placar
  const doAno = (i?: NumeroImprensa) => i && Number(i.periodo_inicio.slice(0, 4)) === P.ano && Number(i.periodo_fim.slice(0, 4)) === P.ano ? i : undefined;
  const lg = doAno(P.imprensa?.lgbtfobia);
  const lgAntes = !lg?.minimo && lg?.extras.anterior;
  if (lg) placa(crimes, { id: "lgbtfobia", cor: "tinta",
    variacoes: lgAntes ? piorou([{ pct: (lg.valor / lgAntes - 1) * 100, sobre: `sobre ${mesesAte(lg.periodo_fim)} ${P.ano - 1}`, fonte: lg.fonte }]) : undefined, pre: lg.minimo ? "Mais de" : undefined, num: [nf(lg.valor), lg.fonte],
    rotulo: `denúncias de violência contra pessoas LGBT no estado ao Disque 100 em ${P.ano}, ${ateDia(lg.periodo_fim)}`,
    legenda: lg.extras.anterior ? [`No mesmo período de ${P.ano - 1}, foram `, [nf(lg.extras.anterior), lg.fonte], "."] : [] });
}
