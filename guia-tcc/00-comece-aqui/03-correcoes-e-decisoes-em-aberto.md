# 03 · Correções e decisões em aberto

O roteiro já traz 4 ajustes técnicos. Aqui estão **eles confirmados** + **pontos adicionais que encontrei lendo com lupa** + **decisões que só você pode tomar**. Leia tudo antes de codar.

Legenda: ✅ confirmado · ⚠️ verificar você mesmo · 🔴 risco de retrabalho

---

## A. Itens verificados

| Item | Status | Observação |
| :-- | :-- | :-- |
| Petrobras = `wd:Q210047` | ✅ | Confere. `Q508338` do escopo antigo estava errado. |
| Vale = `wd:Q583268` | ✅ | Confere em busca. |
| Itaú Unibanco Holding = `wd:Q1424293` | ✅ | Confere em busca. |
| Banco do Brasil = `wd:Q610817` | ✅ | Confere em busca. |
| WEG = `wd:Q634794` | ⚠️🔴 | Minha busca retornou **`Q2063853`** para a WEG. O roteiro diz `Q634794`. **Um dos dois está errado** — mesmo erro do caso Petrobras! Verifique (ver abaixo). |
| Códigos CVM (9512, 4170, 5410, 19348, 1023) | ⚠️ | Confirme no cadastro `cia_aberta-cad` (`CD_CVM` + CNPJ). |

### Como verificar um Q-ID (exercício de SPARQL já na prática)
No site `https://query.wikidata.org` rode:
```sparql
SELECT ?item ?itemLabel ?ticker WHERE {
  VALUES ?item { wd:Q634794 wd:Q2063853 }
  OPTIONAL { ?item wdt:P249 ?ticker }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "pt,en". }
}
```
Se o rótulo for "WEG" (empresa de Jaraguá do Sul), é o certo. **Faça isso para os 5.** Registre o resultado — é um ótimo parágrafo de "validação de dados" na monografia.

---

## B. Pontos adicionais que o roteiro não resolve

### 1. 🔴 Descompasso temporal: balanços de 2024–2025 × notícias de hoje
O RSS do Google News traz notícias **recentes** (dezembro/2026). Seus balanços são de 1T2024–4T2025. A Query 2 "cruza indicadores do trimestre com notícias" — mas as notícias **não são daquele trimestre**.
**Opções:**
- (a) Assumir cruzamento **por conceito, não por data** ("o que se fala de dívida da Petrobras" ao lado "da dívida mais recente") e declarar isso como limitação. *Mais simples, honesto.*
- (b) Usar o **último trimestre disponível** (3T2026 ou 4T2025) como âncora e coletar só notícias recentes.
- (c) Mudar a janela dos 8 trimestres para **4T2024–3T2026**, que o roteiro já cita, e fica mais próxima das notícias. **Recomendo (c) + (a).**

### 2. 🔴 Definição de "Dívida Bruta"
O roteiro soma `ShortTermDebt` + `LongTermDebt`. Na CVM isso normalmente é *Empréstimos e Financiamentos* (circulante `2.01.04`, não circulante `2.02.01`) e muitas vezes **Debêntures** como subconta, e há **arrendamentos** (IFRS 16) que podem ou não entrar. Duas armadilhas:
- **Dupla contagem hierárquica:** `2.01.04` é a conta-pai; `2.01.04.01` e `2.01.04.02` são filhas. Se você carregar pai **e** filhas e somar tudo, soma duas vezes. Decida: carregar só **um nível** como `ShortTermDebt`/`LongTermDebt`, e usar a hierarquia (`tcc:subContaDe`) separadamente na Q3.
- **Banco não tem "dívida" no sentido industrial** (captações são o negócio). Para bancos, "Dívida Bruta" pode nem fazer sentido. Ver decisão D1.
- ⚠️ Confira os códigos reais nos seus CSVs; o roteiro fala em "conferência das contas de dívida nos CSVs reais" — isso é tarefa obrigatória da Fase 2.

### 3. ⚠️ O léxico "SentiLex-PT/BR"
O SentiLex-PT foi construído sobre **português de Portugal** (comentários políticos). Para português **brasileiro** considere também o **OpLexicon**. E o Loughran-McDonald é **inglês**: "adaptado" significa que *você* terá de traduzir/curar. Veja [tema 10](../temas/10-sentimento-lexico-noticias.md). Defina um tamanho viável (ex.: 100–200 termos financeiros curados) e documente.

