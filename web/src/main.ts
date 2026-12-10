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
  return el("div", { class: "cap-corpo" }, undefined, sec);
}
const bloco = (parent: Element, span?: 4 | 5 | 6 | 7 | 8) => el("div", span ? { class: `s${span}` } : {}, undefined, parent);

function numeros(parent: Element, itens: [string, string][]): void {
  const ul = el("ul", { class: "numeros" }, undefined, parent);
  for (const [v, r] of itens) {
    const li = el("li", {}, undefined, ul);
    el("span", { class: "valor" }, v, li);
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

/* ------------------------------------------------------------------ abertura: carrossel de cartazes */
type CorCartaz = "amarelo" | "rosa" | "papel";
interface Cartaz { id: string; aba: string; cor: CorCartaz; href: string; pre: string; num: string; pos: string; legenda: string; carimbo: string }

function cartazSlide(palco: Element, c: Cartaz): void {
  document.getElementById(c.id)?.remove();
  const a = el("a", { class: `cartaz slide ${c.cor}`, id: c.id, href: c.href, role: "tabpanel", "aria-roledescription": "cartaz" }, undefined, palco);
  el("p", { class: "cc-pre" }, c.pre, a);
  el("p", { class: "cc-numero" }, c.num, a);
  el("p", { class: "cc-pos" }, c.pos, a);
  if (c.legenda) el("p", { class: "cc-legenda" }, c.legenda, a);
  el("p", { class: "carimbo" }, c.carimbo, a);
}

/* Troca sozinho a cada 8 s (a barra da aba é o relógio). Para quando a pessoa escolhe um cartaz. */
function carrossel(abasInfo: { id: string; aba: string; cor: CorCartaz }[]): void {
  const palco = secao("carrossel-palco"), ctrl = secao("carrossel-controles"), abas = secao("ci-abas");
  const pausa = secao("ci-pausa") as HTMLButtonElement;
  const slides = abasInfo.map((c) => secao(c.id));
  let atual = 0;
  abas.replaceChildren();
  const mostrar = (i: number, foco = false) => {
    atual = (i + slides.length) % slides.length;
    slides.forEach((s, j) => { s.classList.toggle("ativo", j === atual); s.toggleAttribute("inert", j !== atual); });
    botoes.forEach((b, j) => { b.setAttribute("aria-selected", String(j === atual)); b.tabIndex = j === atual ? 0 : -1; });
    if (foco) botoes[atual].focus();
  };
  const parar = () => { ctrl.classList.add("parado"); pausa.textContent = "Reproduzir"; palco.setAttribute("aria-live", "polite"); };
  const rodar = () => { ctrl.classList.remove("parado"); pausa.textContent = "Pausar"; palco.setAttribute("aria-live", "off"); };
  const botoes = abasInfo.map((c, i) => {
    const b = el("button", { type: "button", class: `ci-aba ${c.cor}`, role: "tab", id: `aba-${c.id}`, "aria-controls": c.id }, undefined, abas);
    el("span", { class: "ci-cor", "aria-hidden": "true" }, undefined, b);
    el("span", { class: "ci-nome" }, c.aba, b);
    el("span", { class: "ci-barra", "aria-hidden": "true" }, undefined, b);
    slides[i].setAttribute("aria-labelledby", b.id);
    b.addEventListener("click", () => { parar(); mostrar(i); });
    return b;
  });
  abas.addEventListener("keydown", (e) => {
    const passo = ({ ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 } as Record<string, number>)[e.key];
    if (passo) { e.preventDefault(); parar(); mostrar(atual + passo, true); }
    else if (e.key === "Home" || e.key === "End") { e.preventDefault(); parar(); mostrar(e.key === "Home" ? 0 : slides.length - 1, true); }
  });
  pausa.addEventListener("click", () => (ctrl.classList.contains("parado") ? rodar() : parar()));
  ctrl.addEventListener("animationend", (e) => { if (e.animationName === "enche") mostrar(atual + 1); });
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
  ctrl.hidden = false;
  mostrar(0);
}

function abertura(resumo: Resumo, trilhos: Trilhos, atos: Atos, seg: Seguranca): void {
  const inicio = new Date(`${resumo.mandato_inicio}T00:00:00-03:00`);
  const dia = Math.floor((Date.now() - inicio.getTime()) / 86_400_000) + 1;
  secao("dia-mandato").textContent = `Dia ${nf(dia)} do mandato`;

  const palco = secao("carrossel-palco");
  const op = trilhos.operador;
  const k = seg.kpis;
  const cartazes: Cartaz[] = [
    { id: "cartaz-policia", aba: "Polícia", cor: "rosa", href: "#seguranca", pre: `Em ${k.ultimo_ano_completo}, a polícia matou`,
      num: nf(k.mortos_ultimo_ano), pos: "pessoas", legenda: `Uma a cada ${nf(k.horas_por_morte, 1)} horas. ${seg.manchete_sub}`, carimbo: "Operação especial" },
    { id: "cartaz-atos", aba: "Decisões", cor: "papel", href: "#atos", pre: "Desde 2023,",
      num: nf(atos.itens.length), pos: "decisões do governo", legenda: atos.manchete_sub, carimbo: "Atividade programada" },
  ];
  if (op) {
    const [a, m] = op.periodo[0].split("-").map(Number);
    cartazes.unshift({ id: "cartaz-linhas89", aba: "Linhas 8 e 9", cor: "amarelo", href: "#trilhos", pre: `Desde ${MESES[m - 1].replace(".", "")} de ${a},`,
      num: nf(op.episodios), pos: "falhas nas linhas 8 e 9", legenda: `Uma a cada ${nf(op.a_cada_dias, 1)} dias, em cada linha.`, carimbo: "Operação com impacto pontual" });
  }
  cartazes.forEach((c) => cartazSlide(palco, c));
  carrossel([{ id: "placa", aba: "Trilhos hoje", cor: "amarelo" }, ...cartazes]);
}

function desenharContador(p: Plantao | null, op: Operador | null): void {
  const num = secao("placa-numero"), pos = secao("placa-pos"), leg = secao("placa-legenda"), car = secao("placa-carimbo");
  leg.replaceChildren();
  car.hidden = true;
  const c = p?.contador;
  if (c && c.dias_sem_falha !== null && c.ultima) {
    num.textContent = nf(c.dias_sem_falha);
    pos.textContent = `${c.dias_sem_falha === 1 ? "dia" : "dias"} sem falha nos trilhos de São Paulo`;
    const u = c.ultima;
    const prefixo = u.linhas.length && !/linha/i.test(u.titulo) ? `${linhasTxt(u.linhas)}, ` : "";
    leg.append(el("strong", {}, "Última: "), `${prefixo}${quando(u.momento)}. ${u.titulo.replace(/\.$/, "")}. Fonte: `);
    link(u.url, u.fonte, leg);
    leg.append(".");
    if (c.falhas_7d > 0) { car.textContent = `${plural(c.falhas_7d, "falha", "falhas")} em 7 dias`; car.hidden = false; }
  } else if (op && op.dias_desde_ultima_falha !== null && op.ultima_falha) {
    num.textContent = nf(op.dias_desde_ultima_falha);
    pos.textContent = `${op.dias_desde_ultima_falha === 1 ? "dia" : "dias"} sem falha nas linhas 8 e 9`;
    leg.append(el("strong", {}, "Última: "), `${nomeLinha(op.ultima_falha.linha)}, ${quando(op.ultima_falha.momento)}. Fonte: `);
    link("https://trilhos.motiva.com.br/viamobilidade8e9/situacao-das-linhas/", "ViaMobilidade", leg);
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
  if (op) {
    const topo = bloco(corpo);
    el("h3", {}, "Linhas 8 e 9, aviso por aviso", topo);
    numeros(topo, [
      [nf(op.dias_cobertos), `dias com registro, de ${dataBR(op.periodo[0])} a ${dataBR(op.periodo[1])}`],
      [`${nf(op.horas_afetadas, 0)} h`, "de circulação prejudicada, somadas"],
      [duracao(op.duracao_mediana_min), "de duração típica (mediana)"],
      [`${nf(op.pct_hora_pico, 0)}%`, "começaram na hora do rush"],
    ]);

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
    for (const tx of cptm.texto) el("p", {}, tx, box);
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
    const pf = el("p", { class: "nota" }, iqs.melhora ? `${iqs.melhora} Fonte: ` : "Fonte: ", ba);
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
      el("p", {}, inc.resumo, li);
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
  for (const p of s.texto) el("p", {}, p, tx);
  const c = s.comparacao_baseline;
  const box = el("div", { class: "destaque" }, undefined, tx);
  el("p", {}, c.texto, box);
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
  el("p", { class: "texto" }, s.baixada.texto, bb);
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
      const d = el("details", { class: "ato" }, undefined, grupo);
      const s = el("summary", {}, undefined, d);
      el("time", { datetime: i.data }, mesBR(i.data, i.data_precisao), s);
      el("span", { class: "categoria" }, `${i.categoria_rotulo}, ${i.tipo_rotulo.toLowerCase()}`, s);
      el("span", { class: "ato-titulo" }, i.titulo, s);
      const cs = el("span", { class: "carimbos" }, undefined, s);
      for (const c of carimbosDoAto(i)) el("span", { class: "carimbo" }, c, cs);
      const corpoAto = el("div", { class: "ato-corpo" }, undefined, d);
      el("p", {}, i.resumo, corpoAto);
      if (i.impacto) { el("h4", {}, "O que mudou", corpoAto); el("p", {}, i.impacto, corpoAto); }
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
        const p = el("p", { class: "contraponto" }, i.contraponto, corpoAto);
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
  if (p.atualizado === versaoPlantao) return;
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
    abertura(resumo, trilhos, atos, seg);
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
