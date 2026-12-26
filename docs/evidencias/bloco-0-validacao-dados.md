# Evidências de Validação Inicial — Bloco 0 (Wikidata e CVM)

- **Data da verificação:** 21/12/2026 (`2026-12-22T00:39:46Z`)
- **Finalidade:** confirmar os identificadores externos (`owl:sameAs` na Wikidata e `CD_CVM` na CVM), validar a disponibilidade dos arquivos ITR/DFP e comparar na prática os planos de contas (`BPP_con` e `DRE_con`) entre empresas industriais e bancos antes da modelagem da ontologia e do ETL.

---

## 1. Verificação dos 5 Q-IDs na Wikidata (WDQS)

**Endpoint consultado:** `https://query.wikidata.org/sparql` (com cabeçalho `User-Agent` identificável).

### 1.1 Consulta básica (rótulos, sede, setor)

```sparql
SELECT ?item ?itemLabel ?itemDescription
       (GROUP_CONCAT(DISTINCT ?hqLabel; separator=", ") AS ?hqs)
       (GROUP_CONCAT(DISTINCT ?industryLabel; separator=", ") AS ?industries)
WHERE {
  VALUES ?item { wd:Q210047 wd:Q583268 wd:Q1424293 wd:Q610817 wd:Q634794 wd:Q2063853 }
  OPTIONAL { ?item wdt:P159 ?hq . }
  OPTIONAL { ?item wdt:P452 ?industry . }
  SERVICE wikibase:label {
    bd:serviceParam wikibase:language "pt,en" .
    ?item rdfs:label ?itemLabel .
    ?item schema:description ?itemDescription .
    ?hq rdfs:label ?hqLabel .
    ?industry rdfs:label ?industryLabel .
  }
}
GROUP BY ?item ?itemLabel ?itemDescription
ORDER BY ?item
```

### 1.2 Consulta estendida (tickers via `p:P414/pq:P249`, CEO `wdt:P169` e subsidiárias `wdt:P355+`)

```sparql
SELECT ?item ?itemLabel
       (GROUP_CONCAT(DISTINCT ?tickerQual; separator=", ") AS ?tickers)
       (GROUP_CONCAT(DISTINCT ?ceoLabel; separator=", ") AS ?ceos)
       (COUNT(DISTINCT ?subDirect) AS ?subDirectCount)
       (COUNT(DISTINCT ?subDeep) AS ?subDeepCount)
WHERE {
  VALUES ?item { wd:Q210047 wd:Q583268 wd:Q634794 wd:Q1424293 wd:Q610817 }
  OPTIONAL { ?item p:P414/pq:P249 ?tickerQual . }
  OPTIONAL { ?item wdt:P169 ?ceo . }
  OPTIONAL { ?item wdt:P355 ?subDirect . }
  OPTIONAL { ?item wdt:P355+ ?subDeep . }
  SERVICE wikibase:label {
    bd:serviceParam wikibase:language "pt,en" .
    ?item rdfs:label ?itemLabel .
    ?ceo rdfs:label ?ceoLabel .
  }
}
GROUP BY ?item ?itemLabel
ORDER BY ?item
```

### 1.3 Resultado consolidado

