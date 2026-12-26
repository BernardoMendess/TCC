# Tema 02 · RDFS, OWL e inferência

**Usado em:** Fase 1 (config do reasoner), Fase 3 (Q1). **Padrões:** RDFS, [OWL 2 Primer](https://www.w3.org/TR/owl2-primer/)

## 1. O problema que a inferência resolve
Você tem dois tipos de lançamento: `tcc:ShortTermDebt` e `tcc:LongTermDebt`. Você quer a **dívida bruta** = soma dos dois.

**Sem inferência** (SQL-style): `WHERE conta IN ('2.01.04','2.02.01')` — e você precisa conhecer os códigos, e eles mudam para bancos.

**Com inferência:** você declara *uma vez*, na ontologia, que ambos *são tipos de* `DebtInstrument`, e a query pede "todos os `DebtInstrument`". O conhecimento fica **no modelo**, não espalhado nas queries.

## 2. RDFS — o mínimo necessário
RDFS (RDF Schema) permite descrever classes e propriedades.

| Termo | Significado | Exemplo |
| :-- | :-- | :-- |
| `rdfs:Class` | "isto é uma classe" | `tcc:Revenue a rdfs:Class` |
| `rdfs:subClassOf` | "todo A é um B" | `tcc:ShortTermDebt rdfs:subClassOf fibo:DebtInstrument` |
| `rdfs:subPropertyOf` | subpropriedade | — |
| `rdfs:domain` / `rdfs:range` | tipo do sujeito / do objeto | `tcc:valorMonetario rdfs:range xsd:decimal` |
| `rdfs:label` / `rdfs:comment` | nome / descrição humana | documentação |

### A regra de inferência mais importante (entailment)
```
SE   X rdf:type A    E    A rdfs:subClassOf B
ENTÃO X rdf:type B
```
Transitiva: se `A ⊂ B` e `B ⊂ C`, então `A ⊂ C`.

> ⚠️ `domain`/`range` **não são validação** (como em SQL). São **dicas de inferência**: se você afirma `range xsd:decimal` e dá um texto, o reasoner não reclama — pode inferir coisas estranhas. Para validar, existe **SHACL** ([ideias extras](../extras/ideias-de-expansao.md)).

## 3. OWL — o que vai além
OWL 2 acrescenta:
- `owl:sameAs` — "estes dois IRIs são a mesma coisa".
- `owl:TransitiveProperty`, `owl:inverseOf`, `owl:equivalentClass`, restrições de cardinalidade etc.

No seu TCC você usa **pouco** de OWL: `owl:sameAs` e, via reasoner, `subClassOf`. E isso é bom — **ontologia leve** é uma decisão defendível ([tema 05](05-fibo-e-ontologias-leves.md)).

### Perfis e reasoners
OWL 2 completo é indecidível/caro em alguns casos; por isso há subconjuntos (perfis: EL, QL, RL). O Jena tem reasoners por regras, incluindo:
| Reasoner | Poder | Custo |
| :-- | :-- | :-- |
| RDFS | só RDFS | baixo |
| `OWLMicroFBRuleReasoner` | RDFS + parte de OWL | médio ← **o seu** |
| `OWLMiniFBRuleReasoner` | mais OWL | maior |
| `OWLFBRuleReasoner` | mais completo | maior ainda |

"FB" = *Forward-Backward* (regras para frente + para trás).

## 4. Dois jeitos de ter inferência
| Estratégia | Como | Prós | Contras |
| :-- | :-- | :-- | :-- |
| **Materialização / reasoner** | Fuseki calcula as triplas inferidas ao carregar (InfModel) | Query simples; `?x a DebtInstrument` | Memória; não reage a cargas novas (reiniciar) |
| **Em tempo de query** | Property path: `?x a/rdfs:subClassOf* fibo:DebtInstrument` | Sem reasoner; sempre atual | Query mais complexa; custo por consulta |

**Dica:** implemente os dois e compare — é um capítulo bônus muito bom.

## 5. Mundo aberto × mundo fechado (conceito de banca!)
Bancos de dados SQL assumem **mundo fechado**: o que não está lá é falso. RDF/OWL assume **mundo aberto**: o que não está lá é *desconhecido*. Consequência: a ausência de uma tripla não permite concluir que algo é falso. Isso é importante ao explicar por que `OPTIONAL` é necessário na Q4 (a Wikidata pode simplesmente não ter o CEO).

## 6. `owl:sameAs` com cuidado
- Significa **identidade total**: tudo que vale para um vale para o outro.
- Pode **multiplicar resultados** (duas IRIs, duas linhas). Use `DISTINCT`.
- Na comunidade, é famoso por ser **mal usado** (para "parecido com"). No seu caso é uso legítimo: a empresa B3 *é* a empresa Wikidata. Alternativa mais fraca: `skos:exactMatch`/`schema:sameAs`. Cite isso como decisão consciente.

## 7. Como o seu TCC usa inferência (resumo)
```mermaid
flowchart TD
    A[Lançamento: a tcc:ShortTermDebt] -->|subClassOf| B[DebtInstrument]
    C[Lançamento: a tcc:LongTermDebt] -->|subClassOf| B
    D[tcc:NetIncome] -->|subClassOf| E[fibo-fnd-acc-aeq:Income]
    B --> Q1[Q1: SUM valor<br/>sobre DebtInstrument]
```

## 8. Armadilhas
1. **Esquecer de reiniciar** o Fuseki após carga → a query não vê o inferido.
2. **Inferência só no grafo padrão** → `GRAPH ?g { ... }` não retorna inferido (roteiro §1).
3. **IRI da FIBO digitada errado** → a inferência "funciona" mas liga a uma classe inexistente e a query retorna vazio. Copie a IRI do visualizador FIBO.
4. **Hierarquia dupla contagem** (pai + filha) — ver [correções](../00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md).

## 9. Exercícios
1. Em papel, dado `a rdf:type tcc:LongTermDebt` e as `subClassOf`, liste **todas** as triplas inferidas.
2. Escreva a query Q1 de duas maneiras: com inferência e com property path. Compare resultados.
3. Explique para um colega, em 3 frases, por que isso é melhor que `WHERE conta IN (...)`.

## 10. Leitura
- OWL 2 Primer (seções 1–5), Hogan et al. (2021) seção de *Deductive knowledge*.
- Documentação Jena: "Reasoners and rule engines".
