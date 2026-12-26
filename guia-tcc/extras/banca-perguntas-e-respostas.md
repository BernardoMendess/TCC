# Banca: 12 perguntas prováveis e como responder

As 3 primeiras são do seu roteiro (ampliadas). As demais, minhas previsões. **Pratique em voz alta.**

---

### 1. "O NeurInvest promete IA; por que um dicionário de palavras?"
**Resposta:** O objetivo é avaliar a **engenharia de dados semânticos** (integração, inferência, federação, trade-off REST/cache × SPARQL). Um modelo neural introduziria variáveis estranhas ao problema e viraria um segundo TCC. O léxico financeiro tem respaldo (Januário et al., 2022), é explicável e reprodutível; a camada semântica fica pronta para módulos de IA futuros. *Reforço:* medi a acurácia do léxico em 50 manchetes rotuladas (se fizer I3).

### 2. "Por que RDF/Fuseki e não PostgreSQL?"
**Resposta:** Relacional exige esquema rígido e JOINs manuais a cada nova fonte/setor (plano de contas bancário × industrial). O grafo harmoniza sob vocabulário comum, **infere** dívida bruta declarativamente e **federa** Wikidata em tempo de consulta. O benchmark mede o custo dessa flexibilidade. *Reforço:* "implementei um baseline SQL e comparei" (I1).

### 3. "Por que uma ontologia própria e não a FIBO inteira?"
**Resposta:** FIBO é modular e pesada; importar tudo onera reasoning e clientes. Segui a abordagem de ontologia leve (euBusinessGraph): reuso de IRIs FIBO/Schema.org e extensão mínima em `tcc:`, preservando interoperabilidade.

### 4. "Cinco empresas bastam? Isso generaliza?"
**Resposta:** O objetivo é **prova de conceito e medição comparativa**, não amostragem estatística do mercado. As 5 cobrem dois regimes contábeis (industrial e bancário), o ponto crítico de heterogeneidade. A escalabilidade é ameaça à validade, declarada, e trabalho futuro. (Se fez I18, cite.)

### 5. "O cache sempre ganha; qual a novidade?"
**Resposta:** A contribuição não é "cache é rápido", mas **quantificar** o trade-off no contexto RDF: overhead da API (b vs a), ganho p50/p95 do cache, impacto na federação (Q4), e o custo em **frescor** (TTL/invalidação). 

### 6. "Seus números são confiáveis? Como mediu?"
**Resposta:** Protocolo: warm-up 5, 100 medições, `perf_counter`, ambiente descrito, CSV bruto versionado, equivalência de payload verificada. Ameaças: máquina única, concorrência 1, rede local. Não usei estimativas do escopo inicial.

### 7. "Como garante que os dados da CVM estão corretos?"
**Resposta:** 4 filtros documentados (versão, exercício, escala, DRE trimestral), testes automatizados e conferência com o release de RI (Receita/Lucro de um trimestre). Mapeamento de contas versionado.

### 8. "O que acontece se a Wikidata estiver fora/lenta/errada?"
**Resposta:** `OPTIONAL` + timeouts; cache de 1 h; snapshot offline; a API degrada sem o enriquecimento. Dados da Wikidata são **contexto**, não numéricos críticos.

### 9. "Por que `owl:sameAs`? Não é problemático?"
**Resposta:** Aqui é uso legítimo: a empresa B3 *é* a entidade Wikidata. Serve de elo de federação. Cuidado com duplicações (`DISTINCT`). `skos:exactMatch` seria alternativa mais fraca.

### 10. "Notícias de hoje com balanços de 2024–25: faz sentido cruzar?"
**Resposta:** O cruzamento é **por empresa e conceito**, não temporal; limitação declarada. Evolução: coletar notícias por janela de cada trimestre (fonte com histórico).

### 11. "Como o sistema evolui para outros setores/empresas?"
**Resposta:** Novos setores = novas linhas no mapeamento + subclasses na ontologia; queries não mudam (se fez I14, mostre).

### 12. "O que você faria diferente / trabalhos futuros?"
**Resposta (roteiro):** baseline SQL ampliado, NLP supervisionado com *gold set*, mais empresas, concorrência, SHACL, publicação do dataset, camada de recomendação.

---

## Como se preparar
1. Slides de **10–15 min**: problema → solução → demonstração → resultados → conclusão.
2. **Demo ao vivo + vídeo de backup.**
3. Tenha **um slide de reserva** para cada pergunta acima (tabela do benchmark, esquema da ontologia, diagrama de inferência).
4. Simule a banca com um amigo.
5. Saiba **explicar em 30 s** cada tecnologia: RDF, OWL, SPARQL, Fuseki, FIBO, Redis, JSON-LD.
6. **Admita** o que não sabe: "não testei isso; seria um bom trabalho futuro" é resposta aceitável.