| Ticker B3 | IRI Wikidata (`owl:sameAs`) | Rótulo (PT) | Sede (`P159`) | Setor (`P452`) | Tickers (`p:P414/pq:P249`) | CEO (`P169`) | Subsidiárias (`P355` / `P355+`) | Status |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :--: | :--: |
| `PETR4` | `http://www.wikidata.org/entity/Q210047` | Petrobras | Rio de Janeiro | indústria petrolífera, gas industry | `XPBRA, XPBR, PBR, PETR4, PETR3` | *(vazio)* | 0 / 0 | ✅ |
| `VALE3` | `http://www.wikidata.org/entity/Q583268` | Vale | Rio de Janeiro | mineração | `VALE, VALE3, XVALO` | *(vazio)* | 1 / 1 | ✅ |
| `WEGE3` | `http://www.wikidata.org/entity/Q634794` | WEG Indústrias | Jaraguá do Sul | engenharia industrial | `WEGE3` | *(vazio)* | 0 / 0 | ✅ |
| `ITUB4` | `http://www.wikidata.org/entity/Q1424293` | Itaú Unibanco | São Paulo | banca, serviços financeiros, setor financeiro | `ITUB, ITUB4, ITUB3` | *(vazio)* | 1 / 1 | ✅ |
| `BBAS3` | `http://www.wikidata.org/entity/Q610817` | Banco do Brasil | Brasília, Rio de Janeiro | banca, serviços financeiros, setor financeiro | `BBAS3, BBAS12, BBAS11` | *(vazio)* | 1 / 1 | ✅ |
| *(descartado)* | `http://www.wikidata.org/entity/Q2063853` | Paulinerkirche | *(vazio)* | *(vazio)* | — | — | — | ❌ |

### 1.4 Achados relevantes da verificação na Wikidata

1. **Divergência da WEG resolvida:** `wd:Q634794` (*WEG Indústrias*, sede em Jaraguá do Sul, ticker `WEGE3`) é o identificador correto; `wd:Q2063853` refere-se a *Paulinerkirche* (página de desambiguação Wikimedia) e foi descartado.
2. **Armadilha de modelagem para tickers (`P249`):** a propriedade direta `wdt:P249` veio vazia para as 5 companhias; os tickers estão modelados como qualificador `pq:P249` na declaração de bolsa de valores (`p:P414`).
3. **Ausência de CEO (`wdt:P169`):** nenhuma das 5 empresas retornou CEO preenchido via `wdt:P169`, confirmando que blocos `OPTIONAL` são obrigatórios na Q4 para não descartar resultados.
4. **Cobertura rasa de subsidiárias (`wdt:P355+`):** profundidade máxima de 1 nível (e zero para Petrobras e WEG), justificando adotar a árvore de contas CVM (`tcc:subContaDe+`) como núcleo benchmarkável da Q3.
5. **Rate limiting severo observado ao vivo:** ao enviar uma segunda consulta em menos de 60 segundos, o WDQS respondeu `HTTP 429: Aggressively rate-limiting to 1 req / min - this rule was created during active wdqs outage (797a132)`. Esse episódio reforça diretamente a Hipótese H3, a necessidade de cache Redis (TTL 3600 s), o espaçamento no benchmark da Q4 e o snapshot offline em `out/wikidata-snapshot.ttl`.

---

## 2. Confirmação dos 5 `CD_CVM` no cadastro da CVM

- **Fonte:** `https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv`
- **SHA-256:** `513a563a80ea03eb611a67e45d22eaa92d16622e8cee0e72d805eaba110aa886`

| Ticker | `CD_CVM` | `CNPJ_CIA` | `DENOM_SOCIAL` | `SIT` | `SETOR_ATIV` | `TP_MERC` |
| :-- | :--: | :-- | :-- | :--: | :-- | :-- |
| `PETR4` | `9512` | `33.000.167/0001-01` | PETRÓLEO BRASILEIRO S.A. - PETROBRAS | ATIVO | Petróleo e Gás | BOLSA *(+ linha BALCÃO ORGANIZADO)* |
| `VALE3` | `4170` | `33.592.510/0001-54` | VALE S.A. | ATIVO | Extração Mineral | BOLSA *(+ linha BALCÃO ORGANIZADO)* |
| `WEGE3` | `5410` | `84.429.695/0001-11` | WEG SA | ATIVO | Emp. Adm. Part. - Máqs., Equip., Veíc. e Peças | BOLSA |
| `ITUB4` | `19348` | `60.872.504/0001-23` | ITAÚ UNIBANCO HOLDING S.A. | ATIVO | Bancos | BOLSA |
| `BBAS3` | `1023` | `00.000.000/0001-91` | BANCO DO BRASIL S.A. | ATIVO | Bancos | BOLSA |

