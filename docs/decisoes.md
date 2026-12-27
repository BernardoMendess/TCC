# Registro de Decisões do TCC (`docs/decisoes.md`)

Este documento registra as decisões de escopo, modelagem semântica, dados e infraestrutura tomadas no **Bloco 0** (e atualizadas ao longo das fases). Serve como referência única para implementação e como insumo direto para os Capítulos 4 (Metodologia) e 5 (Arquitetura) da monografia.

- **Última atualização:** 26/12/2026
- **Evidências de suporte:** [evidencias/bloco-0-validacao-dados.md](evidencias/bloco-0-validacao-dados.md) · [evidencias/bloco-1-ontologia-e-infra.md](evidencias/bloco-1-ontologia-e-infra.md) · [notas-cvm.md](notas-cvm.md) · [evidencias/bloco-2-etl-cvm-noticias.md](evidencias/bloco-2-etl-cvm-noticias.md)

---

## 1. Decisões Estruturais (D1–D6)

### D1 — Inclusão de bancos no recorte (`ITUB4`, `BBAS3`)
- **Decisão:** **Opção A com entrega incremental.** Manter as 5 companhias (`PETR4`, `VALE3`, `WEGE3`, `ITUB4`, `BBAS3`), mas fatiar a Fase 2 verticalmente:
  1. Validar 1 industrial × 1 trimestre (`WEGE3`) de ponta a ponta;
  2. Generalizar para as 3 industriais × 8 trimestres (`PETR4`, `VALE3`, `WEGE3`);
  3. Integrar notícias RSS;
  4. Adicionar `ITUB4` e `BBAS3` usando tabela de mapeamento por setor + fallback por `DS_CONTA` normalizada.
- **Justificativa:** a inspeção real do `ITR 3T25` comprovou heterogeneidade não só entre indústria e bancos, mas também **entre os dois bancos** (PL em `2.03` nas industriais, `2.07` no BB e `2.08` no Itaú; Lucro Consolidado em `3.11` nas industriais/BB e `3.09` no Itaú). Harmonizar esses planos de contas na ontologia é um diferencial forte do TCC.
- **Regra de corte:** se o Bloco 2 ultrapassar a Semana 5, acionar **D1-B** (substituir os 2 bancos por 2 companhias industriais/não-financeiras).

### D2 — Janela temporal dos 8 trimestres
- **Decisão:** **`1T24–4T25`** (`2024-Q1`, `2024-Q2`, `2024-Q3`, `2024-Q4`, `2025-Q1`, `2025-Q2`, `2025-Q3`, `2025-Q4`).
- **Fontes CVM necessárias:** `itr_cia_aberta_2024.zip`, `dfp_cia_aberta_2024.zip`, `itr_cia_aberta_2025.zip`, `dfp_cia_aberta_2025.zip` (todos confirmados disponíveis via HTTP 200 em 21/12/2026).
- **Justificativa:** cobre exatamente dois exercícios fiscais completos e auditados (2024 e 2025), permitindo validar de forma simétrica o cálculo derivado de DRE do 4T (`DFP anual - ITR 9M`) em dois anos consecutivos (`4T24` e `4T25`), sem depender de eventuais reapresentações recentes de 2026.

### D3 — Escopo da Query Q3 (Property Paths)
- **Decisão:** **Ambos**, com papéis distintos:
  - **Núcleo principal e benchmarkável:** hierarquia local de contas CVM via `?filha tcc:subContaDe+ ?pai` (gerada no ETL a partir dos prefixos hierárquicos de `CD_CONTA`, com profundidade real de 3 a 5 níveis).
  - **Bônus exploratório:** consulta federada de subsidiárias `wdt:P355+` na Wikidata.
- **Justificativa:** a verificação no WDQS mostrou que `wdt:P355+` tem profundidade ≤ 1 para as 5 empresas (0 para Petrobras/WEG; 1 para Vale/Itaú/BB). Usar `tcc:subContaDe+` garante uma demonstração rica, determinística e reprodutível de *property paths* no benchmark.

