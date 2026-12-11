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
  { url: "https://adiadorim.org/noticias/2026/09/sp-tarcisio-e-haddad-nao-apresentam-propostas-especificas-para-lgbtqia/", veiculo: "Agência Diadorim, denúncias ao Disque 100" },
  { url: "https://www.cptm.sp.gov.br/", veiculo: "CPTM, Portal da Transparência" },
  { url: "https://www.artesp.sp.gov.br/", veiculo: "Artesp, relatórios anuais" },
];

/** Painéis oficiais das linhas, citados quando o plantão não diz quais leu. */
export const PAINEIS_OFICIAIS: Fonte[] = [
  { url: VIA_MOBILIDADE_8_9, veiculo: "ViaMobilidade, situação das Linhas 8 e 9" },
  { url: METRO, veiculo: "Metrô, situação das linhas" },
];
