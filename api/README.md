# API REST/JSON-LD, Cache Redis e Cool URIs (`api/`)

Este diretório implementa o **Módulo 2 — Consumidor (Backend FastAPI)** do Bloco 4 do TCC (**Critério de Aceite CA3**), expondo o grafo financeiro em Apache Jena Fuseki por meio de:

- **Rotas REST/JSON-LD 1.1** com `@context` válido (embutido e também servido em `/context.jsonld`), validação estrita por listas brancas ([queries/templates.py](../queries/templates.py) — Decisão D9) e paridade direta com as consultas `Q1–Q4` de [queries/](../queries/);
- **Cache-aside em Redis 7** com chaves determinísticas `ativo:*`, TTLs diferenciados (`300 s` para consultas locais, `3600 s` para federação Wikidata Q4), cabeçalho auditável `X-Cache: HIT|MISS`, bypass `?no_cache=true` (cenário `(b)` do benchmark) e invalidação ativa pós-ETL em [etl/load_fuseki.py](../etl/load_fuseki.py);
- **Cool URIs (W3C HTTP 303)** com negociação de conteúdo RFC 9110 (`Vary: Accept`) em `/id/empresa/{ticker}` e representações desreferenciáveis `/data/empresa/{ticker}.ttl` (via `CONSTRUCT`) e `/data/empresa/{ticker}.jsonld`.

---

## 1. Catálogo de Rotas

| Rota | Query SPARQL base | TTL Redis | Formato / Headers | Uso principal |
| :-- | :-- | :--: | :-- | :-- |
| `GET /health` | `/$/ping` (Fuseki) + `PING` (Redis) | — | JSON (`200` ok/degraded · `503` se Fuseki fora) | Healthcheck Docker e diagnóstico |
| `GET /context.jsonld` | Estático ([api/jsonld.py](jsonld.py)) | — | `application/ld+json` | Contexto JSON-LD 1.1 oficial |
| `GET /api/ativos` | Catálogo oficial ([etl/config.py](../etl/config.py)) | — | `application/ld+json` | Seletor das 5 empresas na Tela 1 |
| `GET /api/ativo/{ticker}/resumo` | `Q1` (último tri ou `?periodo=`) + `Q2` | `300 s` | `application/ld+json`, `X-Cache`, `X-Query-Time-Ms` | Tela 1 — Cartões + Feed de notícias |
| `GET /api/ativo/{ticker}/serie-trimestral` | `Q1` (`2024-Q1`..`2025-Q4`) | `300 s` | `application/ld+json`, `X-Cache`, `X-Query-Time-Ms` | Tela 1 — Gráfico 8 tri + **Benchmark Q1** |
| `GET /api/ativo/{ticker}/noticias` | `Q2` (filtros `?conceito=`, `?periodo=`) | `300 s` | `application/ld+json`, `X-Cache`, `X-Query-Time-Ms` | Filtros Tela 1 + **Benchmark Q2** |
| `GET /api/ativo/{ticker}/hierarquia` | `Q3` (`?periodo=2025-Q3&codigo_raiz=2.01.04`) | `300 s` | `application/ld+json`, `X-Cache`, `X-Query-Time-Ms` | **Benchmark Q3** (`subContaDe+`) |
| `GET /api/ativo/{ticker}/enriquecimento` | `Q4` federada (`SERVICE` Wikidata) | `3600 s` | `application/ld+json`, `X-Cache`, `X-Query-Time-Ms` | Tela 1 + **Benchmark Q4** (degradação graciosa em 429/timeout, sem cachear erro) |
| `GET /id/empresa/{ticker}` | Validação de ticker (`404` se inválido) | — | **`303 See Other`**, `Location`, **`Vary: Accept`** | **Cool URI** (recurso não-informação) |
| `GET /data/empresa/{ticker}.ttl` | [api/queries/construct_empresa.rq](queries/construct_empresa.rq) | `300 s` | `text/turtle; charset=utf-8`, `X-Cache`, `Vary: Accept` | Documento RDF Turtle (Cool URI) |
| `GET /data/empresa/{ticker}.jsonld` | `Q1` (último tri) + `Q2` | `300 s` | `application/ld+json; charset=utf-8`, `X-Cache`, `Vary: Accept` | Documento RDF JSON-LD (Cool URI) |

---

## 2. Estratégia de Cache Redis e Invalidação

### 2.1 Chaves determinísticas (`ativo:*`)
| Rota | Chave Redis | TTL |
| :-- | :-- | --: |
| `/api/ativo/{t}/resumo` | `ativo:{T}:resumo:{PERIODO}` | `300 s` |
| `/api/ativo/{t}/serie-trimestral` | `ativo:{T}:serie-trimestral` | `300 s` |
| `/api/ativo/{t}/noticias` | `ativo:{T}:noticias:{CONCEITO\|all}:{PERIODO\|LATEST}` | `300 s` |
| `/api/ativo/{t}/hierarquia` | `ativo:{T}:hierarquia:{PERIODO}:{CODIGO_RAIZ}` | `300 s` |
| `/api/ativo/{t}/enriquecimento` | `ativo:{T}:enriquecimento` | `3600 s` |
| `/data/empresa/{t}.ttl` | `ativo:{T}:data:ttl` | `300 s` |
| `/data/empresa/{t}.jsonld` | `ativo:{T}:data:jsonld` | `300 s` |

