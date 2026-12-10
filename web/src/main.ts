import "./styles.css";
import { barrasH, chaveLegenda, colunas, el, figura, linhas, type Coluna } from "./charts";

/* ------------------------------------------------------------------ tipos dos JSON */
interface Contador { id: string; valor: number | null; rotulo: string; detalhe: string }
interface Resumo { gerado_em: string; mandato_inicio: string; dias_de_mandato: number; contadores: Contador[] }

interface Episodio { linha: string; inicio: string; duracao_min: number; gravidade: string; causa: string; hora_pico: boolean; descricao: string; fonte_url: string }
interface PorLinha { linha: string; nome: string; episodios: number; dias_cobertos: number; por_30_dias: number; horas_afetadas: number; interrupcoes: number; na_hora_de_pico: number }
interface Mensal { linha: string; mes: string; dias_cobertos: number; episodios: number; por_30_dias: number | null }
interface Fonte { url: string; veiculo: string; titulo?: string; publicado?: string }
interface Incidente {
  id: string; data: string; hora_inicio: string; duracao_min: number | null; dominio: string; linhas: string[]; operador: string;
  tipo: string; titulo: string; resumo: string; afetados: number | null; afetados_descricao: string; feridos: number | null;
  mortos: number | null; resposta_oficial: string; fontes: Fonte[]; confianca: string
}
interface CptmAno { ano: number; total: number; internas: number | null; obs: string | null; linhas: string[]; completo: boolean; ate: string; fonte_url: string }
interface Operador {
  recorde_dias_sem_falha: { dias: number; de: string; ate: string } | null;
  fonte: string; linhas_cobertas: string[]; periodo: [string, string]; dias_cobertos: number; episodios: number;
  a_cada_dias: number; dias_desde_ultima_falha: number | null;
  ultima_falha: { momento: string; linha: string; descricao: string } | null;
  duracao_mediana_min: number; horas_afetadas: number; pct_hora_pico: number;
  por_linha: PorLinha[]; mensal: Mensal[]; causas: { causa: string; rotulo: string; episodios: number }[];
  episodios_lista: Episodio[];
}
interface Trilhos {
  manchete: string; manchete_sub: string; notas: string[];
  operador: Operador | null;
  curados: {
    itens: Incidente[];
    cptm_oficial?: { anos: CptmAno[]; texto: string[] } | null;
    artesp_iqs?: { linhas: { linha: string; valor: number; ano: number }[]; fonte_url: string; melhora: string | null } | null;
  };
}
interface Ano { ano: number; mortos: number; pm_servico: number; pm_folga: number; pc: number; vitimas_homicidio: number; mortos_por_100_homicidios: number; completo: boolean; trimestres: number; governo: string }
interface Seguranca {
  titulo: string; manchete: string; manchete_sub: string; texto: string[]; notas: string[]; fontes: (Fonte & { nome?: string })[];
  comparacao_baseline: { texto: string; ic95: [number, number]; veredito: string; razao: number; periodo_a: string; periodo_b: string };
  kpis: { ultimo_ano_completo: number; mortos_ultimo_ano: number; horas_por_morte: number; variacao_vs_base_pct: number; mortos_mandato: number; ultimo_trimestre: string };
  serie_anual: Ano[];
  baixada: { texto: string; participacao_base_pct: number; serie: { periodo: string; mortos: number; estado: number; participacao_pct: number }[] };
}
interface Numero { rotulo: string; valor: number; unidade: string; fonte_url: string }
interface Ato {
  id: string; data: string; data_precisao: string; titulo: string; categoria: string; categoria_rotulo: string; tipo: string; tipo_rotulo: string;
  resumo: string; impacto: string; numeros: Numero[]; contraponto: string; contraponto_url: string; status: string; fontes: Fonte[]; confianca: string
}
interface Atos { titulo: string; manchete: string; manchete_sub: string; por_categoria: { categoria: string; rotulo: string; atos: number }[]; itens: Ato[]; notas: string[] }

interface FontePlantao { veiculo: string; url: string; publicado: string }
interface Ocorrencia { id: string; momento: string; dominio: string; linhas: string[]; operador: string | null; titulo: string; tipo: string; confirmada: boolean; origem: string; fontes: FontePlantao[] }
interface StatusLinha { linha: string; nome: string; operador: string; situacao: string; normal: boolean; mensagem: string | null; lido_em: string; fonte_url: string }
interface Plantao {
  atualizado: string;
  contador: {
    dias_sem_falha: number | null;
    ultima: { momento: string; linhas: string[]; titulo: string; fonte: string; url: string; origem: string } | null;
    falhas_hoje: number; falhas_7d: number; por_linha_7d: { linha: string; falhas: number }[];
  };
  status: StatusLinha[];
  ocorrencias: Ocorrencia[];
  fontes_ativas: { nome: string; url: string; ok: boolean; tipo?: "oficial" | "busca" | "imprensa"; lido_em: string; erro: string | null }[];
}

/* ------------------------------------------------------------------ formatação pt-BR */
const nf = (v: number, casas = 0) => v.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
const MESES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."];
const MESES_CURTOS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const SEMANA = ["dom.", "seg.", "ter.", "qua.", "qui.", "sex.", "sáb."];
function dataBR(iso: string, comHora = false): string {
  const [d, h] = iso.split("T");
  const [a, m, dia] = d.split("-").map(Number);
  let s = `${dia} ${MESES[m - 1]} ${a}`;
  if (comHora && h) s += `, ${hora(iso)}`;
  return s;
}
function hora(iso: string): string {
  const h = iso.split("T")[1];
  if (!h) return "";
  const [hh, mm] = h.split(":");
  return `${Number(hh)}h${mm}`;
}
const mesBR = (iso: string, precisao: string) => {
  if (precisao !== "mes") return dataBR(iso);
  const [a, m] = iso.split("-").map(Number);
  return `${MESES[m - 1]} ${a}`;
};
const mesCurto = (ym: string) => { const [a, m] = ym.split("-"); return `${MESES_CURTOS[Number(m) - 1]}/${a.slice(2)}`; };
function duracao(min: number): string {
  if (min < 60) return `${Math.round(min)} min`;
  const h = Math.floor(min / 60), m = Math.round(min % 60);
  return m ? `${h}h${String(m).padStart(2, "0")}` : `${h}h`;
}
const tri = (p: string) => p.replace("Q", " T");
const plural = (n: number, um: string, varios: string) => `${nf(n)} ${n === 1 ? um : varios}`;

/* datas no fuso de São Paulo, qualquer que seja o fuso de quem lê */
const fmtDiaSP = new Intl.DateTimeFormat("en-CA", { timeZone: "America/Sao_Paulo" });
const diaSP = (diasAtras = 0) => fmtDiaSP.format(new Date(Date.now() - diasAtras * 86_400_000));
function quando(iso: string): string {
  const dia = iso.slice(0, 10);
  const h = hora(iso);
  if (dia === diaSP(0)) return h ? `hoje, ${h}` : "hoje";
  if (dia === diaSP(1)) return h ? `ontem, ${h}` : "ontem";
  return dataBR(iso, Boolean(h));
}

/* ------------------------------------------------------------------ identidade das linhas */
const COR_LINHA: Record<string, string> = {
  "1": "#0455A1", "2": "#007E5E", "3": "#EE372F", "4": "#FFD400", "5": "#9B3894", "6": "#F58220", "7": "#CA016B", "8": "#97A098",
  "9": "#01A9A7", "10": "#049FC3", "11": "#F68368", "12": "#133C8D", "13": "#00B352", "15": "#9E9E9E", "17": "#B8860B",
};
const NOME_LINHA: Record<string, string> = {
  "1": "Azul", "2": "Verde", "3": "Vermelha", "4": "Amarela", "5": "Lilás", "6": "Laranja", "7": "Rubi", "8": "Diamante", "9": "Esmeralda",
  "10": "Turquesa", "11": "Coral", "12": "Safira", "13": "Jade", "15": "Prata", "17": "Ouro",
};
const nomeLinha = (l: string) => `Linha ${l}${NOME_LINHA[l] ? `-${NOME_LINHA[l]}` : ""}`;
function linhasTxt(ls: string[]): string {
  if (!ls.length) return "";
  if (ls.length === 1) return nomeLinha(ls[0]);
  return `Linhas ${ls.slice(0, -1).join(", ")} e ${ls[ls.length - 1]}`;
}
function selo(linha: string, parent: Element): HTMLElement {
  const s = el("span", { class: "selo", "aria-hidden": "true" }, linha, parent);
  s.style.background = COR_LINHA[linha] ?? "#000";
  if (linha === "4" || linha === "6" || linha === "11" || linha === "15" || linha === "8") s.style.color = "#000";
  return s;
}
const ROTULO_GRAVIDADE: Record<string, string> = {
  interrupcao: "circulação interrompida", lentidao: "velocidade reduzida", intervalos: "maiores intervalos", outra: "operação alterada",
};
const cor = (v: string) => `var(${v})`;
const link = (href: string, texto: string, parent: Element, attrs: Record<string, string> = {}) =>
  el("a", { href, rel: "noopener", target: "_blank", ...attrs }, texto, parent);

