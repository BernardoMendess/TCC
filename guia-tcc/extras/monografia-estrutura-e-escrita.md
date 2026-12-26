# Monografia: estrutura e escrita

Escreva **junto** com o código (um capítulo por quinzena). Texto escrito logo após implementar é muito melhor (e mais fácil).

## Estrutura sugerida

| Cap. | Título | Conteúdo | Quando | Fonte neste guia |
| :-- | :-- | :-- | :-- | :-- |
| — | Resumo / Abstract | 150–250 palavras: problema, método, resultado, conclusão | Última semana | — |
| 1 | **Introdução** | Contexto (investidores, dados dispersos), problema, pergunta, objetivos, justificativa, estrutura do texto | Sem. 1–2 | [01](../00-comece-aqui/01-o-tcc-em-uma-pagina.md) |
| 2 | **Referencial teórico** | Linked Data, RDF/OWL/SPARQL, KGs, FIBO/ontologias leves, API sobre SPARQL, cache | Sem. 1–2 (+ blocos 3 depois) | temas 01–05, 09 |
| 3 | **Trabalhos relacionados** | O'Riain (XBRL/LD), euBusinessGraph, KG-E, grlc/RAMOSE, Cabral; tabela comparativa | Sem. 3–4 | [como-ler-os-artigos](como-ler-os-artigos.md) |
| 4 | **Metodologia** | Dados e fontes; ontologia; ETL; classificação léxica; decisões e limitações | Sem. 3–4 | temas 05, 06, 10, 12; fases 1–2 |
| 5 | **Arquitetura e implementação** | Módulos 1 e 2, Docker, Fuseki/inferência, 4 queries, API/cache/Cool URIs, front | Sem. 5–6 | temas 04, 08, 09; fases 3–5 |
| 6 | **Avaliação** | Protocolo do benchmark, ambiente, critérios de aceite | Sem. 7–8 | tema 11 |
| 7 | **Resultados e discussão** | Tabelas, gráficos, H1–H4, trade-offs, ameaças à validade | Sem. 7–8 | fase 5 |
| 8 | **Conclusão** | Respostas aos objetivos, contribuições, limitações, trabalhos futuros | Sem. 9 | [ideias](ideias-de-expansao.md) |
| — | Referências, Apêndices | ABNT; queries completas; ontologia; link do repo | Sem. 9–10 | — |

## O que cada capítulo precisa **provar**
- **Introdução:** que o problema existe e importa.
- **Referencial:** que você domina os conceitos usados (e só eles).
- **Relacionados:** o que já existe e **o que o seu faz de diferente** (lacuna).
- **Metodologia:** que alguém consegue **reproduzir**.
- **Avaliação:** que o experimento é justo.
- **Resultados:** que as conclusões decorrem dos **dados**.

## Lacuna / diferencial (rascunho de argumento)
> Há trabalhos sobre financas como Linked Data (XBRL→RDF), sobre grafos de empresas no Brasil (KG-E) e sobre APIs sobre SPARQL (grlc, RAMOSE). Falta, porém, uma avaliação **empírica e integrada** que combine balanços brasileiros heterogêneos (bancos × indústria), notícias e dados federados, e **meça** o custo do consumo direto frente a REST com cache em uma aplicação de investimentos.

*(Confirme após ler os artigos — não afirme "falta" sem checar.)*

## Figuras que você vai ter
1. Arquitetura geral (mermaid do [01](../00-comece-aqui/01-o-tcc-em-uma-pagina.md)).
2. Diagrama da ontologia (Protégé/WebVOWL).
3. Pipeline ETL.
4. Exemplo de grafo (Cytoscape print).
5. Sequência Cool URIs (303).
6. Fluxo cache-aside.
7. Gráficos do benchmark (barras, boxplot).
8. Prints das telas.

## Tabelas
Mapeamento de contas; fontes de dados; rotas da API; queries × conceitos; resultados; ameaças à validade; critérios de aceite.

## Dicas de escrita
- **Um parágrafo = uma ideia**; comece com a frase principal.
- **Defina** termos na primeira ocorrência.
- Todo número: **fonte ou experimento** que o gerou.
- Evite "revolucionário", "melhor": use "reduziu p95 em X%".
- **Seja honesto nas limitações** — banca valoriza.
- Reserve 1 semana inteira para revisão ABNT e referências (use Zotero/BibTeX).
- Escreva as **ameaças à validade** à medida que as notar (anote em `docs/ameacas.md`).

## Posicionamento em relação ao NeurInvest (texto-guia)
> O NeurInvest é a motivação de uso. Este trabalho constrói e avalia a **camada semântica de dados** que alimentaria seus relatórios fundamentalistas e contextuais; modelos de IA e recomendação personalizada são deliberadamente deixados como camada consumidora futura, desacoplada.

## Ferramentas
LaTeX (abnTeX2) ou Word com modelo da faculdade; Zotero; Mermaid/draw.io para diagramas; Git para versionar o texto também.
