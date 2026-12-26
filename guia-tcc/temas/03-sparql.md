# Tema 03 · SPARQL 1.1

**Usado em:** Fases 3, 4 e 5. **Padrão:** [SPARQL 1.1 Query](https://www.w3.org/TR/sparql11-query/)

SPARQL é para RDF o que SQL é para tabelas. Em vez de `FROM tabela`, você descreve um **padrão de grafo** e o motor acha tudo que casa.

## 1. A query mais simples
```sparql
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?lanc ?valor
WHERE {
  ?lanc a tcc:ShortTermDebt ;
        tcc:valorMonetario ?valor .
}
LIMIT 10
```
Leia: "ache todo `?lanc` que é `ShortTermDebt` e tem um `valorMonetario` `?valor`". Variáveis começam com `?`. Cada linha do `WHERE` é um **padrão de tripla**; compartilhar variável = **join automático**.

## 2. Blocos fundamentais

| Recurso | Para quê | Exemplo |
| :-- | :-- | :-- |
| `FILTER` | Condições | `FILTER(?valor > 1000000)` |
| `OPTIONAL` | Dado que pode faltar (≈ LEFT JOIN) | CEO da Wikidata |
| `UNION` | Ou um padrão ou outro | — |
| `DISTINCT` | Remove duplicatas | após `owl:sameAs` |
| `ORDER BY`, `LIMIT` | Ordenar/limitar | — |
| `GROUP BY` + `SUM/COUNT/AVG` | Agregação | Dívida bruta |
| `VALUES` | Lista de valores fixos | `VALUES ?t { "PETR4" }` |
| `BIND` | Calcular variável | `BIND(?a/?b AS ?ratio)` |
| `GRAPH <g> { }` | Restringir a um Named Graph | por trimestre |
| `SERVICE <url> { }` | **Consulta federada** | Wikidata |
| Property paths | Navegar caminhos | `tcc:subContaDe+` |
| `CONSTRUCT` | Devolve **grafo** (não tabela) | Cool URIs |
| `ASK` | Devolve true/false | testes |

## 3. Agregação (Q1)
```sparql
SELECT ?emp (SUM(?valor) AS ?dividaBruta)
WHERE {
  ?lanc a <.../DebtInstrument> ;
        tcc:daEmpresa ?emp ;
        tcc:periodoReferencia "2025-Q3" ;
        tcc:valorMonetario ?valor .
}
GROUP BY ?emp
```
Armadilhas: (1) `GROUP BY` precisa conter as variáveis não agregadas do `SELECT`; (2) `SUM` de literais não numéricos vira erro/vazio; (3) se existir dupla contagem de contas pai/filha, o número infla.

## 4. Property paths (Q3)
Navegar relações de **profundidade variável** sem JOIN recursivo:

| Sintaxe | Significado |
| :-- | :-- |
| `p+` | um ou mais passos |
| `p*` | zero ou mais |
| `p?` | zero ou um |
| `p1/p2` | sequência |
| `^p` | inverso |
| `p1|p2` | alternativa |

Exemplo: todas as contas abaixo de "Passivo Circulante":
```sparql
SELECT ?filha WHERE { ?filha tcc:subContaDe+ tcc:PassivoCirculante }
```
Em SQL isso exigiria `WITH RECURSIVE`. Ótimo argumento para a banca.

## 5. Federação (`SERVICE`) — Q4
```sparql
SELECT ?emp ?sede ?setor WHERE {
  ?emp owl:sameAs ?wd .
  FILTER(STRSTARTS(STR(?wd), "http://www.wikidata.org/entity/"))
  SERVICE <https://query.wikidata.org/sparql> {
    OPTIONAL { ?wd wdt:P159 ?sede . }
    OPTIONAL { ?wd wdt:P452 ?setor . }
  }
}
```
Detalhes em [tema 07](07-wikidata-e-federacao.md). Regras: sempre `OPTIONAL` quando o dado não é garantido; limite o escopo (`VALUES`) para não varrer a Wikidata.

## 6. Graph Store HTTP Protocol (para carga)
Não é SPARQL Query: é uma API REST para **ler/gravar grafos inteiros**.

| Método | Efeito |
| :-- | :-- |
| `GET /data?graph=URI` | Lê o grafo |
| `PUT /data?graph=URI` | **Substitui** o grafo (idempotente — ótimo para recarregar trimestre) |
| `POST /data?graph=URI` | **Adiciona** triplas |
| `DELETE /data?graph=URI` | Remove o grafo |

Use `PUT` no ETL: rodar duas vezes dá o mesmo resultado.

## 7. SPARQL pela rede
Query via HTTP:
```
GET  /financas/sparql?query=<url-encoded>
POST /financas/sparql   (Content-Type: application/sparql-query)
Accept: application/sparql-results+json
```
O resultado JSON tem forma `{ head: { vars }, results: { bindings: [ { var: { type, value } } ] } }`. Sua API FastAPI traduz isso para o JSON-LD amigável.

## 8. Dicas de depuração
1. Comece com `SELECT * WHERE { ?s ?p ?o } LIMIT 20`.
2. Adicione um padrão por vez e rode a cada passo.
3. Conte: `SELECT (COUNT(*) AS ?n) WHERE {...}`.
4. Resultado vazio? 95% das vezes: IRI errada, prefixo errado ou tipo do literal diferente.
5. Use `STR(?x)` para comparar IRIs/literais "teimosos".
6. Use `EXPLAIN`-like: o Fuseki UI tem query logging.

## 9. Exercícios (faça no Fuseki UI com dados de teste)
1. Liste todas as empresas e seus nomes.
2. Total de lançamentos por Named Graph.
3. Maior valor de lançamento por empresa (`MAX`).
4. Contas-filhas de uma conta usando `+`.
5. Reescreva #1 com `GRAPH`.

## 10. Leitura
SPARQL 1.1 Query Language (capítulos 2–5, 8, 9, 10), Graph Store Protocol (resumo), livro *Learning SPARQL* (Bob DuCharme), tutorial do Wikidata Query Service.