### 4. ⚠️ O RSS do Google News é frágil
Os links são redirecionamentos do Google (`news.google.com/rss/articles/...`), o título costuma vir com " - Nome do Veículo", e não há texto completo — **só título + trecho**. Seu classificador trabalha sobre o **título**. Isso é suficiente, mas diga na monografia. Veja os termos de uso do Google News.

### 5. ⚠️ O "reasoner" em memória
A Fase 1 usa `OWLMicroFBRuleReasoner` num `InfModel` sobre TDB2: o Jena **carrega os dados do grafo em memória** para inferir. Com 5 empresas × 8 tri, é pequeno e funciona. Mas:
- Ele não "reage" a cargas novas → reiniciar o container (já no roteiro).
- **Plano B barato** (recomendo ter): se o reasoner travar, a Q1 pode usar `?x a/rdfs:subClassOf* fibo:DebtInstrument` (property path) — dá o mesmo resultado **sem** reasoner. Isso ainda vira conteúdo de TCC: *"inferência por reasoner × inferência por property path"*.

### 6. ⚠️ Consistência de nomes dos endpoints do Fuseki
O roteiro usa `/financas-raw/data` (cargas) e `/financas/sparql` (consultas com inferência). Escolha os nomes **uma vez** e use uma variável de ambiente em todo lugar (ETL, API, front). Erro clássico: ETL grava em um dataset e a query lê de outro.

### 7. ⚠️ "4 Critérios de Aceite"
O cronograma cita "4 Critérios de Aceite rodando", mas **o roteiro nunca os lista**. Proponho no arquivo [criterios-de-aceite-e-checklist](../extras/criterios-de-aceite-e-checklist.md).

### 8. ⚠️ Referências futuras/recentes
Algumas referências são de 2026 (ex.: Cabral et al., SBBD 2026). **Abra cada DOI** e confirme título, autores e páginas antes de citar. Nunca cite algo que você não abriu.

### 9. ⚠️ Fuseki 6.0 exige Java 21+ / versões de imagem Docker
Confirme a tag da imagem que você vai usar existir (ex.: construir sua própria imagem a partir do tarball oficial é mais seguro que depender de imagens de terceiros desatualizadas).

### 10. 🔴 `owl:sameAs` + reasoner
Com raciocínio de igualdade, `emp:PETR4` e `wd:Q210047` passam a ser "a mesma coisa" e os resultados podem **duplicar** (duas linhas por empresa). Use `SELECT DISTINCT` e/ou teste no início. O `owl:sameAs` aqui serve principalmente como **elo de federação**, não como inferência.

---

## C. Decisões que só você pode tomar

| ID | Decisão | Opções | Minha recomendação |
| :-- | :-- | :-- | :-- |
| **D1** | Bancos no recorte? | **A:** manter ITUB4/BBAS3 e mapear por setor/descrição. **B:** trocar por 2 industriais. | **A**, *mas só depois* de a Fase 2 funcionar com PETR4/VALE3/WEGE3 (**entregue 3 primeiro, bancos depois**). É o diferencial acadêmico, mas o maior risco de prazo. |
| **D2** | Janela de 8 trimestres | 1T24–4T25 ou 4T24–3T26 | 4T24–3T26 (mais perto das notícias). Atenção: 2026 só tem ITR até 3T. |
| **D3** | Q3 com `tcc:subContaDe+` ou `wdt:P355+`? | Árvore de contas / subsidiárias | **Ambos**: contas (local, benchmarkável) e subsidiárias (federada, como bônus). |
| **D4** | Inferência por reasoner ou property path | só reasoner / ambos | Ambos (mais conteúdo, menos risco). |
| **D5** | Repositório: monorepo | — | Monorepo com `etl/`, `api/`, `web/`, `fuseki/`, `queries/`, `benchmark/`, `out/`, `docs/`. |
| **D6** | Léxico: tamanho e fonte | — | Curar ~150 termos, versionar em CSV. |

## Ação imediata (30 min)
1. Verificar os 5 Q-IDs na Wikidata.
2. Abrir 1 CSV da CVM e olhar `BPP_con` de um banco e de uma indústria lado a lado.
3. Decidir D1 e D2 e escrever a decisão num `docs/decisoes.md` (vira texto da monografia).
