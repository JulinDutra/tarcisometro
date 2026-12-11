# Tarcisômetro

Site que mede o governo de São Paulo (desde 1º de janeiro de 2023) com dados públicos:
falhas nas linhas de trem, mortes pela polícia e decisões do governo.

O site segue a [linha editorial](LINHA_EDITORIAL.md), escreve pelo [manual de redação](MANUAL_DE_REDACAO.md) e só publica depois da [rotina de publicação](ROTINA_DE_PUBLICACAO.md).

## Como rodar

Requisitos: Python 3.12+ e Node 20.19+.

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements-dev.txt
npm ci --prefix web
```

Coletar, transformar e exportar tudo (a primeira coleta leva alguns minutos, o cliente espera 1,5 s entre pedidos ao mesmo site):

```powershell
.\.venv\Scripts\python -m observatorio tudo
```

Ver o site em desenvolvimento (API na porta 8010, site na 5173):

```powershell
.\.venv\Scripts\python -m uvicorn api.app:app --port 8010
```

```powershell
npm --prefix web run dev
```

Outros comandos: `coletar-fontes`, `transformar`, `exportar` e `coletar --intervalo 300`
(guarda o status do Metrô a cada 5 minutos para montar a série histórica).

Testes: `.\.venv\Scripts\python -m pytest -q tests` e `npm --prefix web run build`.

Como contribuir, como o código está montado e os padrões que ele segue: [CONTRIBUTING.md](CONTRIBUTING.md).

## Publicar

O site no ar é estático (GitHub Pages) e a coleta roda no GitHub Actions
(`.github/workflows/coleta.yml`):

- a cada 10 minutos: `python -m observatorio plantao` e o site é montado e publicado de novo;
- na primeira coleta depois das 6h30 (São Paulo) de cada dia: `python -m observatorio tudo` antes do plantão;
- a cada push na `main` que mexe no código ou nas bases curadas: `transformar`, `exportar` e plantão.

O agendamento de 10 em 10 minutos do GitHub pode passar horas sem disparar. Por isso cada
coleta termina com o job `proxima`, que espera completar 10 minutos desde o início da execução e
dispara a seguinte (`gh workflow run`), a menos que já haja outra na fila. O agendamento fica
como reserva: se a corrente parar, a próxima execução agendada a reacende. Para parar a corrente,
cancele a execução que estiver no job `proxima`.

Alternativa sem a corrente: um serviço de cron externo (cron-job.org, por exemplo) chamando
`POST /repos/<dono>/<repo>/actions/workflows/coleta.yml/dispatches` com `{"ref": "main"}` a cada
10 minutos. Precisa de uma conta nesse serviço e de um token do GitHub com permissão de Actions
no repositório, criados pelo dono do repositório.

Cada execução começa do zero. O que precisa passar de uma para outra (bronze das fontes
diárias, silver, gold, o DuckDB e os JSON do site) vai em `estado.tar.gz`, guardado no cache
das Actions a cada execução e, uma vez por dia, no release `estado` do repositório. O bronze do
plantão não é guardado na nuvem.

Primeira publicação, a partir de uma máquina com os dados já coletados:

```powershell
.\.venv\Scripts\python -m observatorio estado empacotar estado.tar.gz
gh release create estado estado.tar.gz --prerelease --title "Estado do pipeline" --notes "Cópia inicial dos dados."
gh api -X POST repos/{dono}/{repositorio}/pages -f build_type=workflow
gh workflow run coleta.yml -f completo=false
```

Sem o release `estado`, o workflow avisa e não publica nada.

O site da SSP-SP não responde aos servidores do GitHub. Por isso a resposta bruta das três fontes
da SSP fica em `data/semente`, no próprio repositório, e cada execução na nuvem a copia para o
bronze quando ela é mais nova. Quando a SSP publicar um mês ou um trimestre novo, num computador
no Brasil:

```powershell
.\.venv\Scripts\python -m observatorio coletar-fontes
.\.venv\Scripts\python -m observatorio estado semente
git add data/semente; git commit -m "Dados novos da SSP"; git push
```

Para rodar tudo localmente: `npm --prefix web run build` gera `web/dist`, com os dados em
`web/dist/data/*.json`. A API (`uvicorn api.app:app`) também serve `web/dist` se a pasta existir.

## Como os dados são montados

Camadas no DuckDB (`data/warehouse.duckdb`) com cópia em Parquet:

- **bronze**: resposta original de cada fonte, com um arquivo `.meta` (URL, data da coleta, sha256).
- **silver**: tabelas tipadas por fonte.
- **gold**: métricas e textos de cada capítulo, exportados para `web/public/data`.
- **quality**: checagens que rodam a cada atualização. O site publica a lista na seção Método.

| Fonte | O que dá | Código |
|---|---|---|
| SSP-SP, tabelas trimestrais | mortes por intervenção policial por região, 2017 em diante | `observatorio/sources/ssp_trimestral.py` |
| SSP-SP, dados mensais | vítimas de homicídio doloso, roubos e estupros, mês a mês | `observatorio/sources/ssp_mensal.py` |
| SSP-SP, violência contra a mulher | vítimas de feminicídio, mês a mês, 2018 em diante | `observatorio/sources/ssp_mulher.py` |
| ViaMobilidade (Motiva) + Internet Archive | avisos de status das linhas 8 e 9, maio de 2025 em diante | `observatorio/sources/operador_log.py` |
| Metrô de SP, situação das linhas | status ao vivo das linhas 1, 2, 3, 4, 5, 15 e 17 | `observatorio/sources/metro_live.py` |
| Direto dos Trens (opcional) | histórico de status de todas as linhas desde 2019 | `observatorio/sources/direto_dos_trens.py` |
| Bases curadas | decisões do governo, incidentes noticiados, números oficiais (paralisações da CPTM, índice de qualidade da Artesp) e números sem série aberta que a imprensa publicou (denúncias de violência contra pessoas LGBT ao Disque 100), com fontes | `data/curated/*.json` |

### Histórico de todas as linhas desde 2019

O projeto Direto dos Trens mantém o histórico de status de todas as linhas da CPTM e do Metrô.
O acesso pede um token gratuito para uso não comercial, solicitado por e-mail ao mantenedor
(o endereço está na página do projeto). Com o token:

```powershell
$env:DIRETO_DOS_TRENS_TOKEN = "seu-token"
.\.venv\Scripts\python -m observatorio tudo
```

Isso libera a comparação de todas as linhas com 2019–2022 no capítulo Trilhos.

## Regras do projeto

- Só dados públicos, com link para a fonte. Nada estimado ou inventado.
- Comparações por taxa, contra 2019–2022 (os quatro anos antes do mandato).
- Número que favorece o governo aparece do mesmo jeito.
- Cada decisão traz a resposta oficial quando existe.
- A ironia fica nos títulos. Números e textos dos itens são neutros.
- O site não usa marca, brasão ou identidade visual do governo e diz isso no rodapé.

## Limites conhecidos

- Os avisos das linhas 8 e 9 só existem a partir de maio de 2025; períodos sem cópia arquivada ficam fora das taxas.
- Incidentes noticiados medem o que a imprensa registrou, não todas as falhas.
- Enchentes urbanas são, na maior parte, responsabilidade municipal; só entram com decisão estadual documentada.
- Os dados abertos da Alesp estavam fora do ar durante a construção, por isso não há votações da Assembleia. Vetos do governador entram como decisões.

## Licença

- Código (`observatorio/`, `api/`, `web/src/`, `tests/`): [MIT](LICENSE).
- Textos do site e bases curadas (`data/curated/`): [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.pt-br).
  Cite o Tarcisômetro e mantenha a mesma licença.
- Dados de órgãos públicos e trechos de imprensa seguem as regras de cada fonte, citada ao lado de cada número.
- Fotos do Wikimedia Commons: licença e autor no crédito de cada foto.
- Fonte Archivo: SIL Open Font License, pelo pacote `@fontsource-variable/archivo`.