/* ------------------------------------------------------------------ carga */
/* no site publicado não há API: só os JSON estáticos, refeitos a cada coleta */
const COM_API = import.meta.env.VITE_SEM_API !== "1";
async function carregar<T>(nome: string): Promise<T> {
  const r = await fetch(`${import.meta.env.BASE_URL}data/${nome}.json`, { cache: "no-cache" });
  if (!r.ok) throw new Error(`${nome}.json: HTTP ${r.status}`);
  return r.json() as Promise<T>;
}
async function carregarPlantao(): Promise<Plantao | null> {
  const urls = [`${import.meta.env.BASE_URL}data/plantao.json`];
  if (COM_API) urls.unshift("/api/plantao");
  for (const url of urls) {
    try {
      const r = await fetch(url, { cache: "no-cache" });
      if (r.ok && (r.headers.get("content-type") ?? "").includes("json")) return (await r.json()) as Plantao;
    } catch { /* tenta a próxima */ }
  }
  return null;
}

function secao(id: string): HTMLElement { const s = document.getElementById(id); if (!s) throw new Error(id); return s; }

/* ------------------------------------------------------------------ peças de página */
type Papel = "amarelo" | "rosa" | "papel" | "";
function capitulo(id: string, tituloId: string, titulo: string, sub: string, papel: Papel, selos: string[] = []): HTMLElement {
  const sec = secao(id);
  sec.replaceChildren();
  const faixa = el("header", { class: `cap-faixa ${papel || "nua"}` }, undefined, sec);
  if (selos.length) { const s = el("div", { class: "selos" }, undefined, faixa); selos.forEach((l) => selo(l, s)); }
  el("h2", { id: tituloId }, titulo, faixa);
  if (sub) el("p", { class: "cap-sub" }, sub, faixa);
  const foto = (FOTOS as Record<string, Foto>)[id];
  if (foto) fotoFundo(faixa, foto);
  return el("div", { class: "cap-corpo" }, undefined, sec);
}
const bloco = (parent: Element, span?: 4 | 5 | 6 | 7 | 8) => el("div", span ? { class: `s${span}` } : {}, undefined, parent);

function numeros(parent: Element, itens: [string, string][], ref?: Ref): void {
  const ul = el("ul", { class: "numeros" }, undefined, parent);
  for (const [v, r] of itens) {
    const li = el("li", {}, undefined, ul);
    const sv = el("span", { class: "valor" }, ref ? undefined : v, li);
    if (ref) dado(v, ref, sv);
    el("span", { class: "rotulo" }, r, li);
  }
}

function notas(parent: Element, titulo: string, itens: string[], fontes: Fonte[] = []): void {
  if (!itens.length && !fontes.length) return;
  const box = el("div", { class: "notas" }, undefined, parent);
  el("p", { class: "notas-titulo" }, titulo, box);
  for (const n of itens) el("p", {}, n, box);
  if (fontes.length) {
    const p = el("p", {}, "Fontes: ", box);
    fontes.forEach((f, i) => { if (i) p.append(". "); link(f.url, f.veiculo || f.titulo || f.url, p); });
    p.append(".");
  }
}

/* ------------------------------------------------------------------ números com fonte */
interface Ref { url: string; nome: string }
type Trecho = string | [string, Ref];

