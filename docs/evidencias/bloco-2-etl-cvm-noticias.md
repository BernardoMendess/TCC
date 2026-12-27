# Evidências de Implementação e Validação — Bloco 2 (ETL: CVM + Notícias → RDF → Fuseki)

- **Data de execução:** 26/12/2026 (`2026-12-27T01:06Z` a `01:22Z`)
- **Finalidade:** registrar de forma auditável e reprodutível todas as coletas (URLs, timestamps UTC, tamanhos e hashes **SHA-256**), o fatiamento vertical executado (D1-A), a conferência contábil contra **Releases oficiais de RI (Critério CA1)**, a contagem exata de triplas nos **11 Named Graphs** com prova de idempotência, o contraste de inferência OWL em escala real, as estatísticas da coleta de notícias/léxico, a saída literal da suite `pytest` e os incidentes resolvidos durante o Bloco 2.
- **Documentos complementares do Bloco 2:**
  - Guia operacional do pipeline: [etl/README.md](../../etl/README.md)
  - Relatório exploratório dos 12 CSVs da CVM: [docs/notas-cvm.md](../notas-cvm.md)
  - Amostra estratificada para avaliação manual do léxico: [amostra_50_manchetes.csv](amostra_50_manchetes.csv)

---

## 1. Versões do Ambiente Verificado (Bloco 2)

| Componente | Versão exata observada | Papel |
| :-- | :-- | :-- |
| Python (`.venv`) | `3.11.9` | Execução do pipeline ETL e testes |
| `pandas` / `numpy` | `3.1.2` / `2.4.6` | Leitura e higienização tabular dos CSVs CVM (`latin-1`) |
| `rdflib` | `7.6.0` | Construção, serialização e validação sintática dos grafos Turtle |
| `requests` | `2.34.2` | Download CVM, coleta RSS, Graph Store Protocol (`PUT`/`DELETE`) e SPARQL |
| `feedparser` | `6.0.14` | Parsing dos feeds XML do Google News RSS |
| `python-dotenv` | `1.2.5` | Carregamento de variáveis de ambiente (`.env`) |
| `pytest` | `9.2.0` | Suite automatizada (ontologia + ETL) |
| Apache Jena Fuseki | `5.6.0` (Temurin Java 21) | Armazenamento TDB2 + `OWLMicroFBRuleReasoner` |
| Redis | `7.4.12` (`redis:7-alpine`) | Pronto para invalidação `ativo:*` |

---

## 2. Manifesto de Coleta CVM (ITR e DFP 2024–2025)

**Fonte oficial:** `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{ITR|DFP}/DADOS/`  
**Script:** `python -m etl.baixar_cvm` (`data/raw/cvm/manifesto_cvm.json`, gerado em `2026-12-27T01:06:34Z`).

### 2.1 Pacotes ZIP baixados/verificados (4 arquivos)

| Arquivo ZIP | Origem | HTTP / `Last-Modified` | Tamanho (bytes) | SHA-256 |
| :-- | :--: | :-- | --: | :-- |
| `itr_cia_aberta_2024.zip` | Download | `200` (`Sun, 20 Dec 2026 11:21:25 GMT`) | 32.726.067 | `e575b8a840ded109ae8e7505d659904103de046b711b14f1ce5ae7abce229336` |
| `dfp_cia_aberta_2024.zip` | Download | `200` (`Sun, 20 Dec 2026 10:26:05 GMT`) | 13.397.577 | `0b0182b18d7580c4e009f6d30b361db10ce410c9b9028cedd3a48c3db2df2b73` |
| `itr_cia_aberta_2025.zip` | Local (Bloco 0) | Reutilizado após checagem ZIP íntegro | 31.744.360 | `3808e5fb10e6b743e6e5073f8914534deac4e1d8f88bf2a1209ca1f524270aae` |
| `dfp_cia_aberta_2025.zip` | Download | `200` (`Sun, 20 Dec 2026 10:20:38 GMT`) | 12.960.668 | `fd3336caa10657aa00ec32508ca1c87e662aef297f4c68c442abb1337d188a8c` |

### 2.2 CSVs consolidados extraídos (12 arquivos — `BPA_con`, `BPP_con`, `DRE_con`)

