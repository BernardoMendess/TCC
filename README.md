# Finanças em RDF + Protótipo NeurInvest (TCC)

Serviço de dados financeiros em RDF (Linked Data) integrando demonstrações contábeis da **CVM (ITR/DFP)**, **notícias financeiras (RSS)** e **dados corporativos federados (Wikidata)** para 5 companhias da B3 (`PETR4`, `VALE3`, `WEGE3`, `ITUB4`, `BBAS3`), acompanhado de um protótipo web estilo **NeurInvest** e avaliação empírica de desempenho (**SPARQL direto × API REST/JSON-LD sem cache × API REST/JSON-LD com cache Redis**).

## Arquitetura resumida

- **Módulo 1 — Produtor semântico:** pipeline ETL em Python (`Pandas` + `RDFLib`) gerando triplas em Named Graphs carregadas no **Apache Jena Fuseki** (TDB2 + inferência OWL via `OWLMicroFBRuleReasoner`), com federação `SERVICE` à Wikidata.
- **Módulo 2 — Consumidor (NeurInvest):** API **FastAPI** com serialização **JSON-LD**, cache **Redis** (`X-Cache: MISS/HIT`) e *Cool URIs* (`HTTP 303` + `Vary: Accept`), consumida por um front-end **Next.js** com duas telas:
  - **Modo A (Dashboard):** consome a API REST/JSON-LD com cache.
  - **Modo B (Explorador de grafo):** envia consultas SPARQL diretamente ao Fuseki e renderiza o grafo com Cytoscape.js.

## Estrutura do repositório

| Pasta | Conteúdo |
| :-- | :-- |
| `ontologia/` | Ontologia leve (`ontologia-tcc.ttl`), alinhamentos FIBO/Schema.org e dados mínimos de teste |
| `fuseki/` | Configuração do Apache Jena Fuseki (`config.ttl`), Dockerfile/compose e dados persistentes (volume ignorado no Git) |
| `etl/` | Scripts de coleta, higienização e triplificação (CVM + RSS), mapeamento de contas e léxico financeiro |
| `api/` | Backend FastAPI (rotas REST/JSON-LD, cache Redis, Cool URIs 303) |
| `web/` | Front-end Next.js (Tela 1 · Modo A e Tela 2 · Modo B) |
| `queries/` | Consultas SPARQL versionadas (`Q1` a `Q4` + variantes) |
| `benchmark/` | Protocolo experimental, scripts de medição, CSVs brutos e geração de gráficos |
| `out/` | Artefatos RDF gerados (`.ttl`) e snapshot offline de contingência |
| `data/` | Dados brutos baixados (`data/raw/`, ignorado no Git) |
| `docs/` | Decisões técnicas ([decisoes.md](docs/decisoes.md)), ameaças à validade ([ameacas.md](docs/ameacas.md)), evidências e fichas de leitura |

## Pré-requisitos

- **Docker Desktop** (com `docker compose`)
- **Python 3.11+**
- **Node.js LTS**
- **Git**
- **Protégé** (para inspeção/diagrama da ontologia) e **Zotero** (para gestão de referências ABNT/BibTeX)

## Documentação e acompanhamento

- Registro de decisões e escopo: [docs/decisoes.md](docs/decisoes.md)
- Evidências de validação inicial (Wikidata + CVM): [docs/evidencias/bloco-0-validacao-dados.md](docs/evidencias/bloco-0-validacao-dados.md)
- Diário de ameaças à validade: [docs/ameacas.md](docs/ameacas.md)
- Lista de tarefas do projeto: [guia-tcc/TAREFAS.md](guia-tcc/TAREFAS.md)

> As instruções completas de execução via `docker compose up` serão adicionadas a partir do Bloco 1 (Infraestrutura).
