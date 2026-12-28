# Consultas SPARQL Versionadas (`queries/`)

Este diretório reúne as **consultas SPARQL 1.1 versionadas** do Bloco 3 do TCC (**Critério de Aceite CA2 — Semântica demonstrada**), o executor padronizado com validação por listas brancas ([executar_queries.py](executar_queries.py)), os resultados exportados em [resultados/](resultados/) e a suíte automatizada de testes ([tests/](tests/)).

---

## 1. Catálogo: Query × Conceito × Endpoint

### 1.1 Consultas principais (Q1–Q4 + Q1')

| ID | Arquivo | Conceito de Web Semântica provado | Endpoint padrão | Resultado esperado (sem filtro) |
| :-- | :-- | :-- | :-- | :-- |
| **Q1** | [q1_divida_bruta_inferida.rq](q1_divida_bruta_inferida.rq) | Inferência OWL (`rdfs:subClassOf` → `DebtInstrument` e `Income`) + agregação `SUM` isolada | `/financas/sparql` *(inferido)* | **40 linhas** (`5 empresas × 8 tri`). Em `/financas-raw` retorna **0 linhas**. |
| **Q1'** | [q1_alt_property_path.rq](q1_alt_property_path.rq) | Mesma resposta **sem reasoner OWL** via *property path* `rdf:type/rdfs:subClassOf*` (**Decisão D4 / Hipótese H4**) | `/financas-raw/sparql` *(bruto)* | **40 linhas** rigorosamente equivalentes às de Q1 (diferença `0,00`). |
| **Q2** | [q2_balanco_noticias.rq](q2_balanco_noticias.rq) | Integração estruturado (CVM) + não estruturado (notícias RSS) via `tcc:conceitoFinanceiro` e `tcc:abordaConceito` (**Decisão D7**) | `/financas/sparql` | **65 linhas** (`15` Dívida + `24` Lucro + `23` Patrimônio + `3` Receita) ancoradas dinamicamente em `2025-Q4`; 6 linhas de Dívida de bancos preservadas com valor `N/A`. |
| **Q3** | [q3_hierarquia_paths.rq](q3_hierarquia_paths.rq) | *Property path* recursivo `tcc:subContaDe+` (1 ou mais saltos) + profundidade topológica em grafo (**Decisão D3**) | `/financas/sparql` | `WEGE3 2025-Q3`, raiz `2.01.04` → **5 subcontas** (níveis 1 e 2; exclui a própria raiz). |
| **Q4** | [q4_federada_wikidata.rq](q4_federada_wikidata.rq) | Federação SPARQL (`owl:sameAs` + `SERVICE` com *bind join*) + `OPTIONAL` defensivo | `/financas/sparql` → WDQS | **5 linhas** (1 por empresa); sede e setor presentes nas 5; `ceos` vazio nas 5 (comprova `OPTIONAL`); subsidiárias em `VALE3`, `ITUB4` e `BBAS3`. |

### 1.2 Consultas auxiliares, diagnósticos e contingência offline