| Arquivo CSV | Tamanho (bytes) | SHA-256 |
| :-- | --: | :-- |
| `itr_cia_aberta_BPA_con_2024.csv` | 37.137.042 | `593c55ffac95bb1d79a532c65374a84e9fedbde9eec46e7046fb2efdbd5bacde` |
| `itr_cia_aberta_BPP_con_2024.csv` | 64.510.427 | `aaed8280ddf39515079dae9cb49b1eeff807570255005d3a88f4f2d315ae5c4b` |
| `itr_cia_aberta_DRE_con_2024.csv` | 34.199.185 | `5bc2b7718b99d91abfb7f10a0c5ec80dfd39415c037b8f777c11da3e79cdb2e7` |
| `dfp_cia_aberta_BPA_con_2024.csv` | 12.279.613 | `75dca9ab3680d9a23b178e42eea63a64f28974de084238d86f364936922102eb` |
| `dfp_cia_aberta_BPP_con_2024.csv` | 21.291.665 | `f3c821194dc106bd49a98b1ae10b5138749dd8605d16e3742a52320d745555fb` |
| `dfp_cia_aberta_DRE_con_2024.csv` | 6.821.623 | `bc0e2004b5901dd5c28ca66c52f4f7bb2d4c734f3c9d0fcd7c779ff5959c1a28` |
| `itr_cia_aberta_BPA_con_2025.csv` | 35.766.862 | `7efd339ec7b3c9a6b87d93ed625c2472286ceb50039c8bd1a300263ef9608ee3` |
| `itr_cia_aberta_BPP_con_2025.csv` | 62.002.984 | `0c2d4f4d34373915dfe4b841b3934826afaf70fda20d950e2fe74914a48d233d` |
| `itr_cia_aberta_DRE_con_2025.csv` | 32.752.563 | `0819cdbda24a6b334b0bd39d2ee10841fa4cfc967af7f7c6fcf48736106a4e15` |
| `dfp_cia_aberta_BPA_con_2025.csv` | 11.891.853 | `6b08f2f201207a6355dbfb6d5bdf04b9cc65a3436d992dba217b4cab20c71743` |
| `dfp_cia_aberta_BPP_con_2025.csv` | 20.617.150 | `9f53e78e0310e65304df46042ea99dd23a355c31c6fa3970812a583ffa32d903` |
| `dfp_cia_aberta_DRE_con_2025.csv` | 6.576.032 | `c732a7a865ba8993b066ac1a1f4ea301dee4f6c99e4aceba3cb2d0b7e9ef7b8d` |

---

## 3. Fatiamento Vertical Executado (Decisão D1-A)

| Fatia | Comando executado | Resultado verificado |
| :--: | :-- | :-- |
| **Fatia 1** | `python -m etl.cvm_to_rdf --tickers WEGE3 --periodos 2025-Q3` + `load_fuseki --graphs ontologia empresas itr-2025-Q3` | `WEGE3 2025-Q3` (220 lançamentos, 1.527 triplas), `graph:teste` removido (`HTTP 204`), `DebtInstrument` = `2` em `/financas` × `0` em `/financas-raw`, Receita e Lucro conferidos contra Release RI WEG 3T25. |
| **Fatia 2** | `python -m etl.cvm_to_rdf --setores industrial` | `PETR4`, `VALE3`, `WEGE3` × 8 trimestres (658–670 lançamentos/trimestre, 4.567–4.651 triplas/trimestre), *outer join* do 4T validado em 2024 e 2025. |
| **Fatia 3** | `python -m etl.news_to_rdf` + `--from-raw` + `avaliar_lexico gerar-amostra` | 100 notícias deduplicadas (20/empresa), 665 triplas, cobertura `Divida` nas 5 empresas, reprodutibilidade offline `SHA-256` idêntica, 50 manchetes sorteadas. |
| **Fatia 4** | `python -m etl.cvm_to_rdf` + `python -m etl.load_fuseki` (2×) + `auditar_ri` | 5 companhias (3 industriais + 2 bancos `ITUB4`/`BBAS3`) × 8 trimestres (**7.364 lançamentos**, **51.044 triplas CVM**), 11 Named Graphs (**51.842 triplas totais**), idempotência comprovada. |

