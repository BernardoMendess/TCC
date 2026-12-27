# ✅ TAREFAS — O norte do TCC

Lista única e ordenada de tudo que precisa ser feito. Marque `[x]` conforme avançar. Cada bloco termina com uma **validação**: só passe para o próximo bloco se ela passar.

**Legenda:** 🔴 bloqueia o resto · 🟡 importante · 🟢 opcional/bônus · 📖 estudo · 💻 código · ✍️ escrita

> Detalhes de cada item: pasta [fases/](fases/), [temas/](temas/) e [extras/](extras/).
> Datas de referência: 10 semanas (ajustáveis a 12). Hoje é 15/12/2026 — **defina a semana 1 e as datas finais no Bloco 0**.

---

## 🧭 Visão geral

| Bloco | Semanas | Resultado |
| :-- | :-- | :-- |
| 0. Preparação e decisões | antes da sem. 1 | Decisões tomadas, repositório criado |
| 1. Ontologia + infraestrutura | 1–2 | Fuseki infere `DebtInstrument` |
| 2. ETL (CVM + notícias) | 3–4 | Grafo populado e conferido |
| 3. Queries SPARQL | 5–6 | Q1–Q4 validadas |
| 4. API, cache, Cool URIs | 5–6 | MISS→HIT e 303 funcionando |
| 5. Front + benchmark | 7–8 | 2 telas + CSVs reais |
| 6. Fechamento | 9–10 | Monografia, slides, vídeo |

---

## Bloco 0 · Preparação e decisões (faça ANTES de codar)

### Entender
- [ ] 📖 Ler [01 · O TCC em uma página](00-comece-aqui/01-o-tcc-em-uma-pagina.md)
- [ ] 📖 Ler [02 · História completa de um dado](00-comece-aqui/02-historia-completa-de-um-dado.md)
- [ ] 📖 Ler [03 · Correções e decisões](00-comece-aqui/03-correcoes-e-decisoes-em-aberto.md)
- [ ] 📖 Responder, sem olhar, as 4 perguntas de entendimento do doc 01
- [ ] 📖 Fazer o exercício do doc 02 (escrever o caminho de outro número em papel)

### Verificar dados 🔴
- [x] 🔴 Verificar os **5 Q-IDs da Wikidata** com a query do doc 03 (atenção: **WEG** `Q634794` × `Q2063853`)
- [x] 🟡 Confirmar os 5 `CD_CVM` no cadastro de companhias da CVM
- [x] 🟡 Abrir um CSV `BPP_con` de banco e de indústria e comparar as contas

### Decidir e registrar em `docs/decisoes.md` 🔴
- [x] 🔴 **D1** Bancos: manter (A) ou trocar por industriais (B)? *(rec.: fazer 3 industriais primeiro, bancos depois)*
- [x] 🔴 **D2** Janela dos 8 trimestres *(definido: `1T24–4T25`)*
- [x] 🟡 **D3** Q3: árvore de contas, subsidiárias Wikidata ou ambos
- [x] 🟡 **D4** Inferência: só reasoner ou reasoner + property path *(rec.: ambos)*
- [x] 🟡 Definir "Dívida Bruta" (quais contas, pai × filhas, arrendamentos)
- [x] 🟡 Definir como tratar o descompasso notícias × balanços
- [x] 🟡 Definir nomes dos endpoints do Fuseki (`/financas`, `/financas-raw`) e IRI base (`tcc.br` × `localhost`)
- [x] 🟡 Fechar a lista exata de classes e propriedades (inclui lançamento→empresa, que o roteiro não nomeia)
- [x] 🟡 Congelar os **4 critérios de aceite** ([proposta](extras/criterios-de-aceite-e-checklist.md))

