// Fotos de fundo do Wikimedia Commons, de licença livre, sempre com crédito.
import { CELULAR_MQ, el, link } from "./dom";
import type { Foto } from "./tipos";

const COMMONS = "https://thumb.wikimedia.org/wikipedia/commons/thumb/";

export const FOTOS = {
  trilhosHoje: { src: COMMONS + "b/b5/Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush%2C_S%C3%A3o_Paulo.jpg/1280px-Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush%2C_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Tubular_passageway_of_a_CPTM_Line_9-Emerald_station_during_the_evening_rush,_S%C3%A3o_Paulo.jpg", autor: "Wilfredo Rodríguez", licenca: "CC0", sobre: "Linha 9-Esmeralda na hora do rush, 2016" },
  policia: { src: COMMONS + "b/b8/Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg/1280px-Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Viaturas_da_Pol%C3%ADcia_Militar_de_S%C3%A3o_Paulo.jpg", autor: "Alexandre Carvalho/A2img", licenca: "CC BY 2.0", sobre: "Viaturas da PM, 2017" },
  trivia: { src: COMMONS + "5/5a/Esta%C3%A7%C3%A3o_Calmon_Viana_%28Linha_11_Coral%2C_CPTM%29_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg/1280px-Esta%C3%A7%C3%A3o_Calmon_Viana_%28Linha_11_Coral%2C_CPTM%29_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Esta%C3%A7%C3%A3o_Calmon_Viana_(Linha_11_Coral,_CPTM)_%E2%80%A2_placa_e_trem_S%C3%A9rie_2000.jpg", autor: "Geogast", licenca: "CC BY 4.0", sobre: "Estação Calmon Viana, Linha 11-Coral, 2020" },
  agua: { src: COMMONS + "6/6f/Reservat%C3%B3rio_da_Sabesp_%28Vila_Jaguara%29_01.jpg/1280px-Reservat%C3%B3rio_da_Sabesp_%28Vila_Jaguara%29_01.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Reservat%C3%B3rio_da_Sabesp_(Vila_Jaguara)_01.jpg", autor: "Dornicke", licenca: "CC BY-SA 4.0", sobre: "Reservatório da Sabesp na Vila Jaguara, 2016" },
  professores: { src: COMMONS + "8/80/%282015-03-27%29_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_%2816796045749%29.jpg/1280px-%282015-03-27%29_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_%2816796045749%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:(2015-03-27)_-_Greve_dos_professores_estaduais_de_S%C3%A3o_Paulo_-_10_-_Romerito_Pontes_(16796045749).jpg", autor: "Romerito Pontes", licenca: "CC BY 2.0", sobre: "Greve de professores da rede estadual, 2015" },
  educacao: { src: COMMONS + "6/6d/Secundaristas_protestam_contra_a_m%C3%A1fia_da_merenda-5.jpg/1280px-Secundaristas_protestam_contra_a_m%C3%A1fia_da_merenda-5.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Secundaristas_protestam_contra_a_m%C3%A1fia_da_merenda-5.jpg", autor: "Rovena Rosa/Agência Brasil", licenca: "CC BY 3.0", sobre: "Secundaristas contra a máfia da merenda, 2016" },
  economia: { src: COMMONS + "e/e7/Bovespa%2C_S%C3%A3o_Paulo_city_downtown.jpg/1280px-Bovespa%2C_S%C3%A3o_Paulo_city_downtown.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Bovespa,_S%C3%A3o_Paulo_city_downtown.jpg", autor: "Wilfredo Rodríguez", licenca: "CC BY-SA 4.0", sobre: "Entrada da bolsa de valores, no centro de São Paulo, 2017" },
  moradia: { src: COMMONS + "d/d6/Parais%C3%B3polis_II.jpg/1280px-Parais%C3%B3polis_II.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Parais%C3%B3polis_II.jpg", autor: "Vilar Rodrigo", licenca: "CC BY-SA 3.0", sobre: "Paraisópolis, na Zona Sul de São Paulo, 2014" },
  pressao: { src: COMMONS + "d/d3/MTST_-_ABr-Masp_2014.jpg/1280px-MTST_-_ABr-Masp_2014.jpg", pagina: "https://commons.wikimedia.org/wiki/File:MTST_-_ABr-Masp_2014.jpg", autor: "Marcelo Camargo/Agência Brasil", licenca: "CC BY 3.0 BR", sobre: "Marcha do MTST no vão livre do Masp, 2013" },
  trilhos: { src: COMMONS + "1/16/Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station%2C_S%C3%A3o_Paulo.jpg/1280px-Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station%2C_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Evening_rush_on_the_Line_4-Yellow_platform_at_Pinheiros_station,_S%C3%A3o_Paulo.jpg", autor: "Wilfredo Rodríguez", licenca: "CC0", sobre: "Linha 4-Amarela em Pinheiros, 2016" },
  seguranca: { src: COMMONS + "b/b5/Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg/1280px-Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Pol%C3%ADcia_Militar_in_Avenida_Paulista_2.jpg", autor: "Wilfredo Rodríguez", licenca: "CC BY-SA 4.0", sobre: "Policiais militares na Avenida Paulista, 2016" },
  atos: { src: COMMONS + "a/ab/Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg/1280px-Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Sede_da_Assembleia_Legislativa_do_Estado_de_S%C3%A3o_Paulo.jpg", autor: "Marco Antônio Cardelino", licenca: "CC BY 4.0", sobre: "Sede da Assembleia Legislativa, 2024" },
  trensFalhas: { src: COMMONS + "d/d7/TUE_Serie_7000_ViaMobilidade_%282023%29.jpg/1280px-TUE_Serie_7000_ViaMobilidade_%282023%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:TUE_Serie_7000_ViaMobilidade_(2023).jpg", autor: "Sorocabano 32", licenca: "CC0", sobre: "Trem da ViaMobilidade na estação Osasco, 2023" },
  choque: { src: COMMONS + "7/72/Tropa_de_Choque_em_forma%C3%A7%C3%A3o_Pra%C3%A7a_do_Ciclista%2C_Movimento_Passe_Livre_S%C3%A3o_Paulo%2C_2016.jpg/1280px-Tropa_de_Choque_em_forma%C3%A7%C3%A3o_Pra%C3%A7a_do_Ciclista%2C_Movimento_Passe_Livre_S%C3%A3o_Paulo%2C_2016.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Tropa_de_Choque_em_forma%C3%A7%C3%A3o_Pra%C3%A7a_do_Ciclista,_Movimento_Passe_Livre_S%C3%A3o_Paulo,_2016.jpg", autor: "AmandaLemosNeuroMat", licenca: "CC BY-SA 4.0", sobre: "Tropa de Choque diante de ato contra o aumento da tarifa, 2016" },
  saude: { src: COMMONS + "2/2a/Heliopolis.jpg/1280px-Heliopolis.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Heliopolis.jpg", autor: "funcionário do hospital", licenca: "CC0", sobre: "Pronto-socorro do Hospital Heliópolis, 2012" },
  saudeFila: { src: "https://upload.wikimedia.org/wikipedia/commons/4/41/Pronto_Socorro_-_Hospital_das_Cl%C3%ADnicas_FMUSP_%281994%29_II.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Pronto_Socorro_-_Hospital_das_Cl%C3%ADnicas_FMUSP_(1994)_II.jpg", autor: "Regina Costa e Silva/A2 Fotografia", licenca: "domínio público", sobre: "Pronto-socorro do Hospital das Clínicas, 1994" },
  "agua-luz": { src: COMMONS + "2/29/Apag%C3%A3o_em_S%C3%A3o_Paulo_10_11_2009_%284099620574%29.jpg/1280px-Apag%C3%A3o_em_S%C3%A3o_Paulo_10_11_2009_%284099620574%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Apag%C3%A3o_em_S%C3%A3o_Paulo_10_11_2009_(4099620574).jpg", autor: "Luiz Pantoja", licenca: "CC BY 2.0", sobre: "Apagão em São Paulo, 2009" },
  torneira: { src: COMMONS + "2/22/Tap-gb0fe5d2cc_1920.jpg/1280px-Tap-gb0fe5d2cc_1920.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Tap-gb0fe5d2cc_1920.jpg", autor: "Vien Hoang", licenca: "CC0", sobre: "Torneira aberta, 2016" },
  semana: { src: COMMONS + "8/87/Alagamento_Taboao_-_3348_%288436821124%29.jpg/1280px-Alagamento_Taboao_-_3348_%288436821124%29.jpg", pagina: "https://commons.wikimedia.org/wiki/File:Alagamento_Taboao_-_3348_(8436821124).jpg", autor: "Jardiel Carvalho", licenca: "CC BY 2.0", sobre: "Alagamento em Taboão da Serra, 2013" },
} satisfies Record<string, Foto>;