> **Observação para o ETL:** Petrobras (`9512`) e Vale (`4170`) possuem duas linhas no cadastro (uma para `BOLSA` e outra para `BALCÃO ORGANIZADO`). Qualquer cruzamento com `cad_cia_aberta.csv` deve deduplicar por `CD_CVM` (ou filtrar `TP_MERC == "BOLSA"`).

---

## 3. Disponibilidade dos arquivos ITR/DFP na CVM (2024–2026)

| Arquivo | URL | HTTP | Tamanho (bytes) | `Last-Modified` |
| :-- | :-- | :--: | --: | :-- |
| ITR 2024 | `.../ITR/DADOS/itr_cia_aberta_2024.zip` | 200 | 32.726.067 | 20 Dec 2026 |
| DFP 2024 | `.../DFP/DADOS/dfp_cia_aberta_2024.zip` | 200 | 13.397.577 | 20 Dec 2026 |
| ITR 2025 | `.../ITR/DADOS/itr_cia_aberta_2025.zip` | 200 | 31.744.360 | 20 Dec 2026 |
| DFP 2025 | `.../DFP/DADOS/dfp_cia_aberta_2025.zip` | 200 | 12.960.668 | 20 Dec 2026 |
| ITR 2026 | `.../ITR/DADOS/itr_cia_aberta_2026.zip` | 200 | 29.826.520 | 20 Dec 2026 |

Todos os arquivos da janela selecionada em **D2 (`1T24–4T25`)** — ou seja, ITR 2024, DFP 2024, ITR 2025 e DFP 2025 — estão disponíveis e completos (dois exercícios fiscais fechados).

---

## 4. Comparação real `BPP_con` e `DRE_con` — Indústrias × Bancos

- **Arquivo inspecionado:** `data/raw/cvm/itr_cia_aberta_2025.zip` (SHA-256: `3808e5fb10e6b743e6e5073f8914534deac4e1d8f88bf2a1209ca1f524270aae`)
- **Recorte:** `DT_REFER = 2025-09-30` (3T25), `VERSAO = 1`, `ORDEM_EXERC = ÚLTIMO`, `ESCALA_MOEDA = MIL` (valores abaixo expressos em **R\$ milhões** após conversão). Para DRE, foram selecionadas apenas as linhas trimestrais de 3 meses (`DT_INI_EXERC = 2025-07-01` a `DT_FIM_EXERC = 2025-09-30`).

### 4.1 Comparativo de códigos e valores principais (3T25)

| Conceito | Petrobras (`9512`) | Vale (`4170`) | WEG (`5410`) | Banco do Brasil (`1023`) | Itaú Unibanco (`19348`) |
| :-- | :-- | :-- | :-- | :-- | :-- |
| **Dívida Curto Prazo** | `2.01.04` Empréstimos e Financiamentos: **64.216** | `2.01.04` Empréstimos e Financiamentos: **3.429** | `2.01.04` Empréstimos e Financiamentos: **2.862** | *(sem conta industrial equivalente; captações em `2.02` = 2.236.653)* | *(sem conta industrial equivalente; captações em `2.03` = 2.236.838)* |
| **Dívida Longo Prazo** | `2.02.01` Empréstimos e Financiamentos: **311.867** | `2.02.01` Empréstimos e Financiamentos: **95.193** | `2.02.01` Empréstimos e Financiamentos: **989** | *(ver `2.02.01` Depósitos = 891.322, `2.02.02` Mercado Aberto = 795.250, etc.)* | *(ver `2.03.01` Depósitos = 1.039.562, `2.03.02` Mercado Aberto = 455.396, etc.)* |
| **O que é a conta `2.03` no BPP?** | Patrimônio Líquido Consolidado (**424.961**) | Patrimônio Líquido Consolidado (**224.733**) | Patrimônio Líquido Consolidado (**23.417**) | **Provisões** (`28.967`) | **Passivos Financeiros ao Custo Amortizado** (`2.236.838`) |
| **Patrimônio Líquido Consolidado** | **`2.03`** (424.961) | **`2.03`** (224.733) | **`2.03`** (23.417) | **`2.07`** (187.150) | **`2.08`** (224.707) |
| **Receita (3M)** | `3.01` Receita de Venda de Bens e/ou Serviços (**127.906**) | `3.01` Receita de Venda de Bens e/ou Serviços (**56.701**) | `3.01` Receita de Venda de Bens e/ou Serviços (**10.272**) | `3.01` Receitas de Intermediação Financeira (**84.767**) | `3.01` Receitas da Intermediação Financeira (**97.389**) |
| **Lucro Líquido Consolidado (3M)** | **`3.11`** (32.847) | **`3.11`** (14.671) | **`3.11`** (1.745) | **`3.11`** (3.007) | **`3.09`** (11.600) |

