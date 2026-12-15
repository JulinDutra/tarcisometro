// Formato dos JSON que o pipeline publica em web/public/data (observatorio/export.py e
// observatorio/sources/plantao/calculo.py). Mudou lá, muda aqui.

/* ------------------------------------------------------------------ fonte de um número */
export interface Ref { url: string; nome: string }
/** Pedaço de frase: texto puro ou número com a fonte dele. */
export type Trecho = string | [string, Ref];
export interface Fonte { url: string; veiculo: string; titulo?: string; publicado?: string }

/* ------------------------------------------------------------------ resumo.json */
export interface Contador { id: string; valor: number | null; rotulo: string; detalhe: string }
export interface Resumo { gerado_em: string; mandato_inicio: string; dias_de_mandato: number; contadores: Contador[]; placar?: Placar }
/** Um número do ano: do 1º de janeiro até o último mês publicado, a média do mesmo trecho de 2019 a 2022 e o do ano anterior. */
export interface NoAno { ano: number; total: number; ate: string; anterior: number | null; antes_mandato: number | null; maior_desde: number | null; fonte: Ref }
export interface Placar {
  ano: number;
  policia: NoAno | null;
  policiais: NoAno | null;
  transito: { ano: number; total: number; ate: string; completo: boolean; ano_anterior_inteiro: number | null; fonte: Ref } | null;
  feminicidios: NoAno | null;
  estupros: (NoAno & { vulneravel: number }) | null;
  homicidios: NoAno | null;
  latrocinios: NoAno | null;
  roubos: NoAno | null;
  imprensa?: Record<string, NumeroImprensa>;
}
export interface NumeroImprensa { valor: number; minimo?: boolean; periodo_inicio: string; periodo_fim: string; publicado: string; extras: Record<string, number>; fonte: Ref }

/* ------------------------------------------------------------------ trilhos.json */
export interface Episodio { linha: string; inicio: string; duracao_min: number; gravidade: string; causa: string; hora_pico: boolean; descricao: string; fonte_url: string }
export interface PorLinha { linha: string; nome: string; episodios: number; dias_cobertos: number; por_30_dias: number; horas_afetadas: number; interrupcoes: number; na_hora_de_pico: number }
export interface Mensal { linha: string; mes: string; dias_cobertos: number; episodios: number; por_30_dias: number | null }
export interface Incidente {
  id: string; data: string; hora_inicio: string; duracao_min: number | null; dominio: string; linhas: string[]; operador: string;
  tipo: string; titulo: string; resumo: string; afetados: number | null; afetados_descricao: string; feridos: number | null;
  mortos: number | null; resposta_oficial: string; fontes: Fonte[]; confianca: string
}
export interface CptmAno { ano: number; total: number; internas: number | null; obs: string | null; linhas: string[]; completo: boolean; ate: string; fonte_url: string }
export interface Operador {
  maior_intervalo_entre_registros: { dias: number; de: string; ate: string } | null;
  fonte: string; linhas_cobertas: string[]; periodo: [string, string]; dias_cobertos: number; episodios: number;
  a_cada_dias: number; dias_desde_a_ultima_registrada: number | null;
  ultima_falha: { momento: string; linha: string; descricao: string } | null;
  duracao_mediana_min: number; horas_afetadas: number; pct_hora_pico: number;
  por_linha: PorLinha[]; mensal: Mensal[]; causas: { causa: string; rotulo: string; episodios: number }[];
  episodios_lista: Episodio[];
}
export interface Trilhos {
  manchete: string; manchete_sub: string; notas: string[];
  operador: Operador | null;
  curados: {
    itens: Incidente[];
    cptm_oficial?: { anos: CptmAno[]; texto: string[] } | null;
    estatisticas?: { id: string; valor: number; fonte_url: string; veiculo: string; comparacao: { valor: number } | null }[];
  };
}

/* ------------------------------------------------------------------ seguranca.json */
export interface Ano { ano: number; mortos: number; pm_servico: number; pm_folga: number; pc: number; vitimas_homicidio: number; mortos_por_100_homicidios: number; completo: boolean; trimestres: number; governo: string }
export interface Seguranca {
  titulo: string; manchete: string; manchete_sub: string; texto: string[]; notas: string[]; fontes: (Fonte & { nome?: string })[];
  comparacao_baseline: { texto: string; ic95: [number, number]; veredito: string; razao: number; taxa_a: number; taxa_b: number; periodo_a: string; periodo_b: string };
  kpis: { ultimo_ano_completo: number; mortos_ultimo_ano: number; horas_por_morte: number; variacao_vs_base_pct: number; mortos_mandato: number; ultimo_trimestre: string };
  janela: { ano: number; meses: number; anos: { ano: number; mortos: number; mortos_ultimo_tri: number; vitimas_homicidio: number | null }[] };
  serie_anual: Ano[];
}

/* ------------------------------------------------------------------ atos.json */
export interface Numero { rotulo: string; valor: number; unidade: string; fonte_url: string }
export interface Ato {
  id: string; data: string; data_precisao: string; titulo: string; categoria: string; categoria_rotulo: string; tipo: string; tipo_rotulo: string;
  resumo: string; impacto: string; numeros: Numero[]; contraponto: string; contraponto_url: string; status: string; fontes: Fonte[]; confianca: string
}
export interface Atos { titulo: string; manchete: string; manchete_sub: string; por_categoria: { categoria: string; rotulo: string; atos: number }[]; itens: Ato[]; notas: string[] }

/* ------------------------------------------------------------------ plantao.json (a cada 10 min) */
export interface PlacarVivo {
  alagamentos: { ano?: number; completo: boolean; cobertura: number; fonte: Ref; total?: number; dias?: number; hoje?: number; ate?: string;
    pior?: { data: string; pontos: number; url: string } | null };
  trilhos: { ano?: number; total: number; descarrilamentos: number; incendios: number; colisoes: number; vitimas: number; veiculos?: string[];
    ultimo: { data: string; linhas: string[]; url: string | null; veiculo: string | null; titulo: string } } | null;
  /** Hora do plantão que trouxe o placar; o pipeline não grava, a página põe. */
  atualizado?: string;
}
export interface FontePlantao { veiculo: string; url: string; publicado: string }
export interface Ocorrencia { id: string; momento: string; dominio: string; linhas: string[]; operador: string | null; titulo: string; tipo: string; confirmada: boolean; conta?: boolean; origem: string; fontes: FontePlantao[] }
export interface StatusLinha { linha: string; nome: string; operador: string; situacao: string; normal: boolean; mensagem: string | null; lido_em: string; fonte_url: string }
export interface FonteAtiva { nome: string; url: string; ok: boolean; tipo?: "oficial" | "busca" | "imprensa"; lido_em: string; erro: string | null }
export interface Plantao {
  atualizado: string;
  contador: {
    dias_desde_a_ultima: number | null;
    ultima: { momento: string; linhas: string[]; titulo: string; fonte: string; url: string; origem: string } | null;
    falhas_hoje: number; falhas_7d: number; por_linha_7d: { linha: string; falhas: number }[];
  };
  status: StatusLinha[];
  ocorrencias: Ocorrencia[];
  fontes_ativas: FonteAtiva[];
  placar?: PlacarVivo;
}

/* ------------------------------------------------------------------ /api/agora (só com a API local) */
export interface LinhaAgora { linha: string; nome: string; situacao: string; operador: string; atualizado: string | null }

/* ------------------------------------------------------------------ fotos */
export interface Foto { src: string; pagina: string; autor: string; licenca: string; sobre: string }
