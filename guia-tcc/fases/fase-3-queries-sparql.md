# Fase 3 · As 4 queries SPARQL

**Semanas:** 5–6 (com a Fase 4) · **Pré-leitura:** temas [03](../temas/03-sparql.md), [02](../temas/02-rdfs-owl-inferencia.md), [07](../temas/07-wikidata-e-federacao.md)

## 🎯 Objetivo
Ter 4 consultas versionadas em `queries/`, cada uma provando **um conceito** de Web Semântica, com resultado conferido.

## ✅ Entregável verificável
4 arquivos `.rq` que rodam no Fuseki e devolvem resultados corretos e reproduzíveis. Para cada uma: pergunta, o que prova, resultado esperado.

## 🧩 Mapa query × conceito

| Query | Conceito provado | Pergunta de competência |
| :-- | :-- | :-- |
| **Q1** `q1_divida_bruta_inferida.rq` | Inferência OWL + agregação | Qual a dívida bruta, PL e lucro da empresa X no trimestre Y? |
| **Q2** `q2_balanco_noticias.rq` | Integração estruturado + não estruturado | Que notícias falam do mesmo conceito financeiro da empresa? |
| **Q3** `q3_hierarquia_paths.rq` | Property paths (`+`, `*`) | Quais contas estão sob a conta pai? / Quais subsidiárias? |
| **Q4** `q4_federada_wikidata.rq` | `SERVICE` + `OPTIONAL` | Onde fica a sede, setor, CEO e subsidiárias? |

## 📋 Passo a passo (por query)
**Método para todas:** (1) escreva a pergunta em português; (2) esboce o padrão de grafo no papel; (3) construa a query **um padrão por vez**; (4) confira à mão com 1 empresa; (5) salve com cabeçalho de comentário.

### Cabeçalho padrão de cada `.rq`
```
# Q1 — Dívida bruta inferida
# Pergunta: ...
# Conceito: ...
# Parâmetros: ?empresa, ?periodo
# Esperado: ...
```

### Q1 — Inferência + agregação
- Consultar o endpoint **`/financas/sparql`** (com inferência).
- Filtrar empresa e `tcc:periodoReferencia`.
- `SUM(?valor)` sobre tipo `DebtInstrument` — **sem** listar códigos de conta.
- Traga também PL e Lucro (ex.: via `UNION`/`OPTIONAL`/subqueries). Decida o formato de saída (uma linha por empresa-período com colunas).
- **Prova real:** some à mão no CSV e compare. Teste com e sem `DISTINCT` para detectar dupla contagem.
- Variante bônus: Q1' com property path em vez de reasoner (rode contra `/financas-raw`).

### Q2 — Estruturado + notícias
- Ligue lançamento → conceito (ex.: `ShortTermDebt` → `tcc:Divida`)? **Atenção:** o roteiro liga notícia a conceito via `abordaConceito`; você precisa de um **mapa conta→conceito** (ex.: `tcc:ShortTermDebt tcc:conceitoFinanceiro tcc:Divida`) ou resolver isso na ontologia. Decida e registre.
- Junte por empresa (`schema:about`) e conceito. Mostre valor do trimestre + título + sentimento + data.
- Lembre do **descompasso temporal** (ver correções).

### Q3 — Property paths
- Árvore de contas: `?filha tcc:subContaDe+ ?pai` (precisa de `subContaDe` gerado no ETL a partir da hierarquia de `CD_CONTA`: `2.01.04.01` → `2.01.04` → `2.01`).
- Compare `+` e `*`; mostre profundidade (agrupando/contando).
- Opcional: subsidiárias `wdt:P355+` na Wikidata (provavelmente raso).

### Q4 — Federada
- Comece **direto no WDQS** até funcionar; depois incorpore `owl:sameAs` + `SERVICE`.
- `OPTIONAL` em cada propriedade; `User-Agent` (Fuseki ≥ 5.5).
- Teste para as 5; anote quem tem CEO/sede/setor.
- **Salve um snapshot** do resultado (plano B).

## ⚠️ Armadilhas
| Sintoma | Causa |
| :-- | :-- |
| Q1 vazia | Sem reinício; IRI errada; consultou `/financas-raw` |
| Q1 valor inflado | Pai + filhas; `sameAs` duplicando |
| Q2 sem linhas | `schema:about` apontando para literal em vez de IRI; conceito mal ligado |
| Q3 retorna tudo | Predicado errado ou árvore mal gerada |
| Q4 timeout/429 | Muitas chamadas; esqueceu limitar; sem User-Agent |
| `GRAPH` e inferência | Não combinam (ver tema 08) |

## 📝 Monografia
Seção "Consultas SPARQL": apresente cada query (pergunta, trecho de SPARQL, resultado, o que demonstra). Tabela `query × conceito × endpoint`.

## ☑️ Checklist
- [ ] 4 `.rq` com cabeçalho
- [ ] Q1 conferida à mão
- [ ] Q2 integra notícias e números
- [ ] Q3 navega hierarquia
- [ ] Q4 federada para 5 empresas (com snapshot)
- [ ] Tempos aproximados anotados (insumo do benchmark)

## 🤔 Autoavaliação
1. Por que Q1 não filtra códigos de conta?
2. Por que Q4 precisa de `OPTIONAL`?
3. O que `+` faz que um JOIN simples não faria?
4. Como Q2 prova "integração"?