/* número citado: é link para a fonte, e o nome da fonte aparece ao passar o mouse */
function dado(valor: string, ref: Ref, parent?: Element): HTMLAnchorElement {
  const a = el("a", { class: "dado", href: ref.url, rel: "noopener", target: "_blank" }, valor, parent) as HTMLAnchorElement;
  el("span", { class: "dado-fonte" }, `Fonte: ${ref.nome}`, a);
  return a;
}
function trechos(parent: Element, partes: Trecho[]): Element {
  for (const t of partes) if (typeof t === "string") parent.append(t); else dado(t[0], t[1], parent);
  return parent;
}
const MESES_EXT = "janeiro|fevereiro|março|abril|maio|junho|julho|agosto|setembro|outubro|novembro|dezembro";
const NUM = /(?:R\$\s?)?\d+(?:[.,]\d+)*(?:\s?%|\s?m³|\s(?:mil|milhões|milhão|bilhões|bilhão)\b)?/g;
/* escreve o texto com cada número virando link para a fonte. Ano, dia do mês e número de linha ficam como texto. */
function comDados(parent: Element, texto: string, ref: Ref | ((token: string) => Ref | null)): Element {
  let i = 0;
  for (const m of texto.matchAll(NUM)) {
    const ini = m.index ?? 0, fim = ini + m[0].length;
    const antes = texto.slice(Math.max(0, ini - 16), ini), depois = texto.slice(fim, fim + 16);
    if (/^(19|20)\d\d$/.test(m[0]) || (m[0] === "100" && /cada $/.test(antes)) || depois.startsWith("º") || new RegExp(`^\\s?de (${MESES_EXT})`, "i").test(depois)
      || /linhas?\s[\d,\se]*$/i.test(antes)) continue;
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
/* re-escreve um texto já na página com os números ligados à fonte */
function ligarNumeros(alvo: Element | null, ref: Ref): void {
  if (!alvo) return;
  const t = alvo.textContent ?? "";
  alvo.replaceChildren();
  comDados(alvo, t, ref);
}
const refAto = (i: Ato, url: string): Ref => ({ url, nome: i.fontes.find((f) => f.url === url)?.veiculo ?? hostDe(url) });
const valorDe = (t: string) => {
  const m = t.replace(/R\$\s?/, "").match(/\d+(?:[.,]\d+)*/);
  if (!m) return NaN;
  const v = Number(m[0].replace(/\./g, "").replace(",", "."));
  return /\smil\b/.test(t) ? v * 1000 : v;
};
/* número no texto de uma decisão: a fonte do próprio número, se ele estiver na lista; senão a primeira fonte do item */
function fontesDoAto(i: Ato): (t: string) => Ref | null {
  const primeira = i.fontes[0] ? { url: i.fontes[0].url, nome: i.fontes[0].veiculo } : null;
  return (t) => {
    const v = valorDe(t);
    const n = i.numeros.find((x) => Math.abs(x.valor - v) < 1e-9);
    return n ? refAto(i, n.fonte_url) : primeira;
  };
}

/* ------------------------------------------------------------------ fotos de fundo (Wikimedia Commons, licença livre, com crédito) */
interface Foto { src: string; pagina: string; autor: string; licenca: string; sobre: string }
const COMMONS = "https://thumb.wikimedia.org/wikipedia/commons/thumb/";
const FOTOS = {
  trilhosHoje: { src: COMMONS + "b/b5/Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush%2C_S%C3%A3o_Paulo.jpg/1280px-Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush%2C_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush,_S%C3%A3o_Paulo.jpg", autor: "Wilfredo Rodríguez", licenca: "CC0", sobre: "Linha 9-Esmeralda na hora do rush, 2016" },
  policia: { src: COMMONS + "b/b8/Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg/1280px-Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg", autor: "Alexandre Carvalho/A2img", licenca: "CC BY 2.0", sobre: "Viaturas da PM, 2017" },
  trivia: { src: COMMONS + "5/5a/Esta%C3%A7%C3%A3o_Calmon_Viana_%28Linha_11_Coral%2C_CPTM%29_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg/1280px-Esta%C3%A7%C3%A3o_Calmon_Viana_%28Linha_11_Coral%2C_CPTM%29_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Esta%C3%A7%C3%A3o_Calmon_Viana_(Linha_11_Coral,_CPTM)_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg", autor: "Geogast", licenca: "CC BY 4.0", sobre: "Estação Calmon Viana, Linha 11-Coral, 2020" },
  agua: { src: COMMONS + "6/6f/Reservat%C3%B3rio_da_Sabesp_%28Vila_Jaguara%29_01.jpg/1280px-Reservat%C3%B3rio_da_Sabesp_%28Vila_Jaguara%29_01.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Reservat%C3%B3rio_da_Sabesp_(Vila_Jaguara)_01.jpg", autor: "Dornicke", licenca: "CC BY-SA 4.0", sobre: "Reservatório da Sabesp na Vila Jaguara, 2016" },
  educacao: { src: COMMONS + "8/80/%282015-03-27%29_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_%2816796045749%29.jpg/1280px-%282015-03-27%29_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_%2816796045749%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:(2015-03-27)_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_(16796045749).jpg", autor: "Romerito Pontes", licenca: "CC BY 2.0", sobre: "Greve de professores da rede estadual, 2015" },
  trilhos: { src: COMMONS + "1/16/Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station%2C_S%C3%A3o_Paulo.jpg/1280px-Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station%2C_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station,_S%C3%A3o_Paulo.jpg", autor: "Wilfredo Rodríguez", licenca: "CC0", sobre: "Linha 4-Amarela em Pinheiros, 2016" },
  seguranca: { src: COMMONS + "b/b5/Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg/1280px-Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg", autor: "Wilfredo Rodríguez", licenca: "CC BY-SA 4.0", sobre: "Policiais militares na Avenida Paulista, 2016" },
  atos: { src: COMMONS + "a/ab/Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg/1280px-Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg", autor: "Marco Antônio Cardelino", licenca: "CC BY 4.0", sobre: "Sede da Assembleia Legislativa, 2024" },
  semana: { src: COMMONS + "8/87/Alagamento_Taboao_-_3348_%288436821124%29.jpg/1280px-Alagamento_Taboao_-_3348_%288436821124%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Alagamento_Taboao_-_3348_(8436821124).jpg", autor: "Jardiel Carvalho", licenca: "CC BY 2.0", sobre: "Alagamento em Taboão da Serra, 2013" },
} satisfies Record<string, Foto>;

function fotoFundo(alvo: Element | null, f: Foto): void {
  if (!alvo) return;
  alvo.classList.add("com-foto");
  const d = el("div", { class: "foto", "aria-hidden": "true" }, undefined, alvo) as HTMLElement;
  d.style.backgroundImage = `url("${f.src}")`;
  const c = el("p", { class: "credito" }, `${f.sobre}. Foto: `, alvo);
  link(f.pagina, f.autor, c);
  c.append(`, ${f.licenca}.`);
}

/* ------------------------------------------------------------------ abertura: carrossel de cartazes */
type CorCartaz = "amarelo" | "rosa" | "papel" | "laranja" | "azul";
interface Cartaz { id: string; nome: string; cor: CorCartaz; foto: Foto; pre: string; num: [string, Ref]; pos: string; legenda: Trecho[]; carimbo: string; mais: [string, string] }

function irPara(href: string, a: HTMLAnchorElement): void {
  a.addEventListener("click", (e) => {
    const alvo = document.getElementById(href.slice(1));
    if (alvo instanceof HTMLDetailsElement) alvo.open = true;
    if (!alvo || alvo.hidden) { e.preventDefault(); location.hash = href.startsWith("#ato-") ? "#atos" : "#trilhos"; }
  });
}

function cartazSlide(palco: Element, c: Cartaz): void {
  document.getElementById(c.id)?.remove();
  const f = el("div", { class: `cartaz slide ${c.cor}`, id: c.id }, undefined, palco);
  el("p", { class: "cc-pre" }, c.pre, f);
  const n = el("p", { class: "cc-numero" }, undefined, f) as HTMLElement;
  n.style.setProperty("--chars", String(Math.max(2, c.num[0].length)));
  dado(c.num[0], c.num[1], n);
  el("p", { class: "cc-pos" }, c.pos, f);
  trechos(el("p", { class: "cc-legenda" }, undefined, f), c.legenda);
  el("p", { class: "carimbo" }, c.carimbo, f);
  const a = el("a", { href: c.mais[1] }, c.mais[0], el("p", { class: "cc-mais" }, undefined, f)) as HTMLAnchorElement;
  irPara(c.mais[1], a);
  fotoFundo(f, c.foto);
}

/* Carrossel tradicional: um cartaz por vez, setas nos lados e uma barra por cartaz embaixo.
   Troca sozinho a cada 8 s (a barra ativa é o relógio) e para quando a pessoa escolhe um cartaz. */
interface Aba { id: string; nome: string }

function carrossel(abas: Aba[]): void {
  const raiz = secao("carrossel"), palco = secao("carrossel-palco"), pontos = secao("ci-pontos");
  const pausa = secao("ci-pausa") as HTMLButtonElement, ant = secao("ci-ant"), prox = secao("ci-prox");
  const slides = abas.map((c) => secao(c.id));
  const n = slides.length;
  let atual = 0;
  pontos.replaceChildren();
  const parar = () => { raiz.classList.add("parado"); pausa.textContent = "Reproduzir"; palco.setAttribute("aria-live", "polite"); };
  const rodar = () => { raiz.classList.remove("parado"); pausa.textContent = "Pausar"; palco.setAttribute("aria-live", "off"); };
  const botoes = abas.map((c, i) => {
    const b = el("button", { type: "button", class: "ci-ponto", role: "tab", id: `aba-${c.id}`, "aria-controls": c.id }, undefined, pontos) as HTMLButtonElement;
    el("span", { class: "ci-barra", "aria-hidden": "true" }, undefined, b);
    el("span", { class: "ci-nome" }, c.nome, b);
    slides[i].setAttribute("role", "tabpanel");
    slides[i].setAttribute("aria-roledescription", "cartaz");
    slides[i].setAttribute("aria-labelledby", b.id);
    b.addEventListener("click", () => { parar(); mostrar(i); });
    return b;
  });
  function mostrar(i: number, foco = false): void {
    atual = (i + n) % n;
    slides.forEach((s, j) => { s.classList.toggle("ativo", j === atual); s.toggleAttribute("inert", j !== atual); });
    botoes.forEach((b, j) => { b.setAttribute("aria-selected", String(j === atual)); b.tabIndex = j === atual ? 0 : -1; });
    if (foco) botoes[atual].focus();
  }
  pontos.addEventListener("keydown", (e) => {
    const passo = ({ ArrowRight: 1, ArrowLeft: -1 } as Record<string, number>)[e.key];
    if (passo) { e.preventDefault(); parar(); mostrar(atual + passo, true); }
    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); parar(); mostrar(e.key === "Home" ? 0 : n - 1, true); }
  });
  ant.addEventListener("click", () => { parar(); mostrar(atual - 1); });
  prox.addEventListener("click", () => { parar(); mostrar(atual + 1); });
  pausa.addEventListener("click", () => (raiz.classList.contains("parado") ? rodar() : parar()));
  pontos.addEventListener("animationend", (e) => { if (e.animationName === "enche") mostrar(atual + 1); });
  palco.addEventListener("focusin", parar);
  // arrastar para o lado no celular
  let x0: number | null = null, arrastou = false;
  palco.addEventListener("pointerdown", (e) => { x0 = e.pointerType === "mouse" ? null : e.clientX; arrastou = false; });
  palco.addEventListener("pointerup", (e) => {
    if (x0 === null) return;
    const dx = e.clientX - x0;
    x0 = null;
    if (Math.abs(dx) > 50) { arrastou = true; parar(); mostrar(atual + (dx < 0 ? 1 : -1)); }
  });
  palco.addEventListener("click", (e) => { if (arrastou) { e.preventDefault(); e.stopPropagation(); arrastou = false; } }, true);
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) parar(); else rodar();
  for (const x of [ant, prox, secao("carrossel-controles")]) x.hidden = false;
  mostrar(0);
}

