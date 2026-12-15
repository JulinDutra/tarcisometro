// Abertura: dia do mandato, placa "Trilhos hoje" e os cartazes do carrossel.
import { carrossel } from "../carrossel";
import { refAto } from "../citacao";
import { secao } from "../dom";
import { nf, periodoAte } from "../formato";
import { FOTOS, fotoFundo } from "../fotos";
import { ANO_POSSE, cartazSlide, irPara, type Cartaz } from "../pecas";
import type { Ato, Atos, Ref, Resumo, Seguranca, Trecho } from "../tipos";

const UM_DIA_MS = 86_400_000;

export function abertura(resumo: Resumo, atos: Atos, seg: Seguranca): void {
  const inicio = new Date(`${resumo.mandato_inicio}T00:00:00-03:00`);
  const dia = Math.floor((Date.now() - inicio.getTime()) / UM_DIA_MS) + 1;
  secao("dia-mandato").textContent = `Dia ${nf(dia)} do mandato`;
  irPara("#semana", secao("placa-mais").querySelector("a")!);
  fotoFundo(secao("placa"), FOTOS.trilhosHoje);

  const pol = cartazPolicia(seg);
  const cartazes = [...(pol ? [pol] : []), ...cartazesDeAtos(atos)];
  const palco = secao("carrossel-palco");
  cartazes.forEach((c) => cartazSlide(palco, c));
  carrossel(secao("carrossel"), [{ id: "placa", nome: "Trilhos hoje" }, ...cartazes.map((c) => ({ id: c.id, nome: c.nome }))]);
}

/** Nos meses mais recentes que a SSP publicou, mortes pela polícia para cada 100 assassinatos, contra os mesmos meses de 2019 a 2022. */
function cartazPolicia(seg: Seguranca): Cartaz | null {
  const j = seg.janela;
  const agora = j.anos.find((a) => a.ano === j.ano);
  const antes = j.anos.filter((a) => a.ano >= 2019 && a.ano < ANO_POSSE);
  if (!agora?.vitimas_homicidio || antes.length !== ANO_POSSE - 2019 || antes.some((a) => !a.vitimas_homicidio)) return null;
  const soma = (k: "mortos" | "vitimas_homicidio") => antes.reduce((acc, a) => acc + (a[k] ?? 0), 0);
  const ssp: Ref = { url: seg.fontes[0].url, nome: "SSP-SP, estatísticas trimestrais" };
  const sspMensal: Ref = { url: seg.fontes[1].url, nome: "SSP-SP, ocorrências mensais" };
  const quedaHom = Math.round((1 - agora.vitimas_homicidio / (soma("vitimas_homicidio") / antes.length)) * 100);
  const policiaNaoCaiu = agora.mortos >= soma("mortos") / antes.length;
  return { id: "cartaz-policia", nome: "Polícia", etiqueta: "Polícia", cor: "rosa", foto: FOTOS.policia,
    pre: "A polícia de Tarcísio matou",
    num: [nf(Math.round((agora.mortos / agora.vitimas_homicidio) * 100)), ssp],
    pos: `pessoas para cada 100 assassinadas (homicídio doloso) ${periodoAte(j.ano, j.meses)}`,
    legenda: ["Nos mesmos meses de 2019 a 2022, foram ", [`${nf(Math.round((soma("mortos") / soma("vitimas_homicidio")) * 100))} para cada 100`, ssp], ".",
      ...(quedaHom > 0 && policiaNaoCaiu ? [" Os assassinatos caíram ", [`${nf(quedaHom)}%`, sspMensal] as Trecho, " em relação à média daqueles anos. As mortes pela polícia, não."] : [])],
    carimbo: "Operação especial", mais: ["Mais sobre a polícia", "#seguranca"] };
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
  const ag62 = ag && numDe(ag, /^Reajuste médio/), agReal = ag && numDe(ag, /acima do IPCA/);
  if (ag && ag62 && agReal) cartazes.push({
    id: "cartaz-agua", nome: "Conta de água", etiqueta: "Água", cor: "azul", foto: FOTOS.agua, pre: "A conta da Sabesp sobe", num: ["6,2%", ag62], pos: "em janeiro de 2027",
    legenda: ["A Arsesp, agência do governo Tarcísio, aprovou aumento real de ", ["1,5%", agReal], ", acima da inflação."],
    carimbo: "Reajuste aprovado", mais: ["Mais sobre a Sabesp", `#ato-${ag.id}`],
  });

  const pq = ato("pl-928-2026-extincao-fundos-institutos-pesquisa");
  const pq15 = pq && numDe(pq, /institutos de pesquisa/), pq43 = pq && numDe(pq, /^Fundos a extinguir/);
  if (pq && pq15 && pq43) cartazes.push({
    id: "cartaz-pesquisa", nome: "Pesquisa", etiqueta: "Ciência", cor: "laranja", foto: FOTOS.pesquisa, pre: "Tarcísio quer extinguir", num: ["15 fundos", pq15], pos: "de institutos de pesquisa, como Butantan, Adolfo Lutz e Pasteur",
    legenda: ["Estão entre os ", ["43", pq43], " fundos de um projeto que ele mandou à Alesp em 16 nov., com pedido de urgência. As sobras iriam para aposentadorias. A Academia Brasileira de Ciências e a SBPC pediram a retirada do projeto.",
      ...(pq.contraponto_url ? [" O secretário da Casa Civil, Nerylson Lima, diz que ", ["“não é uma medida de corte fiscal”", refAto(pq, pq.contraponto_url)] as Trecho, "."] : [])],
    carimbo: "Urgência", mais: ["Mais sobre o projeto", `#ato-${pq.id}`],
  });
  return cartazes;
}
