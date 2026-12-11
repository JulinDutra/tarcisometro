// Carga dos JSON. No site publicado não há API: só os JSON estáticos, refeitos a cada coleta.
import type { LinhaAgora, Plantao } from "./tipos";

export const COM_API = import.meta.env.VITE_SEM_API !== "1";

const PRAZO_MS = 15_000;
const DADOS = `${import.meta.env.BASE_URL}data/`;

/** Toda busca tem prazo: rede parada não deixa a página esperando para sempre. */
function buscar(url: string): Promise<Response> {
  const signal = "timeout" in AbortSignal ? AbortSignal.timeout(PRAZO_MS) : undefined;
  return fetch(url, { cache: "no-cache", signal });
}

export async function carregar<T>(nome: string): Promise<T> {
  const r = await buscar(`${DADOS}${nome}.json`);
  if (!r.ok) throw new Error(`${nome}.json: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}

/** Plantão: a API quando houver, senão o JSON estático. Null se nenhum responder. */
export async function carregarPlantao(): Promise<Plantao | null> {
  const urls = [`${DADOS}plantao.json`];
  if (COM_API) urls.unshift("/api/plantao");
  for (const url of urls) {
    try {
      const r = await buscar(url);
      if (r.ok && (r.headers.get("content-type") ?? "").includes("json")) return (await r.json()) as Plantao;
    } catch { /* tenta a próxima */ }
  }
  return null;
}

/** Situação das linhas do Metrô agora, pela API local. Lista vazia sem API ou com erro. */
export async function carregarAgora(): Promise<LinhaAgora[]> {
  if (!COM_API) return [];
  try {
    const r = await buscar("/api/agora");
    if (!r.ok) return [];
    const d = (await r.json()) as { linhas?: LinhaAgora[] };
    return d.linhas ?? [];
  } catch {
    return [];
  }
}