---

## 4. Conferência Contábil contra Releases Oficiais de RI (Critério CA1)

Consulta executada diretamente sobre o endpoint inferido `/financas/sparql` via [etl/auditar_ri.py](../../etl/auditar_ri.py) (subquery isolada para `SUM(?divVal)` sobre `fibo-fbc-fi-fi:DebtInstrument`).

### 4.1 Confronto direto com Releases de RI (valores em R\$ milhões)

| Empresa / Período | Indicador | Valor no Fuseki (`/financas`) | Valor no Release Oficial de RI | Diferença / Análise |
| :-- | :-- | --: | --: | :-- |
| **`WEGE3` · `3T25`** | Receita Operacional Líquida (`3.01`) | **10.271,52** | **10.271,5** (R\$ 10,27 bi) | **0,00%** — exato |
| **`WEGE3` · `3T25`** | Lucro Líquido Controladores (`3.11.01`) | **1.650,47** | **1.650,5** (R\$ 1,65 bi) | **0,00%** — destaque principal do release |
| **`WEGE3` · `3T25`** | Lucro Líquido Consolidado (`3.11` / `tcc:NetIncome`) | **1.744,75** | *(1.650,47 control. + 94,28 não control.)* | Critério congelado em [decisoes.md](../decisoes.md) §2.1 |
| **`WEGE3` · `3T25`** | Dívida Bruta inferida (`2.01.04 + 2.02.01`) | **3.850,86** | *(2.861,80 CP + 989,05 LP)* | 2 instâncias inferidas, zero dupla contagem |
| **`WEGE3` · `4T25` *(derivado)*** | Receita Operacional Líquida (`DFP - 9M`) | **10.246,79** | **10.246,8** | **0,00%** — prova exata do filtro 4 (`4T`) |
| **`WEGE3` · `4T25` *(derivado)*** | Lucro Líquido Controladores (`DFP - 9M`) | **1.587,76** | **1.587,8** | **0,00%** — prova exata do filtro 4 (`4T`) |
| **`PETR4` · `3T25`** | Receita de Vendas (`3.01`) | **127.906,00** | **~127.906** (US\$ 23,5 bi) | **0,00%** — exato em reais |
| **`PETR4` · `3T25`** | Lucro Líquido Controladores (`3.11.01`) | **32.705,00** | **32.705** (R\$ 32,7 bi) | **0,00%** — exato |
| **`PETR4` · `3T25`** | Lucro Líquido Consolidado (`3.11` / `tcc:NetIncome`) | **32.847,00** | *(32.705 control. + 142 não control.)* | Critério congelado em [decisoes.md](../decisoes.md) §2.1 |
| **`PETR4` · `3T25`** | Dívida Bruta inferida (incl. IFRS 16) | **376.083,00** | **US\$ 70,7 bi** (~R\$ 376,1 bi na PTAX de 30/09/2025) | Alinhado ao critério de Dívida Bruta com arrendamentos |
| **`ITUB4` · `3T25`** | Lucro Líquido Contábil Consolidado (`3.09` / `tcc:NetIncome`) | **11.600,00** *(Control.: 11.306,00)* | **11.876,0** *(Lucro Recorrente Gerencial)* | Diferença esperada (−2,3%) entre **lucro contábil CVM** e **lucro recorrente gerencial** do release bancário (registrado em `docs/ameacas.md` como **A11**) |

### 4.2 Série consolidada extraída do Fuseki (5 empresas × 8 trimestres, em R\$ milhões)

