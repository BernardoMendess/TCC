# Evidências de Implementação e Validação — Bloco 1 (Ontologia Leve e Infraestrutura)

- **Data de execução:** 25/12/2026 (`2026-12-26T01:55Z`)
- **Finalidade:** registrar todas as decisões, versões pinadas, verificações oficiais de IRIs da FIBO, incidentes encontrados e correções aplicadas, inventário de arquivos e saídas literais de validação da **ontologia leve** e da **infraestrutura Apache Jena Fuseki (TDB2 + dual-service + OWLMicroFBRuleReasoner) + Redis 7**.
- **Commits do Bloco 1:**
  - `54e0bf0` — `feat(ontologia): adiciona ontologia-tcc.ttl, teste-minimo.ttl e validacao RDFLib`
  - `4ea4bec` — `feat(infra): configura Fuseki com Dockerfile Java 21, TDB2, dual-service e OWLMicroFBRuleReasoner`
  - `48b09e6` — `feat(infra): adiciona docker-compose com Fuseki, Redis 7, healthchecks e .env.example`
  - *(commit de documentação e evidências: gerado após este registro)*

---

## 1. Versões do ambiente verificado

| Componente | Versão exata observada | Origem / Observação |
| :-- | :-- | :-- |
| Docker Engine / Desktop | `28.5.1` (build `e180ab8`) | Host Windows |
| Docker Compose | `v2.40.2-desktop.1` | Host Windows |
| Node.js / npm | `v24.20.0` / `11.19.0` | Host Windows (usado a partir do Bloco 5) |
| Python (`.venv`) | `3.11.9` | `C:\Users\berna\AppData\Local\Microsoft\WindowsApps\...` |
| `rdflib` | `7.6.0` | `.venv` (`requirements.txt`) |
| `pytest` | `9.2.0` | `.venv` (`requirements.txt`) |
| Apache Jena Fuseki | `5.6.0` | Tarball oficial do Apache Archive (`SHA-512` verificado no build) |
| Java no container Fuseki | `OpenJDK Temurin 21.0.13.1+2-LTS` | `eclipse-temurin:21-jre-alpine` |
| Redis no container | `Redis server v=7.4.12` | `redis:7-alpine` |

### Checksum SHA-512 pinado do Apache Jena Fuseki 5.6.0
- **Arquivo:** `https://archive.apache.org/dist/jena/binaries/apache-jena-fuseki-5.6.0.tar.gz` (publicado em `2025-10-10`, 48 MB)
- **SHA-512 oficial:** `53dfe13cdd5f6387a0c62917e275fde2cd2e2f2052bfe7515384934f24915228b8512a2dd2b50b7060cc300c976254349d991fcea239484cae48e0a59d67cd54`
- **Verificação no build Docker:** `/tmp/fuseki.tar.gz: OK`

---

## 2. Verificação ao vivo das IRIs oficiais da FIBO (25/12/2026)

- **Fonte oficial inspecionada:** repositório `edmcouncil/fibo` no commit `c1a1fc127f159daf5b1a5ac7ba80534373b413f8` (`2026-12-22T21:18:19Z`).
- **Achado crítico de modelagem (bom material para o Capítulo 4):** em `FND/Accounting/AccountingEquity.rdf`, as classes `fibo-fnd-acc-aeq:Income`, `fibo-fnd-acc-aeq:OwnersEquity` e `fibo-fnd-acc-aeq:ShareholdersEquity` estão marcadas com `owl:deprecated true` e ligadas via `owl:equivalentClass` às suas contrapartes canônicas ativas em `FND/OwnershipAndControl/Ownership/` (`fibo-fnd-oac-own:`). Por isso, `ontologia/ontologia-tcc.ttl` referencia diretamente as IRIs **ativas e não depreciadas**.

