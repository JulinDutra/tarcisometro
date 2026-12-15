// Números e datas em pt-BR, sempre no fuso de São Paulo, qualquer que seja o fuso de quem lê.

export const nf = (v: number, casas = 0) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
export const MESES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."];
export const MESES_LONGOS = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
/** "de janeiro a setembro de 2026", ou "em 2026" quando o ano já fechou. */
export const periodoAte = (ano: number, meses: number) => (meses === 12 ? `em ${ano}` : `de janeiro a ${MESES_LONGOS[meses - 1]} de ${ano}`);
export const SEMANA = ["dom.", "seg.", "ter.", "qua.", "qui.", "sex.", "sáb."];

const UM_DIA_MS = 86_400_000;
const ANO_SP = Number(new Intl.DateTimeFormat("en", { timeZone: "America/Sao_Paulo", year: "numeric" }).format(new Date()));
const fmtDiaSP = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" });

/** Dia em São Paulo, AAAA-MM-DD, de hoje ou de n dias atrás. */
export const diaSP = (diasAtras = 0) => fmtDiaSP.format(new Date(Date.now() - diasAtras * UM_DIA_MS));

export function hora(iso: string): string {
  const h = iso.split("T")[1];
  if (!h) return "";
  const [hh, mm] = h.split(":");
  return `${Number(hh)}h${mm}`;
}

/** "3 dez." no ano corrente, "3 dez. 2024" nos outros. */
export function dataBR(iso: string, comHora = false): string {
  const [d, h] = iso.split("T");
  const [a, m, dia] = d.split("-").map(Number);
  let s = a === ANO_SP ? `${dia} ${MESES[m - 1]}` : `${dia} ${MESES[m - 1]} ${a}`;
  if (comHora && h) s += `, ${hora(iso)}`;
  return s;
}

export function mesBR(iso: string, precisao: string): string {
  if (precisao !== "mes") return dataBR(iso);
  const [a, m] = iso.split("-").map(Number);
  return a === ANO_SP ? MESES[m - 1] : `${MESES[m - 1]} ${a}`;
}

export function quando(iso: string): string {
  const dia = iso.slice(0, 10);
  const h = hora(iso);
  if (dia === diaSP(0)) return h ? `hoje, ${h}` : "hoje";
  if (dia === diaSP(1)) return h ? `ontem, ${h}` : "ontem";
  return dataBR(iso, Boolean(h));
}

export const ateDia = (iso: string) => (iso.slice(0, 10) === diaSP(0) ? "até hoje" : `até ${dataBR(iso)}`);

export const plural = (n: number, um: string, varios: string) => `${nf(n)} ${n === 1 ? um : varios}`;

/** Fecha a frase com ponto, sem dobrar o ponto da abreviação ("1 dez."). */
export const ponto = (s: string) => (s.endsWith(".") ? s : `${s}.`);

export const inicialMaiuscula = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

/** "a, b e c". */
export function emLista(partes: string[]): string {
  return partes.length > 1 ? `${partes.slice(0, -1).join(", ")} e ${partes[partes.length - 1]}` : partes[0] ?? "";
}