/** Foto de fundo da faixa de um capítulo, se houver uma com o id dele. */
export const fotoDoCapitulo = (id: string): Foto | undefined => (FOTOS as Record<string, Foto>)[id];

/* A foto só baixa quando chega perto da tela (no carrossel, quando o cartaz entra). No celular vem com 960 px. */
export function carregarFoto(d: Element | null): void {
  if (!(d instanceof HTMLElement) || !d.dataset.src) return;
  d.style.backgroundImage = `url("${d.dataset.src}")`;
  delete d.dataset.src;
}

const obsFoto = "IntersectionObserver" in window
  ? new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { carregarFoto(e.target); obsFoto?.unobserve(e.target); } }), { rootMargin: "700px 0px" })
  : null;

export function fotoFundo(alvo: Element | null, f: Foto): void {
  if (!alvo) return;
  alvo.classList.add("com-foto");
  const d = el("div", { class: "foto", "aria-hidden": "true" }, undefined, alvo);
  d.dataset.src = window.matchMedia(CELULAR_MQ).matches ? f.src.replace("/1280px-", "/960px-") : f.src;
  if (alvo.classList.contains("slide")) { /* o carrossel carrega */ } else if (obsFoto) obsFoto.observe(d); else carregarFoto(d);
  const c = el("p", { class: "credito" }, `${f.sobre}. Foto: `, alvo);
  link(f.pagina, f.autor, c);
  c.append(`, ${f.licenca}.`);
}