| Ticker | Período | `#Debt` | Dívida Bruta (R\$ M) | PL (R\$ M) | Receita (R\$ M) | Lucro Cons. (R\$ M) | Control. (R\$ M) |
| :-- | :--: | --: | --: | --: | --: | --: | --: |
| `BBAS3` | `2024-Q1` | 0 | N/A | 180.219,33 | 66.655,19 | 8.680,71 | 8.029,52 |
| `BBAS3` | `2024-Q2` | 0 | N/A | 183.479,15 | 66.597,53 | 9.485,23 | 8.696,96 |
| `BBAS3` | `2024-Q3` | 0 | N/A | 185.848,55 | 68.547,73 | 5.865,37 | 5.266,01 |
| `BBAS3` | `2024-Q4` | 0 | N/A | 184.236,34 | 71.704,82 | 5.140,25 | 4.366,37 |
| `BBAS3` | `2025-Q1` | 0 | N/A | 187.015,21 | 71.720,09 | 4.177,85 | 3.438,80 |
| `BBAS3` | `2025-Q2` | 0 | N/A | 186.448,14 | 77.532,48 | 3.582,26 | 2.782,08 |
| `BBAS3` | `2025-Q3` | 0 | N/A | 187.149,88 | 84.767,06 | 3.006,74 | 2.237,30 |
| `BBAS3` | `2025-Q4` | 0 | N/A | 193.567,42 | 85.442,47 | 6.015,08 | 5.239,94 |
| `ITUB4` | `2024-Q1` | 0 | N/A | 193.677,00 | 79.968,00 | 10.040,00 | 9.811,00 |
| `ITUB4` | `2024-Q2` | 0 | N/A | 202.733,00 | 86.189,00 | 10.370,00 | 10.073,00 |
| `ITUB4` | `2024-Q3` | 0 | N/A | 210.987,00 | 77.935,00 | 10.595,00 | 10.366,00 |
| `ITUB4` | `2024-Q4` | 0 | N/A | 221.284,00 | 91.236,00 | 11.123,00 | 10.835,00 |
| `ITUB4` | `2025-Q1` | 0 | N/A | 211.022,00 | 97.490,00 | 10.707,00 | 10.507,00 |
| `ITUB4` | `2025-Q2` | 0 | N/A | 218.451,00 | 102.761,00 | 11.398,00 | 11.137,00 |
| `ITUB4` | `2025-Q3` | 0 | N/A | 224.707,00 | 97.389,00 | 11.600,00 | 11.306,00 |
| `ITUB4` | `2025-Q4` | 0 | N/A | 215.076,00 | 89.478,00 | 12.144,00 | 11.907,00 |
| `PETR4` | `2024-Q1` | 2 | 308.955,00 | 409.922,00 | 117.721,00 | 23.810,00 | 23.700,00 |
| `PETR4` | `2024-Q2` | 2 | 331.473,00 | 376.040,00 | 122.258,00 | -2.515,00 | -2.605,00 |
| `PETR4` | `2024-Q3` | 2 | 322.157,00 | 395.053,00 | 129.582,00 | 32.676,00 | 32.555,00 |
| `PETR4` | `2024-Q4` | 2 | 373.467,00 | 367.514,00 | 121.268,00 | -16.962,00 | -17.044,00 |
| `PETR4` | `2025-Q1` | 2 | 370.314,00 | 397.603,00 | 123.144,00 | 35.331,00 | 35.209,00 |
| `PETR4` | `2025-Q2` | 2 | 371.437,00 | 401.782,00 | 119.128,00 | 26.774,00 | 26.652,00 |
| `PETR4` | `2025-Q3` | 2 | 376.083,00 | 424.961,00 | 127.906,00 | 32.847,00 | 32.705,00 |
| `PETR4` | `2025-Q4` | 2 | 384.025,00 | 417.587,00 | 127.371,00 | 15.653,00 | 15.563,00 |
| `VALE3` | `2024-Q1` | 2 | 73.312,00 | 194.836,00 | 41.891,00 | 8.332,00 | 8.291,00 |
| `VALE3` | `2024-Q2` | 2 | 84.111,00 | 213.306,00 | 51.735,00 | 14.586,00 | 14.592,00 |
| `VALE3` | `2024-Q3` | 2 | 77.281,00 | 216.276,00 | 52.978,00 | 13.271,00 | 13.386,00 |
| `VALE3` | `2024-Q4` | 2 | 96.012,00 | 213.720,00 | 59.401,00 | -5.758,00 | -4.677,00 |
| `VALE3` | `2025-Q1` | 2 | 92.994,00 | 208.717,00 | 47.411,00 | 8.173,00 | 8.164,00 |
| `VALE3` | `2025-Q2` | 2 | 97.383,00 | 220.965,00 | 49.807,00 | 12.187,00 | 12.081,00 |
| `VALE3` | `2025-Q3` | 2 | 98.622,00 | 224.733,00 | 56.701,00 | 14.671,00 | 14.617,00 |
| `VALE3` | `2025-Q4` | 2 | 103.457,00 | 188.926,00 | 59.676,00 | -23.220,00 | -21.048,00 |
| `WEGE3` | `2024-Q1` | 2 | 2.685,10 | 17.967,17 | 8.033,30 | 1.377,25 | 1.327,96 |
| `WEGE3` | `2024-Q2` | 2 | 4.180,98 | 20.000,71 | 9.274,43 | 1.512,06 | 1.441,66 |
| `WEGE3` | `2024-Q3` | 2 | 3.027,03 | 20.468,55 | 9.856,94 | 1.660,52 | 1.578,68 |
| `WEGE3` | `2024-Q4` | 2 | 3.595,24 | 23.125,22 | 10.822,28 | 1.768,93 | 1.694,30 |
| `WEGE3` | `2025-Q1` | 2 | 3.235,28 | 22.228,79 | 10.078,57 | 1.637,18 | 1.546,04 |
| `WEGE3` | `2025-Q2` | 2 | 2.584,15 | 23.148,12 | 10.207,23 | 1.692,66 | 1.591,95 |
| `WEGE3` | `2025-Q3` | 2 | 3.850,86 | 23.416,57 | 10.271,52 | 1.744,75 | 1.650,47 |
| `WEGE3` | `2025-Q4` | 2 | 4.590,82 | 18.553,36 | 10.246,79 | 1.701,36 | 1.587,76 |

