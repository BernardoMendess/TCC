# Notas Exploratórias dos Dados Contábeis da CVM (`docs/notas-cvm.md`)

- **Data da exploração:** 26/12/2026 (`2026-12-27T01:07Z`)
- **Script gerador do diagnóstico:** [etl/explorar_cvm.py](../etl/explorar_cvm.py) (relatório bruto em `data/raw/cvm/diagnostico_cvm.json`, ignorado no Git)
- **Recorte analisado (D2):** janela `1T24–4T25` (8 trimestres completos), cobrindo os 4 pacotes oficiais da CVM (`ITR 2024`, `DFP 2024`, `ITR 2025`, `DFP 2025`) e os 12 CSVs consolidados (`BPA_con`, `BPP_con`, `DRE_con`) para as 5 companhias (`PETR4`, `VALE3`, `WEGE3`, `ITUB4`, `BBAS3`).

Este documento registra todas as características estruturais, armadilhas empíricas e regras de higienização verificadas diretamente sobre os arquivos reais da CVM antes da codificação do pipeline `etl/cvm_to_rdf.py`. Serve como base técnica do Bloco 2 e insumo direto para o Capítulo 4 (Metodologia) da monografia.

---

## 1. Volumetria e Esquema dos 12 CSVs Consolidados

- **Formato:** texto separado por ponto e vírgula (`;`), codificação `ISO-8859-1` (`latin-1`), separador decimal `.`.
- **Diferença de esquema entre Balanço e DRE:**
  - `BPA_con` e `BPP_con` (14 colunas): `CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA;ST_CONTA_FIXA` — **não possuem `DT_INI_EXERC`** (são demonstrativos de saldo instantâneo / "foto").
  - `DRE_con` (15 colunas): adiciona **`DT_INI_EXERC`** imediatamente antes de `DT_FIM_EXERC` (demonstrativo de fluxo / "filme").

| Arquivo extraído | Linhas totais (toda B3) | Linhas das 5 empresas | `ÚLTIMO` | `PENÚLTIMO` | `MOEDA` | `ESCALA_MOEDA` |
| :-- | --: | --: | --: | --: | :--: | :--: |
| `itr_cia_aberta_BPA_con_2024.csv` | 189.576 | 1.674 | 837 | 837 | `REAL` | `MIL` |
| `itr_cia_aberta_BPP_con_2024.csv` | 324.556 | 2.684 | 1.342 | 1.342 | `REAL` | `MIL` |
| `itr_cia_aberta_DRE_con_2024.csv` | 164.564 | 1.928 | 964 | 964 | `REAL` | `MIL` |
| `dfp_cia_aberta_BPA_con_2024.csv` | 62.680 | 558 | 279 | 279 | `REAL` | `MIL` |
| `dfp_cia_aberta_BPP_con_2024.csv` | 107.116 | 892 | 446 | 446 | `REAL` | `MIL` |
| `dfp_cia_aberta_DRE_con_2024.csv` | 32.776 | 382 | 191 | 191 | `REAL` | `MIL` |
| `itr_cia_aberta_BPA_con_2025.csv` | 182.510 | 1.674 | 837 | 837 | `REAL` | `MIL` |
| `itr_cia_aberta_BPP_con_2025.csv` | 311.800 | 2.676 | 1.338 | 1.338 | `REAL` | `MIL` |
| `itr_cia_aberta_DRE_con_2025.csv` | 157.612 | 1.924 | 962 | 962 | `REAL` | `MIL` |
| `dfp_cia_aberta_BPA_con_2025.csv` | 60.734 | 564 | 282 | 282 | `REAL` | `MIL` |
| `dfp_cia_aberta_BPP_con_2025.csv` | 103.780 | 900 | 450 | 450 | `REAL` | `MIL` |
| `dfp_cia_aberta_DRE_con_2025.csv` | 31.602 | 376 | 188 | 188 | `REAL` | `MIL` |
| **Total (12 arquivos)** | **1.729.306** | **16.232** | **8.116** | **8.116** | — | — |

