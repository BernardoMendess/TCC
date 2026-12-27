# Diário de Ameaças à Validade e Limitações (`docs/ameacas.md`)

Registro contínuo de limitações metodológicas e ameaças à validade (interna, externa, de construto e operacional) identificadas desde o Bloco 0. Alimentará diretamente o Capítulo 7 (Resultados e Discussão) e o Capítulo 8 (Conclusão) da monografia.

---

## 1. Ameaças de Construto (dados e modelagem)

| # | Ameaça / Limitação | Evidência / Contexto | Mitigação adotada |
| :--: | :-- | :-- | :-- |
| **A1** | **Descompasso temporal entre balanços e notícias** | Os demonstrativos CVM cobrem `1T24–4T25` (D2), enquanto o RSS do Google News retorna apenas manchetes recentes (dez/2026). | A integração (Q2) é definida explicitamente como associação **semântica por empresa e conceito financeiro**, e não correlação temporal estrita por trimestre. |
| **A2** | **Heterogeneidade de planos de contas (inclusive intra-bancária)** | Verificação do `ITR 3T25` mostrou PL em `2.03` (indústrias), `2.07` (Banco do Brasil) e `2.08` (Itaú), e Lucro Consolidado em `3.11` (indústrias/BB) vs. `3.09` (Itaú). Bancos não possuem "Dívida Bruta" industrial equivalente. | Mapeamento versionado por setor + fallback por `DS_CONTA` normalizada (`etl/mapa_contas.csv`), testes automatizados de regressão e tratamento explícito de Dívida Bruta como N/A para bancos. |
| **A3** | **Inclusão de arrendamentos (IFRS 16) na Dívida Bruta** | Na Petrobras (3T25), arrendamentos (`2.01.04.03` e `2.02.01.03`) somam R\$ 226,5 bi (~60% da soma `2.01.04 + 2.02.01`). | Definição operacional explícita e uniforme (nível 3 `2.01.04 + 2.02.01`), evitando dupla contagem e alinhando-se ao conceito contábil de Dívida Bruta com arrendamentos. |
| **A4** | **Classificação léxica de sentimento baseada apenas em manchetes** | O RSS do Google News fornece apenas título + trecho curto (links redirecionados); no Bloco 2 foram coletadas 100 manchetes (44% sem tema explícito) e observadas limitações clássicas de léxico (ex.: *"inadimplência sob controle"* classificada como negativa por conter `"inadimplência"`). | O foco do TCC não é NLP/IA; o léxico (226 termos, sem stemming, com bigramas e janela de negação) é versionado e auditável, os XMLs brutos garantem reprodutibilidade offline byte a byte, e a amostra estratificada de 50 manchetes (`docs/evidencias/amostra_50_manchetes.csv`) está pronta para medição manual de acurácia e matriz de confusão. |
| **A11** | **Diferença entre critérios contábeis CVM e métricas gerenciais de RI + assimetria de subcontas no 4T** | Na conferência de RI do Bloco 2: (i) releases de industriais destacam Lucro atribuído aos controladores (`3.11.01`, ex.: WEG 3T25 = R\$ 1,65 bi) enquanto nossa ontologia adota Lucro Consolidado (`3.11` = R\$ 1,74 bi); (ii) bancos destacam Lucro Recorrente Gerencial (Itaú 3T25 = R\$ 11,88 bi) frente ao contábil CVM (`3.09` = R\$ 11,60 bi); (iii) VALE3, ITUB4 e BBAS3 têm subcontas assimétricas entre DFP 12M e ITR 9M. | Critério contábil consolidado padronizado e explicitamente documentado em [decisoes.md](decisoes.md) §2.1 e [bloco-2-etl-cvm-noticias.md](evidencias/bloco-2-etl-cvm-noticias.md), com auditoria cruzada mostrando ambas as colunas (`3.11` e `3.11.01`) e *outer join* na derivação da DRE do 4T. |
| **A12** | **Risco de multiplicação cartesiana em agregações SPARQL (`SUM`) com múltiplos `OPTIONAL`** | Durante a auditoria do Bloco 2 (`auditar_ri.py`), um `OPTIONAL` que casou simultaneamente `3.11.01` (*Controladora*) e `3.11.02` (*Não Controladores*) dobrou o valor de `SUM(?divVal)` no mesmo `GROUP BY`. | Isolamento obrigatório de agregações `SUM` em subconsultas SPARQL dedicadas (adotado em `auditar_ri.py` e normatizado como regra obrigatória para a Query Q1 no Bloco 3), além de conferência manual contra releases de RI. |