| ID | Arquivo | Papel | Endpoint padrão |
| :-- | :-- | :-- | :-- |
| **Q1-DIAG** | [q1_diag_dupla_contagem.rq](q1_diag_dupla_contagem.rq) | Verifica `COUNT(?d) = COUNT(DISTINCT ?d) = 2` e contrasta com soma ingênua de pai + subcontas (`tcc:subContaDe*`), provando inflação de **3,00×** na WEGE3 3T25. | `/financas/sparql` |
| **Q3-NIVEIS** | [q3_niveis_arvore.rq](q3_niveis_arvore.rq) | Usa `tcc:subContaDe*` (0 ou mais saltos) para incluir a própria raiz no nível `0` e agrupar contagem de contas por profundidade (níveis `0..4` sob Passivo Total `"2"`). | `/financas/sparql` |
| **Q3-DIAG** | [q3_diag_join_fixo.rq](q3_diag_join_fixo.rq) | Contrasta `tcc:subContaDe+` com JOIN fixo de 1 e 2 saltos sob `"2"` (`WEGE3 2025-Q3`): JOIN de 2 saltos recupera apenas `25` de `117` contas (**92 perdidas — 78,6%**). | `/financas/sparql` |
| **Q3b** | [q3b_subsidiarias_wikidata.rq](q3b_subsidiarias_wikidata.rq) | Bônus exploratório (**Decisão D3**): `wdt:P355+` federado na Wikidata, confirmando profundidade `≤ 1`. | `/financas/sparql` → WDQS |
| **Q4-WDQS** | [q4_wdqs_direta.rq](q4_wdqs_direta.rq) | Consulta direta para colar no Wikidata Query Service (passo 1 do método da Fase 3). | `https://query.wikidata.org/sparql` |
| **Q4-SNAPSHOT** | [q4_snapshot_construct.rq](q4_snapshot_construct.rq) | Consulta `CONSTRUCT` que gera o snapshot offline [out/wikidata-snapshot.ttl](../out/wikidata-snapshot.ttl) (**Decisão D8**). | `https://query.wikidata.org/sparql` |
| **Q4-OFFLINE** | [q4_offline_snapshot.rq](q4_offline_snapshot.rq) | Plano B sem rede: mesma saída de `q4_federada_wikidata.rq` lendo `graph:wikidata-snapshot` localmente. | `/financas/sparql` *(ou RDFLib)* |

---

## 2. Convenções Adotadas (Decisão D9)

### 2.1 Cabeçalho padronizado
Todo arquivo `.rq` inicia com um bloco de comentários contendo obrigatoriamente os 8 campos abaixo (validados por `pytest` e lidos automaticamente pelo runner):
`Pergunta`, `Conceito`, `Endpoint`, `Parâmetros`, `Saída`, `Esperado`, `Armadilhas` e `Referências`.

### 2.2 Bloco `PARAMS` e proteção contra injeção SPARQL
Cada consulta parametrizável declara seus valores padrão dentro de marcadores explícitos:

```sparql
# >>> PARAMS
VALUES ?empresa { emp:PETR4 emp:VALE3 emp:WEGE3 emp:ITUB4 emp:BBAS3 }
VALUES ?periodo { "2024-Q1"^^xsd:string ... "2025-Q4"^^xsd:string }
# <<< PARAMS
```

- **Execução direta:** colar o arquivo na Web UI do Fuseki (`http://localhost:3030/`) funciona imediatamente, sem editar nada.
- **Substituição segura:** `render_query_template()` em [executar_queries.py](executar_queries.py) substitui **apenas** linhas `VALUES` dentro do bloco `PARAMS`, validando cada entrada contra listas brancas estritas (`COMPANIES_BY_TICKER`, `PERIODS`, `CONCEPT_URI_MAP` e regex `^[1-7](\.\d{2})*$` para código CVM). Essa mesma convenção prepara o template de queries da API FastAPI no Bloco 4.
- **Literais `^^xsd:string`:** em RDF 1.1 / Fuseki 5.6.0, `"2025-Q3"^^xsd:string` equivale exatamente a `"2025-Q3"`; explicitar o tipo garante também 100% de compatibilidade com o motor SPARQL em memória do RDFLib 7.6.0 nos testes offline.