### Organizar
- [x] 💻 Criar repositório Git com pastas: `ontologia/ fuseki/ etl/ api/ web/ queries/ benchmark/ out/ data/ docs/`
- [x] 💻 `.gitignore` (dados brutos, `.venv`, `node_modules`, `.env`) + `README.md` inicial
- [ ] 💻 Ambiente: Docker Desktop, Python 3.11+, Node LTS, Git, Protégé
- [ ] 🟡 Definir a **Semana 1** com datas reais e a data da banca; ajustar o cronograma
- [ ] 🟡 Configurar Zotero e criar `docs/leituras/`

**✔️ Validação do Bloco 0:** decisões D1–D2 escritas, Q-IDs verificados, repositório criado.

---

## Bloco 1 · Ontologia e infraestrutura (semanas 1–2)

Guia: [Fase 1](fases/fase-1-ontologia-e-infraestrutura.md)

### Estudo
- [ ] 📖 Temas [01 RDF](temas/01-rdf-triplas-turtle-named-graphs.md), [02 OWL](temas/02-rdfs-owl-inferencia.md), [05 FIBO](temas/05-fibo-e-ontologias-leves.md), [08 Fuseki](temas/08-jena-fuseki-tdb2.md)
- [ ] 📖 Leituras: RDF Primer, Bizer et al. (2009), OWL 2 Primer, Hogan et al. (2021, seletivo), Bennett (2013), euBusinessGraph → preencher [fichas](extras/como-ler-os-artigos.md)
- [ ] 📖 Fazer os exercícios dos temas 01 e 02

### Ontologia
- [x] ✍️ Listar perguntas de competência (as 4 queries) *(em `ontologia/README.md`)*
- [ ] ✍️ Desenhar no papel o grafo de uma empresa (lançamento + notícia + sameAs) *(diagrama Mermaid de referência pronto em `ontologia/README.md`)*
- [x] 🔴 💻 Copiar as IRIs exatas da FIBO no visualizador oficial *(verificadas em `edmcouncil/fibo` commit `c1a1fc127f`)*
- [x] 🔴 💻 Escrever `ontologia/ontologia-tcc.ttl` (classes, propriedades, alinhamentos, labels em PT)
- [x] 💻 Criar `ontologia/teste-minimo.ttl` (1 `ShortTermDebt` + 1 `LongTermDebt`)
- [x] 💻 Validar o Turtle com RDFLib *(`validar_ontologia.py` + `pytest`: 7 passed)*
- [ ] 🟡 Gerar diagrama no Protégé/WebVOWL (figura da monografia)

### Infraestrutura (em camadas, commit a cada uma)
- [x] 💻 Fuseki simples em Docker (memória) e UI abrindo *(Fuseki 5.6.0 Java 21, UI HTTP 200)*
- [x] 💻 TDB2 persistente com volume
- [x] 💻 Dual-service (`financas-raw` + `financas`)
- [x] 🔴 💻 `InfModel` + `OWLMicroFBRuleReasoner` sobre `UnionGraph`
- [x] 💻 Redis no compose + `PING` *(Redis 7.4.12, `PONG`)*
- [x] 💻 CORS habilitado e testado com `curl` *(`GET` e preflight `OPTIONS`)*
- [x] 🟡 Dados persistem após `docker compose down/up`

### Escrita
- [ ] ✍️ Capítulo 1: Introdução (problema, objetivos, justificativa)
- [ ] ✍️ Capítulo 2: Referencial (RDF, OWL, FIBO, ontologia leve)

**✔️ Validação do Bloco 1:** `?x a DebtInstrument` retorna as duas instâncias em `/financas` e **nada** em `/financas-raw`.
*Se o reasoner travar por 2 dias → Plano B com property path.*

---

## Bloco 2 · ETL: CVM e notícias → RDF (semanas 3–4)

Guia: [Fase 2](fases/fase-2-etl-cvm-noticias-rdf.md)

### Estudo
- [ ] 📖 Temas [06 CVM](temas/06-dados-contabeis-cvm.md), [10 Léxico](temas/10-sentimento-lexico-noticias.md), [12 Python](temas/12-python-pandas-rdflib.md), [07 Wikidata](temas/07-wikidata-e-federacao.md)
- [ ] 📖 Ler Januário et al. (2022) e fazer a ficha
- [ ] 📖 Exercícios de aquecimento do tema 12

