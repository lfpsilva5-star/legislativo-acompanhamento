# Legislativo por dia

Painel público com o que aconteceu a cada dia no processo legislativo federal: normas novas, votações, sessões, propostas apresentadas, vetos e tramitação.

**Painel:** https://lfpsilva5-star.github.io/legislativo-acompanhamento/

## Como funciona

Todo dia, por volta das 5h23 (horário de Brasília), o GitHub Actions roda o coletor, grava os dados em `site/dados` e publica a página. O GitHub às vezes atrasa execuções agendadas. Cada coleta refaz os últimos sete dias, porque as bases oficiais publicam com atraso.

Se uma fonte não responde, o painel mantém o que já tinha e avisa quais dados faltam.

## Fontes

- [Dados abertos da Câmara](https://dadosabertos.camara.leg.br)
- [Dados abertos do Senado](https://legis.senado.leg.br/dadosabertos), que cobrem também o Congresso e as normas federais
- [INLABS](https://inlabs.in.gov.br), da Imprensa Nacional, para o Diário Oficial da União (opcional)

## Ligar o Diário Oficial

1. Faça o cadastro gratuito em https://inlabs.in.gov.br.
2. No repositório, abra Settings, Secrets and variables, Actions.
3. Crie os segredos `INLABS_EMAIL` e `INLABS_SENHA`. Use uma senha exclusiva para esse cadastro.

A seção aparece na coleta seguinte.

## Atualizar na hora ou refazer um período

Em Actions, abra "Atualizar painel" e clique em "Run workflow". Para refazer dias antigos, informe a data inicial. A base do Senado só permite recuperar a tramitação dos últimos 30 dias.

## Rodar no computador

```
pip install -r requirements.txt
python -m coletor --inicio 2026-12-15 --fim 2026-12-21
python -m http.server -d site
python -m pytest
```

O conteúdo é informativo e não substitui as publicações oficiais.
