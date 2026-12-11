// Peças de DOM sem regra de negócio: criar elemento, achar seção, link para fora.

type Attrs = Record<string, string | number>;

const NS = "http://www.w3.org/2000/svg";

export function el<K extends keyof HTMLElementTagNameMap>(tag: K, attrs: Attrs = {}, text?: string, parent?: Element): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  if (text !== undefined) e.textContent = text;
  if (parent) parent.appendChild(e);
  return e;
}

export function svgEl<K extends keyof SVGElementTagNameMap>(tag: K, attrs: Attrs = {}, parent?: Element): SVGElementTagNameMap[K] {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, String(v));
  if (parent) parent.appendChild(e);
  return e;
}

/** Elemento que o index.html tem de ter. Falta dele é erro de montagem, não de dado. */
export function secao(id: string): HTMLElement {
  const s = document.getElementById(id);
  if (!s) throw new Error(id);
  return s;
}

/** Link que abre a fonte em outra aba. */
export const link = (href: string, texto: string, parent: Element, attrs: Record<string, string> = {}) =>
  el("a", { href, rel: "noopener", target: "_blank", ...attrs }, texto, parent);

/** Cor de uma variável do CSS. */
export const cor = (variavel: string) => `var(${variavel})`;

/** Mesma largura de corte do styles.css. */
export const CELULAR_MQ = "(max-width: 760px)";
