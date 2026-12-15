// Segurança pública: quem a polícia de Tarcísio matou, pelas contas da SSP do próprio governo.
import { chaveLegenda, colunas, figura } from "../charts";
import { FOTOS } from "../fotos";
import { MESES, MESES_LONGOS, nf } from "../formato";
import { ANO_POSSE, bloco, capitulo, carrosselDoCapitulo, corDoGoverno, legendaGovernos, notas, type Slide } from "../pecas";
import type { Ano, Ref, Seguranca } from "../tipos";

export function capSeguranca(s: Seguranca): void {
  const corpo = capitulo("seguranca", "titulo-seguranca", "Segurança pública", "Quem a polícia de Tarcísio matou, pelas contas da Secretaria da Segurança Pública do próprio governo.", "rosa");
  const sspTri: Ref = { url: s.fontes[0].url, nome: s.fontes[0].nome ?? "SSP-SP" };
  // o carrossel e, embaixo, os dois gráficos na mesma linha
  carrosselDoCapitulo(corpo, "seguranca", "Segurança pública", cartazesMortes(s, sspTri));
  mortesPorAno(corpo, s.serie_anual);
  mortesPorAssassinato(corpo, s.serie_anual.filter((a) => a.completo));
  notas(bloco(corpo), "Como contamos", s.notas, s.fontes.map((f) => ({ ...f, veiculo: f.veiculo ?? f.nome ?? f.url })));
}

/** As mortes do mandato por trimestre contra os quatro anos antes, e as do último trimestre contra os mesmos meses de 2019 a 2022. */
function cartazesMortes(s: Seguranca, ssp: Ref): Slide[] {
  const j = s.janela, agora = j.anos.find((a) => a.ano === j.ano), ultAntes = j.anos.find((a) => a.ano === ANO_POSSE - 1);
  const antes = j.anos.filter((a) => a.ano >= 2019 && a.ano < ANO_POSSE);
  if (antes.length !== ANO_POSSE - 2019 || !agora || !ultAntes || j.ano < ANO_POSSE) return [];
  const c = s.comparacao_baseline, mand = s.kpis.mortos_mandato;
  const mediaTri = Math.round(antes.reduce((acc, a) => acc + a.mortos_ultimo_tri, 0) / antes.length);
  const meses = `${MESES_LONGOS[j.meses - 3]} a ${MESES_LONGOS[j.meses - 1]} de ${j.ano}`;
  return [{
    nome: "Mortes no mandato", cor: "rosa", foto: FOTOS.choque, pre: "A polícia de Tarcísio matou", num: [nf(mand), ssp],
    pos: `pessoas de janeiro de ${ANO_POSSE} a ${MESES_LONGOS[j.meses - 1]} de ${j.ano}`,
    legenda: ["São ", [nf(Math.round(c.taxa_a)), ssp], " por trimestre, em média. Nos quatro anos antes dele, de 2019 a 2022, foram ", [nf(Math.round(c.taxa_b)), ssp], "."],
  }, {
    nome: "Último trimestre", cor: "rosa", foto: FOTOS.segurancaRazao, pre: "Em três meses, a polícia de Tarcísio matou", num: [nf(agora.mortos_ultimo_tri), ssp],
    pos: `pessoas, de ${meses}`,
    legenda: ["Nos mesmos três meses de 2019 a 2022, a média foi de ", [nf(mediaTri), ssp], ". Em ", String(ultAntes.ano), ", o último ano antes de Tarcísio, foram ", [nf(ultAntes.mortos_ultimo_tri), ssp], "."],
  }];
}

function mortesPorAno(corpo: HTMLElement, anos: Ano[]): void {
  const menor = anos.filter((a) => a.completo).reduce((a, b) => (b.mortos < a.mortos ? b : a));
  const parcial = anos.find((a) => !a.completo);
  const periodoParcial = parcial ? `jan. a ${MESES[parcial.trimestres * 3 - 1]}` : "";
  const f1 = figura(bloco(corpo, 7), "Mortes pela polícia por ano, estado de São Paulo", "PM e Polícia Civil, em serviço e de folga",
    { cabecalho: ["Ano", "Mortos", "PM em serviço", "PM de folga", "Polícia Civil", "Governo"], linhas: anos.map((a) => [a.completo ? a.ano : `${a.ano} (${periodoParcial})`, a.mortos, a.pm_servico, a.pm_folga, a.pc, a.governo]) },
    parcial ? `A SSP publicou os números de ${parcial.ano} até ${MESES_LONGOS[parcial.trimestres * 3 - 1]}.` : undefined);
  legendaGovernos(f1.legenda);
  if (parcial) {
    chaveLegenda(f1.legenda, `${parcial.ano}, ${periodoParcial}`, "transparent", true);
    f1.legenda.lastElementChild?.querySelector(".chave")?.classList.add("vazada");
  }
  colunas(f1.area, anos.map((a) => ({
    rotulo: String(a.ano),
    valor: a.mortos,
    cor: corDoGoverno(a.ano),
    contorno: !a.completo,
    rotuloDireto: a === menor ? nf(a.mortos) : undefined,
    titulo: `${a.ano}${a.completo ? "" : `, ${periodoParcial}`}, ${a.governo}`,
    dica: [{ rotulo: "Mortos", valor: nf(a.mortos) }, { rotulo: "PM em serviço", valor: nf(a.pm_servico) }, { rotulo: "PM de folga", valor: nf(a.pm_folga) }, { rotulo: "Polícia Civil", valor: nf(a.pc) }],
  })), { altura: 300 });
}

/** Mortes pela polícia para cada 100 vítimas de assassinato, só anos completos. */
function mortesPorAssassinato(corpo: HTMLElement, completos: Ano[]): void {
  const razao = (a: Ano) => Math.round((a.mortos / a.vitimas_homicidio) * 1000) / 10;
  const menorRazao = completos.reduce((a, b) => (razao(b) < razao(a) ? b : a));
  const f2 = figura(bloco(corpo, 5), "Mortes pela polícia para cada 100 pessoas assassinadas", "Estado de São Paulo, por ano",
    { cabecalho: ["Ano", "Mortes pela polícia", "Vítimas de assassinato", "Mortes pela polícia para cada 100 assassinatos"],
      linhas: completos.map((a) => [a.ano, a.mortos, a.vitimas_homicidio, nf(razao(a), 1)]) },
    "Os assassinatos (homicídios dolosos) não incluem as mortes pela polícia, que a SSP conta à parte.");
  legendaGovernos(f2.legenda);
  colunas(f2.area, completos.map((a) => ({
    rotulo: String(a.ano),
    valor: razao(a),
    cor: corDoGoverno(a.ano),
    rotuloDireto: a === menorRazao ? nf(razao(a), 1) : undefined,
    titulo: `${a.ano}, ${a.governo}`,
    dica: [{ rotulo: "Para cada 100 assassinatos", valor: nf(razao(a), 1) }, { rotulo: "Mortes pela polícia", valor: nf(a.mortos) }, { rotulo: "Vítimas de assassinato", valor: nf(a.vitimas_homicidio) }],
  })), { altura: 300, fmt: (v) => nf(v, 0) });
}
