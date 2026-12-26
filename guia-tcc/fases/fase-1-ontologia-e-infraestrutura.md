# Fase 1 · Ontologia enxuta e infraestrutura (Fuseki + Redis)

**Semanas:** 1–2 · **Pré-leitura:** temas [01](../temas/01-rdf-triplas-turtle-named-graphs.md), [02](../temas/02-rdfs-owl-inferencia.md), [05](../temas/05-fibo-e-ontologias-leves.md), [08](../temas/08-jena-fuseki-tdb2.md)

## 🎯 Objetivo
Ter um Fuseki rodando em Docker que **infere** `DebtInstrument` a partir de `ShortTermDebt` e `LongTermDebt`, mais um Redis pronto. Nada de dados reais ainda.

## ✅ Entregável verificável
Consulta `?x a fibo:DebtInstrument` retorna **ambas** as instâncias de teste, que só foram declaradas como `ShortTermDebt`/`LongTermDebt`.

## 🧩 Visão da fase
```mermaid
flowchart LR
    A[Desenhar ontologia no papel] --> B[ontologia-tcc.ttl]
    B --> C[Fuseki simples no Docker]
    C --> D[TDB2 + dual-service]
    D --> E[InfModel + reasoner]
    E --> F[CORS + Redis + compose]
    F --> G[Teste de inferência]
```

## 📋 Passo a passo (sugerido, em camadas)

### 1.1 Estrutura do repositório
Crie: `ontologia/`, `fuseki/`, `etl/`, `api/`, `web/`, `queries/`, `benchmark/`, `out/`, `docs/`, `docker-compose.yml`, `README.md`, `.gitignore`.
Faça o primeiro commit já.

### 1.2 Desenhe antes de escrever (papel, 30 min)
- Liste as **perguntas de competência** (as 4 queries).
- Desenhe o grafo de **uma** empresa com um lançamento, uma notícia, um `sameAs`.
- Decida: namespaces (`tcc:`, `emp:`, `lanc:`, `noticia:`, `conta:`), IRI base.
- Defina a **propriedade lançamento→empresa** (o roteiro não nomeia) e a **lançamento→tipo de conta**.

### 1.3 Escreva `ontologia/ontologia-tcc.ttl`
Inclua: prefixos; declaração da ontologia (`owl:Ontology`); classes locais; alinhamentos `subClassOf`; propriedades com `rdfs:label`/`comment` em PT; `domain`/`range` apenas se ajudar. Pegue as IRIs da FIBO **no visualizador oficial**.
- Valide: `rdflib` parse sem erro.
- Visualize no **Protégé** / WebVOWL → salve imagem para a monografia.

### 1.4 Dados de teste mínimos `ontologia/teste-minimo.ttl`
2 lançamentos (um `ShortTermDebt`, um `LongTermDebt`) + 1 empresa. Valores pequenos.

### 1.5 Fuseki em camadas (ver exercício do tema 08)
1. Container simples, 1 dataset em memória, UI abre em `:3030`.
2. Trocar por TDB2 persistente com volume.
3. Dual-service (`financas-raw` + `financas`).
4. `InfModel` + OWLMicro sobre `UnionGraph`.
5. Reiniciar e testar.
**Commit a cada camada que funciona.**

### 1.6 Redis e compose
`redis:7` na porta 6379 + volume opcional. Valide com `redis-cli PING`. Mantenha `api` e `web` como serviços *placeholder* (comentados) até as fases 4–5.

### 1.7 CORS
Habilite e teste com `curl -i -H "Origin: http://localhost:3000" http://localhost:3030/financas/sparql?query=...` → deve haver `Access-Control-Allow-Origin`.

### 1.8 Teste de inferência (validação)
1. Carregue ontologia (`PUT .../data?graph=http://tcc.br/graph/ontologia`) e teste mínimo (`.../graph/teste`).
2. `docker compose restart fuseki`.
3. Rode `SELECT ?x WHERE { ?x a <IRI-DebtInstrument> }` em `/financas/sparql`.
4. Rode a mesma em `/financas-raw/sparql` → deve retornar **vazio** (prova que a inferência é o que faz a diferença!). *Guarde esse contraste: é figura de monografia.*

## ⚠️ Armadilhas
| Sintoma | Causa provável |
| :-- | :-- |
| Resultado vazio em `/financas` | Esqueceu reinício; IRI da FIBO errada; ontologia não carregada |
| Fuseki não sobe | Versão Java incompatível (Fuseki 6 → Java 21); erro no `config.ttl` (veja logs `docker compose logs fuseki`) |
| Dados somem | Sem volume persistente |
| Erro de "lock" TDB2 | Dois processos no mesmo diretório |
| `GRAPH ?g` não mostra inferido | Comportamento esperado |

## 🧪 Plano B se o reasoner encrescar (timebox: 2 dias)
Faça a inferência por **property path** na query (`a/rdfs:subClassOf*`). Registre o problema no diário — é material de "dificuldades e decisões". Volte ao reasoner depois, se der tempo.

## 📝 O que escrever na monografia (esta semana)
- Introdução (problema, justificativa, objetivos).
- Referencial: RDF, OWL/RDFS, FIBO, ontologias leves (blocos 1–2).
- Figura da ontologia.

## ☑️ Checklist de saída
- [ ] `ontologia-tcc.ttl` válido, documentado, com figura
- [ ] `docker compose up` sobe Fuseki + Redis
- [ ] Dados persistem após `down`/`up`
- [ ] Inferência demonstrada (com contraste raw × inferido)
- [ ] CORS testado
- [ ] Decisões registradas em `docs/decisoes.md`
- [ ] Commits organizados

## 🤔 Perguntas de autoavaliação
1. Por que o `ShortTermDebt` aparece como `DebtInstrument` sem você declarar?
2. O que é o `UnionGraph`?
3. Por que reiniciar o container?
4. Como você explicaria `dual-service` a um colega?