function abertura(resumo: Resumo, atos: Atos, seg: Seguranca): void {
  const inicio = new Date(`${resumo.mandato_inicio}T00:00:00-03:00`);
  const dia = Math.floor((Date.now() - inicio.getTime()) / 86_400_000) + 1;
  secao("dia-mandato").textContent = `Dia ${nf(dia)} do mandato`;
  irPara("#semana", secao("placa-mais").querySelector("a")!);
  fotoFundo(secao("placa"), FOTOS.trilhosHoje);

  const k = seg.kpis;
  const ssp: Ref = { url: seg.fontes[0].url, nome: "SSP-SP, estatísticas trimestrais" };
  const cartazes: Cartaz[] = [
    { id: "cartaz-policia", nome: "Polícia", cor: "rosa", foto: FOTOS.policia, pre: `Em ${k.ultimo_ano_completo}, a polícia matou`, num: [nf(k.mortos_ultimo_ano), ssp], pos: "pessoas",
      legenda: ["Uma a cada ", [`${nf(k.horas_por_morte, 1)} horas`, ssp], `. ${seg.manchete_sub}`], carimbo: "Operação especial", mais: ["Mais sobre a polícia", "#seguranca"] },
  ];

  // decisões em destaque: cada número vem do item, com a fonte do próprio item
  const ato = (id: string) => atos.itens.find((i) => i.id === id);
  const numDe = (i: Ato, r: RegExp): Ref | null => { const x = i.numeros.find((n) => r.test(n.rotulo)); return x ? refAto(i, x.fonte_url) : null; };
  const fonteDe = (i: Ato, r: RegExp): Ref | null => { const f = i.fontes.find((x) => r.test(x.url)); return f ? { url: f.url, nome: f.veiculo } : null; };

  const tr = ato("transferencia-linhas-11-12-13-trivia-trens-2026");
  const tr275 = tr && numDe(tr, /Linha 11/), tr90 = tr && numDe(tr, /Prazo/), trVolta = tr && fonteDe(tr, /retoma-operacao/);
  if (tr && tr275 && tr90) cartazes.push({
    id: "cartaz-trivia", nome: "Trens privatizados", cor: "laranja", foto: FOTOS.trivia, pre: "Linha 11 privatizada:", num: ["+275%", tr275], pos: "de ocorrências",
    legenda: ["Na operação assistida da Trivia Trens, segundo o MP-SP. Depois de um incêndio na Linha 12, a Artesp mandou a CPTM reassumir as linhas 11, 12 e 13 por ", ["90 dias", tr90], ".",
      ...(trVolta ? [" A Trivia voltou às linhas 11 e 12 em ", ["26 de novembro", trVolta] as Trecho, "."] : []),
      " O governo chama a concessão de essencial para modernizar o serviço."],
    carimbo: "Operação assistida", mais: ["Mais sobre a concessão", `#ato-${tr.id}`],
  });

  const ag = ato("reajuste-tarifa-sabesp-2027");
  const ag62 = ag && numDe(ag, /^Reajuste médio/), agReal = ag && numDe(ag, /acima do IPCA/), agConta = ag && numDe(ag, /Conta mensal/);
  if (ag && ag62 && agReal && agConta) cartazes.push({
    id: "cartaz-agua", nome: "Conta de água", cor: "azul", foto: FOTOS.agua, pre: "A conta da Sabesp sobe", num: ["6,2%", ag62], pos: "em janeiro",
    legenda: ["Inclui aumento real de ", ["1,5%", agReal], ", acima da inflação. Até 10 m³ por mês, a conta vai de ", ["R$ 75,39", agConta], " para ", ["R$ 80,05", agConta], ".",
      ...(ag.contraponto_url ? [" O governo diz que, sem a privatização, a alta seria de ", ["20,84%", refAto(ag, ag.contraponto_url)] as Trecho, "."] : [])],
    carimbo: "Reajuste aprovado", mais: ["Mais sobre a Sabesp", `#ato-${ag.id}`],
  });

  const ed = ato("pec-reducao-piso-educacao-30-25-2024");
  const ed25 = ed && numDe(ed, /^Novo piso/), ed30 = ed && numDe(ed, /^Piso anterior/), ed11 = ed && numDe(ed, /oposição/);
  if (ed && ed25 && ed30 && ed11) cartazes.push({
    id: "cartaz-educacao", nome: "Educação", cor: "papel", foto: FOTOS.educacao, pre: "O piso da educação caiu para", num: ["25%", ed25], pos: "da receita de impostos",
    legenda: ["Era ", ["30%", ed30], ". A Alesp aprovou a emenda do governador em novembro de 2024. Pela conta da oposição, até ", ["R$ 11,3 bilhões", ed11], " por ano podem sair da educação.",
      ...(ed.contraponto_url ? [" ", ["O governo diz que não é corte", refAto(ed, ed.contraponto_url)] as Trecho, "."] : [])],
    carimbo: "Nota de corte", mais: ["Mais sobre a emenda", `#ato-${ed.id}`],
  });

  const palco = secao("carrossel-palco");
  cartazes.forEach((c) => cartazSlide(palco, c));
  carrossel([{ id: "placa", nome: "Trilhos hoje" }, ...cartazes.map((c) => ({ id: c.id, nome: c.nome }))]);
}

const VIA_STATUS = "https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/";

/** Até 1 dia, o tempo vai em horas (ou minutos): "1 dia" diz pouco quando a falha foi ontem à noite. */
function tempoDesde(dias: number, momento: string): [string, string] {
  const ms = Date.now() - Date.parse(momento);
  if (dias > 1 || !(ms >= 0)) return [nf(dias), dias === 1 ? "dia" : "dias"];
  const h = Math.floor(ms / 3_600_000);
  if (h >= 1) return [nf(h), h === 1 ? "hora" : "horas"];
  const m = Math.max(1, Math.floor(ms / 60_000));
  return [nf(m), m === 1 ? "minuto" : "minutos"];
}

let chaveContador = "";
function desenharContador(p: Plantao | null, op: Operador | null): void {
  const c = p?.contador;
  const tempo = c && c.dias_sem_falha !== null && c.ultima ? tempoDesde(c.dias_sem_falha, c.ultima.momento)
    : op && op.dias_desde_ultima_falha !== null && op.ultima_falha ? tempoDesde(op.dias_desde_ultima_falha, op.ultima_falha.momento)
    : null;
  const chave = JSON.stringify([tempo, c?.ultima?.url, c?.falhas_7d, op?.ultima_falha?.momento]);
  if (chave === chaveContador) return;
  chaveContador = chave;
  const num = secao("placa-numero"), pos = secao("placa-pos"), leg = secao("placa-legenda"), car = secao("placa-carimbo");
  leg.replaceChildren();
  car.hidden = true;
  if (tempo && c && c.dias_sem_falha !== null && c.ultima) {
    num.replaceChildren(dado(tempo[0], { url: c.ultima.url, nome: c.ultima.fonte }));
    pos.textContent = `${tempo[1]} sem falha nos trilhos de São Paulo`;
    const u = c.ultima;
    const prefixo = u.linhas.length && !/linha/i.test(u.titulo) ? `${linhasTxt(u.linhas)}, ` : "";
    leg.append(el("strong", {}, "Última: "), `${prefixo}${quando(u.momento)}. ${u.titulo.replace(/\.$/, "")}. Fonte: `);
    link(u.url, u.fonte, leg);
    leg.append(".");
    if (c.falhas_7d > 0) { car.textContent = `${plural(c.falhas_7d, "falha", "falhas")} em 7 dias`; car.hidden = false; }
  } else if (tempo && op && op.ultima_falha) {
    num.replaceChildren(dado(tempo[0], { url: VIA_STATUS, nome: "ViaMobilidade" }));
    pos.textContent = `${tempo[1]} sem falha nas linhas 8 e 9`;
    leg.append(el("strong", {}, "Última: "), `${nomeLinha(op.ultima_falha.linha)}, ${quando(op.ultima_falha.momento)}. Fonte: `);
    link(VIA_STATUS, "ViaMobilidade", leg);
    leg.append(".");
  } else {
    num.textContent = "?";
    leg.textContent = "Sem dados recentes.";
  }
}

function desenharQuadro(linhasStatus: StatusLinha[], atualizado: string): void {
  if (!linhasStatus.length) return;
  const ol = secao("quadro-linhas");
  ol.replaceChildren();
  for (const s of linhasStatus.filter((x) => !x.normal)) {
    const li = el("li", { class: "ql alerta" }, undefined, ol);
    selo(s.linha, li);
    el("span", { class: "ql-nome" }, s.nome || NOME_LINHA[s.linha] || "", li);
    el("span", { class: "ql-situacao led" }, s.situacao, li);
    if (s.mensagem) el("p", { class: "ql-msg" }, s.mensagem, li);
  }
  const grupos = new Map<string, StatusLinha[]>();
  for (const s of linhasStatus.filter((x) => x.normal)) {
    const k = s.situacao.trim().toLowerCase();
    grupos.set(k, [...(grupos.get(k) ?? []), s]);
  }
  for (const ls of [...grupos.values()].sort((a, b) => b.length - a.length)) {
    const li = el("li", { class: "ql-grupo" }, undefined, ol);
    el("span", { class: "ql-situacao led" }, ls[0].situacao, li);
    const sl = el("span", { class: "ql-selos" }, undefined, li);
    for (const s of ls) {
      const x = selo(s.linha, sl);
      x.removeAttribute("aria-hidden");
      x.setAttribute("role", "img");
      x.setAttribute("aria-label", nomeLinha(s.linha));
      x.title = nomeLinha(s.linha);
    }
  }
  secao("quadro-hora").textContent = atualizado ? `às ${hora(atualizado)}` : "";
  const f = secao("quadro-fonte");
  f.replaceChildren("Fonte: ");
  const ops = new Map<string, string>();
  for (const s of linhasStatus) if (!ops.has(s.operador)) ops.set(s.operador, s.fonte_url);
  [...ops].forEach(([nome, url], i) => { if (i) f.append(", "); link(url, nome, f); });
  f.append(".");
  secao("quadro").hidden = false;
}