---

## 5. Auditoria dos 11 Named Graphs, Idempotência e Inferência OWL

Executadas **duas cargas completas consecutivas** via `python -m etl.load_fuseki` (`relatorio_carga_1.json` e `relatorio_carga_2.json`).

### 5.1 Contagem por Named Graph e prova de idempotência

| Named Graph IRI | Arquivo fonte (`bytes`) | 1ª carga (`HTTP` / triplas) | 2ª carga (`HTTP` / triplas) | Idempotente? |
| :-- | :-- | --: | --: | :--: |
| `http://tcc.br/graph/ontologia` | `ontologia/ontologia-tcc.ttl` (10.140 B) | `200` / **113** | `200` / **113** | ✅ |
| `http://tcc.br/graph/empresas` | `out/empresas.ttl` (1.204 B) | `200` / **20** | `200` / **20** | ✅ |
| `http://tcc.br/graph/itr-2024-Q1` | `out/itr-2024-Q1.ttl` (305.149 B) | `201` / **6.391** | `200` / **6.391** | ✅ |
| `http://tcc.br/graph/itr-2024-Q2` | `out/itr-2024-Q2.ttl` (302.720 B) | `201` / **6.342** | `200` / **6.342** | ✅ |
| `http://tcc.br/graph/itr-2024-Q3` | `out/itr-2024-Q3.ttl` (304.658 B) | `201` / **6.384** | `200` / **6.384** | ✅ |
| `http://tcc.br/graph/itr-2024-Q4` | `out/itr-2024-Q4.ttl` (305.382 B) | `201` / **6.398** | `200` / **6.398** | ✅ |
| `http://tcc.br/graph/itr-2025-Q1` | `out/itr-2025-Q1.ttl` (304.216 B) | `201` / **6.370** | `200` / **6.370** | ✅ |
| `http://tcc.br/graph/itr-2025-Q2` | `out/itr-2025-Q2.ttl` (302.015 B) | `201` / **6.328** | `200` / **6.328** | ✅ |
| `http://tcc.br/graph/itr-2025-Q3` | `out/itr-2025-Q3.ttl` (304.659 B) | `200` / **6.384** | `200` / **6.384** | ✅ |
| `http://tcc.br/graph/itr-2025-Q4` | `out/itr-2025-Q4.ttl` (307.714 B) | `201` / **6.447** | `200` / **6.447** | ✅ |
| `http://tcc.br/graph/noticias` | `out/noticias.ttl` (71.065 B) | `201` / **665** | `200` / **665** | ✅ |
| **Total (11 Named Graphs)** | **2.518.922 B (~2,40 MB)** | **51.842 triplas** | **51.842 triplas** | ✅ |

