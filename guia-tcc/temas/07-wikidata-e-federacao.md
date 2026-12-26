# Tema 07 · Wikidata e consultas federadas

**Usado em:** Fases 2 (`owl:sameAs`) e 3 (Q4).

## 1. O que é a Wikidata
Base de conhecimento colaborativa **em RDF**, mantida pela Wikimedia. Cada coisa tem um **Q-ID** (`Q210047` = Petrobras); cada relação, um **P-ID** (`P159` = sede).

| Prefixo | IRI base | Uso |
| :-- | :-- | :-- |
| `wd:` | `http://www.wikidata.org/entity/` | Entidades (Q…) |
| `wdt:` | `http://www.wikidata.org/prop/direct/` | Propriedades "diretas" (P…) |
| `wikibase:`, `bd:` | — | Serviço de rótulos |

> ⚠️ A IRI da entidade é **`http://`** (não https). `owl:sameAs <https://www.wikidata.org/entity/Q210047>` **não casa**.

### Propriedades úteis (confirme cada uma na Wikidata)
| P-ID | Significado | Observação |
| :-- | :-- | :-- |
| P159 | sede (headquarters location) | |
| P452 | setor/indústria | |
| P169 | CEO | frequentemente desatualizado/ausente |
| P355 | subsidiária | para property path `P355+` |
| P249 | ticker symbol | para validar |
| P17 / P31 | país / instância de | |

## 2. Federação: a ideia
Seu Fuseki guarda os dados da CVM/notícias. A Wikidata fica em outro servidor. Com `SERVICE`, **uma query sua dispara uma subquery remota** e junta o resultado. Você não copia a Wikidata; você *consulta quando precisa*.

```mermaid
sequenceDiagram
    participant U as API/Front
    participant F as Fuseki local
    participant W as query.wikidata.org
    U->>F: SPARQL com SERVICE
    F->>F: resolve ?emp owl:sameAs ?wd (local)
    F->>W: subquery com ?wd ligado
    W-->>F: sede, setor, CEO...
    F-->>U: resultado unido
```

### Vantagens
- Dados sempre atuais; nada para manter.
- Demonstra interoperabilidade de Linked Data de verdade.

### Custos (a tese do benchmark!)
- Latência de rede + processamento remoto (centenas de ms a segundos).
- **Variabilidade** alta, falhas, *rate limit*.
- Dependência de terceiros.

## 3. Regras de uso do Wikidata Query Service (WDQS)
- Enviar **`User-Agent` identificável** (nome do projeto + contato). Fuseki ≥ 5.5 faz isso em `SERVICE` (o roteiro).
- **Timeout** de 60 s por query.
- Limite de tempo de processamento por cliente; **máx. ~5 requisições paralelas** por IP.
- Respostas `429 Too Many Requests` → respeite `Retry-After`.
- ⚠️ Confira as regras vigentes na documentação oficial do WDQS no dia do experimento.

**Por isso:** no benchmark de Q4, 10 requisições espaçadas (2 s) — não 100 em rajada.

## 4. Boas práticas de query federada
1. **Ligue (`?wd`) antes** do `SERVICE` (bind join): o remoto recebe poucos valores.
2. Cada propriedade que pode faltar vai em `OPTIONAL`.
3. Use `VALUES` ou filtros para limitar às 5 empresas.
4. Peça só as colunas necessárias.
5. Para rótulos: `SERVICE wikibase:label { bd:serviceParam wikibase:language "pt,en". }` — mas **dentro do `SERVICE` da Wikidata**.

## 5. Atenção: "graph split" de 2025
Em 2025, o WDQS foi dividido (artigos científicos separados). Empresas continuam no grafo principal — o roteiro afirma isso. **Teste** com uma query simples (`wd:Q210047 wdt:P159 ?x`) antes de basear qualquer coisa nisso.

## 6. Plano B (resiliência)
Se a Wikidata cair na hora da defesa: **cache** Redis (TTL 1 h) + um **snapshot** em `out/wikidata-snapshot.ttl` (resultado da Q4 salvo). Documente como "modo offline de demonstração".

## 7. Exercícios
1. No site do WDQS, ache a sede e o setor das 5 empresas.
2. Descubra quais têm P169 (CEO) preenchido.
3. Tente `wdt:P355+` na Vale: existe cadeia de subsidiárias? (Provavelmente rasa — decida se Q3 usa a Wikidata ou só a árvore de contas.)
4. Meça (cronômetro/`curl -w`) o tempo da query 5 vezes.

## 8. Autoavaliação
1. Por que `owl:sameAs` é necessário para a federação?
2. Por que `OPTIONAL`?
3. Quais limites de uso você precisa respeitar?
4. O que acontece com a latência ao federar? Como o cache ajuda?

## 9. Leitura
Documentação WDQS (User Manual + Query Limits); Buil-Aranda et al. (2013) para a discussão de limites de endpoints; Bizer et al. (2009) seção de *interlinking*.
