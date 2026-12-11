// Endereços das fontes que o site cita por conta própria, fora dos JSON.
// Um lugar só: quando a página de uma fonte muda, troca aqui.
import type { Fonte } from "./tipos";

/** Mesmo endereço de observatorio/sources/operador_log.py (MOTIVA_8_9). */
export const VIA_MOBILIDADE_8_9 = "https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/";
export const METRO = "https://www.metro.sp.gov.br/";
export const INTERNET_ARCHIVE = "https://web.archive.org/";

/** Fontes do Método que não vêm de um JSON. */
export const FONTES_FIXAS: Fonte[] = [
  { url: "https://www.ssp.sp.gov.br/estatistica/violencia-contra-a-mulher", veiculo: "SSP-SP, violência contra a mulher" },
  { url: "https://infosiga.detran.sp.gov.br/#obitos", veiculo: "Infosiga, Detran-SP" },
  { url: "https://publicacoes.forumseguranca.org.br/items/bb542342-3cf8-47a5-a51d-a0eb911914b9", veiculo: "20º Anuário Brasileiro de Segurança Pública" },
  { url: "https://almapreta.com.br/sessao/cotidiano/brasil-aumento-casos-racismo-anuario-seguranca-publica/", veiculo: "Alma Preta, racismo e injúria racial em 2025" },
  { url: "https://www.metropoles.com/sao-paulo/sp-um-crime-contra-lgbts-a-cada-2h", veiculo: "Metrópoles, crimes contra pessoas LGBT" },
  { url: "https://www.cptm.sp.gov.br/", veiculo: "CPTM, Portal da Transparência" },
  { url: "https://www.artesp.sp.gov.br/", veiculo: "Artesp, relatórios anuais" },
];

/** Painéis oficiais das linhas, citados quando o plantão não diz quais leu. */
export const PAINEIS_OFICIAIS: Fonte[] = [
  { url: VIA_MOBILIDADE_8_9, veiculo: "ViaMobilidade, situação das Linhas 8 e 9" },
  { url: METRO, veiculo: "Metrô, situação das linhas" },
];
