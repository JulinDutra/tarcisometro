// Trens e metrô: as linhas entregues a empresas privadas e as que ainda são públicas.
import { barrasH, colunas, figura } from "../charts";
import { comDados } from "../citacao";
import { cor, el, link, secao } from "../dom";
import { dataBR, nf, ponto } from "../formato";
import { INTERNET_ARCHIVE, VIA_MOBILIDADE_8_9 } from "../fontes";
import { FOTOS } from "../fotos";
import { corDaLinha, linhasTxt, mesmaEmpresa, nomeLinha, ROTULO_GRAVIDADE } from "../linhas";
import { bloco, capitulo, carrosselDoCapitulo, corDoGoverno, legendaGovernos, notas, type Slide } from "../pecas";
import type { Episodio, Incidente, Operador, Ref, Trilhos } from "../tipos";

type Estatistica = NonNullable<Trilhos["curados"]["estatisticas"]>[number];

export function capTrilhos(t: Trilhos): void {
  const corpo = capitulo("trilhos", "titulo-trilhos", "Trens e metrô", "As linhas entregues a empresas privadas e as que ainda são públicas, desde 2019.", "amarelo");
  // o quadro ao vivo vem da página estática e é redesenhado pelo plantão
  corpo.append(secao("quadro"));
  carrosselDoCapitulo(corpo, "trilhos", "Trens e metrô", cartazesFalhas(t));
  // os dois gráficos na mesma linha e, embaixo, as listas que abrem
  const fonteCptm = contasDaCptm(corpo, t);
  if (t.operador) causas8e9(corpo, t.operador);
  const listas = el("div", { class: "listas" }, undefined, corpo);
  if (t.operador) falhas8e9(listas, t.operador);
  incidentes(listas, t);
  notas(bloco(corpo), "Como contamos", t.notas, [
    { url: VIA_MOBILIDADE_8_9, veiculo: "ViaMobilidade, situação das linhas" },
    { url: INTERNET_ARCHIVE, veiculo: "Internet Archive" },
    ...(fonteCptm ? [{ url: fonteCptm, veiculo: "CPTM, Portal da Transparência, planilhas de ocorrências notáveis" }] : []),
  ]);
}

/** A contagem da TV Globo, um semestre contra o mesmo de um ano antes: as linhas privatizadas, a Linha 7 e a rede inteira. */
function cartazesFalhas(t: Trilhos): Slide[] {
  const est = (id: string) => t.curados.estatisticas?.find((e) => e.id === id);
  const ref = (e: Estatistica): Ref => ({ url: e.fonte_url, nome: e.veiculo });
  const alta = (e: Estatistica, antes: number) => `${nf(Math.round((e.valor / antes - 1) * 100))}%`;
  const conc = est("tvglobo-falhas-linhas-concedidas-1sem-2026"), l7 = est("tvglobo-falhas-linha-7-1sem-2026"), rede = est("tvglobo-falhas-rede-1sem-2026");
  const slides: Slide[] = [];
  if (conc?.comparacao) slides.push({
    nome: "Linhas privatizadas", cor: "amarelo", foto: FOTOS.trensFalhas, pre: "Sob Tarcísio, as falhas nas linhas privatizadas de trem e metrô cresceram", num: [alta(conc, conc.comparacao.valor), ref(conc)], pos: "em um ano",
    legenda: ["Foram ", [nf(conc.valor), ref(conc)], " no 1º semestre de 2026 nas linhas 4, 5, 7, 8 e 9, contra ", [nf(conc.comparacao.valor), ref(conc)], " um ano antes, pela contagem da TV Globo."],
  });
  if (l7?.comparacao) slides.push({
    nome: "Linha 7", cor: "amarelo", foto: FOTOS.trensLinha7, pre: "Na Linha 7, que Tarcísio entregou à TIC Trens em novembro de 2025, foram", num: [nf(l7.valor), ref(l7)], pos: "falhas no 1º semestre de 2026",
    legenda: ["No mesmo semestre de 2025, com a CPTM, foram ", [nf(l7.comparacao.valor), ref(l7)], ", pela contagem da TV Globo."],
  });
  if (rede?.comparacao) slides.push({
    nome: "Rede inteira", cor: "amarelo", foto: FOTOS.trensFalha, pre: "Na rede inteira de trens e metrô, as falhas cresceram", num: [alta(rede, rede.comparacao.valor), ref(rede)], pos: "em um ano",
    legenda: ["Foram ", [nf(rede.valor), ref(rede)], " no 1º semestre de 2026, contra ", [nf(rede.comparacao.valor), ref(rede)], " um ano antes, pela contagem da TV Globo."],
  });
  return slides;
}

function causas8e9(corpo: HTMLElement, op: Operador): void {
  const fc = figura(bloco(corpo, 5), "Falhas por causa, linhas 8 e 9", `Pelo menos estas falhas, nos avisos da ViaMobilidade desde ${dataBR(op.periodo[0])}, pela causa que a empresa deu. “Não informada”: a empresa não disse.`, {
    cabecalho: ["Causa", "Falhas"], linhas: op.causas.map((c) => [c.rotulo, c.episodios]),
  });
  fc.legenda.remove();
  barrasH(fc.area, op.causas.map((c) => ({ rotulo: c.rotulo, valor: c.episodios, cor: cor("--marca-enfase") })));
}