- `http://tcc.br/graph/teste` (Bloco 1): removido via `DELETE` (`HTTP 204` na Fatia 1; `HTTP 404` nas cargas seguintes).
- Tempo de reinício do Fuseki com 51.842 triplas (`-Xmx2g`): **8,34 s** (1ª carga) e **6,58 s** (2ª carga).

### 5.2 Contraste de inferência OWL em escala real

| Classe alvo (FIBO) | `/financas/sparql` (inferido) | `/financas-raw/sparql` (bruto) | Decomposição esperada × observada |
| :-- | --: | --: | :-- |
| `fibo-fbc-fi-fi:DebtInstrument` | **48** | **0** | `PETR4`: 16 · `VALE3`: 16 · `WEGE3`: 16 · `ITUB4`: 0 · `BBAS3`: 0 (`3 industriais × 8 tri × 2 contas`, zero subcontas) |
| `fibo-fnd-oac-own:Income` | **40** | **0** | `5 empresas × 8 trimestres` |

---

## 6. Notícias RSS, Léxico Financeiro e Reprodutibilidade Offline

### 6.1 Composição do léxico e do mapa de temas versionados
- **[etl/lexico_financeiro.csv](../../etl/lexico_financeiro.csv):** **226 entradas** (`104` positivas `+1`, `122` negativas `-1`), divididas em **70 bigramas/expressões** (`36` positivos, `34` negativos) e **156 unigramas** (`68` positivos, `88` negativos), sem *stemming* e com janela de negação de 2 tokens. Fontes registradas: `Dominio B3` (95), `Loughran-McDonald (adapt.)` (76), `OpLexicon (adapt.)` (44), `SentiLex-PT (adapt.)` (11). A palavra `"divida"` isolada não possui polaridade negativa no unigrama (apenas em bigramas direcionais como `"reducao da divida"` `+1` × `"aumento da divida"` `-1`).
- **[etl/temas_noticias.csv](../../etl/temas_noticias.csv):** **63 termos/expressões** mapeados exclusivamente aos 4 conceitos canônicos da ontologia (`Divida`, `Lucro`, `Receita`, `Patrimonio`), com remoção prévia de expressões homônimas (`"receita federal"`, `"receita estadual"`, `"receita municipal"`).

### 6.2 Coleta RSS (`2026-12-27T01:18:59Z` a `01:19:37Z`, 15 feeds HTTP 200)

- **Entradas brutas coletadas:** 1.456 → **100 notícias deduplicadas selecionadas** (20/empresa) → **665 triplas** em [out/noticias.ttl](../../out/noticias.ttl).
- **Cobertura temática:** **56 com ≥ 1 tema** (56%) e **44 sem tema** (44%) — distribuição de marcações: `Lucro` (24), `Patrimonio` (23), `Divida` (15, presente nas **5 empresas**), `Receita` (3).
- **Distribuição de sentimentos:** `Neutro` (48), `Positivo` (34), `Negativo` (18).

| Ticker | Bruto | Pós-dedup | Selecionadas | Sem tema | `Divida` | `Lucro` | `Patrimonio` | `Receita` | Pos / Neu / Neg |
| :--: | --: | --: | --: | --: | --: | --: | --: | --: | :--: |
| `PETR4` | 302 | 282 | 20 | 5 | 4 | 1 | 9 | 2 | 9 / 11 / 0 |
| `VALE3` | 279 | 240 | 20 | 9 | 3 | 6 | 5 | 0 | 8 / 8 / 4 |
| `WEGE3` | 275 | 241 | 20 | 9 | 2 | 6 | 4 | 0 | 4 / 11 / 5 |
| `ITUB4` | 300 | 233 | 20 | 9 | 3 | 7 | 3 | 0 | 9 / 10 / 1 |
| `BBAS3` | 300 | 237 | 20 | 12 | 3 | 4 | 2 | 1 | 4 / 8 / 8 |
| **Total** | **1.456** | **1.233** | **100** | **44** | **15** | **24** | **23** | **3** | **34 / 48 / 18** |

