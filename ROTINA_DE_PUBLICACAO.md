# Rotina de publicação

Nada vai ao ar sem passar por esta rotina: número novo, texto novo, bloco novo ou mudança de cálculo. Quem escreveu não é quem revisa.

## 1. Cada número

- [ ] A fonte é citada: todo número diz de quem é, seja órgão oficial, veículo de imprensa ou pessoa pública.
- [ ] A fonte foi aberta e lida agora, não lembrada. O link leva à página que mostra o número, não à página inicial do órgão.
- [ ] Sem dado oficial publicado, o número vem de veículo de imprensa confiável ou de pessoa pública comprometida com a verdade, e o fato está atestado: a fonte mostra a base (documento, Lei de Acesso, levantamento próprio, registro público), e o texto atribui o número a ela ("pela contagem da TV Globo").
- [ ] O número foi refeito por um segundo caminho (outra consulta, outra tabela, conta à mão) e bateu.
- [ ] O recorte está certo e escrito: estado ou capital, ano inteiro ou parte do ano, quais linhas.
- [ ] Ano incompleto não é comparado com ano completo.
- [ ] Contagem feita a partir da imprensa leva "pelo menos".
- [ ] Nenhuma afirmação de ausência: "dias sem falha", "nenhuma ocorrência", "sem acidentes". As fontes só registram o que foi publicado, e publicam com atraso.
- [ ] Dado ao vivo mostra a hora. Se a fonte parou de responder, o bloco some em vez de mostrar dado velho.

## 2. Confronto com o mundo

- [ ] Para qualquer número sobre os últimos 7 dias: buscar na imprensa do dia (G1, Metrópoles, Folha, Diário do Transporte) e nos perfis das concessionárias. Se a imprensa mostra um fato que o site não tem, o site está errado até prova em contrário.
- [ ] Para qualquer número anual: procurar o mesmo número publicado por outra fonte (imprensa, Fórum Brasileiro de Segurança Pública, relatório do órgão). Diferença sem explicação trava a publicação.

## 3. Cada texto

- [ ] Segue a [linha editorial](LINHA_EDITORIAL.md): diz quem ganha e quem paga.
- [ ] Segue o [manual de redação](MANUAL_DE_REDACAO.md): fala do mundo, não do site; nenhum número repetido em outro bloco.
- [ ] Leitura fria: um revisor que não escreveu o texto lê a página inteira como leitor novo, no celular, e marca toda frase que não entenderia ou não acreditaria.

## 4. Revisão adversária

- [ ] Um revisor recebe a página pronta e esta rotina, sem as conclusões de quem escreveu, e tenta derrubar cada número, abrindo as fontes.
- [ ] Todo apontamento é corrigido ou respondido por escrito antes do envio.

## 5. Antes de enviar

- [ ] `pytest` passa, incluindo o teste que barra frases de ausência e de bastidor no texto do site.
- [ ] `npm run build` passa.
- [ ] A página foi conferida no computador (1440 px) e no celular (375 px).
- [ ] Depois do envio, a página no ar foi aberta e os números conferidos de novo.

## Registro de erros

Cada erro que foi ao ar, e a checagem que agora o impede.

| Data | Erro | Causa | Checagem nova |
|---|---|---|---|
| dez. 2026 | Painel de "22 decisões" sem significado | Contagem sem pergunta por trás | Todo número responde a uma pergunta do leitor |
| dez. 2026 | Gráfico da CPTM com 2026 baixíssimo | Linhas saíram da CPTM no meio do ano | Recorte e ano incompleto conferidos (item 1) |
| dez. 2026 | "2 dias sem falha" nos trilhos | Afirmação de ausência com fontes atrasadas | Proibido afirmar ausência; teste automático |
| 11 dez. 2026 | "2 dias sem falha" de novo | O mesmo contador continuou no ar | Contador trocado por "pelo menos N falhas em 7 dias"; confronto com a imprensa (item 2) |
| 11 dez. 2026 | "0 falhas" nos dias sem registro da grade da semana | Zero mostrado onde só faltava registro | Travessão no lugar do zero: zero de falhas nunca é publicado |
| 11 dez. 2026 | Baixada Santista com 35 mortes pela polícia no 1º tri. de 2024, quando o MP-SP contou 79 | Tabela regional da SSP incompleta, sem confronto com outra fonte | Bloco retirado; número regional só entra confrontado com o MP ou a imprensa (item 2) |
| 11 dez. 2026 | "Sem a privatização, a alta seria de 20,84%" | Fala do governo resumida sem reler a fonte | Fala oficial sempre relida na fonte antes de resumir |
| 11 dez. 2026 | "É pouco provável que essa diferença seja acaso" | Teste que supõe contagens regulares, e as trimestrais variam muito mais | Sem frase de acaso; só a diferença e a fonte |
| 11 dez. 2026 | Horas, duração típica e % na hora do rush das linhas 8 e 9 | Contas feitas sobre cópias esparsas da página da ViaMobilidade | Registro esparso vira só piso de contagem, nunca duração, média ou frequência |
| 11 dez. 2026 | "A polícia mata mais do que antes" no cabeçalho | Frase sem período: em 2023 a polícia matou menos que em 2019, 2020 e 2021 | Comparação diz contra o quê: "mais do que nos quatro anos anteriores", pela média anual do mandato |
| 11 dez. 2026 | Texto impessoal ("o governo de São Paulo", "a polícia paulista") num site de oposição | Enquadramento de classe virou sujeito oculto | Teste barra governo impessoal; a frase diz Tarcísio |
| 11 dez. 2026 | "Pelo menos 12 falhas em 7 dias" contava uma pessoa na via e duas vezes a mesma notícia das linhas 1 e 2 | Acidente com pessoa tratado como falha; notícia de várias linhas confirmava um evento por linha | Só falha do sistema conta; uma notícia confirma um evento só; a grade lê a mesma marca do cartaz; testes automáticos |
| 11 dez. 2026 | 835, +25%, 6,2% e "30% para 25%" repetidos em dois blocos | Cada bloco escrito sem procurar o número nos outros | Busca automática por número repetido na página antes de enviar |
