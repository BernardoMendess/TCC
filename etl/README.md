# Pipeline ETL — CVM + Notícias RSS → RDF → Fuseki (`etl/`)

Este diretório concentra todo o pipeline de extração, higienização, mapeamento semântico, classificação léxica, triplificação RDF e carga idempotente no **Apache Jena Fuseki** para o TCC **Finanças em RDF + Protótipo NeurInvest**.

---

## 1. Visão Geral da Arquitetura

```mermaid
flowchart TD
    CVM["CVM Dados Abertos (ITR/DFP 2024-2025)"] --> B["baixar_cvm.py"]
    B --> RAW_CVM["data/raw/cvm/ + manifesto_cvm.json"]
    RAW_CVM --> EXP["explorar_cvm.py"]
    EXP --> NOTAS["docs/notas-cvm.md"]
    RAW_CVM --> C2R["cvm_to_rdf.py"]
    MAPA["mapa_contas.csv"] --> C2R
    C2R --> OUT_ITR["out/itr-2024-Q1..2025-Q4.ttl"]

    EMP_PY["gerar_empresas.py"] --> OUT_EMP["out/empresas.ttl"]

    RSS["Google News RSS (pt-BR)"] --> N2R["news_to_rdf.py"]
    N2R --> RAW_RSS["data/raw/rss/YYYY-MM-DD/ + manifesto_rss.json"]
    LEX["lexico_financeiro.csv"] --> N2R
    TEMAS["temas_noticias.csv"] --> N2R
    N2R --> OUT_NEWS["out/noticias.ttl"]
    OUT_NEWS --> EVAL["avaliar_lexico.py"]

    ONTO["ontologia/ontologia-tcc.ttl"] --> LOAD["load_fuseki.py"]
    OUT_EMP --> LOAD
    OUT_ITR --> LOAD
    OUT_NEWS --> LOAD
    LOAD --> F_RAW["Fuseki /financas-raw (PUT por Named Graph)"]
    F_RAW --> F_INF["Fuseki /financas (restart + OWLMicroFBRuleReasoner)"]
    F_INF --> AUD["auditar_ri.py"]
```

---

## 2. Inventário de Arquivos

| Arquivo | Tipo | Papel |
| :-- | :--: | :-- |
| [config.py](config.py) | Módulo | Fonte única de namespaces RDF, catálogo das 5 empresas (`CD_CVM`, Q-IDs Wikidata, consultas RSS), janela `1T24–4T25` e endpoints `.env`. |
| [baixar_cvm.py](baixar_cvm.py) | CLI | Baixa os 4 ZIPs oficiais (ITR/DFP 2024 e 2025), extrai apenas `BPA_con`, `BPP_con` e `DRE_con` e grava `manifesto_cvm.json` com SHA-256. |
| [explorar_cvm.py](explorar_cvm.py) | CLI | Executa diagnóstico estrutural dos 12 CSVs (versões, escalas, estabilidade de contas, checagem pai=filhas e árvore `CD_CONTA`). |
| [gerar_empresas.py](gerar_empresas.py) | CLI | Gera `out/empresas.ttl` (`fibo-be-le-cb:StockCorporation`, `tcc:codigoCVM`, `owl:sameAs`). |
| [mapa_contas.csv](mapa_contas.csv) | Dados | Mapeamento contábil versionado (2 camadas: código exato + fallback por `DS_CONTA` normalizada) harmonizando industriais, BB e Itaú. |
| [cvm_to_rdf.py](cvm_to_rdf.py) | CLI | Aplica os 4 filtros de higienização CVM, deriva o `4T`, valida *fail-fast* por setor, monta a árvore `tcc:subContaDe` e serializa `out/itr-AAAA-QN.ttl`. |
| [lexico_financeiro.csv](lexico_financeiro.csv) | Dados | Léxico financeiro curado em PT-BR (~180 termos entre bigramas e unigramas, sem *stemming*, com fonte de adaptação). |
| [temas_noticias.csv](temas_noticias.csv) | Dados | Palavras-chave e expressões mapeadas exclusivamente aos 4 conceitos canônicos da ontologia (`Divida`, `Lucro`, `Receita`, `Patrimonio`). |
| [news_to_rdf.py](news_to_rdf.py) | CLI | Coleta RSS (ou reprocessa offline via `--from-raw`), deduplica (≤ 20/empresa), classifica tema e sentimento e gera `out/noticias.ttl`. |
| [avaliar_lexico.py](avaliar_lexico.py) | CLI | Sorteia amostra estratificada de 50 manchetes (`seed=42`) e calcula acurácia, precisão/revocação/F1 e matriz de confusão após rotulagem manual. |
| [load_fuseki.py](load_fuseki.py) | CLI | Remove `graph:teste`, envia os 11 Named Graphs via `PUT` idempotente, reinicia o Fuseki (recomputando o `InfModel`), invalida `ativo:*` no Redis e audita contagens/inferência. |
| [auditar_ri.py](auditar_ri.py) | CLI | Consulta `/financas/sparql` e exibe tabela consolidada (Dívida Bruta inferida, PL, Receita, Lucro Consolidado e Controladores) para conferência contra Releases de RI. |
| `tests/` | `pytest` | Suite automatizada cobrindo filtros CVM, mapeamento/anti-dupla contagem, integridade dos `.ttl` gerados e classificação de notícias. |