---

## 2. Ameaças Operacionais e de Dependência Externa

| # | Ameaça / Limitação | Evidência / Contexto | Mitigação adotada |
| :--: | :-- | :-- | :-- |
| **A5** | **Rate limiting severo e instabilidade do Wikidata Query Service (WDQS)** | Na verificação do Bloco 0 (21/12/2026), duas requisições seguidas em < 60 s resultaram em `HTTP 429: Aggressively rate-limiting to 1 req / min (outage 797a132)`. | Cache Redis com TTL de 3600 s na API, protocolo de benchmark Q4 com requisições espaçadas (respeitando `Retry-After`) e snapshot offline (`out/wikidata-snapshot.ttl`) como contingência de demonstração. |
| **A6** | **Incompletude de dados corporativos brasileiros na Wikidata** | Na verificação do Bloco 0, nenhuma das 5 empresas tinha `wdt:P169` (CEO) preenchido e `wdt:P355+` (subsidiárias) teve profundidade ≤ 1. | Uso obrigatório de `OPTIONAL` na Q4 e adoção da hierarquia contábil local (`tcc:subContaDe+`) como núcleo da Q3. |
| **A7** | **Reasoner em memória (`OWLMicroFBRuleReasoner`) não reage a cargas dinâmicas** | O `InfModel` do Jena exige reinício do Fuseki após cargas `PUT` no TDB2. | Reinício automatizado no pipeline de carga (`etl/load_fuseki.py`) + invalidação de cache Redis + Plano B documentado e validado via *property path* (`Q1'`). |
| **A9** | **Evolução e depreciação de módulos na FIBO** | Na verificação ao vivo de 25/12/2026 (`edmcouncil/fibo`, commit `c1a1fc127f`), `fibo-fnd-acc-aeq:Income` e `fibo-fnd-acc-aeq:ShareholdersEquity` foram marcadas como `owl:deprecated` e movidas para `fibo-fnd-oac-own:`. | IRIs verificadas diretamente na fonte oficial antes de congelar a ontologia, commit da FIBO registrado em [evidencias/bloco-1-ontologia-e-infra.md](evidencias/bloco-1-ontologia-e-infra.md) e teste `pytest` bloqueando uso de módulos depreciados. |
| **A10** | **Exposição anônima local do Fuseki (`shiro.ini`)** | Para viabilizar cargas `PUT`, Web UI e preflight `OPTIONS` (CORS) no ambiente de demonstração local, `fuseki/shiro.ini` usa `/** = anon`. | Restrito ao ambiente local containerizado (`localhost`), com aviso explícito no próprio `shiro.ini` para nunca expor o serviço em rede pública sem autenticação. |

---

## 3. Ameaças Externas e de Generalização (a expandir no Bloco 5)

| # | Ameaça / Limitação | Evidência / Contexto | Mitigação adotada |
| :--: | :-- | :-- | :-- |
| **A8** | **Escala reduzida do grafo (5 empresas × 8 trimestres)** | Volume de triplas modesto em comparação a bases produtivas com toda a B3; resultados de latência refletem um grafo de pequeno/médio porte em ambiente local containerizado. | Reportar número exato de triplas por Named Graph, hardware e versões de software no protocolo de benchmark (Bloco 5), discutindo limites de generalização. |