### 2.3 Regras de corretude seguidas em todas as queries
1. **Isolamento de `SUM`/`COUNT` em subconsulta própria (Ameaça A12):** impede multiplicação cartesiana causada por `OPTIONAL`s externos.
2. **Sem `GRAPH` em `/financas/sparql`:** o dataset inferido expõe apenas o `InfModel` como grafo padrão; já em `/financas-raw/sparql` (Q1'), usa-se `GRAPH <urn:x-arq:UnionGraph>` explicitamente.
3. **`SELECT DISTINCT` defensivo:** protege contra duplicação caso regras de igualdade `owl:sameAs` sejam ativadas em outro reasoner.
4. **Prefixos oficiais congelados** ([docs/decisoes.md §3.2](../docs/decisoes.md)): `https://schema.org/`, `http://www.wikidata.org/entity/` e `fibo-fnd-oac-own:` (nunca o módulo depreciado `fibo-fnd-acc-aeq:`).

---

## 3. Como Executar

Certifique-se de que o ambiente Docker está ativo (`docker compose up -d`) e populado (`python -m etl.load_fuseki`).

### 3.1 Via runner Python (`queries/executar_queries.py`)

```powershell
# Listar todas as 12 consultas e seus metadados
.\.venv\Scripts\python.exe -m queries.executar_queries --listar

# Executar uma consulta e exportar CSV + JSON em queries/resultados/
.\.venv\Scripts\python.exe -m queries.executar_queries --query q1_divida_bruta_inferida --salvar

# Filtrar por empresa e período (validados por lista branca)
.\.venv\Scripts\python.exe -m queries.executar_queries --query q1_divida_bruta_inferida --empresa WEGE3 --periodo 2025-Q3

# Contraste inferido x bruto (executar Q1 contra /financas-raw -> 0 linhas)
.\.venv\Scripts\python.exe -m queries.executar_queries --query q1_divida_bruta_inferida --endpoint raw

# Executar Q2 sobrescrevendo o período-âncora dinâmico (2025-Q4 -> 2025-Q3)
.\.venv\Scripts\python.exe -m queries.executar_queries --query q2_balanco_noticias --empresa WEGE3 --conceito Divida --periodo 2025-Q3

# Executar Q3 para outra conta raiz (ex.: Passivo Total "2")
.\.venv\Scripts\python.exe -m queries.executar_queries --query q3_niveis_arvore --empresa PETR4 --periodo 2025-Q4 --codigo-raiz 2

# Modo 100% offline via RDFLib (sem Docker; Q1', Q2, Q3, Q4-OFFLINE)
.\.venv\Scripts\python.exe -m queries.executar_queries --query q1_alt_property_path q2_balanco_noticias q3_hierarquia_paths --modo rdflib

# Medir tempos aproximados das consultas principais (1 aquecimento + 5 repetições)
.\.venv\Scripts\python.exe -m queries.executar_queries --principais --aquecimento 1 --repeticoes 5 --salvar --salvar-tempos --retry-429
```

### 3.2 Via `curl` diretamente no Fuseki

```powershell
# Q1 no endpoint inferido (/financas/sparql)
curl.exe -sS -X POST http://localhost:3030/financas/sparql `
  -H "Accept: application/sparql-results+json" `
  --data-urlencode "query@queries/q1_divida_bruta_inferida.rq"

# Mesma Q1 no endpoint bruto (/financas-raw/sparql -> bindings: [])
curl.exe -sS -X POST http://localhost:3030/financas-raw/sparql `
  -H "Accept: application/sparql-results+json" `
  --data-urlencode "query@queries/q1_divida_bruta_inferida.rq"
```

### 3.3 Via Web UI do Fuseki
Abra `http://localhost:3030/`, selecione o dataset **`/financas`** (para Q1, Q2, Q3, Q4) ou **`/financas-raw`** (para Q1' e teste de contraste) e cole o conteúdo integral de qualquer arquivo `.rq`.

### 3.4 Plano B offline da Wikidata (Decisão D8)

```powershell
# (Re)gerar out/wikidata-snapshot.ttl a partir do WDQS
.\.venv\Scripts\python.exe -m queries.executar_queries --gerar-snapshot-wikidata

# Carregar snapshot sob demanda no Fuseki (graph:wikidata-snapshot)
.\.venv\Scripts\python.exe -m etl.load_fuseki --graphs wikidata-snapshot

# Consultar Q4 100% offline no Fuseki
.\.venv\Scripts\python.exe -m queries.executar_queries --query q4_offline_snapshot

# Remover o grafo opcional após o teste (retorna aos 11 grafos padrão / 51.842 triplas)
.\.venv\Scripts\python.exe -m etl.load_fuseki --delete-graphs wikidata-snapshot
```

### 3.5 Suite de testes automatizados (`pytest`)

```powershell
# Testes offline (sem Docker — valida sintaxe, cabeçalhos, segurança PARAMS, Q1', Q2, Q3, Q4 offline)
.\.venv\Scripts\pytest.exe queries/tests/test_queries_offline.py -v

# Suite completa (ontologia + ETL + queries offline + integração Fuseki)
.\.venv\Scripts\pytest.exe ontologia/test_ontologia.py etl/tests/ queries/tests/ -v

# Incluir teste federado ao vivo contra o WDQS (respeitar rate limit A5)
$env:RUN_WIKIDATA_TESTS = "1"
.\.venv\Scripts\pytest.exe queries/tests/test_queries_fuseki.py -m wikidata -v
```

---

## 4. Notas Metodológicas sobre Diagnósticos

### 4.1 Por que `COUNT(?d)` × `COUNT(DISTINCT ?d)` em vez de `SUM(DISTINCT ?valor)`?
Aplicar `SUM(DISTINCT ?valor)` para "testar dupla contagem" é um **antipadrão estatístico**: se uma companhia tivesse dois instrumentos de dívida legítimos com o mesmo valor numérico (por exemplo, ambos zerados ou coincidentes), `SUM(DISTINCT)` colapsaria os dois valores e produziria uma soma incorreta silenciosamente, além de poder mascarar duplicação real se houvesse 2 linhas com mesmo valor. A auditoria correta em [q1_diag_dupla_contagem.rq](q1_diag_dupla_contagem.rq) compara `COUNT(?lancDiv)` contra `COUNT(DISTINCT ?lancDiv)` (confirmando exatamente `2 = 2` instâncias) e contrapõe esse total à soma ingênua sobre toda a subárvore (`tcc:subContaDe*`), evidenciando concretamente a inflação evitada (`3,00×` na `WEGE3 3T25`: `R$ 11.552,57 mi` vs `R$ 3.850,86 mi`).

---

## 5. Autoavaliação Conceitual (Guia da Fase 3)

1. **Por que Q1 não filtra códigos de conta (`2.01.04`, `2.02.01`, `2.07`, `2.08`, `3.09`, `3.11`)?**  
   Porque o desacoplamento semântico transfere a heterogeneidade dos planos de contas CVM (indústria × Banco do Brasil × Itaú) para o mapeamento na camada de dados e para os axiomas `rdfs:subClassOf` na ontologia. A consulta expressa apenas a intenção financeira (`fibo-fbc-fi-fi:DebtInstrument`, `fibo-fnd-oac-own:Income`, `fibo-fnd-oac-own:ShareholdersEquity`), permanecendo estável mesmo quando novos setores ou subtipos de dívida forem adicionados.
2. **Por que Q4 precisa de `OPTIONAL`?**  
   Porque grafos públicos colaborativos como a Wikidata operam sob a Hipótese do Mundo Aberto (*Open World Assumption*) e apresentam incompletude heterogênea. Nas 5 companhias analisadas, nenhuma possui `wdt:P169` (CEO) preenchido e duas (`PETR4`, `WEGE3`) não possuem `wdt:P355` (subsidiárias). Sem `OPTIONAL`, um único padrão ausente descartaria toda a linha da empresa.
3. **O que `tcc:subContaDe+` faz que um JOIN simples não faria?**  
   Navega árvores de **profundidade arbitrária e variável** em uma única cláusula declarativa, equivalente a `WITH RECURSIVE` em SQL. Em `WEGE3 2025-Q3` (raiz `"2"` Passivo Total, altura 4), um JOIN fixo de 1 salto recupera apenas 3 de 117 subcontas (`2,56%`), e um `UNION` manual de até 2 saltos recupera apenas 25 (`21,37%`), perdendo 92 contas (`78,63%`) dos níveis 3 e 4.
4. **Como Q2 prova "integração" entre dados estruturados e não estruturados?**  
   Reúne, numa mesma consulta sobre o grafo unificado, valores numéricos contábeis extraídos dos CSVs oficiais da CVM (`out/itr-*.ttl`) e manchetes textuais coletadas de feeds RSS (`out/noticias.ttl`), usando a ontologia (`tcc:conceitoFinanceiro` nas classes contábeis + `tcc:abordaConceito` nas notícias) e os identificadores unificados de empresa (`emp:*`) como ponte semântica comum — sem chaves estrangeiras ad hoc nem tabelas intermediárias rígidas.