| Classe | Módulo / arquivo verificado | IRI canônica adotada | Status na FIBO |
| :-- | :-- | :-- | :--: |
| `StockCorporation` | `BE/LegalEntities/CorporateBodies.rdf` | `https://spec.edmcouncil.org/fibo/ontology/BE/LegalEntities/CorporateBodies/StockCorporation` | Ativa (`rdfs:subClassOf Corporation`) |
| `DebtInstrument` | `FBC/FinancialInstruments/FinancialInstruments.rdf` | `https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/DebtInstrument` | Ativa (`rdfs:subClassOf CreditAgreement, FinancialInstrument`) |
| `Income` | `FND/OwnershipAndControl/Ownership.rdf` | `https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/Income` | Ativa *(substitui `fibo-fnd-acc-aeq:Income`, depreciada)* |
| `ShareholdersEquity` | `FND/OwnershipAndControl/Ownership.rdf` | `https://spec.edmcouncil.org/fibo/ontology/FND/OwnershipAndControl/Ownership/ShareholdersEquity` | Ativa *(substitui `fibo-fnd-acc-aeq:ShareholdersEquity`, depreciada)* |
| `NewsArticle` | Schema.org | `https://schema.org/NewsArticle` | Padronizada em `https://` |

### Definições oficiais capturadas (resumo)
- `fibo-be-le-cb:PubliclyHeldCompany` existe como subclasse de `StockCorporation` (`"corporation whose shares are traded and held publicly"`). O vocabulário congelado mantém `fibo-be-le-cb:StockCorporation`.
- `fibo-fbc-fi-fi:DebtInstrument`: `"financial instrument and credit agreement evidencing monies owed by the issuer to the holder on terms as specified"`.
- `fibo-fnd-oac-own:Income`: `"revenue received during a period of time"`.
- `fibo-fnd-oac-own:ShareholdersEquity`: `"equity that is manifested in the form of shares in an entity, fund or structured product"`.

---

## 3. Inventário de arquivos criados/alterados no Bloco 1

| Arquivo | Papel |
| :-- | :-- |
| `ontologia/ontologia-tcc.ttl` | Ontologia leve (113 triplas, 0 `owl:imports`, 11 classes: 5 reusadas + 6 locais; 9 propriedades locais; 4 conceitos canônicos) |
| `ontologia/teste-minimo.ttl` | Instâncias mínimas (`emp:WEGE3`, `2.01.04`, `2.02.01`, subconta `2.01.04.01`, lucro `3.11`) sem declarar tipos FIBO inferíveis |
| `ontologia/README.md` | 4 Perguntas de Competência (CQ1–CQ4), diagramas Mermaid (classes e instância) e guia Protégé/WebVOWL |
| `ontologia/validar_ontologia.py` | Validador CLI em `RDFLib` com checagens de invariantes e métricas |
| `ontologia/test_ontologia.py` | Suite `pytest` (7 testes) da ontologia e dos dados mínimos |
| `requirements.txt` | Dependências Python iniciais (`rdflib>=7.0.0`, `pytest>=8.0.0`) |
| `fuseki/Dockerfile` | Build reprodutível do Apache Jena Fuseki 5.6.0 sobre `eclipse-temurin:21-jre-alpine` com verificação SHA-512 |
| `fuseki/config.ttl` | Configuração *dual-service* (`/financas-raw` + `/financas`) sobre TDB2 único + `ja:InfModel` (`OWLMicroFBRuleReasoner` sobre `<urn:x-arq:UnionGraph>`) |
| `fuseki/shiro.ini` | Acesso anônimo local aos endpoints, Web UI e preflight `OPTIONS` (CORS) |
| `fuseki/validar_infra.ps1` | Script automatizado de validação ponta a ponta (Windows PowerShell 5.1, ASCII puro) |
| `docker-compose.yml` | Orquestração de `fuseki` e `redis:7-alpine` com *healthchecks*, volumes persistentes, rede `tcc-net` e placeholders para `api`/`web` |
| `.env.example` | Variáveis de ambiente padronizadas (`FUSEKI_*`, `REDIS_*`, `IRI_BASE`) |

---

## 4. Validação da Ontologia (RDFLib + pytest)

**Comandos executados:**
```powershell
.\.venv\Scripts\python.exe ontologia/validar_ontologia.py
.\.venv\Scripts\pytest.exe ontologia/test_ontologia.py -v
```

