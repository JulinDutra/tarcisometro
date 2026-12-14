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

/** O último ano completo contra 2019 a 2022: as mortes e, para cada 100 assassinatos, quantas foram da polícia. */
function cartazesMortes(s: Seguranca, ssp: Ref): Slide[] {
  const antes = s.serie_anual.filter((a) => a.completo && a.ano >= 2019 && a.ano <= 2022);
  const ult = [...s.serie_anual].reverse().find((a) => a.completo);
  if (!antes.length || !ult || ult.ano < ANO_POSSE) return [];
  const soma = (k: "mortos" | "vitimas_homicidio") => antes.reduce((acc, a) => acc + a[k], 0);
  const media = soma("mortos") / antes.length;
  const pct = Math.round((ult.mortos / media - 1) * 100);
  return [{
    nome: "Mortes pela polícia", cor: "rosa", foto: FOTOS.choque, pre: `Mortes pela polícia em ${ult.ano}:`, num: [`${pct >= 0 ? "+" : "−"}${nf(Math.abs(pct))}%`, ssp],
    pos: "em relação à média de antes do mandato",
    legenda: ["De 2019 a 2022, a média foi de ", [`${nf(Math.round(media))} mortes`, ssp], " por ano."],
  }, {
    nome: "Para cada 100 assassinatos", cor: "rosa", foto: FOTOS.segurancaRazao, pre: `Para cada 100 pessoas assassinadas (homicídio doloso) em ${ult.ano}, a polícia de Tarcísio matou outras`,
    num: [nf(Math.round((ult.mortos / ult.vitimas_homicidio) * 100)), ssp], pos: "pessoas",
    legenda: ["De 2019 a 2022, foram ", [`${nf(Math.round((soma("mortos") / soma("vitimas_homicidio")) * 100))} para cada 100`, ssp], "."],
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
