# Ideias de expansão (priorizadas)

Ideias para fortalecer o TCC **sem estourar o prazo**. Regra: só entram depois que a fase correspondente passou na validação.

## Legenda
- 🟢 **Essencial/barato** — alto retorno, baixo esforço
- 🟡 **Forte** — vale se sobrar tempo (1–3 dias)
- 🔵 **Bônus/futuro** — cite em "Trabalhos futuros"

---

## 🟢 Barato e valioso

### I1. Baseline relacional (PostgreSQL ou SQLite)
Carregue os **mesmos dados** em SQL e rode Q1/Q2 equivalentes. Compare **latência** e **complexidade da query** (linhas de código, JOINs). Responde com dados à pergunta mais provável da banca ("por que não SQL?"). SQLite basta.
*Esforço:* 1–2 dias · *Fase:* após 3.

### I2. Perguntas de competência como testes automáticos
Cada pergunta (ex.: "dívida bruta de PETR4 em 2025-Q3") vira um teste `pytest` com resultado esperado conferido na mão. Dá rastreabilidade e cobre regressões do ETL.

### I3. Validação do classificador léxico (50 manchetes rotuladas)
Ver [tema 10](../temas/10-sentimento-lexico-noticias.md). Transforma uma limitação em resultado.

### I4. Diário de decisões (`docs/decisoes.md`)
ADR curtos (decisão, alternativas, motivo). Vira capítulo de Metodologia quase pronto.

### I5. Contraste raw × inferido
Mostrar a mesma query nos dois endpoints (Fase 1). Figura simples e muito didática.

### I6. Snapshot offline da Wikidata
Garante a demo mesmo sem internet.

---

## 🟡 Forte

### I7. Indicadores derivados por SPARQL
Calcule **Dívida/PL**, **margem líquida** (Lucro/Receita) com `BIND`/subqueries; mostre no cartão. Demonstra que o grafo suporta análise fundamentalista (conexão com o NeurInvest) sem IA.

### I8. Comparação de duas estratégias de inferência
Reasoner (`OWLMicro`) × property path (`rdfs:subClassOf*`): latência, simplicidade, memória (`docker stats`). Cria uma contribuição empírica a mais.

### I9. Validação com SHACL
Defina shapes: todo lançamento tem valor `xsd:decimal`, período e empresa; toda notícia tem `about` e `url`. Rode com `pyshacl`. Mostra qualidade de dados — complementa o "mundo aberto" de OWL.

### I10. Proveniência (PROV-O) simplificada
Cada Named Graph com `prov:wasDerivedFrom` (arquivo CVM + hash + data de download) e `prov:generatedAtTime`. Responde "de onde vem esse número?".

### I11. Benchmark com concorrência
10–20 clientes simultâneos: mostra onde o cache realmente salva o Fuseki (curva latência × carga). Ferramentas: `hey`, `k6`, `asyncio`.

### I12. Descrição VoID / catálogo do dataset
`void:Dataset` descrevendo contagem de triplas, vocabulários usados, licença (ODbL). Boa prática de Linked Data publicável.

### I13. Versionamento de reapresentações
Em vez de descartar versões antigas, guardar cada `VERSAO` em Named Graph próprio e consultar a mais recente. Mostra poder do Named Graph (mais complexo).

### I14. Evolução do plano de contas
Mostrar que adicionar um **novo setor** (ex.: seguradoras) exige só linhas novas no mapeamento + subclasses, sem mexer nas queries. Experimento de "extensibilidade".

---

## 🔵 Bônus / trabalhos futuros
- **I15. Triple Pattern Fragments / Linked Data Fragments** como terceiro cenário (Verborgh et al. 2016).
- **I16. GraphQL** sobre o grafo (ex.: Ontop, HyperGraphQL).
- **I17. Embeddings / recomendação** sobre o grafo (a "camada de IA" desacoplada futura).
- **I18. Mais empresas e histórico longo** (escalabilidade: 50, 300 empresas) — teste de carga do Fuseki.
- **I19. NLP real** (BERTimbau/LLM) vs léxico, com os 50 rótulos do I3 como *gold set*.
- **I20. Ligar com Metabase** (Cabral et al. 2026) para BI sobre RDF.
- **I21. Notícias com texto completo** e extração de entidades.
- **I22. Dados de preço (cotações)** de outra fonte para correlacionar sentimento × retorno (cuidado: vira outro TCC).
- **I23. Publicação** do dataset (Zenodo, DOI) e da ontologia (w3id.org).

---

## 🧮 Matriz esforço × valor

| Ideia | Esforço | Valor p/ banca | Recomendo? |
| :-- | :-- | :-- | :-- |
| I1 baseline SQL | médio | ⭐⭐⭐⭐⭐ | **Sim** |
| I2 testes de competência | baixo | ⭐⭐⭐⭐ | **Sim** |
| I3 avaliar léxico | baixo | ⭐⭐⭐⭐ | **Sim** |
| I4 ADRs | baixo | ⭐⭐⭐ | **Sim** |
| I7 indicadores | médio | ⭐⭐⭐⭐ | Sim, se sobrar |
| I8 duas inferências | médio | ⭐⭐⭐⭐ | Sim, se sobrar |
| I9 SHACL | médio | ⭐⭐⭐ | Talvez |
| I11 concorrência | médio | ⭐⭐⭐⭐ | Talvez |
| I10 PROV-O | médio | ⭐⭐ | Futuro |
| I15–I23 | alto | ⭐⭐ | Futuro |

## ⚖️ Como escolher
Pergunte: "isso ajuda a **responder a pergunta de pesquisa** ou a **defender uma decisão**?" Se não, vai para Trabalhos Futuros.
