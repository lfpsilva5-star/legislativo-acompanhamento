# Painel "Legislativo por dia": desenho

**Objetivo.** Acompanhar, dia a dia e por link público, o que aconteceu no processo legislativo federal: normas novas, votações, sessões, propostas apresentadas, vetos e tramitação.

**Aprovado pelo usuário em 22/12/2026:** seções do painel, repositório público, publicação a partir da `main`, atualização diária automática e histórico desde 01/12/2026.

## Abordagens
1. **GitHub Actions + arquivos JSON + página estática (escolhida).** Sem servidor nem custo, e o histórico fica no próprio repositório.
2. Página que consulta as bases na hora: dispensa coleta, mas fica lenta, depende das bases no ar e não guarda histórico.
3. Servidor com banco de dados: busca mais forte, porém com custo e manutenção.

## Regras
- Fontes: dados abertos da Câmara e do Senado (que cobre o Congresso e as normas). O Diário Oficial entra pelo INLABS, da Imprensa Nacional, se houver cadastro.
- O Planalto recusa clientes automáticos pelo identificador, não pelo país. O painel não o coleta: o texto da norma é aberto pelo Senado.
- Cada execução refaz os últimos sete dias, porque as bases publicam com atraso.
- Falha de fonte conserva o que já havia sido coletado e aparece no painel. Dia sem dados por falha nunca é mostrado como dia sem movimento.
- Atos em massa (radiodifusão, requerimentos, indicações) ficam agrupados.
- Filtro por assunto (pedido em 22/12/2026): 26 assuntos que unem a classificação da Câmara e a do Senado. Sem classificação oficial, o assunto sai das palavras da ementa e o item avisa.
- Fora do escopo: resumo por IA, alertas por e-mail, assembleias e câmaras municipais.
