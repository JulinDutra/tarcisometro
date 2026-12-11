# Como contribuir

Correção de número, fonte quebrada, falha que o site não registrou, código: tudo é bem-vindo.
Antes de tudo, leia a [linha editorial](LINHA_EDITORIAL.md), o [manual de redação](MANUAL_DE_REDACAO.md)
e a [rotina de publicação](ROTINA_DE_PUBLICACAO.md). Nada vai ao ar sem passar pela rotina.

## Número errado ou fonte quebrada

Abra uma issue com o modelo "Número errado ou fonte quebrada". Diga onde o número está na página,
o que a fonte diz e o link da página da fonte que mostra o número.

## Preparar o ambiente

Requisitos: Python 3.12+ e Node 20.19+.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
npm ci --prefix web
```

Sem dados coletados, a página não tem o que mostrar. Colete uma vez (leva alguns minutos):

```powershell
.\.venv\Scripts\python -m observatorio tudo
```

Ou restaure o estado publicado no release `estado` do repositório:

```powershell
.\.venv\Scripts\python -m observatorio estado restaurar estado.tar.gz
```

## Antes de abrir o pull request

```powershell
.\.venv\Scripts\python -m pytest -q tests
```

```powershell
npm --prefix web run build
```

O `pytest` inclui o teste que barra, no texto do site, frase de ausência ("dias sem falha"),
frase de bastidor e governo impessoal. Confira a página no computador (1440 px) e no celular (375 px).

Mensagem de commit em português, dizendo o que muda para quem lê o site:
"Segunda linha do placar com crimes", e não "refatora placar.ts".

## Como o código está montado

```
observatorio/            pipeline em Python: coleta, transforma e exporta
  __main__.py            linha de comando; FONTES registra as fontes diárias
  config.py              caminhos, linhas, intervalo entre pedidos
  http.py                Cliente HTTP: espera por site, tentativas, cópia no bronze
  storage.py             DuckDB: connect(), registrado(), gravação de camadas
  arquivos.py            gravação atômica e publicação dos JSON do site
  sources/               uma fonte por módulo: ingest() baixa, transform() tipa
  sources/plantao/       plantão de 10 em 10 minutos: coleta, silver, agenda, placar, cálculo
  analysis/              números e textos de cada capítulo (camada gold)
  export.py              gold para web/public/data
api/app.py               API local (FastAPI), só para desenvolvimento
web/src/                 site (TypeScript, Vite, d3-scale)
  main.ts                entrada: carrega os JSON e monta os capítulos
  tipos.ts               formato dos JSON; mudou no pipeline, muda aqui
  capitulos/             um módulo por capítulo da página
  plantao.ts             atualização ao vivo, a cada minuto
  dom.ts, formato.ts, citacao.ts, linhas.ts, fotos.ts, pecas.ts, charts.ts
data/curated/            bases curadas à mão, cada item com fonte
data/semente/            cópia das respostas da SSP, que não responde ao GitHub
tests/                   pytest
```

## Padrões do código

- **Recurso aberto tem dono e fecha sozinho.** Conexão do DuckDB, cliente HTTP e a trava do
  histórico do CGE abrem num `with`. Tabela registrada no DuckDB sai no `finally`
  (`storage.registrado`). No site, o gráfico para de observar a largura quando sai da página,
  toda busca tem prazo e o plantão devolve a função que para a atualização.
- **Arquivo nunca aparece pela metade.** Grava num `.tmp` e troca com `os.replace`
  (`arquivos.gravar_atomico`, `storage.copiar_parquet`).
- **Dependência entra pelo construtor.** `Cliente`, `Coletor`, `Limitador`, `LimitePorIP` e
  `CacheTTL` recebem relógio, espera, transporte ou cliente, com o real como padrão. O teste
  passa o falso (`httpx.MockTransport`, relógio parado). Na API, os dados chegam por `Depends`.
- **Fonte nova não mexe no resto.** Fonte diária: um módulo com `ingest()` e `transform()` e uma
  linha em `FONTES` de `observatorio/__main__.py`. Fonte do plantão: um `FonteStatus` em
  `sources/status_linhas.FONTES`.
- **Valor que viaja entre camadas não muda.** `Fetched`, `FonteStatus` e `Dados` são
  `dataclass(frozen=True)`.
- **Um lugar só.** Endereço de fonte citado pelo site fica em `web/src/fontes.ts` ou no módulo
  da fonte em Python. Regra repetida vira função (`legendaGovernos`, `corDoGoverno`,
  `cge_url_do_dia`).
- **Número no site sempre com fonte.** Use `dado()`, `trechos()` ou `comDados()` de
  `web/src/citacao.ts`: o número vira link para a fonte.
- **Texto do site fala do mundo.** Nunca do site, dos dados ou do gráfico. Nunca afirma
  ausência. O responsável tem nome.

## Conduta

Veja o [código de conduta](CODE_OF_CONDUCT.md). Falha de segurança não vai em issue pública:
veja [SECURITY.md](SECURITY.md).
