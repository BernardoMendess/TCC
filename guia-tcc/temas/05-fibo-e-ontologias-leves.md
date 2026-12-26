# Tema 05 · FIBO e ontologias leves

**Usado em:** Fase 1. **Referências:** Bennett (2013); Roman et al. (2022, euBusinessGraph); Hogan et al. (2021).

## 1. O que é uma ontologia (sem jargão)
Um **vocabulário combinado**: lista das *coisas* (classes), das *relações* (propriedades) e das *regras* entre elas, num formato que máquinas entendem. É o "dicionário + gramática" do seu grafo.

Ex.: define-se que existe a classe `DebtInstrument`, que `ShortTermDebt` é um tipo dela, e que `valorMonetario` liga lançamento a número.

## 2. FIBO — Financial Industry Business Ontology
- Mantida pelo **EDM Council**; ontologia **enorme e modular** do setor financeiro (entidades legais, instrumentos, derivativos, contabilidade...).
- Cada módulo tem **seu próprio namespace** (não há um `fibo:` único).
- Vantagem: padrão reconhecido, vocabulário rico.
- Desvantagem: **pesada** (dezenas/centenas de arquivos, axiomas densos) e **não tem todas as classes** que você quer (ex.: "Receita Líquida" como classe pronta).

### Módulos que você usa (confirme IRIs no visualizador FIBO!)
| Conceito | Módulo (prefixo sugerido) |
| :-- | :-- |
| `DebtInstrument` | `FBC/FinancialInstruments/FinancialInstruments/` (`fibo-fbc-fi-fi:`) |
| Empresa de capital aberto / `StockCorporation` | `BE/LegalEntities/CorporateBodies/` (`fibo-be-le-cb:`) |
| `Income`, `ShareholdersEquity` | `FND/Accounting/AccountingEquity/` (`fibo-fnd-acc-aeq:`) |

⚠️ **Regra de ouro:** nunca invente uma IRI "que parece FIBO". Abra `https://spec.edmcouncil.org/fibo/ontology/` (e o visualizador) e **copie** a IRI. Se o termo não existe, declare no `tcc:` e alinhe com `rdfs:subClassOf`.

## 3. Ontologia leve (*lightweight ontology*)
Em vez de importar a FIBO inteira (`owl:imports`), você:
1. **Reutiliza IRIs** pontuais da FIBO e do Schema.org;
2. **Declara só o necessário** no namespace local `tcc:`;
3. **Alinha** com `rdfs:subClassOf` / `owl:equivalentClass`.

Justificativas de defesa:
- **Desempenho:** reasoner em memória com milhares de axiomas FIBO seria caro.
- **Simplicidade para o cliente web.**
- **Precedente:** euBusinessGraph (Roman et al., 2022) fez o mesmo para dados de empresas.
- **Interoperabilidade preservada** pelos alinhamentos.

## 4. Seu vocabulário fechado: 6 classes e 8 propriedades (o que o roteiro define)

**Classes** (6): reveja contagem — o roteiro lista
1. `fibo-be-le-cb:StockCorporation` (ou publicly held company) — empresa
2. `fibo-fbc-fi-fi:DebtInstrument` — dívida (reuso)
3. `schema:NewsArticle` — notícia (reuso)
4. `tcc:FinancialStatementItem` — item de demonstrativo
5. `tcc:ShortTermDebt`, `tcc:LongTermDebt`, `tcc:Revenue`, `tcc:NetIncome` — contas

> ⚠️ A contagem "6 classes" é aproximada (reusadas + locais). **Fixe a lista** e use exatamente o mesmo número em toda a monografia. Sugestão: "6 classes locais/centrais + reusadas".

**Propriedades** (8): `schema:name`, `schema:url`, `schema:datePublished`, `schema:about`, `tcc:valorMonetario`, `tcc:codigoContaCVM`, `tcc:abordaConceito`, `owl:sameAs`.
**Auxiliares:** `tcc:periodoReferencia`, `tcc:sentimento`, `tcc:subContaDe`. (E provavelmente uma ligação lançamento→empresa, ex.: `tcc:daEmpresa` — *o roteiro não a lista; você precisa dela*. Registre-a.)

## 5. Alinhamento (exemplo)
```turtle
tcc:ShortTermDebt  rdfs:subClassOf fibo-fbc-fi-fi:DebtInstrument , tcc:FinancialStatementItem .
tcc:LongTermDebt   rdfs:subClassOf fibo-fbc-fi-fi:DebtInstrument , tcc:FinancialStatementItem .
tcc:NetIncome      rdfs:subClassOf fibo-fnd-acc-aeq:Income , tcc:FinancialStatementItem .
tcc:Revenue        rdfs:subClassOf tcc:FinancialStatementItem .
```
(Você escreve; isto é só o formato.)

## 6. Como desenhar a sua ontologia (método simples)
1. **Perguntas de competência:** liste as perguntas que o grafo deve responder (ex.: "qual a dívida bruta da empresa X no trimestre Y?"). Elas são os requisitos. As 4 queries já são perguntas de competência.
2. **Reuse:** procure termos em FIBO, Schema.org, Dublin Core, W3C Org.
3. **Declare** o que faltou.
4. **Documente** (`rdfs:label`, `rdfs:comment` em PT).
5. **Teste** com dados mínimos e as queries.
6. **Visualize** (Protégé ou WebVOWL) para a figura da monografia.

## 7. Ferramentas
- **Protégé** (editor de ontologias, gratuito): ótimo para visualizar e checar.
- **WebVOWL**: gera diagrama a partir do `.ttl`.
- **FIBO Viewer**: navegar classes e copiar IRIs.

## 8. Autoavaliação
1. Por que não importar a FIBO inteira?
2. O que significa alinhar `tcc:NetIncome` com `fibo-fnd-acc-aeq:Income`?
3. O que são perguntas de competência?
4. Por que cada módulo FIBO tem seu namespace?

## 9. Leitura
Bennett (2013) completo (curto); euBusinessGraph (seções de metodologia); documentação FIBO (README + estrutura de módulos).