async function quadroSoMetro(): Promise<void> {
  if (!COM_API) return;
  try {
    const r = await fetch("/api/agora");
    if (!r.ok) return;
    const d = (await r.json()) as { linhas: { linha: string; nome: string; situacao: string; operador: string; atualizado: string | null }[] };
    if (!d.linhas?.length) return;
    desenharQuadro(d.linhas.map((l) => ({
      linha: l.linha, nome: l.nome, operador: l.operador || "Metrô", situacao: l.situacao,
      normal: /normal|transit|encerrad/i.test(l.situacao), mensagem: null, lido_em: l.atualizado ?? "", fonte_url: "https://www.metro.sp.gov.br/",
    })), d.linhas[0].atualizado ?? "");
  } catch { /* site estático: sem quadro */ }
}

/* ------------------------------------------------------------------ plantão: a semana */
type TemaSemana = "tudo" | "trilhos" | "chuva";
let temaSemana: TemaSemana = "tudo";
let linhaSemana = "";

const estreito = window.matchMedia("(max-width: 760px)");

function capSemana(p: Plantao | null): void {
  const sec = secao("semana");
  if (!p) { sec.hidden = true; return; }
  const corpo = capitulo("semana", "titulo-semana", "Os últimos 7 dias", "Falhas nos trens e no metrô, chuva e alagamentos.", "");
  sec.hidden = false;
  desenharSemana(el("div", { id: "semana-box" }, undefined, corpo), p);
}

function desenharSemana(box: HTMLElement, p: Plantao): void {
  const dias = Array.from({ length: 7 }, (_, k) => diaSP(6 - k));
  const naSemana = p.ocorrencias.filter((o) => dias.includes(o.momento.slice(0, 10)));
  const deTrilhos = naSemana.filter((o) => o.dominio === "trilhos");
  const linhasSem = [...new Set(deTrilhos.flatMap((o) => o.linhas))].sort((a, b) => Number(a) - Number(b));
  if (!linhasSem.includes(linhaSemana)) linhaSemana = "";

  const filtros = el("div", { class: "filtros", role: "group", "aria-label": "Filtrar os últimos 7 dias" }, undefined, box);
  const temas: [TemaSemana, string, number][] = [
    ["tudo", "Tudo", naSemana.length],
    ["trilhos", "Trens e metrô", deTrilhos.length],
    ["chuva", "Chuva e alagamentos", naSemana.length - deTrilhos.length],
  ];
  const botoes = temas.map(([v, rotulo, n]) => {
    const b = el("button", { type: "button" }, `${rotulo} (${n})`, filtros);
    b.addEventListener("click", () => { temaSemana = v; if (v !== "trilhos") linhaSemana = ""; sel.value = linhaSemana; grade(); });
    return b;
  });
  const sel = el("select", { "aria-label": "Linha" }, undefined, filtros) as HTMLSelectElement;
  el("option", { value: "" }, "Todas as linhas", sel);
  for (const l of linhasSem) el("option", { value: l }, nomeLinha(l), sel);
  sel.value = linhaSemana;
  sel.addEventListener("change", () => { linhaSemana = sel.value; if (linhaSemana) temaSemana = "trilhos"; grade(); });

  const area = el("div", { class: "semana" }, undefined, box);
  el("p", { class: "semana-nota" }, `Atualizado ${quando(p.atualizado)}. Avisos dos operadores, Defesa Civil e noticiário.`, box);

  function visivel(o: Ocorrencia): boolean {
    if (temaSemana === "chuva") return o.dominio !== "trilhos";
    if (temaSemana === "trilhos") return o.dominio === "trilhos" && (!linhaSemana || o.linhas.includes(linhaSemana));
    return true;
  }

  function grade(): void {
    temas.forEach(([v], i) => botoes[i].setAttribute("aria-pressed", String(temaSemana === v)));
    area.replaceChildren();
    const contaChuva = temaSemana === "chuva";
    for (const [k, dia] of dias.entries()) {
      const hoje = k === dias.length - 1;
      const itens = p.ocorrencias
        .filter((o) => o.momento.slice(0, 10) === dia && visivel(o))
        .sort((a, b) => (a.dominio === b.dominio ? a.momento.localeCompare(b.momento) : a.dominio === "trilhos" ? -1 : 1));
      const contadas = itens.filter((o) => o.confirmada && (contaChuva ? o.dominio !== "trilhos" : o.dominio === "trilhos")).length;
      const col = el("details", { class: hoje ? "semana-dia hoje" : "semana-dia" }, undefined, area) as HTMLDetailsElement;
      col.open = !estreito.matches || k >= dias.length - 2;
      const cab = el("summary", { class: "semana-cab" }, undefined, col);
      cab.addEventListener("click", (e) => { if (!estreito.matches) e.preventDefault(); });
      const wd = new Date(`${dia}T12:00:00Z`).getUTCDay();
      const [, m, d] = dia.split("-").map(Number);
      el("span", { class: "semana-data" }, hoje ? "Hoje" : `${SEMANA[wd]} ${d} ${MESES[m - 1]}`, cab);
      const n = el("span", {}, undefined, cab);
      el("span", { class: "semana-n" }, nf(contadas), n);
      el("span", { class: "semana-rot" }, contaChuva ? (contadas === 1 ? "ocorrência" : "ocorrências") : (contadas === 1 ? "falha" : "falhas"), n);
      const ul = el("ul", {}, undefined, col);
      for (const o of itens) {
        const li = el("li", { class: o.dominio === "trilhos" ? "oc" : "oc chuva" }, undefined, ul);
        const topo = el("div", { class: "oc-topo" }, undefined, li);
        o.linhas.forEach((l) => selo(l, topo));
        if (hora(o.momento)) el("time", { datetime: o.momento }, hora(o.momento), topo);
        if (o.dominio !== "trilhos") topo.append(" Chuva");
        if (o.fontes[0]) link(o.fontes[0].url, o.titulo, li); else li.append(o.titulo);
        const fts = el("span", { class: "oc-fontes" }, [...new Set(o.fontes.map((f) => f.veiculo))].join(", "), li);
        if (!o.confirmada) el("span", { class: "oc-aberta" }, "só uma fonte", fts);
      }
      if (!itens.length) el("p", { class: "semana-vazio" }, "Nada registrado.", col);
    }
  }
  grade();
  estreito.onchange = grade;
}

