# Tema 12 · Python na prática: Pandas e RDFLib

**Usado em:** Fase 2 (e Fase 5, benchmark).

## 1. Setup do projeto Python
- Python 3.11+; ambiente virtual por pasta (`python -m venv .venv`).
- `requirements.txt` fixo (`pandas`, `rdflib`, `feedparser`, `requests`/`httpx`, `fastapi`, `uvicorn`, `redis`, `pytest`).
- Rode ETL **fora** do Docker no começo (mais rápido para depurar); containerize depois.

## 2. Pandas: operações que você vai usar
| Necessidade | Ferramenta |
| :-- | :-- |
| Ler CSV `;` latin-1 | `pd.read_csv(..., sep=';', encoding='latin-1', dtype=str)` |
| Filtrar empresas | `df[df.CD_CVM.isin(lista)]` |
| Maior versão por grupo | `groupby([...])['VERSAO'].transform('max')` e comparar |
| Converter número | `pd.to_numeric(..., errors='coerce')` ou `Decimal` |
| Escala | `np.where(ESCALA=='MIL', 1000, 1)` |
| Datas | `pd.to_datetime` |
| Duração do período | `(DT_FIM - DT_INI).dt.days` |
| Juntar DFP e ITR | `merge` com chaves `CD_CVM, CD_CONTA` |
| Verificar duplicatas | `df.duplicated(subset=[...]).sum()` |

**Padrão de trabalho:** use um *notebook/script exploratório* primeiro; só depois consolide em funções pequenas e testáveis (`ler_csv`, `filtrar_versao`, `aplicar_escala`, `dre_trimestral`, `mapear_contas`).

### Dinheiro
Use `decimal.Decimal` ao gerar RDF (ou strings formatadas). Float em dinheiro gera `0.1 + 0.2 != 0.3`. No RDF: `Literal(valor, datatype=XSD.decimal)`.

## 3. RDFLib: o essencial
```python
from rdflib import Graph, Namespace, URIRef, Literal, RDF, XSD
TCC = Namespace("http://tcc.br/onto#")

g = Graph()
g.bind("tcc", TCC)
g.add((URIRef("http://tcc.br/empresa/PETR4"), RDF.type, TCC.Empresa))
g.add((lanc, TCC.valorMonetario, Literal("50000000.00", datatype=XSD.decimal)))
g.serialize("out/teste.ttl", format="turtle")
```
Conceitos:
- `Graph` = conjunto de triplas; `add((s,p,o))`.
- `Namespace` gera IRIs (`TCC.valorMonetario`).
- `bind` define prefixos no Turtle de saída (legibilidade).
- `parse()` lê RDF (para validar).
- `len(g)` conta triplas.

### ⚠️ Atenção do roteiro
`ConjunctiveGraph` foi descontinuado → use `rdflib.Dataset` (várias Named Graphs num objeto) **ou** (recomendado, mais simples) **um `Graph` e um `.ttl` por trimestre**, enviado com `PUT`.

## 4. Gerar IRIs de lançamento (design)
Padrão: `lanc:{TICKER}-{ANO}Q{N}-{CD_CONTA}` (determinístico). Vantagens: recarga idempotente, debug legível. Cuidado com pontos em `CD_CONTA` (`2.01.04`) — IRIs aceitam, mas em Turtle abreviado (`lanc:PETR4-2025Q3-2.01.04`) pontos finais causam erro; serialize por IRI completa (RDFLib faz isso certo).

## 5. Enviar ao Fuseki (conceito)
`requests.put(url, params={"graph": URI}, data=ttl_bytes, headers={"Content-Type": "text/turtle; charset=utf-8"})` → esperar `200/201/204`. Trate erro e logue.

## 6. Testes automatizados (valem ouro na monografia)
Com `pytest`, teste:
- `test_escala`: 50 MIL → 50000.
- `test_versao_maxima`: duas versões → mantém a maior.
- `test_dre_4t`: anual − 9M = valor esperado (use números pequenos fictícios).
- `test_mapeamento_banco`: PL de banco vem de `2.07`.
- `test_turtle_valido`: gerado é parseável.
Mostra rigor sem custar muito.

## 7. Logging e reprodutibilidade
- `logging` em vez de `print`; registre contagens ("lidas 12.340, após filtros 311").
- Script `Makefile`/`tasks.ps1` com `etl`, `load`, `bench`.
- Guarde `data/raw/` fora do Git (`.gitignore`) mas documente de onde baixar; guarde hash.

## 8. Exercício de aquecimento
1. Gere um `.ttl` com 3 lançamentos fictícios usando RDFLib e leia de volta.
2. Leia 1 CSV real da CVM, filtre PETR4 e imprima 10 linhas.
3. Escreva uma função que converta `ESCALA_MOEDA` + `VL_CONTA` em `Decimal`.

## 9. Autoavaliação
1. Por que `dtype=str` ao ler CSV?
2. Por que `Decimal` e não `float`?
3. Por que IRIs determinísticas?
4. O que é idempotência de carga?
