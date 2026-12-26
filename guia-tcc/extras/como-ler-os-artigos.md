# Como ler os artigos (19 referências)

Você não precisa ler tudo na íntegra. **Leitura em camadas:** (1) resumo + introdução + conclusão; (2) figuras/tabelas; (3) seções relevantes. Para cada artigo, preencha uma **ficha** (modelo abaixo).

> ⚠️ **Abra cada DOI** antes de citar. Confirme autores, ano, título e páginas; algumas referências são recentes (2026).

## Ficha de leitura (copie para cada artigo)
```
Referência (ABNT):
Problema que ataca:
Método/solução:
Resultado principal:
Limitações:
Como uso no meu TCC (capítulo/argumento):
Citação-chave (página):
```

## Ordem sugerida (alinhada às fases)

### Bloco 1 — Fundamentos (semanas 1–2)
| Ordem | Referência | Foco | Tempo |
| :-- | :-- | :-- | :-- |
| 1 | RDF 1.1 Primer (W3C) | Seções 1–4 | 1 h |
| 2 | Bizer, Heath & Berners-Lee (2009) | 4 princípios, interlinking | 1,5 h |
| 3 | OWL 2 Primer (W3C) | Classes, subclasses, sameAs | 1,5 h |
| 4 | Hogan et al. (2021) *Knowledge Graphs* | Intro + modelos de grafos + raciocínio dedutivo (é um survey longo: **leia seletivo**) | 3 h |
| 5 | SPARQL 1.1 Query (W3C) | Cap. 2–5, 9, 10 | 3 h |

### Bloco 2 — Modelagem financeira (semanas 1–2)
| Ordem | Referência | Foco |
| :-- | :-- | :-- |
| 6 | Bennett (2013) FIBO | Motivação, estrutura |
| 7 | O'Riain, Curry & Harth (2012) | XBRL→Linked Data: **trabalho relacionado mais próximo**. Anote diferenças |
| 8 | Roman et al. (2022) euBusinessGraph | Metodologia de ontologia leve, decisões de reuso |
| 9 | Rolim et al. (2021) KG-E (SBC) | Caso brasileiro; competências; lições de integração |

### Bloco 3 — Consumo (semanas 5–6)
| Ordem | Referência | Foco |
| :-- | :-- | :-- |
| 10 | Buil-Aranda et al. (2013) | Dados de disponibilidade/latência de endpoints — **justificativa do problema** |
| 11 | Verborgh et al. (2016) TPF | Eixo expressividade × custo de servidor × cacheabilidade |
| 12 | Martin, Unbehauen & Auer (2010) | Cache sobre SPARQL: estratégias e invalidação |
| 13 | Meroño-Peñuela & Hoekstra (2016) grlc | API-sobre-SPARQL |
| 14 | Daquino et al. (2022) RAMOSE | Idem + REST design |
| 15 | Cabral, Lopes & Pinheiro (2026) | Barreira de consumo RDF (BI) |
| 16 | Cool URIs (W3C) | Padrões 303 |
| 17 | JSON-LD 1.1 | `@context`, `@id` |
| 18 | SPARQL Graph Store Protocol | Cargas via HTTP |

### Bloco 4 — Notícias (semana 3–4)
| Ordem | Referência | Foco |
| :-- | :-- | :-- |
| 19 | Januário et al. (2022) | Léxico × supervisionado na B3; sem stemming; precisão neg × pos |

## Quadro comparativo de trabalhos relacionados (monte você)
| Trabalho | Domínio | Fontes | Modelo | Inferência | Federação | Avalia consumo/latência? | Diferença p/ meu TCC |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| O'Riain et al. | | | | | | | |
| euBusinessGraph | | | | | | | |
| KG-E | | | | | | | |
| grlc / RAMOSE | | | | | | | |
| Cabral et al. | | | | | | | |
| **Meu TCC** | | | | | | | |

> Esse quadro é o coração do capítulo **Trabalhos Relacionados** e fixa sua **lacuna**.

## Além das 19: onde buscar mais
Google Scholar (palavras: *financial linked data*, *SPARQL caching*, *knowledge graph B3*), SBC OpenLib, Semantic Web Journal, ISWC/ESWC proceedings. Use "citado por" a partir dos artigos centrais.

## Gestão de referências
Zotero + plugin do navegador; exporte BibTeX; mantenha PDFs anotados numa pasta `docs/leituras/` (fora do Git se for pesado).

## Dicas
- Leia **com uma pergunta na cabeça** ("como isso justifica minha decisão X?").
- Marque **frases citáveis** com página.
- Se não entender uma seção, **pule e volte** — survey (Hogan) não se lê linearmente.
