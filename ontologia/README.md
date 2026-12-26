# Ontologia Leve do TCC (`ontologia/`)

Este diretório contém a ontologia leve em Turtle (`ontologia-tcc.ttl`), o conjunto mínimo de teste para validação de inferência (`teste-minimo.ttl`) e os scripts automatizados de checagem com `RDFLib` e `pytest`.

A ontologia **não utiliza `owl:imports`** (estratégia *lightweight ontology*, inspirada em *euBusinessGraph*): reutiliza IRIs pontuais da **FIBO** (verificadas diretamente no repositório oficial `edmcouncil/fibo` no commit `c1a1fc127f159daf5b1a5ac7ba80534373b413f8`, 22/12/2026) e do **Schema.org** (`https://schema.org/`), declarando localmente apenas as 6 classes e 9 propriedades necessárias para responder às perguntas de competência.

---

## 1. Perguntas de Competência (CQ1–CQ4)

| ID | Consulta | Pergunta em linguagem natural | Requisitos de modelagem |
| :--: | :--: | :-- | :-- |
| **CQ1** | Q1 | Qual é a **dívida bruta** (soma de curto e longo prazo), o **patrimônio líquido** e o **lucro líquido** da companhia X no trimestre Y, sem precisar listar códigos de contas CVM na consulta? | `tcc:ShortTermDebt` e `tcc:LongTermDebt` como subclasses de `fibo-fbc-fi-fi:DebtInstrument`; `tcc:NetIncome` como subclasse de `fibo-fnd-oac-own:Income`; `tcc:valorMonetario`, `tcc:periodoReferencia`, `tcc:daEmpresa`. |
| **CQ2** | Q2 | Quais **notícias financeiras** mencionam a companhia X sob o mesmo **conceito financeiro** (ex.: dívida, lucro) de um indicador contábil, e qual é a polaridade léxica de cada manchete? | `schema:NewsArticle`, `schema:about`, `tcc:abordaConceito`, `tcc:conceitoFinanceiro`, `tcc:FinancialConcept`, `tcc:sentimento`, `schema:datePublished`, `schema:url`. |
| **CQ3** | Q3 | Quais são todas as **subcontas** subordinadas (direta ou indiretamente) a uma conta agregadora da CVM (ex.: `2.01.04` ou `2`)? | `tcc:subContaDe` (**intencionalmente não-transitiva** na ontologia, permitindo exercitar *property path* `tcc:subContaDe+` no SPARQL). |
| **CQ4** | Q4 | Quais metadados corporativos externos (sede, setor, tickers, subsidiárias) estão disponíveis na **Wikidata** para as companhias locais? | `fibo-be-le-cb:StockCorporation`, `owl:sameAs` apontando para `http://www.wikidata.org/entity/Q*`, `tcc:codigoCVM`. |

---

## 2. Diagrama da Ontologia (Hierarquia e Relações)

```mermaid
classDiagram
    direction TB

    class StockCorporation["fibo-be-le-cb:StockCorporation"] {
        <<reusada FIBO>>
        +schema:name : xsd:string
        +tcc:codigoCVM : xsd:string
        +owl:sameAs : wd:Entity
    }

    class DebtInstrument["fibo-fbc-fi-fi:DebtInstrument"] {
        <<reusada FIBO>>
    }

    class Income["fibo-fnd-oac-own:Income"] {
        <<reusada FIBO>>
    }

    class ShareholdersEquity["fibo-fnd-oac-own:ShareholdersEquity"] {
        <<reusada FIBO>>
    }

    class NewsArticle["schema:NewsArticle"] {
        <<reusada Schema.org>>
        +schema:name : xsd:string
        +schema:url : IRI
        +schema:datePublished : xsd:date
        +tcc:sentimento : xsd:string
    }

    class FinancialStatementItem["tcc:FinancialStatementItem"] {
        <<local>>
        +schema:name : xsd:string
        +tcc:codigoContaCVM : xsd:string
        +tcc:valorMonetario : xsd:decimal
        +tcc:periodoReferencia : xsd:string
    }

    class ShortTermDebt["tcc:ShortTermDebt"]
    class LongTermDebt["tcc:LongTermDebt"]
    class Revenue["tcc:Revenue"]
    class NetIncome["tcc:NetIncome"]
    class FinancialConcept["tcc:FinancialConcept"]

    DebtInstrument <|-- ShortTermDebt
    DebtInstrument <|-- LongTermDebt
    Income <|-- NetIncome
    FinancialStatementItem <|-- ShortTermDebt
    FinancialStatementItem <|-- LongTermDebt
    FinancialStatementItem <|-- Revenue
    FinancialStatementItem <|-- NetIncome

    FinancialStatementItem --> StockCorporation : tcc:daEmpresa
    FinancialStatementItem --> FinancialStatementItem : tcc:subContaDe
    FinancialStatementItem --> FinancialConcept : tcc:conceitoFinanceiro
    NewsArticle --> StockCorporation : schema:about
    NewsArticle --> FinancialConcept : tcc:abordaConceito
```