**Saída literal:**
```text
=== Validação da Ontologia TCC ===
ontologia-tcc.ttl : 113 triplas
  Classes totais  : 11 (5 reusadas + 6 locais)
  Props locais    : 9 (4 Object + 5 Datatype)
  Conceitos       : 4
  owl:imports     : 0
teste-minimo.ttl  : 29 triplas
  União combinada : 142 triplas
Status: OK — todas as invariantes satisfeitas.

collected 7 items
ontologia/test_ontologia.py::test_parse_ontologia_e_dados_minimos PASSED [ 14%]
ontologia/test_ontologia.py::test_ontologia_leve_sem_owl_imports PASSED  [ 28%]
ontologia/test_ontologia.py::test_contagem_vocabulario_congelado PASSED  [ 42%]
ontologia/test_ontologia.py::test_alinhamentos_subclassof_fibo PASSED    [ 57%]
ontologia/test_ontologia.py::test_subconta_nao_transitiva PASSED         [ 71%]
ontologia/test_ontologia.py::test_sem_modulos_depreciados_ou_schema_http PASSED [ 85%]
ontologia/test_ontologia.py::test_teste_minimo_exige_inferencia_e_evita_dupla_contagem PASSED [100%]
============================== 7 passed in 0.19s ==============================
```

---

## 5. Validação ponta a ponta da Infraestrutura (`fuseki/validar_infra.ps1`)

**Comando executado:**
```powershell
powershell -ExecutionPolicy Bypass -File .\fuseki\validar_infra.ps1
```

### 5.1 Healthcheck, carga e contagem de triplas por Named Graph
- `Fuseki /$/ping` → **HTTP 200**
- `Web UI http://localhost:3030/` → **HTTP 200**
- `Redis PING` → **`PONG`**
- `PUT /financas-raw/data?graph=http://tcc.br/graph/ontologia` → **HTTP 201** (`113` triplas)
- `PUT /financas-raw/data?graph=http://tcc.br/graph/teste` → **HTTP 201** (`29` triplas)

### 5.2 Contraste Inferência (`/financas/sparql`) × Raw (`/financas-raw/sparql`)

**Query `DebtInstrument`:**
```sparql
PREFIX fibo-fbc-fi-fi: <https://spec.edmcouncil.org/fibo/ontology/FBC/FinancialInstruments/FinancialInstruments/>
PREFIX tcc: <http://tcc.br/onto#>
SELECT ?x ?v
WHERE {
  ?x a fibo-fbc-fi-fi:DebtInstrument ;
     tcc:valorMonetario ?v .
}
ORDER BY ?x
```

| Endpoint / Estratégia | Linhas | Resultado observado |
| :-- | :--: | :-- |
| `/financas/sparql` (após `docker compose restart fuseki`) | **2** | `lanc:WEGE3-2025Q3-2.01.04` (`100.0`) e `lanc:WEGE3-2025Q3-2.02.01` (`250.5`). **Subconta `2.01.04.01` corretamente excluída.** |
| `/financas/sparql` (`COUNT(DISTINCT ?x)` e `SUM(?v)`) | **1** | `qtd = 2`, `total = 350.5` |
| `/financas/sparql` (`fibo-fnd-oac-own:Income`) | **1** | `lanc:WEGE3-2025Q3-3.11` (`1745.0`) |
| `/financas-raw/sparql` (grafo padrão) | **0** | Vazio *(prova que o tipo `DebtInstrument` surge exclusivamente por inferência)* |
| `/financas-raw/sparql` (`GRAPH ?g { ... }`) | **0** | Vazio |
| `/financas-raw/sparql` — **Plano B (D4)** com `rdfs:subClassOf*` | **2** | Mesmos 2 lançamentos (`100.0` e `250.5`) |

**JSON literal de `/financas/sparql` (contraste pronto para figura/apêndice da monografia):**
```json
{
  "head": { "vars": [ "x", "v" ] },
  "results": {
    "bindings": [
      {
        "x": { "type": "uri", "value": "http://tcc.br/id/lancamento/WEGE3-2025Q3-2.01.04" },
        "v": { "type": "literal", "datatype": "http://www.w3.org/2001/XMLSchema#decimal", "value": "100.0" }
      },
      {
        "x": { "type": "uri", "value": "http://tcc.br/id/lancamento/WEGE3-2025Q3-2.02.01" },
        "v": { "type": "literal", "datatype": "http://www.w3.org/2001/XMLSchema#decimal", "value": "250.5" }
      }
    ]
  }
}
```