---

## 2. Armadilhas Empíricas Identificadas (e Como o ETL as Trata)

### 2.1 `CD_CVM` com zeros à esquerda (6 dígitos)
Nos arquivos CSV lidos com `dtype=str`, o campo `CD_CVM` vem sempre preenchido à esquerda com zeros até 6 caracteres:
- `001023` (`BBAS3`), `004170` (`VALE3`), `005410` (`WEGE3`), `009512` (`PETR4`), `019348` (`ITUB4`).
- **Regra no ETL:** normalizar imediatamente via `str.strip().lstrip("0")` antes de filtrar ou cruzar com `COMPANIES_BY_CVM` (`"1023"`, `"4170"`, `"5410"`, `"9512"`, `"19348"`), preservando o formato canônico em `tcc:codigoCVM`.

### 2.2 Reapresentações (`VERSAO > 1`)
Mesmo quando a CVM consolida o ZIP com apenas a última entrega vigente, cinco conjuntos empresa-período já aparecem com `VERSAO` igual a `2` ou `3` (e em arquivos futuros/reprocessados múltiplas versões podem coexistir no mesmo CSV):

| Empresa | Documento | `DT_REFER` | `VERSAO` vigente |
| :-- | :--: | :--: | :--: |
| `VALE3` | DFP 2024 (`BPA/BPP/DRE`) | `2024-12-31` | **`3`** |
| `VALE3` | ITR 1T25 (`BPA/BPP/DRE`) | `2025-03-31` | **`2`** |
| `PETR4` | ITR 2T25 (`BPA/BPP/DRE`) | `2025-06-30` | **`2`** |
| `VALE3` | DFP 2025 (`BPA/BPP/DRE`) | `2025-12-31` | **`2`** |
| `ITUB4` | DFP 2025 (`BPA/BPP/DRE`) | `2025-12-31` | **`2`** |

- **Regra no ETL:** converter `VERSAO` para `int` (nunca comparar lexicograficamente como string, onde `"9" > "10"`) e manter exclusivamente `VERSAO == max(VERSAO)` por `(CD_CVM, DT_REFER)`.

### 2.3 Exercício comparativo (`ORDEM_EXERC = PENÚLTIMO`)
Exatamente **50% das linhas** (8.116 de 16.232) correspondem ao exercício comparativo anterior (`PENÚLTIMO`).
- **Regra no ETL:** manter exclusivamente `ORDEM_EXERC == "ÚLTIMO"` (comparação normalizada sem acento/espaço).

### 2.4 Escala monetária (`ESCALA_MOEDA`) e notação científica em `Decimal`
- Todas as 5 empresas reportam em `MOEDA = REAL` e `ESCALA_MOEDA = MIL` em todos os 8 trimestres (os valores originais vêm com 10 casas decimais, ex.: `0.0000000000` ou `2861803.0000000000`).
- **Armadilha crítica de `Decimal` × `xsd:decimal`:** multiplicar `Decimal("0.0000000000") * Decimal("1000")` em Python gera `"0E-10"` em `str()`, que é **inválido para `xsd:decimal`** (notação científica só é aceita em `xsd:double`/`xsd:float`).
- **Regra no ETL:** converter com `Decimal`, multiplicar por `1000` (`MIL`) ou `1` (`UNIDADE`), falhar explicitamente diante de qualquer outra escala, e **quantizar/formatar sempre em ponto fixo `0.01`** (`f"{val:.2f}"`) antes de instanciar `Literal(..., datatype=XSD.decimal)`.

### 2.5 Janelas temporais da `DRE_con` e derivação do 4T (`DFP 12M - ITR 3T 9M`)
A inspeção de `DT_INI_EXERC` e `DT_FIM_EXERC` em `DRE_con` confirmou o padrão exato nos dois anos (2024 bissexto e 2025 não bissexto):