- **Prova de reprodutibilidade offline (`--from-raw data/raw/rss/2026-12-27`):**
  - `SHA-256` antes: `C96A0C2871A65B1D9AE1D7F4BBA9286FCE4E66D884148A77CF51C5AF1DA186EA`
  - `SHA-256` depois: `C96A0C2871A65B1D9AE1D7F4BBA9286FCE4E66D884148A77CF51C5AF1DA186EA` (**idêntico byte a byte**)
- **Hashes SHA-256 dos 15 XMLs brutos (`data/raw/rss/2026-12-27/manifesto_rss.json`):**
  - `PETR4`: `q1=e47fc0bf…5d9` · `q2=da133085…89e` · `q3=f31466db…e5d`
  - `VALE3`: `q1=cdd10b4c…b71` · `q2=282a6dd4…875` · `q3=96a6ade8…fe`
  - `WEGE3`: `q1=f8163fcd…192` · `q2=8511a1b1…8c9` · `q3=62396497…297`
  - `ITUB4`: `q1=9ff310c7…08c` · `q2=a91e407e…44` · `q3=d7c5290e…8ec`
  - `BBAS3`: `q1=b0ede3db…8b9` · `q2=3c884a0f…691` · `q3=2393a702…97b`
- **Avaliação manual em 50 manchetes:** amostra estratificada (`10/empresa`, `seed=42`) salva em [amostra_50_manchetes.csv](amostra_50_manchetes.csv). Após o preenchimento manual das colunas `temas_manual` e `sentimento_manual` pelo autor, executar `python -m etl.avaliar_lexico calcular-metricas` para anexar acurácia, macro-F1 e matriz de confusão 3×3 nesta seção.

---

## 7. Suite de Testes Automatizados (`pytest`)

**Comando executado:**
```powershell
.\.venv\Scripts\pytest.exe ontologia/test_ontologia.py etl/tests/ -v
```

**Saída literal:**
```text
============================= test session starts =============================
platform win32 -- Python 3.11.9, pytest-9.2.0, pluggy-1.7.0
collected 26 items

ontologia/test_ontologia.py::test_parse_ontologia_e_dados_minimos PASSED [  3%]
ontologia/test_ontologia.py::test_ontologia_leve_sem_owl_imports PASSED  [  7%]
ontologia/test_ontologia.py::test_contagem_vocabulario_congelado PASSED  [ 11%]
ontologia/test_ontologia.py::test_alinhamentos_subclassof_fibo PASSED    [ 15%]
ontologia/test_ontologia.py::test_subconta_nao_transitiva PASSED         [ 19%]
ontologia/test_ontologia.py::test_sem_modulos_depreciados_ou_schema_http PASSED [ 23%]
ontologia/test_ontologia.py::test_teste_minimo_exige_inferencia_e_evita_dupla_contagem PASSED [ 26%]
etl/tests/test_cvm_filtros.py::test_normalizacao_cd_cvm_zeros_esquerda PASSED [ 30%]
etl/tests/test_cvm_filtros.py::test_ultima_versao_numerica_com_dois_digitos PASSED [ 34%]
etl/tests/test_cvm_filtros.py::test_so_exercicio_corrente_descarta_penultimo PASSED [ 38%]
etl/tests/test_cvm_filtros.py::test_aplicar_escala_mil_unidade_negativos_e_sem_notacao_cientifica PASSED [ 42%]
etl/tests/test_cvm_filtros.py::test_aplicar_escala_rejeita_escala_desconhecida PASSED [ 46%]
etl/tests/test_cvm_filtros.py::test_dre_trimestral_filtra_3m_e_deriva_4t_com_outer_join PASSED [ 50%]
etl/tests/test_mapeamento_e_rdf.py::test_mapeamento_industrial_evita_dupla_contagem PASSED [ 53%]
etl/tests/test_mapeamento_e_rdf.py::test_mapeamento_bancos_bb_e_itau_heterogeneos PASSED [ 57%]
etl/tests/test_mapeamento_e_rdf.py::test_mapeamento_fallback_por_descricao_quando_codigo_muda PASSED [ 61%]
etl/tests/test_mapeamento_e_rdf.py::test_fail_fast_quando_conta_essencial_ausente PASSED [ 65%]
etl/tests/test_mapeamento_e_rdf.py::test_hierarquia_subcontas_sem_links_orfaos PASSED [ 69%]
etl/tests/test_mapeamento_e_rdf.py::test_para_rdf_nao_materializa_classes_inferiveis PASSED [ 73%]
etl/tests/test_mapeamento_e_rdf.py::test_artefatos_out_empresas_e_trimestres_validos PASSED [ 76%]
etl/tests/test_news_lexico.py::test_limpar_titulo_remove_sufixo_veiculo PASSED [ 80%]
etl/tests/test_news_lexico.py::test_lexico_curado_tamanho_equilibrio_e_divida_neutra PASSED [ 84%]
etl/tests/test_news_lexico.py::test_classificar_sentimento_sem_stemming_bigramas_e_negacao PASSED [ 88%]
etl/tests/test_news_lexico.py::test_classificar_temas_multiplos_e_sem_tema PASSED [ 92%]
etl/tests/test_news_lexico.py::test_iri_noticia_deterministica_e_escape_turtle PASSED [ 96%]
etl/tests/test_news_lexico.py::test_out_noticias_ttl_valido_e_conforme_ontologia PASSED [100%]

======================== 26 passed, 1 warning in 4.89s ========================
```

