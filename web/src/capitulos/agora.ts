// Placa "Trilhos hoje": a contagem de 7 dias e o quadro com a situação de cada linha.
import { dado } from "../citacao";
import { carregarAgora } from "../dados";
import { el, link, secao } from "../dom";
import { dataBR, diaSP, hora, nf, quando } from "../formato";
import { METRO, VIA_MOBILIDADE_8_9 } from "../fontes";
import { linhasTxt, NOME_LINHA, nomeLinha, selo } from "../linhas";
import { detectorDeMudanca, irPara } from "../pecas";
import type { Operador, Plantao, StatusLinha } from "../tipos";

const UM_DIA_MS = 86_400_000;

/** Só se afirma o que foi registrado: dia sem registro não é dia sem falha
    (as declarações oficiais e as notícias chegam com atraso). */
export class Contador {
  private readonly mudou = detectorDeMudanca();

  desenhar(p: Plantao | null, op: Operador | null): void {
    // mais de 24 h sem atualizar: a fonte parou, e a contagem de 7 dias sai do cartaz (ROTINA_DE_PUBLICACAO.md)
    const velho = !p?.atualizado || Date.now() - Date.parse(p.atualizado) > UM_DIA_MS;
    const c = velho ? undefined : p?.contador;
    // dado de outro dia: a janela de 7 dias termina no dia do dado, e o cartaz diz qual é
    const diaDado = p?.atualizado?.slice(0, 10) ?? "";
    const atrasado = !!diaDado && diaDado !== diaSP();
    if (!this.mudou([c?.falhas_7d, c?.ultima?.url, op?.episodios, atrasado])) return;
    const num = secao("placa-numero"), pos = secao("placa-pos"), leg = secao("placa-legenda"), car = secao("placa-carimbo");
    leg.replaceChildren();
    car.hidden = true;
    if (c && c.falhas_7d > 0) {
      const a = el("a", { class: "dado", href: "#semana" }, nf(c.falhas_7d));
      irPara("#semana", a);
      num.replaceChildren(a);
      pos.textContent = `${c.falhas_7d === 1 ? "falha" : "falhas"} nos trens e no metrô de São Paulo ${atrasado ? `nos 7 dias até ${dataBR(diaDado)}` : "em 7 dias"}`;
      const u = c.ultima;
      if (u) {
        const prefixo = u.linhas.length && !/linha/i.test(u.titulo) ? `${linhasTxt(u.linhas)}, ` : "";
        // até 1 dia, o tempo vai em horas: "1 dia" diz pouco quando a falha foi ontem à noite
        const dia = /\d+h\d+/.test(u.titulo) ? quando(u.momento).replace(/, \d+h\d+$/, "") : quando(u.momento);
        const quandoTxt = `${/^\d/.test(dia) ? "em " : ""}${dia}${dia.endsWith(".") ? "" : "."}`;
        leg.append(el("strong", {}, `A mais recente registrada foi ${quandoTxt}`), ` ${prefixo}`);
        link(u.url, u.titulo.replace(/\.$/, ""), leg);
        leg.append(".");
      }
    } else if (op && op.episodios > 0) {
      num.replaceChildren(dado(nf(op.episodios), { url: VIA_MOBILIDADE_8_9, nome: "ViaMobilidade" }));
      pos.textContent = `falhas nas linhas 8 e 9 desde ${dataBR(op.periodo[0])}`;
    } else {
      num.textContent = "?";
      leg.textContent = "Os registros dos últimos dias não carregaram.";
    }
  }
}

/** Linhas com problema uma a uma; as normais agrupadas pela mesma situação. */
export function desenharQuadro(linhasStatus: StatusLinha[], atualizado: string): void {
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

/** Sem plantão, o quadro mostra só o Metrô, lido pela API local. No site estático não há quadro. */
export async function quadroSoMetro(): Promise<void> {
  const linhas = await carregarAgora();
  if (!linhas.length) return;
  desenharQuadro(linhas.map((l) => ({
    linha: l.linha, nome: l.nome, operador: l.operador || "Metrô", situacao: l.situacao,
    normal: /normal|transit|encerrad/i.test(l.situacao), mensagem: null, lido_em: l.atualizado ?? "", fonte_url: METRO,
  })), linhas[0].atualizado ?? "");
}
