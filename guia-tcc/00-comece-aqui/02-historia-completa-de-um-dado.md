# 02 · A história completa de um dado (PETR4 do CSV à tela)

Esta é a melhor forma de enxergar o TCC inteiro. Vamos seguir **um único número** — a dívida de curto prazo da Petrobras no 3º trimestre de 2025 — por todas as camadas. Os valores abaixo são **fictícios**, só para ilustrar.

---

## Passo 0 · O dado nasce na CVM
No arquivo `itr_cia_aberta_BPP_con_2025.csv` (balanço passivo consolidado) existe uma linha assim:

```
CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA;ST_CONTA_FIXA
33.000.167/0001-01;2025-09-30;1;PETROBRAS;9512;DF Consolidado - Balanço Patrimonial Passivo;REAL;MIL;ÚLTIMO;2025-09-30;2.01.04;Empréstimos e Financiamentos;50000;S
```

Problemas: o valor está em **MIL** (50000 = R$ 50 milhões); pode haver **versões** (reapresentações); e `2.01.04` só significa "empréstimos" **no plano de contas industrial**.

## Passo 1 · ETL limpa (Pandas)
Você aplica os 4 filtros (versão, ordem do exercício, escala, DRE trimestral) e obtém:

| empresa | período | conta | descrição | valor (R$) |
| :-- | :-- | :-- | :-- | :-- |
| 9512 | 2025-Q3 | 2.01.04 | Empréstimos e Financiamentos | 50.000.000 |

## Passo 2 · ETL triplifica (RDFLib)
Cada linha vira **triplas** (sujeito–predicado–objeto):

```turtle
@prefix emp:  <http://tcc.br/empresa/> .
@prefix tcc:  <http://tcc.br/onto#> .
@prefix lanc: <http://tcc.br/lancamento/> .

lanc:PETR4-2025Q3-2.01.04
    a tcc:ShortTermDebt ;
    tcc:codigoContaCVM "2.01.04" ;
    tcc:valorMonetario 50000000.00 ;
    tcc:periodoReferencia "2025-Q3" ;
    tcc:daEmpresa emp:PETR4 .   # (ou propriedade equivalente que você definir)
```

Observe: o lançamento é **do tipo `tcc:ShortTermDebt`** — e só isso. Ninguém escreveu "é dívida bruta".

## Passo 3 · Ontologia dá significado
Na `ontologia-tcc.ttl` está declarado:

```turtle
tcc:ShortTermDebt rdfs:subClassOf fibo-fnd:DebtInstrument .
tcc:LongTermDebt  rdfs:subClassOf fibo-fnd:DebtInstrument .
```

## Passo 4 · Fuseki infere
Quando o Fuseki carrega com o *reasoner*, ele **deduz** automaticamente:

```turtle
lanc:PETR4-2025Q3-2.01.04 a fibo-fnd:DebtInstrument .   # ← não escrito por você!
```

Por isso, a Query 1 pode somar "tudo que é `DebtInstrument`" **sem saber** quais códigos de conta existem. Se amanhã surgir uma `tcc:DebenturesDebt`, basta declarar a subclasse — a query não muda.

## Passo 5 · Notícias entram no mesmo grafo
Uma notícia do RSS vira:

```turtle
<http://tcc.br/noticia/abc123>
    a schema:NewsArticle ;
    schema:name "Petrobras reduz dívida e anuncia dividendos" ;
    schema:url <https://...> ;
    schema:datePublished "2025-11-10"^^xsd:date ;
    schema:about emp:PETR4 ;
    tcc:abordaConceito tcc:Divida ;
    tcc:sentimento "Positivo" .
```

Perceba `tcc:abordaConceito tcc:Divida`: é o **elo** entre "número de dívida" e "notícia sobre dívida" (Query 2).

## Passo 6 · Wikidata dá o contexto
```turtle
emp:PETR4 owl:sameAs <http://www.wikidata.org/entity/Q210047> .
```
Na hora da consulta (Query 4), o Fuseki "vai buscar" lá: sede, CEO, subsidiárias. **Nada disso é copiado para o seu grafo** — é federado em tempo real.

## Passo 7 · A API serve
`GET /api/ativo/PETR4/resumo`:
1. Procura no Redis a chave `ativo:PETR4:2025-Q3`.
2. **MISS?** → roda Q1 no Fuseki, grava no Redis (TTL 300 s), devolve com `X-Cache: MISS`.
3. **HIT?** → devolve direto do Redis com `X-Cache: HIT`.

## Passo 8 · A tela mostra
A Tela 1 exibe o cartão "Dívida Bruta: R$ X bi" e, discretamente, "42 ms · cache HIT". É esse rodapé que alimenta a discussão do TCC.

## Passo 9 · A tela 2 pergunta ao Fuseki diretamente
A Tela 2 envia SPARQL do navegador → Fuseki e desenha o grafo com Cytoscape. Aqui você **vê** o custo da flexibilidade: mais lenta, resultado cru, o cliente precisa saber SPARQL.

---

## Mapa: onde cada conceito aparece

| Etapa | Conceito | Tema | Fase |
| :-- | :-- | :-- | :-- |
| 0 | Dados abertos CVM | [06](../temas/06-dados-contabeis-cvm.md) | 2 |
| 1 | Higienização | [06](../temas/06-dados-contabeis-cvm.md), [12](../temas/12-python-pandas-rdflib.md) | 2 |
| 2 | RDF / Turtle | [01](../temas/01-rdf-triplas-turtle-named-graphs.md) | 2 |
| 3–4 | Ontologia, inferência | [02](../temas/02-rdfs-owl-inferencia.md), [05](../temas/05-fibo-e-ontologias-leves.md) | 1 |
| 5 | Notícias + léxico | [10](../temas/10-sentimento-lexico-noticias.md) | 2 |
| 6 | Federação | [07](../temas/07-wikidata-e-federacao.md) | 3 |
| 7 | API + cache | [09](../temas/09-api-rest-jsonld-e-cache-redis.md) | 4 |
| 8–9 | Front + benchmark | [11](../temas/11-metodologia-de-benchmark.md) | 5 |

## Exercício
Escolha **outro** número (ex.: Lucro Líquido da WEG no 2T25) e escreva à mão, em papel, os passos 0–8 para ele. Se conseguir, você entendeu o TCC.
