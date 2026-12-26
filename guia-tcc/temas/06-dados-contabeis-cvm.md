# Tema 06 · Dados contábeis da CVM (ITR e DFP)

**Usado em:** Fase 2. É a parte "suja" do TCC — e onde você mais vai aprender.

## 1. Contabilidade em 10 minutos (o mínimo)

| Demonstrativo | Arquivo | Pergunta que responde | Natureza |
| :-- | :-- | :-- | :-- |
| **Balanço Patrimonial Ativo (BPA)** | `BPA_con` | O que a empresa **tem**? | **Foto** numa data |
| **Balanço Patrimonial Passivo (BPP)** | `BPP_con` | O que **deve** + patrimônio dos sócios | **Foto** numa data |
| **DRE** (Resultado) | `DRE_con` | Quanto **ganhou/perdeu** no período? | **Filme** de um período |

- **Ativo = Passivo + Patrimônio Líquido.**
- **Circulante** = vence/realiza em até 12 meses; **Não circulante** = depois.
- **Receita Líquida**, **Lucro Líquido**: da DRE.
- `con` = **consolidado** (grupo todo, incluindo controladas). Existe também `ind` (individual). Mantenha **sempre consolidado**.

### Dívida Bruta (definição de trabalho)
Empréstimos e financiamentos (+ debêntures) de curto prazo + de longo prazo. *Defina e documente*; há variações (com/sem arrendamentos).

## 2. ITR × DFP
| Sigla | Nome | Periodicidade | Cobre |
| :-- | :-- | :-- | :-- |
| **ITR** | Informações Trimestrais | 1T, 2T, 3T | Trimestres |
| **DFP** | Demonstrações Financeiras Padronizadas | Anual | Ano (base do 4T) |

⚠️ **Não há ITR do 4T.** O 4T vem da DFP:
- **Balanço (BPA/BPP) 4T** = balanço de 31/12 da DFP (é foto, serve direto).
- **DRE 4T** = DRE do ano (DFP) − DRE acumulada até 30/09 (ITR 3T, coluna "9 meses").

## 3. Estrutura dos arquivos
URL base: `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{ITR|DFP}/DADOS/`

Cada ZIP anual contém vários CSVs (`itr_cia_aberta_BPA_con_2025.csv`, `..._BPA_ind_...`, `..._DRE_con_...` etc.). Pegue **só** `BPA_con`, `BPP_con`, `DRE_con`.

**Formato:** separador `;`, encoding **latin-1 (ISO-8859-1)**, decimal com `.`. Em Pandas: `pd.read_csv(path, sep=';', encoding='latin-1', dtype=str)` (leia tudo como string e converta você mesmo).

### Colunas importantes
| Coluna | Significado | Cuidado |
| :-- | :-- | :-- |
| `CD_CVM` | Código da companhia | Use como chave (não nome) |
| `DENOM_CIA` | Nome | pode variar |
| `DT_REFER` | Data de referência do documento | Identifica o trimestre |
| `VERSAO` | Número da reapresentação | Pegue a **maior** |
| `ORDEM_EXERC` | `ÚLTIMO` ou `PENÚLTIMO` | Descartar `PENÚLTIMO` (comparativo) |
| `ESCALA_MOEDA` | `UNIDADE` ou `MIL` | Multiplicar valores |
| `DT_INI_EXERC`, `DT_FIM_EXERC` | Início/fim do período | Na DRE: distingue 3 meses × acumulado |
| `CD_CONTA` | Código hierárquico (`2.01.04`) | Estrutura em árvore |
| `DS_CONTA` | Descrição | Necessária para bancos |
| `VL_CONTA` | Valor | Pode ser negativo |
| `ST_CONTA_FIXA` | `S`/`N`: conta padronizada | Priorize `S` |

⚠️ Nomes exatos de colunas variam um pouco entre anos/arquivos; **abra o CSV e confira** (e o dicionário em `.../META/`).

## 4. Os 4 filtros de higienização (explicados)

1. **Versão:** empresas reapresentam documentos. Para cada `(CD_CVM, DT_REFER)` fique com `VERSAO` máxima. (Em Pandas: `groupby` + `max` + `merge`.)
2. **Ordem do exercício:** o arquivo de 2025 também traz os números de 2024 como comparação (`PENÚLTIMO`). Use só `ÚLTIMO`.
3. **Escala:** `MIL` → ×1000. Resultado em reais, `Decimal`.
4. **DRE trimestral:** no ITR 2T/3T há linhas de 3 meses **e** do acumulado. Diferencie por `DT_INI_EXERC`/`DT_FIM_EXERC` (duração ≈ 90 dias = trimestre; ≈ 180/270 = acumulado). 4T = anual − acumulado 9M.

### Teste de sanidade
Para um trimestre da Petrobras, compare Receita Líquida e Lucro Líquido com o **release de resultados** do site de RI. Pequenas diferenças de arredondamento ok; diferença de ×1000 = erro de escala.

## 5. Plano de contas: industriais × bancos
| Conta | Industrial | Banco (resolução específica) |
| :-- | :-- | :-- |
| `2.03` (BPP) | Patrimônio Líquido | Provisões |
| PL | `2.03` | `2.07` |
| `3.01` (DRE) | Receita de vendas | Receitas da intermediação financeira |
| Lucro | `3.11` (varia) | `3.09`/`3.11` (varia) |

Isto é **a** justificativa da ontologia: um conceito (`tcc:NetIncome`) com mapeamentos diferentes por setor. Estratégia no ETL:
1. Tabela de mapeamento `(setor, CD_CONTA, DS_CONTA padrão) → classe tcc:`.
2. Fallback por **descrição** (`DS_CONTA` normalizada: minúsculas, sem acento).
3. Teste automático: se não mapear conta essencial → falha explícita.

⚠️ Para Lucro Líquido há várias linhas ("lucro antes de impostos", "atribuído a controladores", "consolidado do período"). **Escolha uma** (sugestão: "Lucro/Prejuízo Consolidado do Período") e documente.

## 6. Pipeline mental
```mermaid
flowchart LR
    Z[ZIPs] --> E[extrair 3 CSVs/ano]
    E --> F[filtrar CD_CVM dos 5]
    F --> V[versão máxima]
    V --> O[ORDEM_EXERC=ÚLTIMO]
    O --> S[escala→reais]
    S --> D[DRE: 3M, 4T derivado]
    D --> M[mapear contas→classes]
    M --> T[triplificar]
```

## 7. Licença e citação
Dados sob ODbL (conforme o roteiro; confirme na página do dataset). Cite: "CVM — Dados Abertos, Cia Aberta, ITR/DFP, acessado em <data>". Guarde os ZIPs originais (e hash) para reprodutibilidade.

## 8. Exercícios
1. Abra `BPP_con` de um banco e de uma indústria. Liste 5 códigos que significam coisas diferentes.
2. Calcule à mão (calculadora) o 4T da DRE de uma empresa.
3. Conte quantas linhas têm `ORDEM_EXERC = PENÚLTIMO`.

## 9. Autoavaliação
1. Por que o 4T não existe no ITR?
2. Diferença entre dado de "foto" e de "filme"?
3. O que acontece se você esquecer o filtro de versão?
4. Por que `2.03` não é confiável como "PL" para todas as empresas?
