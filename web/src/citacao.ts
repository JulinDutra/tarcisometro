// Número citado é link para a fonte, e o nome da fonte aparece ao passar o mouse.
import { el } from "./dom";
import { MESES_LONGOS } from "./formato";
import type { Ato, Ref, Trecho } from "./tipos";

export function dado(valor: string, ref: Ref, parent?: Element): HTMLAnchorElement {
  const a = el("a", { class: "dado", href: ref.url, rel: "noopener", target: "_blank" }, valor, parent);
  el("span", { class: "dado-fonte" }, `Fonte: ${ref.nome}`, a);
  return a;
}

/** Puxa a etiqueta da fonte para dentro da tela quando ela passaria da borda direita. */
function ajustarFonte(e: Event): void {
  const a = e.target instanceof Element ? e.target.closest(".dado") : null;
  const f = a?.querySelector<HTMLElement>(".dado-fonte");
  if (!f) return;
  f.style.removeProperty("--dx");
  const r = f.getBoundingClientRect();
  const sobra = r.right - (document.documentElement.clientWidth - 8);
  if (sobra > 0) f.style.setProperty("--dx", `${-Math.min(sobra, Math.max(0, r.left - 8))}px`);
}

/** Liga o ajuste da etiqueta para a página toda. Devolve a função que desliga. */
export function ligarAjusteDaFonte(alvo: Document = document): () => void {
  alvo.addEventListener("pointerover", ajustarFonte);
  alvo.addEventListener("focusin", ajustarFonte);
  return () => {
    alvo.removeEventListener("pointerover", ajustarFonte);
    alvo.removeEventListener("focusin", ajustarFonte);
  };
}

export function trechos(parent: Element, partes: Trecho[]): Element {
  for (const t of partes) if (typeof t === "string") parent.append(t); else dado(t[0], t[1], parent);
  return parent;
}

const NUM = /(?:R\$\s?)?\d+(?:[.,]\d+)*(?:\s?%|\s?m³|\s(?:mil|milhões|milhão|bilhões|bilhão)\b)?/g;
const DIA_DO_MES = new RegExp(`^\\s?de (${MESES_LONGOS.join("|")})`, "i");

/** Escreve o texto com cada número virando link para a fonte. Ano, dia do mês e número de linha ficam como texto. */
export function comDados(parent: Element, texto: string, ref: Ref | ((token: string) => Ref | null)): Element {
  let i = 0;
  for (const m of texto.matchAll(NUM)) {
    const ini = m.index ?? 0, fim = ini + m[0].length;
    const antes = texto.slice(Math.max(0, ini - 16), ini), depois = texto.slice(fim, fim + 16);
    if (/^(19|20)\d\d$/.test(m[0]) || (m[0] === "100" && /cada $/.test(antes)) || depois.startsWith("º") || DIA_DO_MES.test(depois)
      || /linhas?\s\(?[\d,\se]*$/i.test(texto.slice(Math.max(0, ini - 40), ini))) continue;
    const r = typeof ref === "function" ? ref(m[0]) : ref;
    if (!r) continue;
    parent.append(texto.slice(i, ini));
    dado(m[0], r, parent);
    i = fim;
  }
  parent.append(texto.slice(i));
  return parent;
}

const hostDe = (url: string) => { try { return new URL(url).hostname.replace(/^www\./, ""); } catch { return url; } };

/** Fonte de um endereço citado numa decisão: o veículo da lista do item, ou o domínio. */
export const refAto = (i: Ato, url: string): Ref => ({ url, nome: i.fontes.find((f) => f.url === url)?.veiculo ?? hostDe(url) });

function valorDe(t: string): number {
  const m = t.replace(/R\$\s?/, "").match(/\d+(?:[.,]\d+)*/);
  if (!m) return NaN;
  const v = Number(m[0].replace(/\./g, "").replace(",", "."));
  return /\smil\b/.test(t) ? v * 1000 : v;
}

/** Número no texto de uma decisão: a fonte do próprio número, se ele estiver na lista; senão a primeira fonte do item. */
export function fontesDoAto(i: Ato): (t: string) => Ref | null {
  const primeira = i.fontes[0] ? { url: i.fontes[0].url, nome: i.fontes[0].veiculo } : null;
  return (t) => {
    const v = valorDe(t);
    const n = i.numeros.find((x) => Math.abs(x.valor - v) < 1e-9);
    return n ? refAto(i, n.fonte_url) : primeira;
  };
}