/* ------------------------------------------------------------------ trilhos */
function capTrilhos(t: Trilhos): void {
  const corpo = capitulo("trilhos", "titulo-trilhos", "Trens e metrô", "Metrô, CPTM e as linhas concedidas a empresas privadas, desde 2019.", "amarelo");

  const op = t.operador;
  const via: Ref = { url: VIA_STATUS, nome: "ViaMobilidade, situação das linhas" };
  if (op) {
    const topo = bloco(corpo);
    el("h3", {}, "Linhas 8 e 9, aviso por aviso", topo);
    numeros(topo, [
      [nf(op.dias_cobertos), `dias com registro, de ${dataBR(op.periodo[0])} a ${dataBR(op.periodo[1])}`],
      [`${nf(op.horas_afetadas, 0)} h`, "de circulação prejudicada, somadas"],
      [duracao(op.duracao_mediana_min), "de duração típica (mediana)"],
      [`${nf(op.pct_hora_pico, 0)}%`, "começaram na hora do rush"],
    ], via);

    const mb = bloco(corpo, 7);
    el("p", { class: "nota" }, "Falhas a cada 30 dias. Coluna tracejada: mês com poucos dias de dados. Mês vazio: sem dados.", mb);
    const mult = el("div", { class: "multiplos" }, undefined, mb);
    const yComum = Math.max(...op.mensal.map((m) => m.por_30_dias ?? 0));
    for (const pl of op.por_linha) {
      const meses = op.mensal.filter((m) => m.linha === pl.linha);
      const f = figura(mult, nomeLinha(pl.linha), `${pl.episodios} falhas, ${nf(pl.horas_afetadas, 0)} h prejudicadas, ${pl.interrupcoes} com circulação interrompida`, {
        cabecalho: ["Mês", "Dias com dados", "Falhas", "Por 30 dias"],
        linhas: meses.map((m) => [mesCurto(m.mes), m.dias_cobertos, m.episodios, m.por_30_dias === null ? "sem dado" : nf(m.por_30_dias, 1)]),
      });
      f.legenda.remove();
      ligarNumeros(f.fig.querySelector(".grafico-sub"), via);
      const s = selo(pl.linha, document.createElement("span"));
      s.style.cssText += ";width:1.6rem;height:1.6rem;font-size:.8rem;float:left;margin:1px .5rem 0 0";
      f.fig.querySelector("figcaption")!.prepend(s);
      const dados: Coluna[] = meses.map((m) => ({
        rotulo: mesCurto(m.mes), valor: m.por_30_dias, cor: cor("--marca-enfase"),
        contorno: m.por_30_dias !== null && m.dias_cobertos < 20,
        titulo: `${mesCurto(m.mes)}, linha ${pl.linha}`,
        dica: m.por_30_dias === null
          ? [{ rotulo: "", valor: m.dias_cobertos ? `só ${m.dias_cobertos} dias com dados` : "sem dados" }]
          : [{ rotulo: "Falhas", valor: String(m.episodios) }, { rotulo: "Por 30 dias", valor: nf(m.por_30_dias, 1) }, { rotulo: "Dias com dados", valor: String(m.dias_cobertos) }],
      }));
      colunas(f.area, dados, { altura: 200, fmt: (v) => nf(v), maxRotulos: 6, yMax: yComum });
    }

    const bc = bloco(corpo, 5);
    el("h3", {}, "Causa informada no aviso", bc);
    const fc = figura(bc, "Falhas por causa", "Linhas 8 e 9 somadas. “Não informada” quando o aviso não diz.", {
      cabecalho: ["Causa", "Falhas"], linhas: op.causas.map((c) => [c.rotulo, c.episodios]),
    });
    fc.legenda.remove();
    barrasH(fc.area, op.causas.map((c) => ({ rotulo: c.rotulo, valor: c.episodios, cor: cor("--marca-enfase") })));

    const bl = bloco(corpo);
    el("h3", {}, "Os avisos, um por um", bl);
    const lista = [...op.episodios_lista].sort((a, b) => b.inicio.localeCompare(a.inicio));
    const abre = el("details", { class: "abre-lista" }, undefined, bl);
    el("summary", { class: "botao" }, `Ver os ${lista.length} avisos, do mais recente ao mais antigo`, abre);
    const ul = el("ul", { class: "log" }, undefined, abre);
    const item = (e: Episodio) => {
      const li = el("li", {}, undefined, ul);
      li.style.setProperty("--cor-linha", COR_LINHA[e.linha] ?? "#000");
      el("span", { class: "log-titulo" }, `${nomeLinha(e.linha)}: ${ROTULO_GRAVIDADE[e.gravidade] ?? e.gravidade}`, li);
      el("time", { datetime: e.inicio }, `${dataBR(e.inicio, true)}. Durou ${duracao(e.duracao_min)}${e.duracao_min >= 720 ? " ou mais" : ""}.${e.hora_pico ? " Hora do rush." : ""}`, li);
      el("p", {}, e.descricao, li);
    };
    lista.forEach(item);
  }

  const cur = t.curados;
  const cptm = cur.cptm_oficial;
  if (cptm?.anos.length) {
    const cab = bloco(corpo);
    el("h3", {}, "As contas da própria CPTM", cab);
    el("p", { class: "texto" }, "Vezes por ano em que a circulação parou totalmente em algum trecho das linhas da CPTM.", cab);
    const parcial = cptm.anos.find((a) => !a.completo);
    const grupos: string[] = [];
    let ultimo = "";
    for (const a of cptm.anos) {
      const ls = a.linhas.join(", ");
      if (ls !== ultimo) { grupos.push(`${a.ano}: linhas ${ls}`); ultimo = ls; }
    }
    const fc2 = figura(bloco(corpo, 7), "Paralisações totais de trecho nas linhas da CPTM, por ano", "Contagem oficial da CPTM. O número de linhas operadas caiu ao longo do tempo.", {
      cabecalho: ["Ano", "Paralisações", "Por falha da CPTM", "Linhas operadas"],
      linhas: cptm.anos.map((a) => [a.completo ? a.ano : `${a.ano} (até ${dataBR(a.ate)})`, a.total, a.internas ?? "sem dado", a.linhas.join(", ")]),
    }, [`Linhas operadas pela CPTM a partir de ${grupos.join(". A partir de ")}.`,
      ...cptm.anos.filter((a) => a.obs).map((a) => `${a.ano}: ${a.obs}`),
      parcial ? `A coluna tracejada de ${parcial.ano} vai só até ${dataBR(parcial.ate)}.` : ""].filter(Boolean).join(" "));
    chaveLegenda(fc2.legenda, "Governos anteriores", cor("--marca-apagada"), true);
    chaveLegenda(fc2.legenda, "Governo Tarcísio", cor("--marca-enfase"), true);
    colunas(fc2.area, cptm.anos.map((a) => ({
      rotulo: a.completo ? String(a.ano) : `${a.ano}*`, valor: a.total,
      cor: a.ano >= 2023 ? cor("--marca-enfase") : cor("--marca-apagada"), contorno: !a.completo,
      titulo: `${a.ano}${a.completo ? "" : ` (até ${dataBR(a.ate)})`}`,
      dica: [{ rotulo: "Paralisações", valor: String(a.total) }, { rotulo: "Por falha da CPTM", valor: a.internas === null ? "sem dado" : String(a.internas) }, { rotulo: "Linhas", valor: a.linhas.join(", ") }],
    })), { altura: 240 });
    const box = el("div", { class: "destaque s5" }, undefined, corpo);
    box.style.marginTop = "0";
    const refCptm: Ref = { url: cptm.anos[cptm.anos.length - 1].fonte_url, nome: "CPTM, Portal da Transparência" };
    for (const tx of cptm.texto) comDados(el("p", {}, undefined, box), tx, refCptm);
    const pf = el("p", { class: "nota" }, "Fonte: ", box);
    link(cptm.anos[cptm.anos.length - 1].fonte_url, "CPTM, Portal da Transparência, planilhas de ocorrências notáveis", pf);
    pf.append(".");
  }

  const iqs = cur.artesp_iqs;
  if (iqs?.linhas.length) {
    const ba = bloco(corpo, 5);
    el("h3", {}, "A nota do regulador", ba);
    el("p", {}, `A Artesp, agência que fiscaliza as concessões, dá a cada linha privada um índice de qualidade. 1,00 é o contrato cumprido.`, ba);
    const fi = figura(ba, `Índice de Qualidade dos Serviços, ${iqs.linhas[0].ano}`, "Linhas concedidas. 1,00 = meta do contrato cumprida.", {
      cabecalho: ["Linha", "Índice"], linhas: iqs.linhas.map((l) => [nomeLinha(l.linha), nf(l.valor, 2)]),
    });
    fi.legenda.remove();
    barrasH(fi.area, iqs.linhas.map((l) => ({ rotulo: nomeLinha(l.linha), valor: l.valor, cor: cor("--marca-enfase") })), (v) => nf(v, 2));
    const pf = el("p", { class: "nota" }, undefined, ba);
    if (iqs.melhora) comDados(pf, `${iqs.melhora} `, { url: iqs.fonte_url, nome: "Artesp" });
    pf.append("Fonte: ");
    link(iqs.fonte_url, `Artesp, Relatório Anual de Atividades ${iqs.linhas[0].ano}`, pf);
    pf.append(".");
  }

  const incTrilhos = cur.itens.filter((i) => i.dominio === "trilhos");
  if (incTrilhos.length) {
    const bi = bloco(corpo, iqs?.linhas.length ? 7 : undefined);
    el("h3", {}, "Incidentes graves desde 2019", bi);
    el("p", { class: "nota" }, "Uma seleção dos casos que saíram na imprensa.", bi);
    const lst = el("ul", { class: "log" }, undefined, bi);
    const ordenados = [...incTrilhos].sort((a, b) => b.data.localeCompare(a.data));
    const itemInc = (inc: Incidente) => {
      const li = el("li", {}, undefined, lst);
      if (inc.linhas[0]) li.style.setProperty("--cor-linha", COR_LINHA[inc.linhas[0]] ?? "#000");
      el("span", { class: "log-titulo" }, inc.titulo, li);
      el("time", { datetime: inc.data }, `${dataBR(inc.data)}${inc.linhas.length ? `. ${linhasTxt(inc.linhas)}` : ""}${inc.operador ? ` (${inc.operador})` : ""}.`, li);
      if (inc.fontes[0]) comDados(el("p", {}, undefined, li), inc.resumo, { url: inc.fontes[0].url, nome: inc.fontes[0].veiculo }); else el("p", {}, inc.resumo, li);
      if (inc.resposta_oficial) el("p", { class: "resposta" }, `Resposta oficial: ${inc.resposta_oficial}`, li);
      const pf = el("p", { class: "fontes-inc" }, "", li);
      inc.fontes.forEach((f, i) => { if (i) pf.append(", "); link(f.url, f.veiculo, pf); });
    };
    ordenados.slice(0, 4).forEach(itemInc);
    if (ordenados.length > 4) {
      const b = el("button", { class: "botao", type: "button" }, `Mostrar os ${ordenados.length} incidentes`, bi);
      b.addEventListener("click", () => { ordenados.slice(4).forEach(itemInc); b.remove(); });
    }
  }

  notas(bloco(corpo), "Como contamos", t.notas, [
    { url: "https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/", veiculo: "ViaMobilidade, situação das linhas" },
    { url: "https://web.archive.org/", veiculo: "Internet Archive" },
  ]);
}

