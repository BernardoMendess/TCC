# Critérios de aceite e checklist geral

O roteiro cita "4 Critérios de Aceite" mas não os lista. **Proposta** (ajuste e congele na semana 2):

## ✅ Os 4 critérios de aceite (proposta)

| # | Critério | Como verificar (objetivo) |
| :-- | :-- | :-- |
| **CA1 — Dados corretos e integrados** | Grafo com 5 empresas × 8 trimestres + notícias; Receita/Lucro de ≥1 trimestre batem com release de RI | Query de contagem por grafo + comparação documentada em `docs/evidencias/` |
| **CA2 — Semântica demonstrada** | Q1 (inferência+agregação), Q2 (integração), Q3 (paths), Q4 (federada) retornam resultados corretos | 4 `.rq` rodando; Q1 conferida à mão; teste contrastando `/financas-raw` (vazio) × `/financas` |
| **CA3 — Consumo web funcional** | API com JSON-LD, cache HIT/MISS auditável e Cool URIs 303 | `curl` mostrando `X-Cache` MISS→HIT e `303 + Vary: Accept` + Turtle válido |
| **CA4 — Avaliação empírica reprodutível** | Benchmark com protocolo (5+100), CSV bruto, p50/p95/p99/KB; Q4 espaçado | `benchmark/*.csv` + script gera tabela/gráficos; ambiente documentado |

**Critério transversal (CA0):** `docker compose up` reproduz o ambiente a partir do repositório limpo, com README de execução.

## 📅 Checklist por semana

### Semanas 1–2 (Fase 1)
- [ ] Verificar 5 Q-IDs Wikidata e 5 `CD_CVM`
- [ ] Decidir D1–D6 e registrar
- [ ] Ontologia + figura
- [ ] Fuseki + Redis no compose
- [ ] Inferência demonstrada
- [ ] Rascunho Introdução + Referencial (RDF/OWL/FIBO)
- [ ] Fichas de leitura dos Blocos 1–2

### Semanas 3–4 (Fase 2)
- [ ] ETL de 1 empresa × 1 tri validado
- [ ] ETL completo
- [ ] Léxico + coleta RSS + 50 rótulos
- [ ] Carga em Named Graphs
- [ ] Conferência com release RI
- [ ] Rascunho Metodologia

### Semanas 5–6 (Fases 3 e 4)
- [ ] Q1–Q4 validadas
- [ ] API + cache + 303
- [ ] Testes automatizados
- [ ] Rascunho Arquitetura + Trabalhos Relacionados

### Semanas 7–8 (Fase 5)
- [ ] Tela 1 e Tela 2
- [ ] Benchmark + Q4
- [ ] Gráficos e análise
- [ ] Rascunho Resultados

### Semanas 9–10
- [ ] **Congelar código** (só correções)
- [ ] Vídeo de backup
- [ ] Conclusão, Resumo, ABNT
- [ ] Slides + ensaio
- [ ] Repositório limpo (`README`, licença, `.env.example`)

## 🚨 Indicadores de atraso
| Sinal | Ação |
| :-- | :-- |
| Fase 2 passou da semana 5 | Cortar bancos (D1-B) |
| Reasoner travado > 2 dias | Plano B property path |
| Tela 2 consumindo tempo | Reduzir a 1 consulta fixa |
| Sem tempo de benchmark completo | Reduzir para Q1+Q3 (mantenha protocolo) |

## 🧱 Prioridade de corte (se apertar)
Corte nesta ordem: bônus (I15+) → Q3 com Wikidata → bancos → Tela 2 sofisticada → ideias 🟡.
**Nunca corte:** ETL validado, inferência (Q1), cache + benchmark, texto.
