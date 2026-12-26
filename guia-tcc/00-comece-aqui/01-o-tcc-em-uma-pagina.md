# 01 · O TCC em uma página

## A ideia em uma frase
> Construir um **grafo de conhecimento (RDF)** de dados financeiros de 5 empresas da B3 — juntando **balanços da CVM**, **notícias** e **dados da Wikidata** — e **medir** o que custa e o que ganha ao consumir esse grafo (a) direto via SPARQL ou (b) por uma API REST com cache Redis, usando como "cliente de teste" um protótipo estilo **NeurInvest**.

## Em linguagem de gente

Imagine que você quer saber: *"qual a dívida bruta da Petrobras no 3º tri de 2025, o que saiu de notícia sobre dívida da Petrobras, e onde fica a sede dela?"*

Hoje essa resposta está espalhada em **três mundos que não conversam**:

| Mundo | Formato | Problema |
| :-- | :-- | :-- |
| Balanços (CVM) | CSVs gigantes, códigos de conta (`2.01.04`) | Cada tipo de empresa usa contas diferentes (banco ≠ indústria) |
| Notícias | Texto solto (RSS) | Sem estrutura, sem ligação com os números |
| Dados da empresa (sede, CEO) | Wikidata | Outro sistema, outro vocabulário |

O TCC mostra que, se você descrever tudo no **mesmo modelo (RDF)**, com **vocabulário compartilhado (ontologia)**, uma única consulta (**SPARQL**) consegue juntar os três mundos. Depois, o TCC faz a pergunta de engenharia: *"isso é rápido o suficiente para um app? vale colocar uma API e um cache na frente?"* — e responde **com medições**, não com opinião.

## Pergunta de pesquisa (sugestão de redação)
> *Qual é o custo (latência, complexidade de consumo) e o benefício (expressividade, integração, inferência) de consumir um grafo RDF financeiro integrado (CVM + notícias + Wikidata) diretamente via SPARQL em comparação com o consumo por uma API REST/JSON-LD com cache Redis, no contexto de uma aplicação de análise de ativos?*

## Objetivos
**Geral:** projetar, implementar e avaliar um serviço de dados financeiros em RDF consumido por um protótipo de aplicação de investimentos.

**Específicos** (cada um vira uma seção da monografia):
1. Modelar uma ontologia leve que reutilize FIBO e Schema.org.
2. Construir um pipeline ETL que transforme ITR/DFP da CVM e notícias RSS em RDF.
3. Demonstrar **inferência OWL** (Dívida Bruta inferida), **agregação**, **property paths** e **federação com a Wikidata** via 4 queries SPARQL.
4. Expor os dados por API REST/JSON-LD com cache Redis e *Cool URIs* (HTTP 303).
5. Comparar empiricamente SPARQL direto × API sem cache × API com cache.

## Hipóteses (para o benchmark ter propósito)
| # | Hipótese | Como o benchmark confirma/refuta |
| :-- | :-- | :-- |
| H1 | A API com cache terá p95 muito menor que o SPARQL direto em consultas repetidas | Cenário (c) vs (a) |
| H2 | A API **sem** cache adiciona overhead sobre o SPARQL direto (salto de rede + serialização) | Cenário (b) vs (a) |
| H3 | Consultas federadas (Wikidata) têm alta variabilidade; o cache a mascara | Rodada Q4 espaçada |
| H4 | A inferência OWL simplifica a query (menos filtros de conta), sem custo proibitivo | Comparar Q1 com vs. sem inferência (ideia extra) |

> Hipótese refutada **também é resultado válido** em TCC. Não torça o experimento para dar certo.

## Contribuições (o que a banca vai achar de valor)
- Um **modelo de dados aberto** que harmoniza planos de contas de bancos e indústrias.
- Um **pipeline reprodutível** (`docker compose up`).
- **Números reais** sobre o trade-off SPARQL direto × REST+cache.
- Um **protótipo** que mostra o uso prático.

## O que o TCC **não** é (importante para a defesa)
- ❌ Não é um sistema de IA/recomendação. O NeurInvest comercial promete IA; **seu TCC constrói a base de dados semântica** que um módulo de IA consumiria no futuro.
- ❌ Não é análise de investimentos (não diz "compre/venda").
- ❌ Não é um estudo de NLP. O sentimento é um **léxico simples e determinístico**, de propósito.
- ❌ Não é uma comparação RDF × SQL (isso seria um *bônus*, ver [ideias](../extras/ideias-de-expansao.md)).

## Os 4 blocos do sistema

```mermaid
flowchart LR
    subgraph Fontes
        CVM[CSVs CVM<br/>ITR/DFP]
        RSS[Google News RSS]
        WD[Wikidata]
    end
    subgraph Modulo1[Módulo 1 · Produtor semântico]
        ETL[ETL Python<br/>Pandas + RDFLib]
        FUS[(Apache Jena Fuseki<br/>TDB2 + OWL)]
    end
    subgraph Modulo2[Módulo 2 · NeurInvest consumidor]
        API[FastAPI]
        RED[(Redis)]
        WEB[Next.js<br/>Tela 1 e Tela 2]
    end
    CVM --> ETL
    RSS --> ETL
    ETL -->|Turtle / Named Graphs| FUS
    WD -. SERVICE federado .-> FUS
    FUS --> API
    API <--> RED
    API -->|Modo A: REST/JSON-LD| WEB
    FUS -->|Modo B: SPARQL direto| WEB
```

- **Modo A (dashboard):** navegador → API → (Redis) → Fuseki. Estável, rápido, simples para o cliente.
- **Modo B (explorador de grafo):** navegador → Fuseki direto. Flexível, mas mais lento e mais difícil para o cliente.

A diferença **entre A e B** é o coração científico do trabalho.

## Teste de entendimento (responda sem olhar)
1. Qual é a pergunta de pesquisa em uma frase?
2. Por que o TCC tem um "Modo A" e um "Modo B"?
3. Por que NÃO há IA no projeto, e como você justifica isso na banca?
4. Cite 3 coisas que o RDF permite aqui e que um CSV não permitiria.

Se travou em alguma, releia o trecho correspondente antes de seguir.
