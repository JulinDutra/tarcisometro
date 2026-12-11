# Segurança

## Como relatar

Não abra issue pública. Use o relato privado do GitHub: aba **Security** do repositório,
botão **Report a vulnerability**. Diga o que achou, como reproduzir e o que alguém poderia fazer
com a falha.

## O que interessa

- A API (`api/app.py`): consulta que escape dos parâmetros, leitura de arquivo fora de
  `data/`, contorno do limite de pedidos por IP.
- Os workflows (`.github/workflows`): vazamento de token ou execução de código vindo de fora.
- O site: injeção de HTML a partir dos dados coletados.

O site publicado é estático, não tem login e não guarda dado de quem lê.
