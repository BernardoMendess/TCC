# Tema 08 · Apache Jena Fuseki e TDB2

**Usado em:** Fases 1 e 2 (infra e carga). É o "banco de dados" do TCC.

## 1. Peças do Jena (quem é quem)
| Componente | O que é |
| :-- | :-- |
| **Jena** | Framework Java para RDF/SPARQL |
| **ARQ** | Motor SPARQL do Jena |
| **TDB2** | Armazenamento persistente em disco (o "banco") |
| **Fuseki** | Servidor HTTP com endpoints SPARQL, Graph Store, UI web |
| **Reasoners** | Motores de inferência (RDFS/OWL) |

## 2. Conceitos do Fuseki
- **Dataset:** um "banco" (ex.: `/financas`). Pode ter vários *services* (endpoints).
- **Service:** `/sparql` (consulta), `/update`, `/data` (Graph Store), `/get`.
- **Config:** arquivo `config.ttl` descreve datasets, serviços e armazenamento.

## 3. O desenho "dual-service" do seu roteiro
```mermaid
flowchart LR
    ETL[ETL<br/>PUT /financas-raw/data] --> RAW[(TDB2 bruto<br/>Named Graphs)]
    RAW --> INF[InfModel<br/>OWLMicroFBRuleReasoner<br/>sobre UnionGraph]
    INF --> SPQ[/financas/sparql<br/>consultas com inferência/]
    RAW --> RSPQ[/financas-raw/sparql<br/>consultas sem inferência/]
```
- **`financas-raw`**: grava e consulta dados **sem inferência** (cargas limpas por grafo nomeado).
- **`financas`**: grafo padrão = modelo inferido sobre a **união** de todos os Named Graphs do TDB2 bruto.

Por que dois? Porque o `InfModel` em memória **não** é bom para escrever e **não recalcula** sozinho após cargas.

## 4. O que está dentro do `config.ttl` (conceitos — você escreve)
1. `fuseki:Server` listando os serviços.
2. Serviço `/financas-raw` → `fuseki:dataset` TDB2 (`tdb2:DatasetTDB2` com `tdb2:location`).
3. Serviço `/financas` → dataset `ja:RDFDataset` cujo `ja:defaultGraph` é um **`ja:InfModel`**:
   - `ja:reasoner [ ja:reasonerURL <http://jena.hpl.hp.com/2003/OWLMicroFBRuleReasoner> ]`
   - `ja:baseModel` → `tdb2:GraphTDB2` com `tdb2:graphName <urn:x-arq:UnionGraph>` do mesmo TDB2.

Consulte exemplos oficiais: Jena docs → *Fuseki → Configuration* e *Inference* (`ja:InfModel` examples).

## 5. Armadilhas conhecidas (do roteiro, explicadas)
| Problema | Efeito | Correção |
| :-- | :-- | :-- |
| Inferência não se atualiza após novas cargas | Query não vê `DebtInstrument` | `docker compose restart fuseki` após o ETL |
| `GRAPH ?g {}` no dataset inferido | Não retorna triplas inferidas | Consultar **sem** `GRAPH` (union no default) |
| Versão < 5.5 sem `User-Agent` em `SERVICE` | Wikidata bloqueia | Fuseki 5.6.0 ou 6.0.0 |
| Fuseki 6 exige Java 21 | Container não sobe | Imagem/base Java 21 |
| Sem CORS | Navegador bloqueia Modo B | Habilitar CORS (config/proxy) |
| Volume Docker não persistente | Perde dados a cada `down` | Montar volume para o diretório TDB2 |
| Duas instâncias abrindo o mesmo TDB2 | Corrupção/erro de lock | **Um** processo Fuseki por diretório TDB2 (dois *services* no mesmo processo é ok) |

## 6. CORS (Modo B)
O navegador só deixa uma página em `localhost:3000` chamar `localhost:3030` se o servidor devolver `Access-Control-Allow-Origin`. Opções: configurar no Fuseki (`shiro.ini`/filtro conforme a versão) ou colocar um proxy reverso (nginx) à frente. Teste com `curl -i -H "Origin: http://localhost:3000" ...` e procure o cabeçalho.

## 7. Docker em termos práticos
- `docker-compose.yml`: define 4 serviços (`fuseki`, `redis`, `api`, `web`).
- **Volumes:** `./fuseki/databases:/fuseki/databases` (persistência), `./fuseki/config.ttl:/fuseki/config.ttl`.
- **Rede:** dentro do compose, a API chama `http://fuseki:3030`, não `localhost`. Já o **navegador** (Modo B) chama `http://localhost:3030`. Fonte clássica de confusão!
- **Healthchecks:** garanta que a API só suba após o Fuseki estar pronto (`depends_on` + `healthcheck`).

## 8. Operação diária
| Tarefa | Como |
| :-- | :-- |
| Ver UI | `http://localhost:3030` |
| Rodar query | UI → dataset → query |
| Carga de grafo | `PUT /financas-raw/data?graph=...` (Content-Type `text/turtle`) |
| Zerar tudo | parar container, apagar diretório TDB2 |
| Contar triplas por grafo | `SELECT ?g (COUNT(*) AS ?n) WHERE { GRAPH ?g {?s ?p ?o} } GROUP BY ?g` |

## 9. Exercício guiado (antes da Fase 1 de verdade)
1. Suba o Fuseki sozinho (Docker, 1 dataset em memória) e crie dados na UI.
2. Faça `curl -X PUT` de um `.ttl` mínimo em um grafo nomeado.
3. Consulte com `GRAPH`.
4. Só depois configure TDB2 e inferência.

*(Subir em camadas reduz drasticamente o tempo de debug.)*

## 10. Autoavaliação
1. Por que dois endpoints (raw e inferido)?
2. Por que reiniciar o container após a carga?
3. Qual a diferença entre `localhost:3030` e `fuseki:3030`?
4. O que o `UnionGraph` representa?

## 11. Leitura
Docs Jena: Fuseki (configuration, security/CORS), TDB2, Inference; notas de versão do Fuseki 5.5+/6.0.