### D4 — Estratégia de inferência OWL
- **Decisão:** **Ambos** (`OWLMicroFBRuleReasoner` + Plano B / comparação com *property path*):
  - **Caminho principal:** `ja:InfModel` com `OWLMicroFBRuleReasoner` sobre `<urn:x-arq:UnionGraph>` no dataset `/financas` do Apache Jena Fuseki.
  - **Variante de comparação e Plano B:** consulta equivalente `Q1'` usando `?x a/rdfs:subClassOf* fibo-fbc-fi-fi:DebtInstrument` diretamente contra `/financas-raw`.
- **Justificativa:** mitiga o risco de prazo caso o reasoner trave (timebox de 2 dias na Fase 1) e fornece material empírico para discutir *reasoner materializado em memória × inferência em tempo de consulta por property path* (Hipótese H4).

### D5 — Organização do repositório
- **Decisão:** monorepo único Git com pastas separadas por responsabilidade (`ontologia/`, `fuseki/`, `etl/`, `api/`, `web/`, `queries/`, `benchmark/`, `out/`, `data/`, `docs/`), mantendo dados brutos (`data/raw/`), volumes TDB2 (`fuseki/databases/`) e PDFs de leitura fora do versionamento.

### D6 — Léxico de classificação de notícias
- **Decisão:** curar e versionar um léxico financeiro determinístico em `etl/lexico_financeiro.csv` (**226 entradas**: 70 bigramas/expressões + 156 unigramas; 104 positivos e 122 negativos) e mapa temático em `etl/temas_noticias.csv` (63 termos mapeados exclusivamente aos 4 conceitos canônicos da ontologia), baseados na adaptação do domínio financeiro (Loughran-McDonald) combinada a OpLexicon, SentiLex-PT e vocabulário B3, aplicados **sem stemming** com janela de negação de 2 tokens sobre o título limpo (conforme Januário et al., 2022), com amostra estratificada de 50 manchetes pronta em `docs/evidencias/amostra_50_manchetes.csv`.

---

## 2. Definições de Domínio e Regras Contábeis

### 2.1 Definição operacional de "Dívida Bruta"
- **Regra para companhias industriais (`PETR4`, `VALE3`, `WEGE3`):**
  - `tcc:ShortTermDebt` = conta consolidada nível 3 **`2.01.04`** (*Empréstimos e Financiamentos* — Passivo Circulante).
  - `tcc:LongTermDebt` = conta consolidada nível 3 **`2.02.01`** (*Empréstimos e Financiamentos* — Passivo Não Circulante).
  - **Dívida Bruta (Q1)** = `SUM(?valor)` sobre todas as instâncias inferidas como `fibo-fbc-fi-fi:DebtInstrument` para a empresa e período.
- **Prevenção de dupla contagem hierárquica:** a inspeção real do `BPP_con` confirmou que `2.01.04` é a soma exata de `2.01.04.01` + `2.01.04.02` (Debêntures) + `2.01.04.03` (Financiamento por Arrendamento), e o mesmo vale para `2.02.01`. Por isso, **somente as contas pai `2.01.04` e `2.02.01`** recebem os tipos `tcc:ShortTermDebt` / `tcc:LongTermDebt`; suas subcontas são carregadas apenas como `tcc:FinancialStatementItem` com arestas `tcc:subContaDe` (para navegação na Q3 sem inflar a soma da Q1).
- **Arrendamentos (IFRS 16):** incluídos na Dívida Bruta por estarem agregados em `2.01.04` e `2.02.01` (na Petrobras 3T25, arrendamentos representam R\$ 226,5 bi de R\$ 376,1 bi, alinhado ao conceito de Dívida Bruta com arrendamentos divulgado pelo RI da Petrobras).
- **Tratamento para bancos (`ITUB4`, `BBAS3`):** bancos não possuem o conceito industrial de "Dívida Bruta" (captações e depósitos fazem parte da intermediação financeira). No modelo semântico, para bancos são mapeados de forma consistente **Patrimônio Líquido Consolidado** (`2.07` no BB; `2.08` no Itaú), **Receitas de Intermediação Financeira** (`3.01`) e **Lucro Líquido Consolidado** (`3.11` no BB; `3.09` no Itaú). Na Q1 e na Tela 1, a ausência de `DebtInstrument` industrial para bancos é tratada explicitamente via `OPTIONAL` / exibição "N/A (instituição financeira)", documentada como característica do domínio.
- **Definição de Lucro Líquido (`tcc:NetIncome`):** adotar sempre a linha **"Lucro/Prejuízo Consolidado do Período"** (total consolidado antes da divisão controladores × não controladores: `3.11` em PETR4/VALE3/WEGE3/BBAS3 e `3.09` em ITUB4), conferindo contra os releases de RI.