### CVM (fatie verticalmente)
- [x] 💻 Baixar ZIPs ITR/DFP; extrair `BPA_con`, `BPP_con`, `DRE_con`; registrar data e hash *(`etl/baixar_cvm.py` + hashes SHA-256 em `docs/evidencias/bloco-2-etl-cvm-noticias.md`)*
- [x] 💻 Explorar em notebook 1 empresa/1 trimestre; anotar em `docs/notas-cvm.md` *(`etl/explorar_cvm.py` + `docs/notas-cvm.md` cobrindo os 12 CSVs 2024–2025)*
- [x] 🔴 💻 Implementar os 4 filtros (versão, `ORDEM_EXERC`, escala, DRE trimestral + 4T derivado) *(`etl/cvm_to_rdf.py`)*
- [x] 🔴 💻 Criar `etl/mapa_contas.csv` (setor, conta, descrição → classe `tcc:`) — conferir contas de dívida nos CSVs reais *(48/48 checagens pai=filhas exatas)*
- [x] 💻 Gerar `.ttl` por trimestre com IRIs determinísticas *(`out/itr-2024-Q1.ttl`..`out/itr-2025-Q4.ttl`)*
- [x] 🔴 💻 **WEG × 1 trimestre** de ponta a ponta até o Fuseki, conferido com o release de RI *(WEG 3T25 + WEG 4T25 derivado + PETR4 3T25 + ITUB4 3T25 em `docs/evidencias/bloco-2-etl-cvm-noticias.md`)*
- [x] 💻 Generalizar para 3 industriais × 8 trimestres
- [x] 🟡 💻 Adicionar bancos (se D1-A): mapeamento por `DS_CONTA` (PL = `2.07` BB / `2.08` Itaú; Lucro = `3.11` BB / `3.09` Itaú)
- [x] 💻 Gerar `out/empresas.ttl` com `owl:sameAs` verificados *(`etl/gerar_empresas.py`)*
- [x] 🟡 💻 Gerar a hierarquia `tcc:subContaDe` a partir dos códigos de conta (para Q3) *(profundidade 4–5, zero links órfãos)*

### Notícias
- [x] 💻 Coletar RSS (até 20/empresa), dedup, salvar XML bruto datado *(100 notícias, XMLs + SHA-256 em `data/raw/rss/2026-12-27/`, reprodutibilidade offline comprovada)*
- [x] 💻 Curar léxico (`etl/lexico_financeiro.csv`, 226 termos com fonte + `etl/temas_noticias.csv`)
- [x] 💻 Classificar tema (palavras-chave) e sentimento (sem stemming, bigramas + negação)
- [x] 💻 Gerar `out/noticias.ttl` *(665 triplas)*
- [ ] 🟡 Rotular 50 manchetes à mão e medir acurácia do léxico *(amostra estratificada pronta em `docs/evidencias/amostra_50_manchetes.csv`; após preenchimento manual, rodar `python -m etl.avaliar_lexico calcular-metricas`)*

### Carga
- [x] 💻 `etl/load_fuseki.py`: `PUT` por Named Graph (idempotente) + reinício do Fuseki *(11 grafos, 51.842 triplas, 2 cargas idênticas, `DebtInstrument` 48×0, `Income` 40×0)*
- [x] 💻 Testes `pytest` (escala, versão, DRE 4T, mapeamento de banco, Turtle válido, notícias/léxico) *(26 passed)*

### Escrita
- [ ] ✍️ Capítulo 4: Metodologia (dados, ontologia, ETL, regras, limitações)
- [ ] ✍️ Começar o quadro de trabalhos relacionados

**✔️ Validação do Bloco 2:** contagem de triplas por grafo correta + Receita/Lucro de 1 trimestre batem com o release oficial.

---

## Bloco 3 · Queries SPARQL (semanas 5–6)

Guia: [Fase 3](fases/fase-3-queries-sparql.md)

