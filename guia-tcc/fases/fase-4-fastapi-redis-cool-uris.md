# Fase 4 · Backend FastAPI, cache Redis e Cool URIs (Modo A)

**Semanas:** 5–6 · **Pré-leitura:** temas [09](../temas/09-api-rest-jsonld-e-cache-redis.md), [04](../temas/04-linked-data-e-cool-uris.md)

## 🎯 Objetivo
Uma API que expõe os dados do grafo de forma estável, com cache auditável e URIs de Linked Data.

## ✅ Entregável verificável
1. `curl -i -H "Accept: text/turtle" http://localhost:8000/id/empresa/PETR4` → `303 See Other` + `Location` + `Vary: Accept`; seguir o redirect devolve Turtle válido.
2. Duas chamadas seguidas a `/api/ativo/PETR4/resumo`: 1ª `X-Cache: MISS`, 2ª `X-Cache: HIT`; `?no_cache=true` força `MISS`.

## 🧩 Arquitetura da fase
```mermaid
flowchart LR
    Web[Next.js] --> API[FastAPI]
    API --> R[(Redis)]
    API --> F[(Fuseki)]
    Curl[curl / agente Linked Data] -->|/id/empresa/X| API
```

## 📋 Passo a passo

### 4.1 Esqueleto
`api/` com `main.py`, `settings.py`; `GET /health`. Rode com `uvicorn`. Veja `/docs`.

### 4.2 Cliente Fuseki
Função assíncrona `executar_sparql(query, endpoint)` com `httpx.AsyncClient`, timeouts, `Accept: application/sparql-results+json`. Levante erro claro se status ≠ 200.

### 4.3 Templates das queries
Leia os arquivos de `queries/` e injete **apenas** parâmetros validados (ticker na lista; período no regex `^\d{4}-Q[1-4]$`). **Não** concatene entrada crua.

### 4.4 Rotas (uma por vez, com teste)
| Rota | Passos |
| :-- | :-- |
| `/api/ativo/{t}/resumo` | Q1 do último trimestre + resumo de notícias (Q2) |
| `/api/ativo/{t}/serie-trimestral` | Q1 para 8 trimestres |
| `/api/ativo/{t}/enriquecimento` | Q4 |

### 4.5 JSON-LD
Defina um `@context` (arquivo estático `/context.jsonld`) e inclua `@id`, `@type` nas respostas. Valide no Playground. Mantenha campos simples para o front.

### 4.6 Cache
`cache.py`: `obter(chave)`, `gravar(chave, valor, ttl)`. Chave determinística: `ativo:{T}:{rota}:{periodo}`. Header `X-Cache`. Parâmetro `no_cache`. TTL: 300/3600.
- Ao fim do ETL: limpar `ativo:*`.

### 4.7 Cool URIs
`/id/empresa/{t}` → 303 conforme `Accept` (ver tema 04); `/data/empresa/{t}.ttl` via `CONSTRUCT`; fallback HTML → rota do app.

### 4.8 Tratamento de erros
Ticker desconhecido → 404; Fuseki fora → 503; Wikidata lenta → devolve resposta sem enriquecimento + aviso (não derruba a API).

### 4.9 Testes
`pytest` + `httpx.AsyncClient`/`TestClient`: MISS→HIT, 303, 404, validação de ticker. 

### 4.10 Dockerize
Adicione o serviço `api` ao compose (usando `http://fuseki:3030`, `redis://redis:6379`).

## ⚠️ Armadilhas
| Sintoma | Causa |
| :-- | :-- |
| API não alcança Fuseki | Usou `localhost` dentro do container |
| Sempre MISS | Chave muda a cada chamada (inclui timestamp/param irrelevante) |
| Cache velho após ETL | Não invalidou |
| 303 vira 307 | Não definiu `status_code=303` |
| Navegador cacheia redirect errado | Falta `Vary: Accept` |
| Event loop travado | Usou `requests` síncrono em `async def` |
| Injeção SPARQL | Entrada crua na query |

## 📝 Monografia
"Arquitetura do sistema": diagrama (use o do tema 09), decisões (TTL, chaves, invalidação), tabela de rotas, descrição de Cool URIs com sequência de requisições, screenshots de `/docs` e dos `curl`.

## ☑️ Checklist
- [ ] 3 rotas + `/health`
- [ ] JSON-LD com `@context` válido
- [ ] `X-Cache` HIT/MISS e `no_cache`
- [ ] Invalidação pós-ETL
- [ ] 303 + `Vary` + Turtle válido
- [ ] Testes automatizados passando
- [ ] Serviço `api` no compose

## 🤔 Autoavaliação
1. Por que o cache fica na API e não no Fuseki?
2. Qual a diferença entre `/id/` e `/data/`?
3. Como você evitaria servir dados antigos após novo ETL?
4. Por que validar o ticker?