---

## 3. Grafo de Instância (Exemplo: `emp:WEGE3`)

```mermaid
flowchart LR
    WEG["emp:WEGE3<br/>(StockCorporation)<br/>CVM: 5410"]
    WD["wd:Q634794<br/>(Wikidata)"]
    CP["lanc:WEGE3-2025Q3-2.01.04<br/>(ShortTermDebt)<br/>R$ 100,00"]
    LP["lanc:WEGE3-2025Q3-2.02.01<br/>(LongTermDebt)<br/>R$ 250,50"]
    SUB["lanc:WEGE3-2025Q3-2.01.04.01<br/>(FinancialStatementItem)<br/>R$ 100,00"]
    LL["lanc:WEGE3-2025Q3-3.11<br/>(NetIncome)<br/>R$ 1.745,00"]
    CD["conceito:Divida<br/>(FinancialConcept)"]
    CL["conceito:Lucro<br/>(FinancialConcept)"]
    NOT["noticia:exemplo<br/>(NewsArticle · Bloco 2)"]

    WEG -- "owl:sameAs" --> WD
    CP -- "tcc:daEmpresa" --> WEG
    LP -- "tcc:daEmpresa" --> WEG
    SUB -- "tcc:daEmpresa" --> WEG
    SUB -- "tcc:subContaDe" --> CP
    LL -- "tcc:daEmpresa" --> WEG
    CP -. "inferido via subClassOf" .-> DI(["fibo-fbc-fi-fi:DebtInstrument"])
    LP -. "inferido via subClassOf" .-> DI
    LL -. "inferido via subClassOf" .-> INC(["fibo-fnd-oac-own:Income"])
    NOT -- "schema:about" --> WEG
    NOT -- "tcc:abordaConceito" --> CD
    CP -. "classe → conceito" .-> CD
    LL -. "classe → conceito" .-> CL
```

---

## 4. Validação e visualização

### Validação automatizada (RDFLib + pytest)

```powershell
python ontologia/validar_ontologia.py
pytest ontologia/test_ontologia.py -v
```

### Exportação de figura no Protégé ou WebVOWL

- **Protégé Desktop:** *File → Open* → selecione `ontologia/ontologia-tcc.ttl`. Em *Window → Tabs → OntoGraf* (ou plugin *OWLViz*) exporte o diagrama da hierarquia de classes para inclusão na monografia.
- **WebVOWL:** acesse um visualizador WebVOWL compatível, carregue `ontologia/ontologia-tcc.ttl` (*Ontology → Select ontology file*) e exporte em SVG/PNG.

## 5. Arquivos desta pasta

| Arquivo | Função |
| :-- | :-- |
| `ontologia-tcc.ttl` | Vocabulário fechado (11 classes: 5 reusadas + 6 locais; 14 propriedades: 5 reusadas + 9 locais; 4 conceitos canônicos) |
| `teste-minimo.ttl` | Instâncias mínimas (`emp:WEGE3`, 2 dívidas, 1 subconta anti-dupla contagem, 1 lucro) **sem** tipos FIBO inferíveis declarados explicitamente |
| `validar_ontologia.py` | Validador CLI com métricas e checagens de invariantes |
| `test_ontologia.py` | Suite `pytest` da ontologia e dos dados mínimos |
