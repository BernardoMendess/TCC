# Fase 2 · ETL: CVM + notícias → RDF → Fuseki

**Semanas:** 3–4 · **Pré-leitura:** temas [06](../temas/06-dados-contabeis-cvm.md), [10](../temas/10-sentimento-lexico-noticias.md), [12](../temas/12-python-pandas-rdflib.md), [07](../temas/07-wikidata-e-federacao.md) (parte `owl:sameAs`)

## 🎯 Objetivo
Transformar dados reais em RDF e carregá-los nos Named Graphs certos.

## ✅ Entregável verificável
1. Query de contagem por grafo mostra: ontologia, empresas, 8 trimestres, notícias.
2. **Receita Líquida e Lucro Líquido de 1 trimestre da Petrobras (ou WEG)** batem com o release oficial de RI.

## 🧩 Visão
```mermaid
flowchart TD
    subgraph cvm[cvm_to_rdf.py]
      A[ler CSVs] --> B[filtrar 5 empresas] --> C[4 filtros] --> D[mapear contas] --> E[Graph por trimestre]
    end
    subgraph news[news_to_rdf.py]
      F[RSS] --> G[dedup] --> H[tema + sentimento] --> I[noticias.ttl]
    end
    E --> J[out/itr-AAAA-Qn.ttl]
    I --> K[out/noticias.ttl]
    L[empresas.ttl com sameAs] --> M
    J --> M[load_fuseki.py<br/>PUT por Named Graph]
    K --> M
    M --> N[restart fuseki]
```

## 📋 Passo a passo

### 2.0 Estratégia: fatie verticalmente
**Não** faça "os 8 trimestres × 5 empresas" de primeira. Faça nesta ordem:
1. **1 empresa industrial (WEG), 1 trimestre**, de ponta a ponta até o Fuseki. Valide com o release.
2. Generalize para 3 industriais × 8 trimestres.
3. Notícias.
4. **Só então** bancos (decisão D1).

### 2.1 Baixar e organizar
`data/raw/cvm/` com os ZIPs; extraia só BPA_con/BPP_con/DRE_con. Script `etl/baixar_cvm.py` (opcional) ou download manual + registro de hash. Anote data de download.

### 2.2 Explorar (notebook, sem pressa)
Para uma empresa/trimestre: olhe as colunas, `ORDEM_EXERC`, `VERSAO`, `ESCALA_MOEDA`. Veja a DRE de ITR 3T (aparecem 3M e 9M?). **Escreva o que descobriu em `docs/notas-cvm.md`.**

### 2.3 Construir `etl/cvm_to_rdf.py` em funções
| Função | Faz |
| :-- | :-- |
| `ler_csv(arq)` | read_csv correto |
| `filtrar_empresas(df)` | 5 `CD_CVM` |
| `ultima_versao(df)` | filtro 1 |
| `so_exercicio_corrente(df)` | filtro 2 |
| `aplicar_escala(df)` | filtro 3 |
| `dre_trimestral(itr, dfp)` | filtro 4 (3M; 4T derivado) |
| `mapear(df, setor)` | CD_CONTA/DS_CONTA → classe `tcc:` |
| `para_rdf(df)` | cria `Graph` |
| `salvar(g, caminho)` | Turtle |

### 2.4 Mapeamento de contas
Crie um **CSV/YAML de mapeamento versionado** (`etl/mapa_contas.csv`): `setor, cd_conta, ds_conta_regex, classe_tcc`. Comece com 5 classes: ShortTermDebt, LongTermDebt, Revenue, NetIncome, (PL: `ShareholdersEquity` alinhada ao FIBO). Mostre na monografia como tabela (setor × código).

⚠️ Decida as armadilhas de **dupla contagem** (pai/filha) e de **qual linha é "Lucro"**. Ver [correções](../00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md).

### 2.5 `out/empresas.ttl`
Para cada empresa: IRI, nome, tipo, `CD_CVM`, `owl:sameAs` com Wikidata **verificado**. Atenção ao Q-ID da WEG.

### 2.6 `etl/news_to_rdf.py`
Coleta → dedup → tema → sentimento → Turtle. Salve XML bruto. Meça: quantas notícias por empresa, quantas sem tema. (Veja tema 10.)

### 2.7 `etl/load_fuseki.py`
- `PUT` por grafo: `.../financas-raw/data?graph=<IRI>` com `text/turtle`.
- Checar status; registrar contagem.
- Ao final: reiniciar Fuseki (via `docker compose restart fuseki`, chamado por `subprocess` ou manualmente) e **invalidar o Redis** (a partir da Fase 4).

### 2.8 Validação
1. `SELECT ?g (COUNT(*) AS ?triplas) WHERE { GRAPH ?g {?s ?p ?o} } GROUP BY ?g` em `/financas-raw`.
2. Compare valores com o release de RI (print/PDF salvo em `docs/evidencias/`).
3. Teste de regressão: `pytest` verde.

## ⚠️ Armadilhas
| Sintoma | Causa |
| :-- | :-- |
| Valores ×1000 | Escala ignorada |
| Lucro 4T absurdo | Esqueceu subtrair acumulado 9M (ou usou DRE 12M como 3M) |
| Valores duplicados | Versões / `PENÚLTIMO` |
| Acentos quebrados (`Ã§`) | Encoding errado (use latin-1) |
| Turtle inválido | Aspas/`\n` em títulos de notícia — deixe o RDFLib escapar |
| `PUT` 415/400 | `Content-Type` ausente |
| Banco sem Dívida | Esperado — veja D1 |
| ETL lento | Filtre por `CD_CVM` logo após ler; leia só colunas necessárias |

## 📝 Monografia
Metodologia: modelagem; pipeline ETL (diagrama); regras de higienização; mapeamento de contas; coleta/classificação de notícias; **limitações**.

## ☑️ Checklist
- [ ] ETL de 1 empresa × 1 trimestre validado
- [ ] 8 tri × empresas escolhidas
- [ ] Mapeamento versionado
- [ ] Notícias (≤20/empresa) com tema e sentimento
- [ ] `PUT` idempotente; contagem por grafo
- [ ] Conferido contra release de RI
- [ ] Testes `pytest` básicos
- [ ] `docs/decisoes.md` atualizado

## 🤔 Autoavaliação
1. Por que `PUT` e não `POST`?
2. Como derivar a DRE do 4T?
3. Qual a vantagem de IRIs determinísticas?
4. O que acontece com resultados se um banco não for mapeado?
