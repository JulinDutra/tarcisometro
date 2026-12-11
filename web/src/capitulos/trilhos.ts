// Trens e metrô: as linhas entregues a empresas privadas e as que ainda são públicas.
import { barrasH, colunas, figura } from "../charts";
import { comDados, trechos } from "../citacao";
import { cor, el, link } from "../dom";
import { dataBR, nf, plural, ponto } from "../formato";
import { INTERNET_ARCHIVE, VIA_MOBILIDADE_8_9 } from "../fontes";
import { FOTOS } from "../fotos";
import { corDaLinha, linhasTxt, mesmaEmpresa, nomeLinha, ROTULO_GRAVIDADE } from "../linhas";
import { bloco, capitulo, corDoGoverno, legendaGovernos, manchete, notas } from "../pecas";
import type { Episodio, Incidente, Operador, Ref, Trecho, Trilhos } from "../tipos";

/** Incidentes visíveis antes do botão "Mostrar". */
const INCIDENTES_INICIAIS = 4;

export function capTrilhos(t: Trilhos): void {
  const corpo = capitulo("trilhos", "titulo-trilhos", "Trens e metrô", "As linhas entregues a empresas privadas e as que ainda são públicas, desde 2019.", "amarelo");
  mancheteFalhas(corpo, t);
  if (t.operador) linhas8e9(corpo, t.operador);
  contasDaCptm(corpo, t);
  const comNota = notaDoRegulador(corpo, t);
  incidentes(corpo, t, comNota);
  notas(bloco(corpo), "Como contamos", t.notas, [
    { url: VIA_MOBILIDADE_8_9, veiculo: "ViaMobilidade, situação das linhas" },
    { url: INTERNET_ARCHIVE, veiculo: "Internet Archive" },
  ]);
}

function mancheteFalhas(corpo: HTMLElement, t: Trilhos): void {
  const est = (id: string) => t.curados.estatisticas?.find((e) => e.id === id);
  const conc = est("tvglobo-falhas-linhas-concedidas-1sem-2026"), l7 = est("tvglobo-falhas-linha-7-1sem-2026"), rede = est("tvglobo-falhas-rede-1sem-2026");
  if (!conc?.comparacao || !rede?.comparacao) return;
  const rc: Ref = { url: conc.fonte_url, nome: conc.veiculo }, rr: Ref = { url: rede.fonte_url, nome: rede.veiculo };
  manchete(corpo, {
    cor: "amarelo", foto: FOTOS.trensFalhas, pre: "Sob Tarcísio, as falhas nas linhas privatizadas de trem e metrô cresceram", num: [`${nf(Math.round((conc.valor / conc.comparacao.valor - 1) * 100))}%`, rc], pos: "em um ano",
    legenda: [
      "Foram ", [nf(conc.valor), rc], " no 1º semestre de 2026, contra ", [nf(conc.comparacao.valor), rc], " um ano antes, pela contagem da TV Globo.",
      ...(l7?.comparacao ? [" Na Linha 7, que Tarcísio entregou à TIC Trens em novembro de 2025, foram de ", [nf(l7.comparacao.valor), { url: l7.fonte_url, nome: l7.veiculo }] as Trecho, " para ", [nf(l7.valor), { url: l7.fonte_url, nome: l7.veiculo }] as Trecho, "."] : []),
      " Na rede inteira de trens e metrô, ", [nf(rede.valor), rr], ", contra ", [nf(rede.comparacao.valor), rr], ".",
    ],
  });
}