/* ------------------------------------------------------------------ segurança */
function capSeguranca(s: Seguranca): void {
  const corpo = capitulo("seguranca", "titulo-seguranca", "Polícia", "Pessoas mortas por policiais em serviço e de folga, segundo a Secretaria da Segurança Pública.", "rosa");
  const tx = el("div", { class: "texto s5" }, undefined, corpo);
  const sspTri: Ref = { url: s.fontes[0].url, nome: s.fontes[0].nome ?? "SSP-SP" };
  const sspMes: Ref = s.fontes[1] ? { url: s.fontes[1].url, nome: s.fontes[1].nome ?? "SSP-SP" } : sspTri;
  for (const p of s.texto) comDados(el("p", {}, undefined, tx), p, /homic/i.test(p) && !/polícia matou/i.test(p) ? sspMes : sspTri);
  const c = s.comparacao_baseline;
  const box = el("div", { class: "destaque" }, undefined, tx);
  comDados(el("p", {}, undefined, box), c.texto, sspTri);
  const claro = c.veredito === "aumento" || c.veredito === "queda";
  el("p", { class: "nota" }, `${claro ? "A diferença é maior do que o acaso explicaria" : "A diferença pode ser acaso"} (intervalo de 95% para a razão: ${nf(c.ic95[0], 2)} a ${nf(c.ic95[1], 2)}).`, box);

  const anos = s.serie_anual;
  const ultimoCompleto = [...anos].reverse().find((a) => a.completo)!;
  const menor = anos.filter((a) => a.completo).reduce((a, b) => (b.mortos < a.mortos ? b : a));
  const parcial = anos.find((a) => !a.completo);
  const f1 = figura(bloco(corpo, 7), "Mortes pela polícia por ano, estado de São Paulo", "PM e Polícia Civil, em serviço e de folga",
    { cabecalho: ["Ano", "Mortos", "PM em serviço", "PM de folga", "Polícia Civil", "Governo"], linhas: anos.map((a) => [a.completo ? a.ano : `${a.ano} (parcial)`, a.mortos, a.pm_servico, a.pm_folga, a.pc, a.governo]) },
    parcial ? `${parcial.ano}: só ${parcial.trimestres} trimestres publicados, por isso a coluna tracejada.` : undefined);
  chaveLegenda(f1.legenda, "Governos anteriores", cor("--marca-apagada"), true);
  chaveLegenda(f1.legenda, "Governo Tarcísio", cor("--marca-enfase"), true);
  colunas(f1.area, anos.map((a) => ({
    rotulo: a.completo ? String(a.ano) : `${a.ano}*`,
    valor: a.mortos,
    cor: a.ano >= 2023 ? cor("--marca-enfase") : cor("--marca-apagada"),
    contorno: !a.completo,
    rotuloDireto: a === menor || a === ultimoCompleto || a === parcial ? nf(a.mortos) : undefined,
    titulo: `${a.ano}${a.completo ? "" : ` (até o ${a.trimestres}º trimestre)`}, ${a.governo}`,
    dica: [{ rotulo: "Mortos", valor: nf(a.mortos) }, { rotulo: "PM em serviço", valor: nf(a.pm_servico) }, { rotulo: "PM de folga", valor: nf(a.pm_folga) }, { rotulo: "Polícia Civil", valor: nf(a.pc) }],
  })), { altura: 300 });

  const completos = anos.filter((a) => a.completo);
  const base = completos.filter((a) => a.ano >= 2019 && a.ano <= 2022);
  const media = (k: "mortos" | "vitimas_homicidio") => base.reduce((acc, a) => acc + a[k], 0) / base.length;
  const mBase = media("mortos"), hBase = media("vitimas_homicidio");
  const idxM = completos.map((a) => Math.round((a.mortos / mBase) * 1000) / 10);
  const idxH = completos.map((a) => Math.round((a.vitimas_homicidio / hBase) * 1000) / 10);
  const rot = completos.map((a) => String(a.ano));
  const i2023 = rot.indexOf("2023");
  const f2 = figura(bloco(corpo, 5), "Mortes pela polícia e vítimas de homicídio, em índice", "Linha tracejada: média de 2019 a 2022 = 100. Só anos completos.",
    { cabecalho: ["Ano", "Mortes pela polícia", "Índice", "Vítimas de homicídio", "Índice"], linhas: completos.map((a, i) => [a.ano, a.mortos, nf(idxM[i], 1), a.vitimas_homicidio, nf(idxH[i], 1)]) },
    "Homicídio doloso não inclui mortes por intervenção policial: as duas séries não se sobrepõem.");
  chaveLegenda(f2.legenda, "Mortes pela polícia", cor("--serie-vermelha"));
  chaveLegenda(f2.legenda, "Vítimas de homicídio doloso", cor("--serie-azul"));
  linhas(f2.area, rot, [
    { id: "m", nome: "Mortes pela polícia", cor: cor("--serie-vermelha"), valores: idxM, rotuloFinal: `Polícia: ${nf(idxM[idxM.length - 1], 0)}` },
    { id: "h", nome: "Homicídios", cor: cor("--serie-azul"), valores: idxH, rotuloFinal: `Homicídios: ${nf(idxH[idxH.length - 1], 0)}` },
  ], { fmt: (v) => nf(v, 0), referencia: { valor: 100, rotulo: "" }, faixa: i2023 >= 0 ? { de: i2023, ate: rot.length - 1, rotulo: "Governo Tarcísio" } : undefined, yMin: 0 });

  const bb = bloco(corpo, 7);
  el("h3", {}, "Baixada Santista", bb);
  comDados(el("p", { class: "texto" }, undefined, bb), s.baixada.texto, sspTri);
  const bs = s.baixada.serie;
  const rotB = bs.map((b) => tri(b.periodo));
  const iMax = bs.reduce((im, b, i) => (b.participacao_pct > bs[im].participacao_pct ? i : im), 0);
  const iB23 = bs.findIndex((b) => b.periodo.startsWith("2023"));
  const f3 = figura(bb, "Parcela das mortes pela polícia que aconteceu na Baixada Santista", "Por trimestre, em % do total do estado (Deinter 6)",
    { cabecalho: ["Trimestre", "Baixada", "Estado", "%"], linhas: bs.map((b) => [tri(b.periodo), b.mortos, b.estado, nf(b.participacao_pct, 1)]) });
  f3.legenda.remove();
  linhas(f3.area, rotB, [{ id: "b", nome: "Baixada Santista", cor: cor("--serie-vermelha"), valores: bs.map((b) => b.participacao_pct) }], {
    fmt: (v) => `${nf(v, 0)}%`, yMin: 0, maxRotulos: 6,
    referencia: { valor: s.baixada.participacao_base_pct, rotulo: `média 2019–2022: ${nf(s.baixada.participacao_base_pct, 1)}%`, noFim: true },
    faixa: iB23 >= 0 ? { de: iB23, ate: bs.length - 1, rotulo: "Governo Tarcísio" } : undefined,
    destaques: [{ serie: "b", i: iMax, texto: `${tri(bs[iMax].periodo)}: ${nf(bs[iMax].participacao_pct, 1)}%` }],
  });

  notas(bloco(corpo), "Como contamos", s.notas, s.fontes.map((f) => ({ ...f, veiculo: f.veiculo ?? f.nome ?? f.url })));
}

/* ------------------------------------------------------------------ decisões */
function carimbosDoAto(a: Ato): string[] {
  const out: string[] = [];
  if (a.tipo === "privatizacao" || a.tipo === "concessao") out.push(a.tipo_rotulo);
  if (a.tipo === "reajuste_tarifa") out.push("Reajuste");
  if (/justi/i.test(a.status)) out.push("Na Justiça");
  if (/revogad/i.test(a.status)) out.push("Revogado");
  if (/suspens/i.test(a.status)) out.push("Suspenso");
  return out;
}
const situacao = (s: string) => (s.charAt(0).toUpperCase() + s.slice(1)).replace(/Justica/g, "Justiça").replace(/concluido/g, "concluído");

