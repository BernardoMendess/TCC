# Tema 11 · Metodologia de benchmark

**Usado em:** Fase 5 e capítulo de Resultados. **Referências:** Buil-Aranda et al. (2013); Verborgh et al. (2016).

Um benchmark mal feito vale **menos que nenhum**. A banca vai atacar aqui.

## 1. O que você quer medir
**Latência ponta a ponta** (do cliente à resposta completa) de 3 cenários para as queries locais Q1, Q2, Q3:

| Cenário | Caminho |
| :-- | :-- |
| (a) SPARQL direto | cliente → Fuseki |
| (b) API sem cache | cliente → FastAPI → Fuseki (`?no_cache=true`) |
| (c) API com cache | cliente → FastAPI → Redis (HIT) |

E Q4 (federada), à parte: SPARQL federado direto × API+cache, 10 requisições espaçadas.

## 2. Métricas
| Métrica | Por quê |
| :-- | :-- |
| Média | Visão geral, sensível a *outliers* |
| **p50 (mediana)** | Caso típico |
| **p95 / p99** | Cauda: experiência dos piores casos |
| Desvio-padrão / min / max | Variabilidade |
| Tamanho do payload (KB) | Custo de rede/serialização |
| Taxa de erro | Confiabilidade (principalmente Q4) |

Percentil p95 = valor abaixo do qual estão 95% das medições. Com 100 amostras, p99 é basicamente "a pior ou segunda pior" — reconheça a limitação (pouca amostra).

## 3. Protocolo (checklist)
1. **Ambiente fixo:** mesma máquina, sem outros programas pesados, notebook na tomada, sem VPN. **Registre** CPU, RAM, SO, versões (Fuseki, Redis, Python, Docker).
2. **Warm-up:** 5 requisições descartadas (JIT do Java, caches do SO, conexões).
3. **100 medições** por cenário × query.
4. **Sequencial** (concorrência 1) no básico. *Bônus:* um teste com concorrência (ex.: 10 clientes) — mostra o ganho real do cache.
5. **Mesma query, mesmos parâmetros** em todos os cenários.
6. **Cache controlado:**
   - (c) → garanta HIT: 1ª chamada aquece (descartada), depois mede.
   - (b) → `?no_cache=true`.
7. **Relógio correto:** `time.perf_counter()` (monotônico), não `time.time()`.
8. **Ordem:** intercale ou rode em blocos? Melhor randomizar a ordem dos cenários ou repetir o experimento 2–3 vezes e comparar (*ruído do SO*).
9. **Salvar bruto:** CSV com `timestamp, cenario, query, run, latencia_ms, status, bytes, x_cache`. As estatísticas saem do CSV bruto, **nunca** só o resumo.
10. **Validar corretude:** o resultado dos 3 cenários tem o mesmo conteúdo? (Compare hash do payload normalizado.) Rápido-e-errado não vale.

## 4. Armadilhas
| Armadilha | Consequência |
| :-- | :-- |
| Fuseki tem seus próprios caches (página/OS/query plan) | (a) pode ficar muito mais rápido que o "esperado" após warm-up. Discuta. |
| Cache HIT ≈ ms: "Redis ganhou" é óbvio | A conclusão forte não é "cache é rápido" e sim **quanto**, **a que custo** (staleness) e **o que acontece no MISS**. |
| Comparar (a) retorna bindings crus × (c) JSON-LD reformatado | Payloads diferentes; reporte KB e discuta |
| Medir no navegador × `requests` Python | Escolha **um** método principal. Cliente Python (`httpx`) é mais controlável; o navegador entra na Tela como demonstração |
| 100 requisições à Wikidata | Bloqueio 429 |
| Não registrar versões | Irreprodutível |

## 5. Como apresentar
- **Tabela:** cenário × query × (média, p50, p95, p99, KB).
- **Gráficos:** barras de p50/p95; **boxplot** ou histograma de latências; *CDF* (bônus).
- **Análise:** fator de aceleração (ex.: "p95 do cache é X× menor"), **overhead da API** em (b) vs (a), discussão da Q4.
- **Ameaças à validade:** máquina única, dataset pequeno (5 empresas), sem concorrência, rede local (latência de rede ≈ 0, em produção seria maior → o cache valeria mais).

## 6. Estatística mínima suficiente
- Reporte mediana e p95; evite concluir com média quando há cauda.
- Se quiser rigor: **intervalo de confiança por bootstrap** da mediana (poucas linhas em Python/NumPy). Bônus.
- Não faça "teste de significância" complicado se não domina; descreva diferenças com honestidade.

## 7. Ferramentas
`httpx` ou `requests` + `time.perf_counter`, `pandas` (`describe`, `quantile`), `matplotlib`/`seaborn`. Alternativas: `hey`, `wrk`, `k6` (bônus para concorrência).

## 8. Estrutura do `run_bench.py` (conceito)
```
para cada query em [Q1,Q2,Q3]:
  para cada cenário em [a,b,c]:
     warmup(5)
     repetir 100x:
        t0 = perf_counter(); resposta = chamar(); dt = perf_counter()-t0
        registrar(csv, ...)
resumir(csv) → tabela
```

## 9. Autoavaliação
1. Por que descartar warm-up?
2. Por que p95 é mais informativo que média para UX?
3. O que muda se o Fuseki estivesse em outra máquina?
4. Quais ameaças à validade você citaria?

## 10. Leitura
Buil-Aranda et al. (2013) — metodologia de monitoramento de endpoints; seção de avaliação de Verborgh et al. (2016); "How not to lie with benchmarks" (busca por artigos/talks).
