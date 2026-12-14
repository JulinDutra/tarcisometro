// Método: como comparamos, as fontes lidas e os limites dos dados.
import { el, link } from "../dom";
import { FONTES_FIXAS, PAINEIS_OFICIAIS } from "../fontes";
import { capitulo } from "../pecas";
import type { Fonte, FonteAtiva, Plantao, Seguranca } from "../tipos";

/** Tipo de uma fonte do plantão. JSON antigo não traz o campo: deduz pelo nome e pelo endereço. */
const tipoDe = (f: FonteAtiva) =>
  f.tipo ?? (f.nome.startsWith("Google Notícias") ? "busca" : /rss|feed/i.test(f.url) ? "imprensa" : "oficial");

export function capMetodo(s: Seguranca, p: Plantao | null): void {
  const corpo = capitulo("metodo", "titulo-metodo", "Método", "", "");
  const lista = (titulo: string, itens: (string | Fonte)[], span: 4 | 5 | 6) => {
    const b = el("div", { class: `metodo-col s${span}` }, undefined, corpo);
    el("h3", {}, titulo, b);
    const ul = el("ul", {}, undefined, b);
    for (const i of itens) {
      const li = el("li", {}, undefined, ul);
      if (typeof i === "string") li.textContent = i; else link(i.url, i.veiculo, li);
    }
  };
  lista("Como comparamos", [
    "Por taxa, contra 2019–2022, os quatro anos antes do mandato.",
    "Uma notícia entra na contagem de falhas quando duas fontes a confirmam ou quando o operador registra a falha.",
    "Pessoa na via e atropelamento aparecem na lista dos 7 dias, mas não entram na contagem de falhas. Notícia que não diz a linha também não entra.",
    "Tarcísio escolhe o secretário da Segurança e o comando da polícia, e decide o que privatizar. As mortes pela polícia e as falhas nos trens do mandato dele são cobradas dele.",
  ], 4);
  lista("Fontes", fontesLidas(s, p), 4);
  lista("Limites", [
    "O histórico das linhas 8 e 9 começa em maio de 2025 e não cobre todos os dias.",
    "Só a CPTM publica uma contagem anual de paralisações desde 2019. O Metrô e as empresas privadas não publicam nada comparável.",
    "Alagamentos entram na lista dos últimos 7 dias, mas a drenagem urbana é, na maior parte, responsabilidade das prefeituras.",
    "Em janeiro de 2023, a SSP passou a contar os feminicídios por outro sistema. A comparação com os anos anteriores atravessa essa troca.",
    "A SSP não publica, mês a mês, os casos de racismo nem os crimes contra pessoas LGBT. Para pessoas LGBT, os números de 2026 são as denúncias ao Disque 100, do governo federal, que não são boletins de ocorrência, e as mortes violentas contadas pelo Grupo Gay da Bahia.",
  ], 4);
}

function fontesLidas(s: Seguranca, p: Plantao | null): (string | Fonte)[] {
  const ativas = (p?.fontes_ativas ?? []).filter((f) => f.ok);
  const oficiais = ativas.filter((f) => tipoDe(f) === "oficial");
  const fontes: (string | Fonte)[] = [
    ...s.fontes.map((f) => ({ url: f.url, veiculo: f.nome ?? f.veiculo })),
    ...FONTES_FIXAS,
    ...(oficiais.length ? oficiais.map((f) => ({ url: f.url, veiculo: f.nome })) : PAINEIS_OFICIAIS),
  ];
  const imprensa = [...new Set(ativas.filter((f) => tipoDe(f) === "imprensa").map((f) => f.nome))];
  if (ativas.some((f) => tipoDe(f) === "busca")) imprensa.push("Google Notícias");
  if (imprensa.length) fontes.push(`Imprensa: ${imprensa.join(", ")}.`);
  return fontes;
}