- [ ] 📖 Tema [03 SPARQL](temas/03-sparql.md) + exercícios (no Fuseki UI)
- [ ] 💻 Cada query: pergunta → esboço → construir um padrão por vez → conferir à mão → salvar com cabeçalho
- [ ] 🔴 💻 `q1_divida_bruta_inferida.rq` (inferência + `SUM` + PL + lucro) — conferir à mão; testar dupla contagem
- [ ] 💻 `q2_balanco_noticias.rq` (decidir o elo conta → conceito)
- [ ] 💻 `q3_hierarquia_paths.rq` (`subContaDe+`)
- [ ] 💻 `q4_federada_wikidata.rq` (começar direto no WDQS; `OPTIONAL`; para as 5 empresas)
- [ ] 🟡 💻 Salvar **snapshot** da Q4 (plano B offline)
- [ ] 🟢 💻 Q1 alternativa com property path (contra `/financas-raw`)
- [ ] 💻 Anotar tempos aproximados de cada query
- [ ] ✍️ Seção "Consultas SPARQL" (tabela query × conceito)

**✔️ Validação do Bloco 3:** 4 `.rq` rodando com resultados corretos; contraste inferido × raw documentado.

---

## Bloco 4 · API, cache e Cool URIs (semanas 5–6)

Guia: [Fase 4](fases/fase-4-fastapi-redis-cool-uris.md)

- [ ] 📖 Temas [09 API/cache](temas/09-api-rest-jsonld-e-cache-redis.md), [04 Cool URIs](temas/04-linked-data-e-cool-uris.md)
- [ ] 📖 Ler Martin (2010), grlc, RAMOSE, Cool URIs, JSON-LD 1.1
- [ ] 💻 FastAPI com `/health` e cliente `httpx` assíncrono para o Fuseki
- [ ] 💻 Templates de query com **validação** de ticker/período (sem injeção SPARQL)
- [ ] 💻 Rotas `resumo`, `serie-trimestral`, `enriquecimento` com JSON-LD (`@context`)
- [ ] 🔴 💻 Cache Redis: chave determinística, TTL 300/3600, `X-Cache`, `?no_cache=true`
- [ ] 💻 Invalidar `ativo:*` após cada carga de ETL
- [ ] 🔴 💻 `/id/empresa/{t}` → 303 + `Vary: Accept`; `/data/empresa/{t}.ttl` via `CONSTRUCT`
- [ ] 💻 Tratamento de erros (404/503; Wikidata lenta não derruba a API)
- [ ] 💻 Testes automatizados (MISS→HIT, 303, 404)
- [ ] 💻 Serviço `api` no compose
- [ ] ✍️ Capítulo 5: Arquitetura (diagramas, rotas, decisões de cache, Cool URIs)
- [ ] ✍️ Capítulo 3: Trabalhos relacionados (quadro comparativo preenchido)

**✔️ Validação do Bloco 4:** `curl` mostra `303` + Turtle válido e `MISS`→`HIT`.

---

## Bloco 5 · Front-end e benchmark (semanas 7–8)

Guia: [Fase 5](fases/fase-5-frontend-e-benchmark.md)

- [ ] 📖 Tema [11 Benchmark](temas/11-metodologia-de-benchmark.md); ler Buil-Aranda (2013) e Verborgh (2016)
- [ ] 💻 Projeto Next.js + variáveis de ambiente
- [ ] 💻 **Tela 1** (Modo A): seletor, cartões, gráfico de 8 trimestres, notícias por tema/sentimento, ms + `X-Cache`
- [ ] 💻 Expor `X-Cache` via CORS (`expose_headers`)
- [ ] 💻 **Tela 2** (Modo B): SPARQL direto, Cytoscape.js, query e latência visíveis, limite de nós
- [ ] 💻 `benchmark/run_bench.py`: 5 warm-up + 100 medições × Q1–Q3 × cenários (a), (b), (c); CSV bruto
- [ ] 💻 Verificar equivalência de resultados entre cenários
- [ ] 💻 Benchmark Q4: 10 requisições espaçadas (a) × (c)
- [ ] 💻 Script de análise: média, p50, p95, p99, KB + gráficos (barras/boxplot)
- [ ] 🟡 Documentar o ambiente (CPU, RAM, SO, versões)
- [ ] ✍️ Capítulos 6–7: Avaliação e Resultados (H1–H4, trade-offs, ameaças à validade)
- [ ] ✍️ Capturar prints das telas e dos `curl`