---

## 8. Incidentes Encontrados e Resoluções Aplicadas

| # | Incidente / Achado | Causa raiz | Resolução aplicada |
| :--: | :-- | :-- | :-- |
| **1** | `Decimal("0.0000000000") * 1000` serializou como `"0E-10"` no diagnóstico | Em Python, multiplicação de `Decimal` com expoente `-10` preserva notação científica em `str()`, que é **inválida para `xsd:decimal`**. | Quantização fixa `.quantize(Decimal("0.01"))` + formatação `f"{val:.2f}"` em `format_decimal_literal()` + teste `pytest` bloqueando `"E"`/`"e"` em todos os `out/itr-*.ttl`. |
| **2** | Variação textual na DRE dos bancos (`BBAS3` usa `"Lucro ou Prejuízo Líquido Consolidado do Período"` e `"Receitas de..."` vs `"Lucro/Prejuízo..."` e `"Receitas da..."` no Itaú) | Heterogeneidade nos rótulos oficiais submetidos à CVM. | Descoberta antecipada via `explorar_cvm.py` e absorvida pelas regexes versionadas em `etl/mapa_contas.csv` com testes dedicados. |
| **3** | Primeira coleta RSS (2 consultas) trouxe `0` notícias de `Divida` nas 3 industriais e marcou `"Receita Federal"` como `conceito:Receita` | Consultas combinadas `OR` priorizaram `lucro`/`balanço`; homonímia de `"Receita Federal"`. | Adicionada 3ª frente dedicada a dívida/endividamento/crédito por empresa (`config.py`), desambiguação da `Vale` (`VALE3 OR mineradora`) e *stop-phrases* (`receita federal/estadual/municipal`) em `classificar_temas()`. |
| **4** | `SUM(?divVal)` em `auditar_ri.py` dobrou (2×) após incluir subconta de controladores no mesmo `WHERE` | Na DRE da CVM, tanto `3.11.01` (*Empresa Controladora*) quanto `3.11.02` (*Não Controladores*) contêm `"controlador"`, gerando produto cartesiano 2×2 antes do `SUM`. | Isolado `SUM(?divVal)` em subconsulta SPARQL própria (`SELECT ?emp ?periodo (SUM(?divVal)...)`) e adicionado filtro `!CONTAINS(..., "não")` — padrão documentado em **A12** para prevenir o mesmo erro na Query Q1 do Bloco 3. |
| **5** | `graph:teste` do Bloco 1 possuía valores fictícios para `WEGE3 2025-Q3` com as mesmas IRIs reais | O `UnionGraph` funde todos os Named Graphs no TDB2. | `load_fuseki.py` remove automaticamente `http://tcc.br/graph/teste` via `DELETE` antes das cargas `PUT`. |