### 2.2 Tratamento do descompasso temporal (balanços × notícias)
- **Problema:** os balanços cobrem `1T24–4T25` (D2), enquanto o RSS do Google News retorna notícias recentes (dezembro/2026).
- **Decisão:** adotar a **abordagem (a)** — o cruzamento na Query Q2 e no dashboard ocorre **por empresa e conceito financeiro** (ex.: indicadores de dívida do trimestre mais recente da janela `4T25` acompanhados das notícias recentes classificadas sob `tcc:Divida`), **não por janela de data exata**.
- **Documentação:** registrado explicitamente como limitação metodológica em [ameacas.md](ameacas.md) e na seção de limitações da monografia.

### 2.3 Convenções operacionais do pipeline ETL (fechadas no Bloco 2)
- **Nome uniforme de Named Graph para o 4T:** todos os 8 trimestres utilizam o padrão uniforme `http://tcc.br/graph/itr-AAAA-QN` (`out/itr-2024-Q1.ttl` a `out/itr-2025-Q4.ttl`), sendo `Q4` composto por `BPA_con`/`BPP_con` da `DFP` + `DRE_con` derivada (`DFP 12M - ITR 3T 9M`) via *outer join* em `(CD_CVM, CD_CONTA)` com `Decimal("0.00")` para subcontas assimétricas.
- **Formatação `xsd:decimal` estrita:** todos os valores monetários são quantizados em 2 casas decimais (`0.01`) e formatados em ponto fixo (`f"{val:.2f}"`), proibindo notação científica (ex.: `0E-10`).
- **Remoção automática do `graph:teste`:** `etl/load_fuseki.py` executa `DELETE` em `http://tcc.br/graph/teste` antes de carregar os 11 grafos de produção, evitando que dados sintéticos do Bloco 1 colidam com `WEGE3 2025-Q3` no `UnionGraph`.
- **Notícias sem tema:** permanecem em `out/noticias.ttl` sem tripla `tcc:abordaConceito` (mantendo congelados os 4 conceitos da ontologia sem introduzir `conceito:Outros`), enquanto o classificador temático remove homônimos não contábeis (`"receita federal"`, `"receita estadual"`, `"receita municipal"`).
- **Versionamento dos `.ttl` em `out/`:** os 10 artefatos RDF gerados (`out/empresas.ttl`, `out/itr-*.ttl`, `out/noticias.ttl`, ~2,4 MB no total) são versionados no Git para garantir recarga 100% offline no Fuseki (Critério **CA0** e contingência da defesa). Os arquivos brutos (`data/raw/`) permanecem fora do Git com seus hashes SHA-256 registrados em `docs/evidencias/`.

---

## 3. Convenções de Infraestrutura, Endpoints e URIs