---

## 3. Execução Passo a Passo (Reprodutibilidade)

Certifique-se de que as dependências estão instaladas no `.venv` e que o Fuseki e o Redis estão ativos (`docker compose up -d`).

### 3.1 Execução completa (do zero até o Fuseki populado)

```powershell
# 1. Instalar dependências Python
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 2. Baixar ZIPs da CVM (2024 e 2025) e extrair BPA_con, BPP_con e DRE_con
.\.venv\Scripts\python.exe -m etl.baixar_cvm

# 3. (Opcional) Rodar diagnóstico exploratório dos 12 CSVs
.\.venv\Scripts\python.exe -m etl.explorar_cvm

# 4. Gerar out/empresas.ttl e os 8 trimestres out/itr-2024-Q1..2025-Q4.ttl
.\.venv\Scripts\python.exe -m etl.gerar_empresas
.\.venv\Scripts\python.exe -m etl.cvm_to_rdf

# 5. Coletar notícias RSS (ou reprocessar offline com --from-raw data/raw/rss/YYYY-MM-DD)
.\.venv\Scripts\python.exe -m etl.news_to_rdf

# 6. Carregar os 11 Named Graphs no Fuseki (PUT idempotente + restart + auditoria)
.\.venv\Scripts\python.exe -m etl.load_fuseki

# 7. Auditar indicadores inferidos para conferência contra Releases de RI
.\.venv\Scripts\python.exe -m etl.auditar_ri

# 8. Rodar toda a suite de testes (Ontologia + ETL)
.\.venv\Scripts\pytest.exe ontologia/test_ontologia.py etl/tests/ -v
```

### 3.2 Execução em fatias verticais (depuração e validação incremental)

```powershell
# Fatia 1: somente WEG x 3T25
.\.venv\Scripts\python.exe -m etl.cvm_to_rdf --tickers WEGE3 --periodos 2025-Q3
.\.venv\Scripts\python.exe -m etl.load_fuseki --graphs ontologia empresas itr-2025-Q3

# Fatia 2: somente as 3 companhias industriais x 8 trimestres
.\.venv\Scripts\python.exe -m etl.cvm_to_rdf --setores industrial

# Reprocessamento 100% offline de notícias a partir do XML bruto salvo
.\.venv\Scripts\python.exe -m etl.news_to_rdf --from-raw data/raw/rss/2026-12-27

# Avaliação manual das 50 manchetes
.\.venv\Scripts\python.exe -m etl.avaliar_lexico gerar-amostra
.\.venv\Scripts\python.exe -m etl.avaliar_lexico calcular-metricas
```

---

## 4. Regras de Higienização, Mapeamento e Integridade

### 4.1 Os 4 filtros CVM (`cvm_to_rdf.py`)
1. **Normalização de `CD_CVM` + versão máxima numérica:** remove zeros à esquerda (`"005410"` → `"5410"`), converte `VERSAO` para `int` (evitando erro lexicográfico `"9" > "10"`) e retém apenas a maior versão por `(CD_CVM, DT_REFER)`.
2. **Exercício corrente:** filtra exclusivamente `ORDEM_EXERC == "ÚLTIMO"`, descartando linhas comparativas `PENÚLTIMO`.
3. **Escala em `Decimal` exato:** `MIL` → `× 1000`, `UNIDADE` → `× 1`; rejeita escalas desconhecidas; quantiza em `0.01` e formata sempre em ponto fixo (`f"{val:.2f}"`), impedindo notação científica (`0E-10`) inválida para `xsd:decimal`.
4. **DRE trimestral e derivação do 4T:** em `1T–3T` retém apenas linhas de 3 meses (`75 ≤ dias ≤ 105`), descartando acumulados 6M/9M; para o `4T`, calcula `DFP(12M) - ITR_3T(9M)` via **`outer join`** em `(CD_CVM, CD_CONTA)` (ausente = `Decimal("0.00")`), preservando a árvore completa mesmo diante de subcontas assimétricas entre DFP e ITR 3T.