### 4.2 Decomposição da dívida e arrendamentos (IFRS 16) nas industriais (3T25, R\$ milhões)

| Conta (`BPP_con`) | Descrição | Petrobras | Vale | WEG |
| :-- | :-- | --: | --: | --: |
| **`2.01.04`** *(pai)* | **Empréstimos e Financiamentos (CP)** | **64.216** | **3.429** | **2.861,8** |
| `2.01.04.01` *(filha)* | Empréstimos e Financiamentos | 13.197 | 2.498 | 2.861,8 *(803,1 MN + 2.058,7 ME)* |
| `2.01.04.02` *(filha)* | Debêntures | 0 | 0 | 0 |
| `2.01.04.03` *(filha)* | Financiamento por Arrendamento | 51.019 | 931 | 0 |
| **`2.02.01`** *(pai)* | **Empréstimos e Financiamentos (LP)** | **311.867** | **95.193** | **989,1** |
| `2.02.01.01` *(filha)* | Empréstimos e Financiamentos | 136.373 | 92.400 | 989,1 *(364,9 MN + 624,1 ME)* |
| `2.02.01.02` *(filha)* | Debêntures | 0 | 0 | 0 |
| `2.02.01.03` *(filha)* | Financiamento por Arrendamento | 175.494 | 2.793 | 0 |
| **Soma `2.01.04 + 2.02.01`** | **Dívida Bruta (com arrendamentos IFRS 16)** | **376.083** | **98.622** | **3.850,9** |

### 4.3 Conclusões diretas para a modelagem e o ETL

1. **Heterogeneidade mesmo entre bancos:** a comparação real revelou que **Itaú Unibanco (`19348`)** e **Banco do Brasil (`1023`)** diferem entre si nos códigos de contas fixas: no Itaú, o Patrimônio Líquido Consolidado é `2.08` (e não `2.07`) e o Lucro Líquido Consolidado é `3.09` (e não `3.11`). Isso confirma empiricamente a necessidade de mapeamento por setor/descrição (`DS_CONTA` normalizada) e fortalece a justificativa acadêmica da ontologia.
2. **Prevenção de dupla contagem na Dívida Bruta:** nas 3 industriais, `2.01.04` é a soma exata de `2.01.04.01 + .02 + .03` (e analogamente para `2.02.01`). Portanto, apenas o nível 3 (`2.01.04` e `2.02.01`) deve ser tipado como `tcc:ShortTermDebt` e `tcc:LongTermDebt`; as subcontas entram apenas como `tcc:FinancialStatementItem` com relação `tcc:subContaDe` para a Query Q3.
3. **Arrendamentos (IFRS 16):** na Petrobras, os financiamentos por arrendamento (`2.01.04.03` e `2.02.01.03`) representam cerca de 60% do total de `2.01.04 + 2.02.01`. Adotar o total consolidado de `2.01.04` + `2.02.01` alinha-se ao conceito de Dívida Bruta contábil com arrendamentos (IFRS 16) e evita distorções por empresa.
