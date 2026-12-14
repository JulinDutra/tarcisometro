// Cobrar: os próximos atos de rua e onde reclamar de cada serviço, de pressao.json.
import { el, link, secao } from "../dom";
import { MESES, SEMANA, diaSP } from "../formato";
import { capitulo } from "../pecas";
import type { Ref } from "../tipos";

interface Canal { quem: string; contato: string; url: string; quando: string }
interface Setor { id: string; nome: string; canais: Canal[] }
interface Protesto { id: string; titulo: string; data: string; hora: string; local: string; cidade: string; chamada: string; fonte: Ref }
export interface Pressao { setores: Setor[]; protestos: Protesto[] }

export function capPressao(p: Pressao): void {
  // ato que já passou sai sozinho; sem ato marcado, ficam os dos últimos 60 dias
  const hoje = diaSP(0);
  const proximos = p.protestos.filter((a) => a.data >= hoje).sort((a, b) => a.data.localeCompare(b.data));
  const recentes = p.protestos.filter((a) => a.data < hoje && a.data >= diaSP(60)).sort((a, b) => b.data.localeCompare(a.data)).slice(0, 3);
  const atos = proximos.length ? proximos : recentes;
  if (!atos.length && !p.setores.length) return;
  const corpo = capitulo("pressao", "titulo-pressao", "Cobre Tarcísio",
    "Na rua, no próximo ato. No balcão de cada serviço, até a queixa chegar a quem manda nele.", "");
  secao("pressao").hidden = false;

  if (atos.length) {
    const b = el("div", { class: "rua" }, undefined, corpo);
    el("h3", {}, proximos.length ? "Próximos atos" : "Atos recentes", b);
    const ul = el("ul", { class: "rua-lista" }, undefined, b);
    for (const a of atos) {
      const [ano, mes, dia] = a.data.split("-").map(Number);
      const semana = SEMANA[new Date(Date.UTC(ano, mes - 1, dia)).getUTCDay()];
      const li = el("li", { class: "cartaz rua-cartaz", id: `rua-${a.id}` }, undefined, ul);
      const d = el("p", { class: "rua-data" }, undefined, li);
      el("span", { class: "rua-dia" }, String(dia), d);
      el("span", { class: "rua-mes" }, String(ano) === hoje.slice(0, 4) ? MESES[mes - 1] : `${MESES[mes - 1]} ${ano}`, d);
      el("p", { class: "rua-hora" }, [semana, a.hora].filter(Boolean).join(", "), li);
      el("h4", { class: "rua-titulo" }, a.titulo, li);
      el("p", { class: "rua-local" }, a.cidade === "São Paulo" ? a.local : `${a.local}, ${a.cidade}`, li);
      const c = el("p", { class: "rua-chamada" }, `Chamada: ${a.chamada}. `, li);
      link(a.fonte.url, a.fonte.nome, c);
    }
  }

  if (p.setores.length) {
    const b = el("div", { class: "balcao" }, undefined, corpo);
    el("h3", {}, "Onde reclamar", b);
    el("p", { class: "balcao-intro" }, "Reclame primeiro na empresa e anote o protocolo. Sem solução, leve o protocolo à ouvidoria dela, à agência que a fiscaliza ou ao Fala.SP.", b);
    const ul = el("ul", { class: "balcao-lista" }, undefined, b);
    for (const s of p.setores) {
      const li = el("li", { class: "balcao-setor", id: `balcao-${s.id}` }, undefined, ul);
      el("h4", {}, s.nome, li);
      // a ordem é a da escada: a empresa, quem a regula, quem manda
      const ol = el("ol", {}, undefined, li);
      for (const c of s.canais) {
        const item = el("li", {}, undefined, ol);
        link(c.url, c.quem, el("p", { class: "balcao-quem" }, undefined, item));
        if (c.contato) el("p", { class: "balcao-contato" }, c.contato, item);
        if (c.quando) el("p", { class: "balcao-quando" }, c.quando, item);
      }
    }
  }
}