| Período | Documento | `DT_INI_EXERC` → `DT_FIM_EXERC` | Duração (dias) | Papel no ETL |
| :--: | :--: | :--: | :--: | :-- |
| `1T` | ITR | `01-01` → `03-31` | 90 (2024) / 89 (2025) | Trimestre `Q1` (3M) |
| `2T` | ITR | `01-01` → `06-30` | 181 / 180 | Acumulado 6M (**descartar**) |
| `2T` | ITR | `04-01` → `06-30` | 90 | Trimestre `Q2` (3M) |
| `3T` | ITR | `01-01` → `09-30` | 273 / 272 | Acumulado 9M (**base para derivar `Q4`**) |
| `3T` | ITR | `07-01` → `09-30` | 91 | Trimestre `Q3` (3M) |
| `4T` | DFP | `01-01` → `12-31` | 365 (2024) / 364 (2025) | Acumulado 12M → **`Q4 = DFP(12M) - ITR_3T(9M)`** |

#### Assimetria real de subcontas entre DFP (12M) e ITR 3T (9M)
A exploração revelou que, embora `PETR4` e `WEGE3` tenham conjuntos idênticos de `CD_CONTA` entre DFP e ITR 3T, **`VALE3`, `ITUB4` e `BBAS3` apresentam subcontas que aparecem em apenas um dos dois arquivos**:

| Ano | Empresa | Contas DFP 12M | Contas ITR 9M | Presentes só na DFP 12M | Presentes só no ITR 3T 9M |
| :--: | :--: | --: | --: | :-- | :-- |
| 2024 | `VALE3` | 36 | 36 | `3.06.02.01`, `3.06.02.02` | `3.04.03.01`, `3.04.03.02` |
| 2024 | `ITUB4` | 41 | 44 | — | `3.01.08`, `3.01.09`, `3.04.06.01` |
| 2024 | `BBAS3` | 37 | 39 | — | `3.09.01`, `3.09.02` |
| 2025 | `VALE3` | 36 | 36 | `3.06.02.01`, `3.06.02.02` | `3.04.03.01`, `3.04.03.02` |
| 2025 | `ITUB4` | 40 | 44 | — | `3.01.08`, `3.01.09`, `3.04.03.01`, `3.04.06.01` |
| 2025 | `BBAS3` | 35 | 39 | — | `3.09.01`, `3.09.02`, `3.99.01.01`, `3.99.02.01` |

- **Regra no ETL:** derivar o `4T` usando **`outer join`** em `(CD_CVM, CD_CONTA)` preenchendo valores ausentes com `Decimal("0")` (e priorizando `DS_CONTA` da DFP, com fallback para ITR 3T). Nenhuma conta essencial (`3.01`, `3.09`, `3.11`) é afetada por essa assimetria, mas o *outer join* preserva a integridade completa da árvore contábil da DRE no 4T.

---

## 3. Estabilidade dos Códigos e Descrições nos 8 Trimestres (`1T24–4T25`)

A varredura confirmou **100% de estabilidade de códigos entre 2024 e 2025** para cada empresa individualmente, ao mesmo tempo em que reforçou a heterogeneidade **inter-setorial** (indústrias × bancos) e **intra-bancária** (`BBAS3` × `ITUB4`) — inclusive em pequenas variações textuais de `DS_CONTA`:

