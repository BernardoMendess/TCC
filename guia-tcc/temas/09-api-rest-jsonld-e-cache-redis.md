# Tema 09 · API REST, JSON-LD e cache Redis

**Usado em:** Fase 4. **Referências:** Martin et al. (2010), Meroño-Peñuela & Hoekstra (2016, grlc), Daquino et al. (2022, RAMOSE), Verborgh et al. (2016, TPF), JSON-LD 1.1.

## 1. Por que uma API na frente do SPARQL?
SPARQL direto no navegador:
- exige que o cliente **conheça SPARQL e o modelo**;
- expõe o banco (segurança, abuso, consultas caras);
- é **difícil de cachear** (query arbitrária = URL arbitrária);
- retorna formato genérico (`bindings`).

Uma API REST:
- **contrato estável** (`/api/ativo/PETR4/resumo`);
- consultas **pré-definidas** e otimizadas (as 4 queries);
- **cache** simples (chave determinística);
- retorna JSON de aplicação.

A literatura (grlc, RAMOSE) chama isso de **"APIs sobre SPARQL"** e é prática estabelecida — cite.

## 2. FastAPI (o que aprender)
| Conceito | Onde usar |
| :-- | :-- |
| Rotas com parâmetros de path/query | `/ativo/{ticker}/resumo?no_cache=true` |
| `async def` + `httpx.AsyncClient` | Chamar Fuseki sem bloquear |
| `Response`, `JSONResponse`, `RedirectResponse` | 303, headers custom |
| Dependências (`Depends`) | Cliente Redis/HTTP reutilizado |
| Pydantic | Validar ticker (`PETR4|VALE3|...`) |
| CORS middleware | Front Next.js → API |
| Docs automáticas em `/docs` | Ótimo para screenshot da monografia |

Estrutura sugerida (sem código):
```
api/
  main.py          # app + rotas
  sparql.py        # cliente Fuseki + templates das queries
  cache.py         # get/set Redis, chave, TTL
  jsonld.py        # transformação bindings → JSON-LD
  settings.py      # variáveis de ambiente
```

## 3. JSON-LD em 5 minutos
JSON normal + **`@context`** que mapeia chaves para IRIs, tornando-o RDF.

```json
{
  "@context": {
    "name": "https://schema.org/name",
    "valorMonetario": { "@id": "http://tcc.br/onto#valorMonetario", "@type": "http://www.w3.org/2001/XMLSchema#decimal" }
  },
  "@id": "http://tcc.br/id/empresa/PETR4",
  "name": "Petróleo Brasileiro S.A."
}
```
- `@id` = IRI do nó; `@type` = tipo; `@context` = dicionário.
- Para o front é **só JSON**; para uma máquina semântica, é RDF.
- Teste a validade no JSON-LD Playground.

## 4. Cache — fundamentos

### Cache-aside (o padrão que você usa)
```mermaid
flowchart TD
    R[Requisição] --> K{Chave no Redis?}
    K -- sim HIT --> H[Devolve do Redis<br/>X-Cache: HIT]
    K -- não MISS --> Q[Executa SPARQL no Fuseki]
    Q --> S[Grava no Redis com TTL]
    S --> M[Devolve<br/>X-Cache: MISS]
```

### Decisões de projeto
| Decisão | Seu roteiro | Por quê |
| :-- | :-- | :-- |
| **Chave** | `ativo:PETR4:2025-Q3` (+ rota/versão) | Determinística: mesma entrada → mesma chave |
| **TTL local** | 300 s | Dado muda só após novo ETL |
| **TTL federado** | 3600 s | Wikidata muda devagar e é cara |
| **Bypass** | `?no_cache=true` | Benchmark do cenário (b) |
| **Observabilidade** | `X-Cache: HIT|MISS` | Auditar |

### Invalidação (a parte difícil — ponto para a monografia)
"Só há duas coisas difíceis em computação: invalidar cache e nomear coisas."
Estratégias para o TCC:
1. **TTL** (o que você faz).
2. **Invalidação ao carregar ETL:** `FLUSHDB`/apagar chaves `ativo:*` após o `load_fuseki.py` (simples e correta — recomendo).
3. **Versionamento de chave:** `ativo:v{data_etl}:PETR4:...`.

Sempre discuta: *staleness* (dado velho) × latência.

### Detalhes técnicos
- Serialize em JSON string (`SET key value EX ttl`).
- Cuidado com **cache stampede** (muitos MISS simultâneos): em TCC, apenas mencione.
- Mede-se também **tempo do próprio Redis** (será da ordem de < 1–5 ms local).

## 5. Rotas do roteiro, explicadas
| Rota | Query | TTL |
| :-- | :-- | :-- |
| `GET /api/ativo/{t}/resumo` | Q1 (+ Q2 opcional) | 300 |
| `GET /api/ativo/{t}/serie-trimestral` | Q1 por 8 trimestres | 300 |
| `GET /api/ativo/{t}/enriquecimento` | Q4 | 3600 |
| `GET /id/empresa/{t}` | — (redireciona 303) | — |
| `GET /data/empresa/{t}.ttl` | CONSTRUCT | opcional |

## 6. Cuidados
- **Não monte SPARQL concatenando strings do usuário** (injeção SPARQL). Valide ticker contra lista permitida e injete só valores validados.
- **Timeouts** no `httpx` (federado ≥ 30 s; local 5–10 s).
- **Erros:** Fuseki fora → 502/503 com mensagem clara; Wikidata falha → resposta parcial sem `enriquecimento`.
- **CORS** liberado só para `localhost:3000`.

## 7. Exercícios
1. Faça uma rota `/health` que testa Fuseki e Redis.
2. Faça uma rota que devolve um valor fixo com `X-Cache`, só para treinar HIT/MISS.
3. No Redis CLI (`docker exec -it redis redis-cli`), use `KEYS ativo:*`, `TTL <chave>`.
4. Valide um JSON-LD seu no Playground.

## 8. Autoavaliação
1. Por que cachear a resposta da API em vez de confiar só no cache do Fuseki?
2. Quando o cache atrapalha (dado desatualizado)? Como mitigar?
3. Qual a diferença entre TTL e invalidação ativa?
4. Por que a API reduz o risco de segurança em relação a expor o SPARQL?

## 9. Leitura
Martin et al. (2010); Daquino et al. (2022); Verborgh et al. (2016) seções de design; Cabral et al. (2026) para o argumento de "barreira de consumo".