### 3.1 Endpoints do Apache Jena Fuseki (variáveis de ambiente)
| Dataset / Serviço | Endpoint | Papel |
| :-- | :-- | :-- |
| `financas-raw` | `/financas-raw/data` | Carga idempotente via Graph Store Protocol (`PUT` por Named Graph) |
| `financas-raw` | `/financas-raw/sparql` | Consultas **sem inferência** (contraste de validação da Q1 e execução de Q1' com property path) |
| `financas` | `/financas/sparql` | Consultas **com inferência OWL** (`InfModel` sobre `UnionGraph`) — usado pela API (Modo A) e Tela 2 (Modo B) |

> Dentro da rede Docker Compose, a API acessa `http://fuseki:3030`; o navegador (Modo B) e testes locais acessam `http://localhost:3030`. Ambos serão parametrizados via `.env`.

### 3.2 IRI base, namespaces e Cool URIs
- **IRI base dos dados RDF:** `http://tcc.br/` (namespace conceitual estável adotado em todo o grafo e na monografia).
- **Resolução HTTP local (Cool URIs — Fase 4):** a API FastAPI em `http://localhost:8000` implementa os caminhos correspondentes (`/id/empresa/{ticker}` → `303 See Other` + `Vary: Accept` → `/data/empresa/{ticker}.ttl` ou `.jsonld` ou rota web `/ativo/{ticker}`), com mapeamento explícito documentado entre o domínio lógico `http://tcc.br` e o host local de demonstração `http://localhost:8000`.
- **Prefixos padronizados:**

| Prefixo | IRI | Uso |
| :-- | :-- | :-- |
| `tcc:` | `http://tcc.br/onto#` | Classes e propriedades locais da ontologia |
| `emp:` | `http://tcc.br/id/empresa/` | Recursos de empresas (`emp:PETR4`, `emp:WEGE3`, ...) |
| `lanc:` | `http://tcc.br/id/lancamento/` | Lançamentos contábeis (`lanc:PETR4-2025Q3-2.01.04`) |
| `noticia:` | `http://tcc.br/id/noticia/` | Artigos de notícia (`noticia:<hash12>`) |
| `conceito:` | `http://tcc.br/id/conceito/` | Conceitos financeiros temáticos (`conceito:Divida`, `conceito:Lucro`, `conceito:Receita`, `conceito:Patrimonio`) |
| `graph:` | `http://tcc.br/graph/` | Named Graphs (`graph:ontologia`, `graph:empresas`, `graph:itr-2025-Q3`, `graph:noticias`) |
| `wd:` | `http://www.wikidata.org/entity/` | Entidades Wikidata (`http://`, nunca `https://`) |
| `schema:` | `https://schema.org/` | Vocabulário Schema.org (padronizado em `https://` para alinhamento com Schema.org atual e JSON-LD 1.1) |
| `fibo-be-le-cb:` | `https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/` | Módulo FIBO de entidades corporativas |
| `fibo-fbc-fi-fi:` | `https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/` | Módulo FIBO de instrumentos financeiros |
| `fibo-fnd-oac-own:` | `https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/` | Módulo FIBO canônico de `Income` e `ShareholdersEquity` (ver nota abaixo) |

> **Versão do Fuseki fixada no Bloco 1:** `apache-jena-fuseki-5.6.0` (sobre `eclipse-temurin:21-jre-alpine`, SHA-512 verificado), garantindo `User-Agent` em consultas federadas `SERVICE`, Web UI completa na porta `3030`, CORS habilitado e compatibilidade comprovada com `tdb2:DatasetTDB2` + `ja:InfModel` + `OWLMicroFBRuleReasoner`.

---

## 4. Vocabulário Fechado da Ontologia (Lista Congelada)

> **IRIs FIBO verificadas ao vivo em 25/12/2026** nos arquivos oficiais do repositório `edmcouncil/fibo` (commit `c1a1fc127f159daf5b1a5ac7ba80534373b413f8`, 22/12/2026). **Achado importante:** em `FND/Accounting/AccountingEquity.rdf`, as classes `fibo-fnd-acc-aeq:Income` e `fibo-fnd-acc-aeq:ShareholdersEquity` foram marcadas com `owl:deprecated true` e declaradas `owl:equivalentClass` para os termos ativos em `FND/OwnershipAndControl/Ownership/` (`fibo-fnd-oac-own:`). Por isso, a ontologia adota diretamente as IRIs **ativas e não depreciadas** (`fibo-fnd-oac-own:Income` e `fibo-fnd-oac-own:ShareholdersEquity`).

### 4.1 Classes — **11 classes no total (5 reusadas + 6 locais)**

| Grupo | Classe | Papel / Alinhamento |
| :-- | :-- | :-- |
| **Reusada (FIBO)** | `fibo-be-le-cb:StockCorporation` | Companhia aberta/por ações (instâncias `emp:*`) |
| **Reusada (FIBO)** | `fibo-fbc-fi-fi:DebtInstrument` | Superclasse semântica inferida para dívida (Q1) |
| **Reusada (FIBO)** | `fibo-fnd-oac-own:Income` | Superclasse semântica para resultado/lucro (substitui `fibo-fnd-acc-aeq:Income`, depreciada) |
| **Reusada (FIBO)** | `fibo-fnd-oac-own:ShareholdersEquity` | Superclasse semântica para patrimônio líquido (substitui `fibo-fnd-acc-aeq:ShareholdersEquity`, depreciada) |
| **Reusada (Schema)** | `schema:NewsArticle` | Notícia coletada via RSS |
| **Local (`tcc:`)** | `tcc:FinancialStatementItem` | Item genérico de demonstrativo contábil CVM (BPA/BPP/DRE) |
| **Local (`tcc:`)** | `tcc:ShortTermDebt` | `rdfs:subClassOf fibo-fbc-fi-fi:DebtInstrument , tcc:FinancialStatementItem` |
| **Local (`tcc:`)** | `tcc:LongTermDebt` | `rdfs:subClassOf fibo-fbc-fi-fi:DebtInstrument , tcc:FinancialStatementItem` |
| **Local (`tcc:`)** | `tcc:Revenue` | `rdfs:subClassOf tcc:FinancialStatementItem` |
| **Local (`tcc:`)** | `tcc:NetIncome` | `rdfs:subClassOf fibo-fnd-oac-own:Income , tcc:FinancialStatementItem` |
| **Local (`tcc:`)** | `tcc:FinancialConcept` | Conceito temático de ligação balanço ↔ notícias (`conceito:Divida`, etc.) |

*(Para Patrimônio Líquido, os lançamentos serão tipados como `tcc:FinancialStatementItem` e `fibo-fnd-oac-own:ShareholdersEquity`, mantendo a contagem congelada de 11 classes. Nota: `tcc:subContaDe` é mantida propositalmente **não-transitiva** na ontologia para que a consulta Q3 demonstre *property paths* `tcc:subContaDe+` no SPARQL.)*

### 4.2 Propriedades — **14 propriedades no total (5 reusadas + 9 locais)**

| Grupo | Propriedade | Domínio → Imagem (conceitual) | Papel |
| :-- | :-- | :-- | :-- |
| **Reusada** | `schema:name` | Empresa / Notícia / Item → `xsd:string` | Nome ou manchete |
| **Reusada** | `schema:url` | Notícia → IRI | Link da notícia |
| **Reusada** | `schema:datePublished` | Notícia → `xsd:date` | Data de publicação |
| **Reusada** | `schema:about` | Notícia → `StockCorporation` | Liga notícia à empresa (`emp:*`) |
| **Reusada** | `owl:sameAs` | `StockCorporation` → `wd:Q*` | Elo de federação com Wikidata |
| **Local (`tcc:`)** | `tcc:daEmpresa` | `FinancialStatementItem` → `StockCorporation` | **Liga lançamento contábil à empresa** (lacuna preenchida em relação ao roteiro) |
| **Local (`tcc:`)** | `tcc:codigoContaCVM` | `FinancialStatementItem` → `xsd:string` | Código hierárquico CVM (ex.: `"2.01.04"`) |
| **Local (`tcc:`)** | `tcc:valorMonetario` | `FinancialStatementItem` → `xsd:decimal` | Valor já convertido em reais (R\$) |
| **Local (`tcc:`)** | `tcc:periodoReferencia` | `FinancialStatementItem` → `xsd:string` | Trimestre padronizado (ex.: `"2025-Q3"`) |
| **Local (`tcc:`)** | `tcc:subContaDe` | `FinancialStatementItem` → `FinancialStatementItem` | Hierarquia contábil para *property paths* (Q3) |
| **Local (`tcc:`)** | `tcc:abordaConceito` | `NewsArticle` → `FinancialConcept` | Tema financeiro da notícia (Q2) |
| **Local (`tcc:`)** | `tcc:conceitoFinanceiro` | Classe/Item → `FinancialConcept` | Elo conta/classe contábil → conceito temático (Q2) |
| **Local (`tcc:`)** | `tcc:sentimento` | `NewsArticle` → `xsd:string` | Polaridade léxica (`"Positivo"`, `"Negativo"`, `"Neutro"`) |
| **Local (`tcc:`)** | `tcc:codigoCVM` | `StockCorporation` → `xsd:string` | Código oficial da companhia na CVM (ex.: `"9512"`) |

---

## 5. Identificadores Verificados das 5 Companhias

| Ticker | IRI local | `CD_CVM` | CNPJ | Setor no ETL | IRI Wikidata (`owl:sameAs`) |
| :-- | :-- | :--: | :-- | :-- | :-- |
| `PETR4` | `emp:PETR4` | `9512` | `33.000.167/0001-01` | `industrial` | `http://www.wikidata.org/entity/Q210047` |
| `VALE3` | `emp:VALE3` | `4170` | `33.592.510/0001-54` | `industrial` | `http://www.wikidata.org/entity/Q583268` |
| `WEGE3` | `emp:WEGE3` | `5410` | `84.429.695/0001-11` | `industrial` | `http://www.wikidata.org/entity/Q634794` |
| `ITUB4` | `emp:ITUB4` | `19348` | `60.872.504/0001-23` | `banco` | `http://www.wikidata.org/entity/Q1424293` |
| `BBAS3` | `emp:BBAS3` | `1023` | `00.000.000/0001-91` | `banco` | `http://www.wikidata.org/entity/Q610817` |

---

## 6. Critérios de Aceite Congelados (CA0 + CA1–CA4)

| Código | Critério | Verificação objetiva |
| :--: | :-- | :-- |
| **CA0** | **Reprodutibilidade** | `docker compose up` sobe todo o ambiente a partir de um clone limpo seguindo o `README.md` e `.env.example`. |
| **CA1** | **Dados corretos e integrados** | Grafo populado com as empresas selecionadas × 8 trimestres (`1T24–4T25`) + notícias; Receita e Lucro de ≥ 1 trimestre conferidos contra release oficial de RI em `docs/evidencias/`. |
| **CA2** | **Semântica demonstrada** | 4 consultas `.rq` (Q1 inferência + agregação, Q2 integração balanço + notícias, Q3 *property paths*, Q4 federação Wikidata) rodando com resultados validados; contraste explícito `/financas` (infere) × `/financas-raw` (vazio). |
| **CA3** | **Consumo web funcional** | API FastAPI servindo JSON-LD com cache Redis auditável (`X-Cache: MISS → HIT`) e *Cool URIs* (`303 See Other` + `Vary: Accept` + Turtle válido via `CONSTRUCT`), verificados por `curl` e testes automatizados. |
| **CA4** | **Avaliação empírica reprodutível** | Benchmark executando protocolo (5 warm-up + 100 medições para Q1–Q3 nos cenários a/b/c; 10 medições espaçadas para Q4), com CSVs brutos versionados, p50/p95/p99/KB gerados por script e ambiente documentado. |

---

## 7. Cronograma Base (10 semanas — preencher datas reais)

> **A definir com o orientador:** Data de início da Semana 1 (`____/____/____`) · Data prevista da banca (`____/____/____`).

| Bloco | Semanas | Datas reais | Marco de saída |
| :-- | :--: | :--: | :-- |
| 0. Preparação e decisões | Pré-S1 | Concluído em 21/12/2026 | Q-IDs/CVM validados, `docs/decisoes.md` fechado, monorepo pronto |
| 1. Ontologia + Infraestrutura | S1–S2 | Concluído em 25/12/2026 | Fuseki infere `DebtInstrument` em `/financas` e vazio em `/financas-raw` |
| 2. ETL (CVM + Notícias) | S3–S4 | Concluído em 26/12/2026 *(pendente rotulagem manual 50 manchetes)* | 11 Named Graphs (51.842 triplas) carregados, idempotentes e conferidos contra releases RI |
| 3. Queries SPARQL + 4. API/Cache/303 | S5–S6 | *(a preencher)* | Q1–Q4 validadas; `303` + Turtle e `MISS → HIT` funcionando |
| 5. Front-end + Benchmark | S7–S8 | *(a preencher)* | Telas Modo A e Modo B + CSVs brutos e gráficos reais |
| 6. Fechamento e Defesa | S9–S10 | *(a preencher)* | Código congelado, vídeo de backup, monografia ABNT e ensaio |