### 5.3 Comportamento de `owl:sameAs` no `OWLMicroFBRuleReasoner`
- Consulta `SELECT ?e WHERE { ?e a fibo-be-le-cb:StockCorporation } ORDER BY ?e` em `/financas/sparql`:
  - **Sem `DISTINCT`:** `1 linha` (`http://tcc.br/id/empresa/WEGE3`)
  - **Com `DISTINCT`:** `1 linha` (`http://tcc.br/id/empresa/WEGE3`)
- **Conclusão prática:** o `OWLMicroFBRuleReasoner` do Jena 5.6.0 **não** expandiu `owl:sameAs` duplicando `emp:WEGE3` como `wd:Q634794` nesta consulta. Ainda assim, manteremos `SELECT DISTINCT` nas consultas Q1–Q4 como boa prática defensiva caso o conjunto de regras ou o reasoner mude.

### 5.4 CORS (Modo B — navegador `localhost:3000` → `localhost:3030`)
- `GET /financas/sparql?query=ASK%20%7B%20%3Fs%20%3Fp%20%3Fo%20%7D` com `Origin: http://localhost:3000`:
  - `Access-Control-Allow-Origin: http://localhost:3000`
- `OPTIONS /financas/sparql` com `Origin: http://localhost:3000`, `Access-Control-Request-Method: POST`, `Access-Control-Request-Headers: content-type,accept`:
  - `Access-Control-Allow-Origin: http://localhost:3000`

### 5.5 Persistência TDB2 após `docker compose down` → `up -d`
- Após derrubar e recriar os containers **sem recarregar** os arquivos `.ttl`, a consulta `DebtInstrument` em `/financas/sparql` retornou imediatamente as **2 instâncias** (`100.0` e `250.5`).

---

## 6. Incidentes encontrados e resoluções aplicadas

| # | Incidente | Causa raiz | Resolução |
| :--: | :-- | :-- | :-- |
| **1** | Fuseki não subiu na 1ª tentativa com `IllegalArgumentException: Specified object [iniRealm] with property [credentialsMatcher] without first defining that object's class` | No Apache Shiro do Fuseki 5.6.0, quando a seção `[users]` de `shiro.ini` está vazia, o objeto `iniRealm` não é instanciado automaticamente. | Removidas as linhas `plainMatcher` e `iniRealm.credentialsMatcher` de `fuseki/shiro.ini` (o acesso local é totalmente `anon`). Reinício confirmou boot limpo sem erros. |
| **2** | Erro de parser ao executar `fuseki/validar_infra.ps1` no Windows PowerShell 5.1 (`Operador '<' reservado para uso futuro`) | O PowerShell 5.1 interpreta arquivos `.ps1` em UTF-8 **sem BOM** como Windows-1252; travessões (`—`) corrompem o delimitador de strings. | Reescritos os textos de saída do `validar_infra.ps1` em ASCII puro, garantindo portabilidade independente da página de código do Windows. |
| **3** | Entradas órfãs de Python 3.12 e 3.14 no `py --list-paths` (`C:\Python312\python.exe` ausente) | Instalações anteriores parcialmente removidas no host Windows. | Criado `.venv` usando explicitamente `python` (`Python 3.11.9`). |
| **4** | Classes `Income` e `ShareholdersEquity` depreciadas no módulo `fibo-fnd-acc-aeq:` | Reestruturação oficial da FIBO moveu ambas para `FND/OwnershipAndControl/Ownership/`. | Adotadas diretamente as IRIs ativas `fibo-fnd-oac-own:Income` e `fibo-fnd-oac-own:ShareholdersEquity` e atualizados `docs/decisoes.md` e os testes RDFLib. |

---

## 7. Pendência manual (fora do escopo de código)
- Exportar a imagem visual da ontologia no **Protégé Desktop** ou **WebVOWL** a partir de `ontologia/ontologia-tcc.ttl` para inclusão como figura na monografia (os diagramas Mermaid já estão prontos em `ontologia/README.md`).
