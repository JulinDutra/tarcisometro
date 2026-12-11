// Abertura: dia do mandato, placa "Trilhos hoje" e os cartazes do carrossel.
import { carrossel } from "../carrossel";
import { refAto } from "../citacao";
import { secao } from "../dom";
import { nf } from "../formato";
import { FOTOS, fotoFundo } from "../fotos";
import { cartazSlide, irPara, type Cartaz } from "../pecas";
import type { Ato, Atos, Ref, Resumo, Seguranca, Trecho } from "../tipos";

const UM_DIA_MS = 86_400_000;

export function abertura(resumo: Resumo, atos: Atos, seg: Seguranca): void {
  const inicio = new Date(`${resumo.mandato_inicio}T00:00:00-03:00`);
  const dia = Math.floor((Date.now() - inicio.getTime()) / UM_DIA_MS) + 1;
  secao("dia-mandato").textContent = `Dia ${nf(dia)} do mandato`;
  irPara("#semana", secao("placa-mais").querySelector("a")!);
  fotoFundo(secao("placa"), FOTOS.trilhosHoje);

  const cartazes = [cartazPolicia(seg), ...cartazesDeAtos(atos)];
  const palco = secao("carrossel-palco");
  cartazes.forEach((c) => cartazSlide(palco, c));
  carrossel([{ id: "placa", nome: "Trilhos hoje" }, ...cartazes.map((c) => ({ id: c.id, nome: c.nome }))]);
}

function cartazPolicia(seg: Seguranca): Cartaz {
  const k = seg.kpis;
  const ssp: Ref = { url: seg.fontes[0].url, nome: "SSP-SP, estatísticas trimestrais" };
  return { id: "cartaz-policia", nome: "Polícia", etiqueta: "Polícia", cor: "rosa", foto: FOTOS.policia, pre: `Em ${k.ultimo_ano_completo}, a polícia de Tarcísio matou`, num: [nf(k.mortos_ultimo_ano), ssp], pos: "pessoas",
    legenda: ["Uma a cada ", [`${nf(k.horas_por_morte, 1)} horas`, ssp], `. ${seg.manchete_sub}`], carimbo: "Operação especial", mais: ["Mais sobre a polícia", "#seguranca"] };
}

/** Decisões em destaque: cada número vem do item, com a fonte do próprio item. Item que falta não vira cartaz. */
function cartazesDeAtos(atos: Atos): Cartaz[] {
  const cartazes: Cartaz[] = [];
  const ato = (id: string) => atos.itens.find((i) => i.id === id);
  const numDe = (i: Ato, r: RegExp): Ref | null => { const x = i.numeros.find((n) => r.test(n.rotulo)); return x ? refAto(i, x.fonte_url) : null; };
  const fonteDe = (i: Ato, r: RegExp): Ref | null => { const f = i.fontes.find((x) => r.test(x.url)); return f ? { url: f.url, nome: f.veiculo } : null; };

  const tr = ato("transferencia-linhas-11-12-13-trivia-trens-2026");
  const tr275 = tr && numDe(tr, /Linha 11/), tr90 = tr && numDe(tr, /Prazo/), trVolta = tr && fonteDe(tr, /retoma-operacao/);
  if (tr && tr275 && tr90) cartazes.push({
    id: "cartaz-trivia", nome: "Trens privatizados", etiqueta: "Trens e metrô", cor: "amarelo", foto: FOTOS.trivia, pre: "Linha 11 privatizada:", num: ["+275%", tr275], pos: "de ocorrências",
    legenda: ["Alta registrada pelo MP-SP enquanto a Trivia Trens dividia a operação com a CPTM. Dois dias depois de a Trivia assumir sozinha, um incêndio na Linha 12 levou a Artesp a devolver as linhas 11, 12 e 13 à CPTM por ", ["90 dias", tr90], ".",
      ...(trVolta ? [" A Trivia voltou às linhas 11 e 12 em ", ["26 nov.", trVolta] as Trecho, "."] : []),
      ...(tr.contraponto_url ? [" Tarcísio chamou a concessão de ", ["essencial para modernizar", refAto(tr, tr.contraponto_url)] as Trecho, " o serviço."] : [])],
    carimbo: "Devolvida em 2 dias", mais: ["Mais sobre a concessão", `#ato-${tr.id}`],
  });

  const ag = ato("reajuste-tarifa-sabesp-2027");
  const ag62 = ag && numDe(ag, /^Reajuste médio/), agReal = ag && numDe(ag, /acima do IPCA/), agConta = ag && numDe(ag, /Conta mensal/), agFundo = ag && numDe(ag, /Fausp/);
  if (ag && ag62 && agReal && agConta) cartazes.push({
    id: "cartaz-agua", nome: "Conta de água", etiqueta: "Água", cor: "azul", foto: FOTOS.agua, pre: "A conta da Sabesp sobe", num: ["6,2%", ag62], pos: "em janeiro de 2027",
    legenda: ["Inclui aumento real de ", ["1,5%", agReal], ", acima da inflação. Até 10 m³ por mês, a conta vai de ", ["R$ 75,39", agConta], " para ", ["R$ 80,05", agConta], ".",
      ...(ag.contraponto_url && agFundo ? [" Para segurar a alta da empresa privada, o governo Tarcísio pôs ", ["R$ 4 bilhões", agFundo] as Trecho, " de dinheiro público. Sem eles, admite o próprio governo, a conta subiria ", ["20,84%", refAto(ag, ag.contraponto_url)] as Trecho, "."] : [])],
    carimbo: "Reajuste aprovado", mais: ["Mais sobre a Sabesp", `#ato-${ag.id}`],
  });

  const ed = ato("pec-reducao-piso-educacao-30-25-2024");
  const ed25 = ed && numDe(ed, /^Novo piso/), ed30 = ed && numDe(ed, /^Piso anterior/), ed11 = ed && numDe(ed, /oposição/);
  if (ed && ed25 && ed30 && ed11) cartazes.push({
    id: "cartaz-educacao", nome: "Educação", etiqueta: "Educação", cor: "laranja", foto: FOTOS.educacao, pre: "O piso da educação caiu para", num: ["25%", ed25], pos: "da receita de impostos",
    legenda: ["Era ", ["30%", ed30], ". A Alesp aprovou a emenda do governador em novembro de 2024. Pela conta da oposição, até ", ["R$ 11,3 bilhões", ed11], " podem sair da educação.",
      ...(ed.contraponto_url ? [" ", ["O governo Tarcísio jura que não é corte", refAto(ed, ed.contraponto_url)] as Trecho, "."] : [])],
    carimbo: "Nota de corte", mais: ["Mais sobre a emenda", `#ato-${ed.id}`],
  });
  return cartazes;
}