| Conceito Ontológico | Industriais (`PETR4`, `VALE3`, `WEGE3`) | Banco do Brasil (`BBAS3`) | Itaú Unibanco (`ITUB4`) |
| :-- | :-- | :-- | :-- |
| `tcc:ShortTermDebt` | `2.01.04` — *Empréstimos e Financiamentos* (`ST=S`) | *(N/A — instituição financeira)* | *(N/A — instituição financeira)* |
| `tcc:LongTermDebt` | `2.02.01` — *Empréstimos e Financiamentos* (`ST=S`) | *(N/A — instituição financeira; `2.02.01` = Depósitos)* | *(N/A — instituição financeira; `2.02.01` = Derivativos em 1T24)* |
| `fibo-fnd-oac-own:ShareholdersEquity` | **`2.03`** — *Patrimônio Líquido Consolidado* (`ST=S`) | **`2.07`** — *Patrimônio Líquido Consolidado* (`ST=S`) | **`2.08`** — *Patrimônio Líquido Consolidado* (`ST=S`) |
| `tcc:Revenue` | `3.01` — *Receita de Venda de Bens e/ou Serviços* (`ST=S`) | `3.01` — *Receitas **de** Intermediação Financeira* (`ST=S`) | `3.01` — *Receitas **da** Intermediação Financeira* (`ST=S`) |
| `tcc:NetIncome` | **`3.11`** — *Lucro/Prejuízo Consolidado do Período* (`ST=S`) | **`3.11`** — *Lucro **ou** Prejuízo **Líquido** Consolidado do Período* (`ST=S`) | **`3.09`** — *Lucro/Prejuízo Consolidado do Período* (`ST=S`) |

> **Descoberta valiosa para o mapeamento:** a descrição do Lucro Consolidado no Banco do Brasil é `"Lucro ou Prejuízo Líquido Consolidado do Período"` (diferente de `"Lucro/Prejuízo Consolidado do Período"` no Itaú e nas industriais), e a preposição da Receita varia entre `"de"` (BB) e `"da"` (Itaú). O arquivo versionado [etl/mapa_contas.csv](../etl/mapa_contas.csv) incorpora regexes exatas que acomodam essas variações sem risco de falso positivo.

---

## 4. Prova Empírica Anti-Dupla Contagem (`2.01.04` e `2.02.01`)

Foram executadas **48 verificações** (`3 industriais × 8 trimestres × 2 contas de dívida`) confrontando o saldo da conta agregadora nível 3 (`2.01.04` e `2.02.01`) contra a soma exata de suas filhas imediatas (`.01`, `.02`, `.03`):
- **Resultado:** **48/48 igualdades exatas (`diferença = 0.00`)**, **0 divergências**.
- **Consequência direta:** apenas as contas nível 3 `2.01.04` e `2.02.01` recebem `rdf:type tcc:ShortTermDebt` / `tcc:LongTermDebt`. Todas as subcontas (`.01`, `.02`, `.03` e nível 5) são triplificadas apenas como `tcc:FinancialStatementItem` com arestas `tcc:subContaDe`.

---

## 5. Estrutura da Árvore Hierárquica `CD_CONTA` (Insumo para Q3)

Referência medida em `2025-Q3` (padrão representativo dos 8 trimestres):

| Empresa | Total de contas (BPA + BPP + DRE) | Profundidade máxima | Arestas `tcc:subContaDe` válidas | Raízes sem pai no demonstrativo |
| :--: | --: | :--: | --: | :-- |
| `PETR4` | 218 | 5 | 204 | `1`, `2`, `3.01..3.11`, `3.99` (14) |
| `VALE3` | 224 | 5 | 210 | `1`, `2`, `3.01..3.11`, `3.99` (14) |
| `WEGE3` | 220 | 5 | 206 | `1`, `2`, `3.01..3.11`, `3.99` (14) |
| `ITUB4` | 138 | 4 | 126 | `1`, `2`, `3.01..3.09`, `3.99` (12) |
| `BBAS3` | 121 | 5 | 107 | `1`, `2`, `3.01..3.11`, `3.99` (14) |

- **Achado importante:** no `BPA_con` e no `BPP_con` existem as contas raiz nível 1 (`1` = Ativo Total, `2` = Passivo Total). Já na `DRE_con`, as contas começam no nível 2 (`3.01`, `3.02`, ..., `3.11`, `3.99`) **sem existir uma conta pai `"3"`**.
- **Regra no ETL:** emitir `filha tcc:subContaDe pai` **somente quando o código pai existir no conjunto de contas daquela empresa e trimestre**, garantindo 0 arestas apontando para recursos inexistentes.
