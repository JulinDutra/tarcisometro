// Identidade das linhas de trem e metrô: número, nome, cor e empresa.
import { el } from "./dom";

const COR_LINHA: Record<string, string> = {
  "1": "#0455A1", "2": "#007E5E", "3": "#EE372F", "4": "#FFD400", "5": "#9B3894", "6": "#F58220", "7": "#CA016B", "8": "#97A098",
  "9": "#01A9A7", "10": "#049FC3", "11": "#F68368", "12": "#133C8D", "13": "#00B352", "15": "#9E9E9E", "17": "#B8860B",
};
/** Linhas de cor clara, que pedem número em preto. */
const TEXTO_PRETO = new Set(["4", "6", "8", "11", "15"]);

export const NOME_LINHA: Record<string, string> = {
  "1": "Azul", "2": "Verde", "3": "Vermelha", "4": "Amarela", "5": "Lilás", "6": "Laranja", "7": "Rubi", "8": "Diamante", "9": "Esmeralda",
  "10": "Turquesa", "11": "Coral", "12": "Safira", "13": "Jade", "15": "Prata", "17": "Ouro",
};

// linhas que estão (ou estavam) sob a mesma empresa
const GRUPO_EMPRESA: Record<string, string> = {
  "1": "metro", "2": "metro", "3": "metro", "15": "metro", "17": "metro", "8": "via89", "9": "via89", "11": "trivia", "12": "trivia", "13": "trivia",
};

export const ROTULO_GRAVIDADE: Record<string, string> = {
  interrupcao: "circulação interrompida", lentidao: "velocidade reduzida", intervalos: "maiores intervalos", outra: "operação alterada",
};

export const corDaLinha = (l: string) => COR_LINHA[l] ?? "#000";

export const nomeLinha = (l: string) => `Linha ${l}${NOME_LINHA[l] ? `-${NOME_LINHA[l]}` : ""}`;

export const mesmaEmpresa = (ls: string[]) => new Set(ls.map((l) => GRUPO_EMPRESA[l] ?? l)).size <= 1;

/** "Linha 9-Esmeralda" ou "Linhas 8, 9 e 11". */
export function linhasTxt(entrada: string[]): string {
  const ls = [...entrada].sort((a, b) => Number(a) - Number(b));
  if (!ls.length) return "";
  if (ls.length === 1) return nomeLinha(ls[0]);
  return `Linhas ${ls.slice(0, -1).join(", ")} e ${ls[ls.length - 1]}`;
}

/** Quadrado com o número da linha na cor dela. */
export function selo(linha: string, parent: Element): HTMLElement {
  const s = el("span", { class: "selo", "aria-hidden": "true" }, linha, parent);
  s.style.background = corDaLinha(linha);
  if (TEXTO_PRETO.has(linha)) s.style.color = "#000";
  return s;
}