- **Bypass controlado:** `?no_cache=true` pula leitura **e** escrita no Redis e retorna `X-Cache: MISS`, permitindo medir o cenário `(b)` (*API sem cache*) no benchmark sem poluir o cache.
- **Proteção contra cache negativo:** se o WDQS retornar `HTTP 429` ou timeout em `/enriquecimento`, a API responde `200 OK` com `enriquecimentoDisponivel: false` e `aviso`, **sem gravar no Redis** (evita servir falha por 1 hora).
- **Invalidação ativa pós-ETL:** ao finalizar a carga dos Named Graphs, [etl/load_fuseki.py](../etl/load_fuseki.py) chama `invalidate_redis_cache()`, removendo todas as chaves `ativo:*` via `SCAN`/`DEL`.
- **CORS:** o middleware expõe explicitamente `Access-Control-Expose-Headers: X-Cache, X-Query-Time-Ms, Vary, Location` para instrumentação no navegador (Tela 1 — Bloco 5).

---

## 3. Como Executar e Verificar

### 3.1 Via Docker Compose (recomendado — CA0 e CA3)
```powershell
docker compose up -d --build
docker compose ps
```
- Documentação interativa Swagger/OpenAPI: `http://localhost:8000/docs`
- Healthcheck: `http://localhost:8000/health`

### 3.2 Desenvolvimento local com `uvicorn` (fora do Docker)
```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --host 0.0.0.0 --port 8000 --reload
```

### 3.3 Validação via `curl` (Critério de Aceite CA3)
```powershell
# 1. Cool URI -> 303 See Other + Location + Vary: Accept
curl.exe -i -H "Accept: text/turtle" http://localhost:8000/id/empresa/PETR4

# 2. Seguir o redirect -> Turtle válido (CONSTRUCT)
curl.exe -iL -H "Accept: text/turtle" http://localhost:8000/id/empresa/PETR4

# 3. Negociação para JSON-LD e HTML
curl.exe -i -H "Accept: application/ld+json" http://localhost:8000/id/empresa/PETR4
curl.exe -i -H "Accept: text/html" http://localhost:8000/id/empresa/PETR4

# 4. Cache Redis: 1ª chamada MISS -> 2ª chamada HIT -> ?no_cache=true MISS
curl.exe -i http://localhost:8000/api/ativo/PETR4/resumo
curl.exe -i http://localhost:8000/api/ativo/PETR4/resumo
curl.exe -i "http://localhost:8000/api/ativo/PETR4/resumo?no_cache=true"

# 5. Inspecionar chaves e TTL no Redis
docker compose exec -T redis redis-cli KEYS "ativo:*"
docker compose exec -T redis redis-cli TTL "ativo:PETR4:resumo:2025-Q4"
```

### 3.4 Testes automatizados (`pytest`)
```powershell
# Unitários offline (sem Docker — valida JSON-LD via RDFLib, 303, cache, 404/422/503, CORS)
.\.venv\Scripts\pytest.exe api/tests/test_api_unit.py -v

# Integração contra a stack Docker (Fuseki + Redis + API)
.\.venv\Scripts\pytest.exe api/tests/test_api_integration.py -v
```

---

## 4. Autoavaliação Conceitual (Guia da Fase 4)

1. **Por que o cache fica na API e não no Fuseki?**  
   O endpoint SPARQL aceita consultas arbitrárias, o que torna o espaço de chaves praticamente infinito e difícil de cachear com previsibilidade. Na camada da API REST, as consultas são pré-definidas e parametrizadas sobre um domínio fechado (5 tickers × 8 trimestres), permitindo chaves determinísticas (`ativo:*`), TTLs distintos por fonte (300 s local vs. 3600 s Wikidata), resposta já serializada em JSON-LD (eliminando também o custo de rede/parsing HTTP com o Fuseki) e invalidação direta pós-ETL.
2. **Qual a diferença entre `/id/` e `/data/`?**  
   Segundo *Cool URIs for the Semantic Web* (W3C), `/id/empresa/PETR4` identifica o **recurso não-informação** (a companhia no mundo real), enquanto `/data/empresa/PETR4.ttl` e `/data/empresa/PETR4.jsonld` identificam **documentos de informação** que descrevem a companhia em formatos específicos. O redirecionamento `303 See Other` evita confundir metadados do documento com propriedades da empresa.
3. **Como evitar servir dados antigos após um novo ETL?**  
   Combinando duas camadas: (i) **invalidação ativa** logo após a carga idempotente e o reinício do Fuseki (`etl/load_fuseki.py` remove todas as chaves `ativo:*` no Redis) e (ii) **TTL conservador** (300 s para consultas locais) como rede de segurança caso uma atualização ocorra fora do pipeline padrão.
4. **Por que validar o ticker e os demais parâmetros?**  
   Porque parâmetros injetados sem validação em strings SPARQL abrem vulnerabilidade de **SPARQL Injection** (equivalente a SQL Injection, podendo alterar cláusulas `WHERE`, forçar varreduras caras ou tentar ataques de negação de serviço). A validação estrita por lista branca (`COMPANIES_BY_TICKER`, `PERIODS`, `CONCEPT_URI_MAP` e regex `^[1-7](\.\d{2})*$`) em [queries/templates.py](../queries/templates.py) garante que apenas identificadores canônicos cheguem ao Fuseki e converte entradas inválidas imediatamente em `404`/`422`.