### 4.2 Mapeamento contábil (`mapa_contas.csv`) e invariantes semânticas
- **Prevenção de dupla contagem:** nas industriais (`PETR4`, `VALE3`, `WEGE3`), somente nível 3 `2.01.04` e `2.02.01` recebem `tcc:ShortTermDebt` / `tcc:LongTermDebt`. Suas subcontas (`.01`, `.02`, `.03`) são emitidas apenas como `tcc:FinancialStatementItem` com arestas `tcc:subContaDe`.
- **Harmonização inter-setorial e intra-bancária:** `Patrimônio Líquido` mapeia `2.03` (industriais), `2.07` (BB) e `2.08` (Itaú); `Lucro Líquido Consolidado` mapeia `3.11` (industriais e BB) e `3.09` (Itaú), com fallback de prioridade 2 por regex sobre `DS_CONTA` normalizada.
- **Preservação da inferência OWL:** os `.ttl` de dados **nunca** materializam `fibo-fbc-fi-fi:DebtInstrument` nem `fibo-fnd-oac-own:Income`. Ambos surgem exclusivamente por inferência no endpoint `/financas/sparql`.
- **Validação *fail-fast*:** cada `(empresa, trimestre)` deve conter exatamente 1 ocorrência de cada classe obrigatória do seu setor (5 classes nas industriais; 3 nos bancos e **0** dívida industrial).

### 4.3 Classificação léxica e temática de notícias (`news_to_rdf.py`)
- **Coleta balanceada:** 3 consultas por empresa (`q1` geral, `q2` resultados/dividendos, `q3` dívida/crédito), deduplicadas por URL e título normalizado até o limite de **20 notícias/empresa** (100 no total), com XMLs brutos salvos em `data/raw/rss/YYYY-MM-DD/`.
- **Sem *stemming* (Januário et al., 2022):** normalização por remoção de acentos e conversão para minúsculas. Expressões compostas/bigramas (ex.: `"queda da divida"`, `"aumento da divida"`, `"lucro recorde"`) são avaliadas primeiro e consomem seus tokens; unigramas são avaliados nos tokens restantes; janela simples de negação (`"nao"`, `"sem"`, `"nem"`, `"nunca"`, `"jamais"` até 2 tokens antes) inverte o sinal.
- **Desambiguação temática:** remove expressões homônimas não contábeis (`"receita federal"`, `"receita estadual"`, `"receita municipal"`) antes de casar `conceito:Receita`. Notícias sem casamento de tema permanecem no grafo sem `tcc:abordaConceito` (mantendo congelados os 4 conceitos da ontologia).

---

## 5. Mapa dos 11 Named Graphs no Fuseki

| Named Graph IRI | Arquivo fonte | Papel |
| :-- | :-- | :-- |
| `http://tcc.br/graph/ontologia` | `ontologia/ontologia-tcc.ttl` | TBox (11 classes, 9 propriedades locais, 4 conceitos) |
| `http://tcc.br/graph/empresas` | `out/empresas.ttl` | 5 companhias da B3 + `owl:sameAs` Wikidata |
| `http://tcc.br/graph/itr-2024-Q1` … `itr-2025-Q4` (8 grafos) | `out/itr-2024-Q1.ttl` … `out/itr-2025-Q4.ttl` | Lançamentos contábeis BPA + BPP + DRE (4T combina DFP + DRE derivada) |
| `http://tcc.br/graph/noticias` | `out/noticias.ttl` | Até 100 manchetes RSS classificadas por tema e sentimento |

> **Nota:** `load_fuseki.py` remove automaticamente `http://tcc.br/graph/teste` (usado na validação do Bloco 1) para impedir que valores fictícios da WEG colidam com os dados reais no `UnionGraph`.

---

## 6. Troubleshooting Rápido

| Sintoma | Causa provável | Solução |
| :-- | :-- | :-- |
| `FileNotFoundError` em `cvm_to_rdf.py` | CSVs ainda não baixados/extraídos | Execute `python -m etl.baixar_cvm`. |
| `DebtInstrument` retorna 0 em `/financas` | Fuseki não foi reiniciado após `PUT` | Rode `python -m etl.load_fuseki` (sem `--no-restart`) ou `docker compose restart fuseki`. |
| Valores duplicados ou estranhos para `WEGE3 2025-Q3` | `graph:teste` do Bloco 1 ainda presente no TDB2 | Rode `python -m etl.load_fuseki` (sem `--keep-teste`). |
| `ValueError: Validação fail-fast falhou` | Conta essencial ausente ou descrição alterada pela CVM | Rode `python -m etl.explorar_cvm` e ajuste `etl/mapa_contas.csv`. |
| Mudança nas manchetes ao reexecutar `news_to_rdf` | RSS ao vivo varia continuamente | Use `--from-raw data/raw/rss/<DATA>` para reprocessamento 100% determinístico. |