function linhas8e9(corpo: HTMLElement, op: Operador): void {
  const via: Ref = { url: VIA_MOBILIDADE_8_9, nome: "ViaMobilidade, situação das linhas" };
  const falhas = op.por_linha.reduce((acc, l) => acc + l.episodios, 0);

  const bc = bloco(corpo, 7);
  el("h3", {}, "Linhas 8 e 9: o que falhou", bc);
  trechos(el("p", { class: "texto" }, undefined, bc), ["Nos avisos da ViaMobilidade, pelo menos ", [plural(falhas, "falha", "falhas"), via], ` desde ${ponto(dataBR(op.periodo[0]))}`]);
  const fc = figura(bc, "Falhas por causa, linhas 8 e 9", "Causa dita pela ViaMobilidade. “Não informada”: a empresa não disse.", {
    cabecalho: ["Causa", "Falhas"], linhas: op.causas.map((c) => [c.rotulo, c.episodios]),
  });
  fc.legenda.remove();
  barrasH(fc.area, op.causas.map((c) => ({ rotulo: c.rotulo, valor: c.episodios, cor: cor("--marca-enfase") })));

  const bl = bloco(corpo, 5);
  el("h3", {}, "Todas as falhas", bl);
  const lista = [...op.episodios_lista].sort((a, b) => b.inicio.localeCompare(a.inicio));
  const abre = el("details", { class: "abre-lista" }, undefined, bl);
  el("summary", { class: "botao" }, `Ver as ${lista.length} falhas, da mais recente à mais antiga`, abre);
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

function contasDaCptm(corpo: HTMLElement, t: Trilhos): void {
  const cptm = t.curados.cptm_oficial;
  if (!cptm?.anos.length) return;
  const cab = bloco(corpo);
  el("h3", {}, "As contas da própria CPTM", cab);
  el("p", { class: "texto" }, "Vezes por ano em que a circulação parou totalmente em algum trecho das linhas da CPTM.", cab);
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
  const fc2 = figura(bloco(corpo, 7), `Paralisações totais nas linhas da CPTM, ${anos[0].ano} a ${anos[anos.length - 1].ano}`, "Contagem da própria CPTM.", {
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
  const box = el("div", { class: "destaque s5" }, undefined, corpo);
  box.style.marginTop = "0";
  const fonte = anos[anos.length - 1].fonte_url;
  const refCptm: Ref = { url: fonte, nome: "CPTM, Portal da Transparência" };
  for (const tx of cptm.texto) comDados(el("p", {}, undefined, box), tx, refCptm);
  const pf = el("p", { class: "nota" }, "Fonte: ", box);
  link(fonte, "CPTM, Portal da Transparência, planilhas de ocorrências notáveis", pf);
  pf.append(".");
}

/** Devolve true se desenhou: o bloco de incidentes encolhe para caber ao lado. */
function notaDoRegulador(corpo: HTMLElement, t: Trilhos): boolean {
  const iqs = t.curados.artesp_iqs;
  if (!iqs?.linhas.length) return false;
  const ano = iqs.linhas[0].ano;
  const ba = bloco(corpo, 5);
  el("h3", {}, "A nota do regulador", ba);
  el("p", {}, `A Artesp, agência que fiscaliza as concessões, dá a cada linha privada um índice de qualidade. 1,00 é o contrato cumprido.`, ba);
  const fi = figura(ba, `Índice de Qualidade dos Serviços, ${ano}`, "Linhas operadas por empresas privadas.", {
    cabecalho: ["Linha", "Índice"], linhas: iqs.linhas.map((l) => [nomeLinha(l.linha), nf(l.valor, 2)]),
  });
  fi.legenda.remove();
  barrasH(fi.area, iqs.linhas.map((l) => ({ rotulo: nomeLinha(l.linha), valor: l.valor, cor: cor("--marca-enfase") })), (v) => nf(v, 2));
  const pf = el("p", { class: "nota" }, undefined, ba);
  if (iqs.melhora) comDados(pf, `${iqs.melhora} `, { url: iqs.fonte_url, nome: "Artesp" });
  pf.append("Fonte: ");
  link(iqs.fonte_url, `Artesp, Relatório Anual de Atividades ${ano}`, pf);
  pf.append(".");
  return true;
}

function incidentes(corpo: HTMLElement, t: Trilhos, aoLado: boolean): void {
  // greve é luta de trabalhador e obra é programada: nenhuma das duas entra como incidente
  const incTrilhos = t.curados.itens.filter((i) => i.dominio === "trilhos" && i.tipo !== "greve" && i.tipo !== "obra");
  if (!incTrilhos.length) return;
  const bi = bloco(corpo, aoLado ? 7 : undefined);
  bi.id = "incidentes-trilhos";
  el("h3", {}, "Incidentes desde 2019", bi);
  el("p", { class: "nota" }, "Casos noticiados pela imprensa.", bi);
  const lst = el("ul", { class: "log" }, undefined, bi);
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
  ordenados.slice(0, INCIDENTES_INICIAIS).forEach(itemInc);
  if (ordenados.length > INCIDENTES_INICIAIS) {
    const b = el("button", { class: "botao", type: "button" }, `Mostrar os ${ordenados.length} incidentes`, bi);
    b.addEventListener("click", () => { ordenados.slice(INCIDENTES_INICIAIS).forEach(itemInc); b.remove(); });
  }
}