function falhas8e9(listas: HTMLElement, op: Operador): void {
  const lista = [...op.episodios_lista].sort((a, b) => b.inicio.localeCompare(a.inicio));
  const abre = el("details", { class: "abre-lista" }, undefined, listas);
  el("summary", { class: "botao" }, "Ver as falhas das linhas 8 e 9, da mais recente à mais antiga", abre);
  const ul = el("ul", { class: "log" }, undefined, abre);
  const item = (e: Episodio) => {
    const li = el("li", {}, undefined, ul);
    li.style.setProperty("--cor-linha", corDaLinha(e.linha));
    el("span", { class: "log-titulo" }, `${nomeLinha(e.linha)}: ${ROTULO_GRAVIDADE[e.gravidade] ?? e.gravidade}`, li);
    el("time", { datetime: e.inicio }, ponto(dataBR(e.inicio, true)), li);
    el("p", {}, e.descricao, li);
  };
  lista.forEach(item);
}

/** A conta da própria CPTM, ano a ano, com o que ela diz embaixo. Devolve a planilha que serviu de fonte. */
function contasDaCptm(corpo: HTMLElement, t: Trilhos): string | undefined {
  const cptm = t.curados.cptm_oficial;
  if (!cptm?.anos.length) return;
  // Só anos completos: no ano em curso a CPTM já não opera as mesmas linhas.
  const anos = cptm.anos.filter((a) => a.completo);
  const minus = (s: string) => s.replace(/^(As|A) /, (m) => m.toLowerCase());
  // o rodapé conta, em ordem, as linhas que a CPTM perdeu
  const mudancas: string[] = [`Em ${anos[0].ano}, a CPTM operava as ${linhasTxt(anos[0].linhas).replace(/^Linhas/, "linhas")}.`];
  anos.forEach((a, i) => {
    const antes = i ? anos[i - 1].linhas : a.linhas;
    const sairam = antes.filter((l) => !a.linhas.includes(l));
    if (sairam.length && !anos[i - 1]?.obs) mudancas.push(`Em ${a.ano}, ${linhasTxt(sairam).replace(/^Linhas/, "as linhas")} ${sairam.length > 1 ? "deixaram" : "deixou"} a CPTM.`);
    if (a.obs) {
      const foram: string[] = a.obs.match(/\d+/g) ?? [];
      const ficou = a.linhas.filter((l) => !foram.includes(l));
      mudancas.push(`Em ${a.ano}, ${minus(a.obs.replace(" a partir de julho", " em julho").replace(/\.$/, ""))}${!a.completo && ficou.length ? `, e a CPTM ficou só com a ${linhasTxt(ficou)}` : ""}.`);
    }
  });
  const fc2 = figura(bloco(corpo, 7), `Paralisações totais nas linhas da CPTM, ${anos[0].ano} a ${anos[anos.length - 1].ano}`, "Vezes por ano em que a circulação parou totalmente em algum trecho. Contagem da própria CPTM.", {
    cabecalho: ["Ano", "Paralisações", "Por falha da CPTM", "Linhas operadas"],
    linhas: anos.map((a) => [a.ano, a.total, a.internas ?? "sem dado", a.linhas.join(", ")]),
  }, mudancas.join(" "));
  legendaGovernos(fc2.legenda);
  colunas(fc2.area, anos.map((a) => ({
    rotulo: String(a.ano), valor: a.total,
    cor: corDoGoverno(a.ano),
    titulo: String(a.ano),
    dica: [{ rotulo: "Paralisações", valor: String(a.total) }, { rotulo: "Por falha da CPTM", valor: a.internas === null ? "sem dado" : String(a.internas) }, { rotulo: "Linhas", valor: a.linhas.join(", ") }],
  })), { altura: 240 });
  const fonte = anos[anos.length - 1].fonte_url;
  const refCptm: Ref = { url: fonte, nome: "CPTM, Portal da Transparência" };
  for (const tx of cptm.texto) comDados(el("p", { class: "texto" }, undefined, fc2.fig.parentElement!), tx, refCptm);
  return fonte;
}

function incidentes(listas: HTMLElement, t: Trilhos): void {
  // greve é luta de trabalhador e obra é programada: nenhuma das duas entra como incidente
  const incTrilhos = t.curados.itens.filter((i) => i.dominio === "trilhos" && i.tipo !== "greve" && i.tipo !== "obra");
  if (!incTrilhos.length) return;
  const abre = el("details", { class: "abre-lista", id: "incidentes-trilhos" }, undefined, listas);
  el("summary", { class: "botao" }, "Ver os incidentes noticiados pela imprensa desde 2019", abre);
  const lst = el("ul", { class: "log" }, undefined, abre);
  const ordenados = [...incTrilhos].sort((a, b) => b.data.localeCompare(a.data));
  const itemInc = (inc: Incidente) => {
    const li = el("li", {}, undefined, lst);
    if (inc.linhas[0]) li.style.setProperty("--cor-linha", corDaLinha(inc.linhas[0]));
    el("span", { class: "log-titulo" }, inc.titulo, li);
    el("time", { datetime: inc.data }, ponto(`${inc.linhas.length ? `${ponto(dataBR(inc.data))} ${linhasTxt(inc.linhas)}` : dataBR(inc.data)}${inc.operador && mesmaEmpresa(inc.linhas) ? ` (${inc.operador})` : ""}`), li);
    if (inc.fontes[0]) comDados(el("p", {}, undefined, li), inc.resumo, { url: inc.fontes[0].url, nome: inc.fontes[0].veiculo }); else el("p", {}, inc.resumo, li);
    if (inc.resposta_oficial) el("p", { class: "resposta" }, `Resposta oficial: ${inc.resposta_oficial}`, li);
    const pf = el("p", { class: "fontes-inc" }, "", li);
    inc.fontes.forEach((f, i) => { if (i) pf.append(", "); link(f.url, f.veiculo, pf); });
  };
  ordenados.forEach(itemInc);
}
