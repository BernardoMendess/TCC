# Tema 01 · RDF, triplas, Turtle e Named Graphs

**Usado em:** Fase 1 (ontologia), Fase 2 (ETL). **Padrão:** [RDF 1.1 Primer](https://www.w3.org/TR/rdf11-primer/)

## 1. A ideia central
Uma tabela guarda dados em **linhas e colunas**. RDF guarda dados como **afirmações curtas** de três partes:

```
sujeito  —  predicado  —  objeto
"quem"      "relação"     "o quê/com quem"
```

Exemplos em português:
- *Petrobras — tem sede em — Rio de Janeiro*
- *Lançamento-123 — tem valor — 50.000.000*
- *Notícia-9 — fala sobre — Petrobras*

Cada afirmação é uma **tripla**. Um conjunto de triplas é um **grafo**: sujeitos e objetos são **nós**, predicados são **setas**.

```mermaid
flowchart LR
    N[Notícia 9] -- schema:about --> P[PETR4]
    P -- owl:sameAs --> W[wd:Q210047]
    L[Lançamento 123] -- tcc:daEmpresa --> P
    L -- tcc:valorMonetario --> V["50000000"]
```

### Por que isso é útil?
- **Sem esquema fixo:** uma nova fonte só adiciona triplas; não precisa `ALTER TABLE`.
- **Tudo se liga:** o mesmo nó (`PETR4`) é referenciado por balanço, notícia e Wikidata.
- **Significado explícito:** predicados são IRIs com definição pública (vocabulários).

## 2. Os três tipos de coisa que aparecem numa tripla

| Tipo | Como se escreve | Para quê |
| :-- | :-- | :-- |
| **IRI** | `<http://tcc.br/empresa/PETR4>` ou abreviada `emp:PETR4` | Identificar coisas (empresas, contas, conceitos) e predicados |
| **Literal** | `"Petrobras"`, `50000000.00`, `"2025-09-30"^^xsd:date` | Valores (texto, número, data), podem ter **tipo** (`xsd:decimal`) ou **idioma** (`"dívida"@pt`) |
| **Nó em branco** | `_:b1` | "Alguma coisa" sem identificador global (evite no seu TCC; use IRIs) |

> ⚠️ **Literal ≠ IRI.** `"PETR4"` é um texto; `emp:PETR4` é uma coisa. Confundir os dois é o erro #1 de iniciante e causa joins que "não casam".

> ⚠️ **Tipo do literal importa.** `"50"` (string) ≠ `50` (integer) ≠ `"50"^^xsd:decimal`. `SUM` só funciona sobre números. Use `xsd:decimal` para dinheiro (nunca `float`).

## 3. Turtle: a sintaxe para ler e escrever
Turtle é o formato textual mais legível de RDF (`.ttl`).

```turtle
@prefix emp:    <http://tcc.br/empresa/> .
@prefix tcc:    <http://tcc.br/onto#> .
@prefix schema: <https://schema.org/> .
@prefix xsd:    <http://www.w3.org/2001/XMLSchema#> .
@prefix owl:    <http://www.w3.org/2002/07/owl#> .

emp:PETR4
    a schema:Corporation ;                      # "a" = rdf:type
    schema:name "Petróleo Brasileiro S.A." ;    # ";" repete o mesmo sujeito
    owl:sameAs <http://www.wikidata.org/entity/Q210047> .
```

Regras rápidas:
- `.` termina um bloco de triplas.
- `;` mantém o sujeito e troca predicado+objeto.
- `,` mantém sujeito e predicado e troca só o objeto.
- `a` é atalho de `rdf:type` ("é uma instância de").
- `@prefix` é só abreviação de IRI (nada mágico).

### Exercício 1.1
Escreva à mão em Turtle: "A WEG é uma empresa, chamada 'WEG S.A.', sediada em Jaraguá do Sul, que tem a notícia N1 sobre ela."

## 4. Outros formatos (para saber que existem)
| Formato | Extensão | Uso no TCC |
| :-- | :-- | :-- |
| Turtle | `.ttl` | Principal (carga no Fuseki, Cool URIs) |
| JSON-LD | `.jsonld` | Respostas da API ([tema 09](09-api-rest-jsonld-e-cache-redis.md)) |
| N-Triples | `.nt` | Debug, contagem de linhas |
| RDF/XML | `.rdf` | Legado, ignore |
| TriG / N-Quads | `.trig`/`.nq` | Várias Named Graphs num arquivo |

## 5. Named Graphs (grafos nomeados)
Uma **quádrupla** é uma tripla + o nome do grafo a que pertence. Pense em **pastas**: cada Named Graph é um conjunto de triplas com nome.

No TCC:
| Named Graph | Conteúdo |
| :-- | :-- |
| `http://tcc.br/graph/ontologia` | Classes e propriedades |
| `http://tcc.br/graph/empresas` | Empresas + `owl:sameAs` (decida se vai aqui ou no de ontologia) |
| `http://tcc.br/graph/itr-2025-Q3` | Lançamentos daquele trimestre |
| `http://tcc.br/graph/noticias` | Notícias |

Vantagens: **recarregar um trimestre sem tocar nos outros**, **proveniência** (de qual fonte veio?), consultas por `GRAPH <...>`.

⚠️ O *default graph* e o *union graph*: dependendo da configuração, `SELECT` fora de `GRAPH` enxerga só o grafo padrão. Seu roteiro resolve isso apontando o grafo padrão para o `urn:x-arq:UnionGraph` (união de todos). Releia no [tema 08](08-jena-fuseki-tdb2.md).

## 6. Modelagem: boas práticas para o TCC
1. **Uma IRI por coisa, estável e legível:** `emp:PETR4`, `lanc:PETR4-2025Q3-2.01.04`.
2. **Reifique "lançamentos" como nós**, não como propriedades da empresa. Errado: `emp:PETR4 tcc:dividaCP2025Q3 5000`. Certo: um nó de lançamento com empresa, conta, período e valor (é o que o roteiro faz).
3. **Dinheiro:** `xsd:decimal`, em reais sem escala.
4. **Reuse vocabulários** (Schema.org, FIBO) antes de inventar.
5. **Não misture dado e esquema** no mesmo arquivo: ontologia separada dos dados.

## 7. Como validar que seu Turtle está certo
- `rapper -i turtle arquivo.ttl` (Raptor) ou `riot --validate arquivo.ttl` (Jena) ou `rdflib` (`Graph().parse(...)`).
- Conte triplas: `len(g)`.
- Visualize um pedaço no Fuseki UI.

## 8. Perguntas de autoavaliação
1. Diferença entre IRI e literal?
2. Por que `"50000000"` e `"50000000"^^xsd:decimal` se comportam diferente num `SUM`?
3. Para que servem Named Graphs no seu projeto (dê 2 motivos)?
4. Por que modelar o lançamento como nó em vez de propriedade da empresa?

## 9. Leitura recomendada
- RDF 1.1 Primer (seções 1–4).
- Bizer, Heath & Berners-Lee (2009) — para o conceito de dados interligados.
- Hogan et al. (2021) — seção de grafos de conhecimento (só a introdução).
