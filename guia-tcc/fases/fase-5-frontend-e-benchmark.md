# Fase 5 · Protótipo NeurInvest (Next.js) e benchmark

**Semanas:** 7–8 · **Pré-leitura:** tema [11](../temas/11-metodologia-de-benchmark.md)

## 🎯 Objetivo
Duas telas que exercitam os dois modos de consumo + um benchmark rigoroso com números reais.

## ✅ Entregável verificável
1. Tela 1 funcionando (cartões, gráfico 8 trimestres, notícias, ms + HIT/MISS).
2. Tela 2 desenhando grafo via SPARQL direto, mostrando a query e a latência.
3. `benchmark/*.csv` brutos + tabela de resultados + gráficos.

## 🧩 Os dois modos
```mermaid
flowchart LR
    subgraph T1[Tela 1 · Modo A]
      U1[Navegador] --> A[FastAPI] --> R[(Redis)]
      A --> F1[(Fuseki)]
    end
    subgraph T2[Tela 2 · Modo B]
      U2[Navegador] -->|SPARQL + CORS| F2[(Fuseki)]
    end
```

## 📋 Passo a passo

### 5.1 Projeto web
Next.js (App Router) + TypeScript. Variáveis: `NEXT_PUBLIC_API_URL=http://localhost:8000`, `NEXT_PUBLIC_FUSEKI_URL=http://localhost:3030` (**do navegador**, não do container).

### 5.2 Tela 1 — Relatório do Ativo (Modo A)
- Seletor de 5 tickers.
- Cartões: Dívida Bruta (inferida), PL, Receita, Lucro do último trimestre.
- Gráfico (Recharts/Chart.js) da evolução em 8 trimestres.
- Feed de notícias agrupado por tema, com chip de sentimento.
- **Rodapé de instrumentação:** tempo da requisição (use `performance.now()`) + valor do header `X-Cache`. Mostre também "fonte: FastAPI/Redis".
- Tratar: carregando, erro, vazio.
- ⚠️ Para ler `X-Cache` do navegador, a API precisa **expor o header via CORS** (`Access-Control-Expose-Headers: X-Cache`).

### 5.3 Tela 2 — Explorador Semântico (Modo B)
- Botões de consultas pré-definidas (ex.: "Empresa + contas + notícias", "Wikidata").
- Use `CONSTRUCT` ou `SELECT` e transforme em `nodes/edges` para o **Cytoscape.js** (layout `cose`/`fcose`).
- Cores por tipo (Empresa, Conta, Notícia, Wikidata).
- Painel com **a query executada** e **latência**.
- Clique no nó mostra propriedades.
- Limite a quantidade de nós (LIMIT) para não travar.

### 5.4 Comparação visual
Numa tabelinha no próprio app (ou apêndice): mesma informação em A vs B. É material de discussão.

### 5.5 `benchmark/run_bench.py`
Siga o [protocolo do tema 11](../temas/11-metodologia-de-benchmark.md): 5 warm-up + 100 medições × (Q1,Q2,Q3) × (a,b,c). CSV bruto. Verificação de equivalência de resultados.

### 5.6 Benchmark Q4
10 requisições, 2 s de pausa: (a) federado direto × (c) API+Redis. Registre também falhas/429.

### 5.7 Análise e gráficos
`pandas` + `matplotlib`: tabela (média, p50, p95, p99, KB), barras e boxplot. Texto de interpretação com **ameaças à validade**.

### 5.8 Prints e vídeo
Capture telas, rode a demo e **grave um vídeo de backup** (semana 9).

## ⚠️ Armadilhas
| Sintoma | Causa |
| :-- | :-- |
| CORS bloqueado na Tela 2 | CORS do Fuseki desativado |
| `X-Cache` não aparece no JS | Falta `expose_headers` |
| Grafo ilegível | Muitos nós; sem LIMIT |
| Benchmark "perfeito demais" | Cache ativo no cenário errado; Fuseki aquecido; medindo só o Redis |
| Números inventados | Usar estimativas ("~150 ms") do escopo — **proibido**; só dados medidos |
| Hydration errors Next | Usar `window`/`performance` no servidor |

## 📝 Monografia
Resultados e Discussão: tabela, gráficos, interpretação H1–H4, discussão de trade-offs (expressividade × latência × complexidade × frescor), limitações, trabalhos futuros.

## ☑️ Checklist
- [ ] Tela 1 completa e instrumentada
- [ ] Tela 2 com Cytoscape, query e latência visíveis
- [ ] CSVs brutos versionados
- [ ] Tabela e gráficos gerados por script (reprodutível)
- [ ] Q4 separado e espaçado
- [ ] Ambiente do benchmark documentado
- [ ] Critérios de aceite verificados

## 🤔 Autoavaliação
1. Por que a Tela 2 é mais lenta/complexa que a 1?
2. O que significa p95?
3. Por que a Q4 não tem 100 requisições?
4. O que sua pesquisa diria se o SPARQL direto fosse mais rápido que a API sem cache? (Resposta esperada: faz sentido — a API adiciona um salto; o ganho vem do cache e do contrato.)
