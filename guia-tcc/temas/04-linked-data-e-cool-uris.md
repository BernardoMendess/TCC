# Tema 04 · Linked Data e Cool URIs (HTTP 303)

**Usado em:** Fase 4. **Referências:** Bizer, Heath & Berners-Lee (2009); W3C *Cool URIs for the Semantic Web* (Sauermann & Cyganiak, 2008).

## 1. Linked Data — os 4 princípios (Berners-Lee, 2006)
1. Use **URIs** como nomes para as coisas.
2. Use **URIs HTTP**, para que as pessoas possam consultá-las.
3. Ao consultar uma URI, devolva **informação útil**, usando padrões (RDF, SPARQL).
4. Inclua **links para outras URIs**, para que se descubra mais coisa.

Como o TCC cumpre cada um:
| Princípio | No TCC |
| :-- | :-- |
| 1 | `http://tcc.br/id/empresa/PETR4` identifica a empresa |
| 2 | HTTP resolvível via FastAPI |
| 3 | `Accept: text/turtle` → devolve Turtle |
| 4 | `owl:sameAs` para Wikidata |

> Sugestão: escreva na monografia uma tabela como essa. Mostra que você *aplicou* o conceito, não só citou.

## 2. O problema que Cool URIs resolve
`http://tcc.br/empresa/PETR4` identifica **a empresa** (uma coisa do mundo real). Mas se alguém faz `GET` nessa URL, o servidor devolve um **documento** (HTML/Turtle). Se a mesma URI significa "a empresa" *e* "a página sobre a empresa", você afirma coisas absurdas: "a empresa foi criada em 2026-12-15" (data de criação do arquivo!).

**Solução:** separar
| Tipo | URI | Significa |
| :-- | :-- | :-- |
| Recurso não-informação (a coisa) | `/id/empresa/PETR4` | A Petrobras |
| Documento HTML | `/page/empresa/PETR4` (ou app) | Página sobre ela |
| Documento RDF | `/data/empresa/PETR4.ttl` | Dados sobre ela |

E o servidor, ao receber `GET /id/empresa/PETR4`, responde **`303 See Other`** com `Location` apontando ao documento adequado.

## 3. Negociação de conteúdo
O cliente diz o que quer no cabeçalho `Accept`; o servidor escolhe.

```mermaid
sequenceDiagram
    participant C as Cliente
    participant A as FastAPI
    participant F as Fuseki
    C->>A: GET /id/empresa/PETR4  (Accept: text/turtle)
    A-->>C: 303 See Other<br/>Location: /data/empresa/PETR4.ttl<br/>Vary: Accept
    C->>A: GET /data/empresa/PETR4.ttl
    A->>F: CONSTRUCT { ... } WHERE { ... }
    F-->>A: Turtle
    A-->>C: 200 OK (text/turtle)
```

| Accept | Redireciona para |
| :-- | :-- |
| `text/turtle` | `/data/empresa/{t}.ttl` |
| `application/ld+json` | `/data/empresa/{t}.jsonld` |
| `text/html` (navegador) | página do app (`/ativo/{t}`) |

**`Vary: Accept`** diz a caches/proxies que a resposta depende desse cabeçalho. Sem ele, um cache pode servir Turtle para um navegador.

## 4. Por que 303 e não 301/302?
- 301/302 dizem "o recurso *mudou de lugar*" — a coisa em si teria o novo endereço.
- **303** diz "o que você pediu é uma coisa que não posso entregar; **veja** outro recurso que a descreve". Semântica exata do que precisamos.

## 5. Implementação (conceito, sem código pronto)
Passos de lógica da rota:
1. Ler `Accept`. Decidir formato (com *fallback* para HTML).
2. Validar ticker (404 se desconhecido).
3. Responder 303 com `Location` e `Vary: Accept`.
4. Rota `/data/...` executa `CONSTRUCT` e devolve o formato correto (RDFLib serializa).

## 6. Teste (critério da Fase 4)
```
curl -i -H "Accept: text/turtle" http://localhost:8000/id/empresa/PETR4
```
Esperado: `HTTP/1.1 303 See Other`, `location:`, `vary: Accept`. Depois: `curl -iL ...` segue e mostra Turtle válido.

## 7. Armadilhas
- Escolher um domínio base (`http://tcc.br/`) que **não resolve** é aceitável em TCC, mas explique: as IRIs dos *dados* usam esse namespace; as URLs *servidas* são `localhost`. Duas alternativas: (a) usar `http://localhost:8000/id/...` direto nas IRIs (simples, funciona em demo); (b) manter namespace "oficial" e documentar um mapeamento. Decida cedo e seja consistente (decisão para registrar).
- Não devolver 200 com HTML em `/id/` — viola o padrão.
- Seguir redirects: `curl -L`.

## 8. Autoavaliação
1. Por que `/id/` e `/data/` são separados?
2. Qual a diferença semântica entre 301 e 303?
3. O que o `Vary: Accept` evita?
4. Quais dos 4 princípios de Linked Data o `owl:sameAs` atende?

## 9. Leitura
Cool URIs for the Semantic Web (completo, é curto); Bizer et al. (2009) seções 1–3; capítulo "Publishing Linked Data" de *Linked Data: Evolving the Web into a Global Data Space* (Heath & Bizer).