**✔️ Validação do Bloco 5:** telas funcionando + CSVs brutos + tabela/gráficos gerados por script. **Só números medidos** (nada de "~150 ms").

---

## Bloco 6 · Fechamento (semanas 9–10)

- [ ] 🔴 **Congelar o código** (só correções de bugs)
- [ ] 🔴 Verificar que `docker compose up` reproduz tudo num clone limpo (+ `README` de execução, `.env.example`)
- [ ] 🔴 Verificar os 4 critérios de aceite
- [ ] 💻 Gravar vídeo de backup da demonstração
- [ ] ✍️ Capítulo 8: Conclusão (objetivos × resultados, limitações, trabalhos futuros)
- [ ] ✍️ Resumo e Abstract
- [ ] ✍️ Revisar normas ABNT e todas as referências (abrir cada DOI)
- [ ] ✍️ Apêndices: queries completas, ontologia, link do repositório
- [ ] ✍️ Slides (10–15 min) + slides de reserva para cada pergunta da [banca](extras/banca-perguntas-e-respostas.md)
- [ ] 🟡 Ensaiar a defesa em voz alta, pelo menos 2 vezes (uma com outra pessoa)
- [ ] 🟡 Revisão final do texto por outra pessoa

---

## 🟢 Ideias bônus (só se o prazo permitir)

Detalhes em [ideias-de-expansao](extras/ideias-de-expansao.md). Ordem recomendada:

- [ ] 🟢 **I1** Baseline SQL (SQLite/PostgreSQL) para comparar com RDF
- [ ] 🟢 **I2** Perguntas de competência como testes automáticos
- [ ] 🟢 **I3** Validar o léxico (já listado no Bloco 2)
- [ ] 🟢 **I7** Indicadores derivados (Dívida/PL, margem)
- [ ] 🟢 **I8** Comparar reasoner × property path (latência, memória)
- [ ] 🟢 **I11** Benchmark com concorrência
- [ ] 🟢 **I9** SHACL · **I10** PROV-O · **I12** VoID

---

## 🔁 Tarefas recorrentes (toda semana)

- [ ] Commit organizado e push
- [ ] Atualizar `docs/decisoes.md` e `docs/ameacas.md` (ameaças à validade)
- [ ] Escrever o capítulo correspondente à semana
- [ ] Fichas de leitura dos artigos da semana
- [ ] Revisar o checklist da semana em [criterios-de-aceite-e-checklist](extras/criterios-de-aceite-e-checklist.md)
- [ ] Conversar com o orientador (levar dúvidas e decisões)

---

## 🚨 Regras de corte (se atrasar)

Corte nesta ordem: ideias bônus → Q3 com Wikidata → bancos → Tela 2 sofisticada → ideias 🟡.
**Nunca corte:** ETL validado, inferência (Q1), cache + benchmark, texto.

| Sinal de atraso | Ação |
| :-- | :-- |
| Bloco 2 passou da semana 5 | Trocar bancos por industriais (D1-B) |
| Reasoner travado > 2 dias | Plano B: property path |
| Tela 2 consumindo tempo | Reduzir a 1 consulta fixa |
| Sem tempo para o benchmark completo | Fazer só Q1 + Q3, mantendo o protocolo |

---

## 🎯 Próximos 3 passos (comece aqui hoje)

1. Ler os 3 documentos de `00-comece-aqui/`.
2. Verificar os 5 Q-IDs da Wikidata (especialmente a WEG).
3. Escrever `docs/decisoes.md` com D1 e D2.