function capAtos(a: Atos): void {
  const corpo = capitulo("atos", "titulo-atos", "Decisões", "Leis, decretos, concessões e reajustes que mexeram com a vida de quem mora em São Paulo.", "papel");

  const filtros = el("div", { class: "filtros", role: "group", "aria-label": "Filtrar decisões" }, undefined, corpo);
  let categoria = "";
  let busca = "";
  const botoes: HTMLButtonElement[] = [];
  const botao = (rotulo: string, valor: string) => {
    const b = el("button", { type: "button", "aria-pressed": valor === "" ? "true" : "false" }, rotulo, filtros);
    b.addEventListener("click", () => { categoria = valor; botoes.forEach((x) => x.setAttribute("aria-pressed", String(x === b))); desenhar(); });
    botoes.push(b);
  };
  botao(`Todas (${a.itens.length})`, "");
  for (const c of a.por_categoria) botao(`${c.rotulo} (${c.atos})`, c.categoria);
  const inp = el("input", { type: "search", placeholder: "Buscar nas decisões", "aria-label": "Buscar nas decisões" }, undefined, filtros) as HTMLInputElement;
  inp.addEventListener("input", () => { busca = inp.value.trim().toLowerCase(); desenhar(); });

  const lista = el("div", { "aria-live": "polite" }, undefined, corpo);
  const itens = [...a.itens].sort((x, y) => y.data.localeCompare(x.data));
  const norm = (s: string) => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();

  function desenhar(): void {
    lista.replaceChildren();
    const q = norm(busca);
    const vis = itens.filter((i) => (!categoria || i.categoria === categoria) && (!q || norm(`${i.titulo} ${i.resumo} ${i.impacto}`).includes(q)));
    if (!vis.length) { el("p", { class: "vazio" }, "Nenhuma decisão com esse filtro. Limpe a busca ou escolha outra área.", lista); return; }
    let anoAtual = "";
    let grupo: HTMLElement = lista;
    for (const i of vis) {
      const ano = i.data.slice(0, 4);
      if (ano !== anoAtual) {
        anoAtual = ano;
        const g = el("div", { class: "ano-grupo" }, undefined, lista);
        el("h3", {}, ano, g);
        grupo = el("div", { class: "ano-itens" }, undefined, g);
      }
      const d = el("details", { class: "ato", id: `ato-${i.id}` }, undefined, grupo);
      const s = el("summary", {}, undefined, d);
      el("time", { datetime: i.data }, mesBR(i.data, i.data_precisao), s);
      el("span", { class: "categoria" }, `${i.categoria_rotulo}, ${i.tipo_rotulo.toLowerCase()}`, s);
      el("span", { class: "ato-titulo" }, i.titulo, s);
      const cs = el("span", { class: "carimbos" }, undefined, s);
      for (const c of carimbosDoAto(i)) el("span", { class: "carimbo" }, c, cs);
      const corpoAto = el("div", { class: "ato-corpo" }, undefined, d);
      const daqui = fontesDoAto(i);
      comDados(el("p", {}, undefined, corpoAto), i.resumo, daqui);
      if (i.impacto) { el("h4", {}, "O que mudou", corpoAto); comDados(el("p", {}, undefined, corpoAto), i.impacto, daqui); }
      if (i.numeros.length) {
        el("h4", {}, "Números", corpoAto);
        const ul = el("ul", {}, undefined, corpoAto);
        for (const n of i.numeros) {
          const li = el("li", {}, `${n.rotulo}: `, ul);
          const num = nf(n.valor, n.valor % 1 ? 1 : 0);
          const resto = n.unidade.replace(/^R\$\s*/, "");
          const v = n.unidade === "%" ? `${num}%` : n.unidade.startsWith("R$") ? `R$ ${num}${resto ? ` ${resto}` : ""}` : `${num} ${n.unidade}`;
          link(n.fonte_url, v, li);
        }
      }
      if (i.contraponto) {
        el("h4", {}, "O que diz o governo", corpoAto);
        const p = el("p", { class: "contraponto" }, undefined, corpoAto);
        comDados(p, i.contraponto, i.contraponto_url ? refAto(i, i.contraponto_url) : daqui);
        if (i.contraponto_url) { p.append(" "); link(i.contraponto_url, "Fonte", p); }
      }
      if (i.status) { el("h4", {}, "Situação", corpoAto); el("p", {}, situacao(i.status), corpoAto); }
      el("h4", {}, "Fontes", corpoAto);
      const uf = el("ul", {}, undefined, corpoAto);
      for (const f of i.fontes) {
        const li = el("li", {}, undefined, uf);
        link(f.url, `${f.veiculo}${f.titulo ? `: ${f.titulo}` : ""}`, li);
        if (f.publicado) li.append(` (${dataBR(f.publicado)})`);
      }
      if (i.confianca === "media") el("p", { class: "confianca-media" }, "As fontes não confirmam todos os detalhes.", corpoAto);
    }
  }
  desenhar();
  if (a.notas.length) notas(bloco(corpo), "Como escolhemos", a.notas);
}

/* ------------------------------------------------------------------ método */
function capMetodo(s: Seguranca, p: Plantao | null): void {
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
    "Mudança depois de 2023 não prova que o governo causou a mudança.",
  ], 4);
  const ativas = (p?.fontes_ativas ?? []).filter((f) => f.ok);
  const tipo = (f: Plantao["fontes_ativas"][number]) =>
    f.tipo ?? (f.nome.startsWith("Google Notícias") ? "busca" : /rss|feed/i.test(f.url) ? "imprensa" : "oficial");
  const oficiais = ativas.filter((f) => tipo(f) === "oficial");
  const fontes: (string | Fonte)[] = [
    ...s.fontes.map((f) => ({ url: f.url, veiculo: f.nome ?? f.veiculo })),
    { url: "https://www.cptm.sp.gov.br/", veiculo: "CPTM, Portal da Transparência" },
    { url: "https://www.artesp.sp.gov.br/", veiculo: "Artesp, relatórios anuais" },
  ];
  if (oficiais.length) oficiais.forEach((f) => fontes.push({ url: f.url, veiculo: f.nome }));
  else fontes.push(
    { url: "https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/", veiculo: "ViaMobilidade, situação das Linhas 8 e 9" },
    { url: "https://www.metro.sp.gov.br/", veiculo: "Metrô, situação das linhas" },
  );
  const imprensa = [...new Set(ativas.filter((f) => tipo(f) === "imprensa").map((f) => f.nome))];
  if (ativas.some((f) => tipo(f) === "busca")) imprensa.push("Google Notícias");
  if (imprensa.length) fontes.push(`Imprensa: ${imprensa.join(", ")}.`);
  lista("Fontes", fontes, 4);
  lista("Limites", [
    "O histórico das linhas 8 e 9 começa em maio de 2025 e tem lacunas. Dias sem dados não contam como dias sem falha.",
    "Só a CPTM publica uma série oficial de paralisações desde 2019. As outras linhas não têm série comparável.",
    "Alagamentos entram na lista dos últimos 7 dias, mas a drenagem urbana é, na maior parte, responsabilidade das prefeituras.",
  ], 4);
}

/* ------------------------------------------------------------------ plantão ao vivo */
let versaoPlantao = "";
async function atualizarPlantao(t: Trilhos): Promise<void> {
  const p = await carregarPlantao();
  if (!p) {
    if (!versaoPlantao) { desenharContador(null, t.operador); void quadroSoMetro(); }
    return;
  }
  if (p.atualizado === versaoPlantao) { desenharContador(p, t.operador); return; }
  versaoPlantao = p.atualizado;
  desenharContador(p, t.operador);
  if (p.status.length) desenharQuadro(p.status, p.atualizado); else void quadroSoMetro();
  capSemana(p);
}

/* ------------------------------------------------------------------ início */
async function iniciar(): Promise<void> {
  try {
    const [resumo, trilhos, seg, atos, plantao] = await Promise.all([
      carregar<Resumo>("resumo"), carregar<Trilhos>("trilhos"), carregar<Seguranca>("seguranca"), carregar<Atos>("atos"), carregarPlantao(),
    ]);
    abertura(resumo, atos, seg);
    capSemana(plantao);
    capTrilhos(trilhos);
    capSeguranca(seg);
    capAtos(atos);
    capMetodo(seg, plantao);
    secao("gerado-em").textContent = `Dados atualizados em ${dataBR(resumo.gerado_em, true)}.`;
    await atualizarPlantao(trilhos);
    setInterval(() => void atualizarPlantao(trilhos), 60_000);
  } catch (err) {
    console.error(err);
    const m = document.getElementById("conteudo")!;
    el("p", { class: "vazio" }, "Os dados não carregaram. Recarregue a página.", m);
  }
}

void iniciar();
