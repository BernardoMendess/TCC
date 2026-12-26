# 📘 Guia do TCC — Finanças em RDF + Protótipo NeurInvest

Este guia foi escrito para você **fazer o TCC na mão, aprendendo**. Ele não entrega o código pronto: explica o *porquê* de cada peça, dá o caminho, aponta armadilhas e propõe exercícios. O código é seu.

> Fonte-base: `roteiro_de_estudos_e_plano_de_implementa_o_para_o_tcc.md` (seu roteiro). Onde eu discordo, completo ou encontro algo para verificar, está marcado com ⚠️ e reunido em [03-correcoes-e-decisoes-em-aberto](00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md).

---

## 🧭 Norte
👉 **[TAREFAS.md](TAREFAS.md)** — lista completa e ordenada de tudo que precisa ser feito, com checkboxes e validação por bloco.

## Como usar (ordem sugerida)

1. **Entender o TCC** (1–2 horas de leitura, sem código):
   - [01 · O TCC em uma página](00-comece-aqui/01-o-tcc-em-uma-pagina.md)
   - [02 · A história completa de um dado (PETR4 do começo ao fim)](00-comece-aqui/02-historia-completa-de-um-dado.md)
   - [03 · Correções e decisões em aberto](00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md) ← **leia antes de codar**
2. **Estudar os temas** só quando a fase pedir (pasta `temas/`).
3. **Executar as fases** em ordem (pasta `fases/`). Cada fase tem objetivo, passo a passo, armadilhas, checklist de validação e perguntas de autoavaliação.
4. **Escrever a monografia** em paralelo ([extras/monografia](extras/monografia-estrutura-e-escrita.md)).

---

## 🗺️ Mapa da pasta

### `00-comece-aqui/` — clareza
| Arquivo | Para quê |
| :-- | :-- |
| [01-o-tcc-em-uma-pagina](00-comece-aqui/01-o-tcc-em-uma-pagina.md) | Problema, pergunta de pesquisa, hipóteses, contribuições, o que NÃO é o TCC |
| [02-historia-completa-de-um-dado](00-comece-aqui/02-historia-completa-de-um-dado.md) | Acompanha o lucro da Petrobras de um CSV da CVM até a tela |
| [03-correcoes-e-decisoes-em-aberto](00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md) | Erros/riscos no roteiro + decisões que você precisa tomar |

### `temas/` — o que estudar (explicado do zero)
| # | Tema | Usado na fase |
| :-- | :-- | :-- |
| 01 | [RDF, triplas, Turtle, Named Graphs](temas/01-rdf-triplas-turtle-named-graphs.md) | 1, 2 |
| 02 | [RDFS, OWL e inferência](temas/02-rdfs-owl-inferencia.md) | 1, 3 |
| 03 | [SPARQL](temas/03-sparql.md) | 3, 4, 5 |
| 04 | [Linked Data e Cool URIs (303)](temas/04-linked-data-e-cool-uris.md) | 4 |
| 05 | [FIBO e ontologias leves](temas/05-fibo-e-ontologias-leves.md) | 1 |
| 06 | [Dados contábeis da CVM (ITR/DFP)](temas/06-dados-contabeis-cvm.md) | 2 |
| 07 | [Wikidata e consultas federadas](temas/07-wikidata-e-federacao.md) | 2, 3 |
| 08 | [Apache Jena Fuseki e TDB2](temas/08-jena-fuseki-tdb2.md) | 1, 2 |
| 09 | [API REST, JSON-LD e cache Redis](temas/09-api-rest-jsonld-e-cache-redis.md) | 4 |
| 10 | [Classificação léxica de notícias](temas/10-sentimento-lexico-noticias.md) | 2 |
| 11 | [Metodologia de benchmark](temas/11-metodologia-de-benchmark.md) | 5 |
| 12 | [Python: Pandas e RDFLib na prática](temas/12-python-pandas-rdflib.md) | 2 |

### `fases/` — o que fazer
| Fase | Resultado |
| :-- | :-- |
| [Fase 1](fases/fase-1-ontologia-e-infraestrutura.md) | Ontologia + Docker (Fuseki+Redis) + inferência funcionando |
| [Fase 2](fases/fase-2-etl-cvm-noticias-rdf.md) | ETL: CVM + RSS → RDF → Fuseki |
| [Fase 3](fases/fase-3-queries-sparql.md) | 4 queries SPARQL validadas |
| [Fase 4](fases/fase-4-fastapi-redis-cool-uris.md) | API, cache, Cool URIs |
| [Fase 5](fases/fase-5-frontend-e-benchmark.md) | 2 telas + benchmark com números reais |

### `extras/`
| Arquivo | Conteúdo |
| :-- | :-- |
| [ideias-de-expansao](extras/ideias-de-expansao.md) | Ideias priorizadas (essencial / forte / bônus) |
| [monografia-estrutura-e-escrita](extras/monografia-estrutura-e-escrita.md) | Capítulos, o que escrever em cada, mapeamento com as fases |
| [banca-perguntas-e-respostas](extras/banca-perguntas-e-respostas.md) | 12 perguntas prováveis e como responder |
| [como-ler-os-artigos](extras/como-ler-os-artigos.md) | Ordem e foco de leitura das 19 referências |
| [criterios-de-aceite-e-checklist](extras/criterios-de-aceite-e-checklist.md) | Definição de "pronto" + checklist semanal |
| [glossario](extras/glossario.md) | Todos os termos, A–Z |

---

## 🧭 Regra de ouro
> **Não avance de fase sem passar na validação da fase atual.** Cada fase termina com um teste objetivo (uma query, um `curl`, um número conferido). Se passou, está pronto; se não, não está.
