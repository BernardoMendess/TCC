# Tema 10 · Classificação léxica de notícias

**Usado em:** Fase 2 (`news_to_rdf.py`). **Referência:** Januário et al. (2022).

## 1. O que você vai fazer (e o que não)
Para cada notícia (título) você vai atribuir:
1. **Conceito/tema:** Dívida, Receita ou Lucro → `tcc:abordaConceito` (palavras-chave).
2. **Sentimento:** Positivo / Neutro / Negativo → `tcc:sentimento` (léxico).

Isso é **classificação baseada em regras/dicionário**: determinística, explicável, reprodutível. **Não** é aprendizado de máquina — e a justificativa é científica (isolar variáveis) e de escopo.

## 2. Léxico: como funciona
Um **dicionário** mapeia palavras a polaridade.

| Palavra | Polaridade |
| :-- | :-- |
| lucro, alta, recorde, dividendos | + |
| prejuízo, queda, calote, rombo, dívida (?) | − |

Algoritmo básico:
1. Normalizar título (minúsculas; **sem stemming**, como indica Januário et al.).
2. Tokenizar.
3. Somar polaridades dos tokens presentes no léxico.
4. `score > 0` → Positivo; `< 0` → Negativo; `0` → Neutro.

### Refinamentos simples (opcionais)
- **Negação:** "não houve prejuízo" (olhe 1–3 tokens antes).
- **Multi-palavra:** "queda de lucro" (bigramas).
- **Termos de domínio:** "dívida" é *neutra* em contabilidade, mas negativa em manchete ("dívida cresce"). Cuidado!

## 3. Léxicos mencionados
| Léxico | Idioma | Nota |
| :-- | :-- | :-- |
| **Loughran–McDonald** | Inglês, financeiro | Padrão-ouro em finanças. Você precisará **traduzir/adaptar** manualmente. |
| **SentiLex-PT** | Português (base **europeia**) | Adjetivos de opinião; confira cobertura em manchetes brasileiras |
| **OpLexicon** | Português **brasileiro** | Alternativa a considerar |
| **LIWC-PT** | PT | Licença |

⚠️ Verifique licença e disponibilidade de cada um. O que importa: seu léxico **final** versionado em `etl/lexico_financeiro.csv` (`termo;polaridade;fonte`) — é artefato citável.

## 4. O que Januário et al. (2022) ensinam (para limitações)
- Modelos supervisionados (Naive Bayes, MLP) ganham de léxico puro.
- Entre léxicos, o **financeiro adaptado** foi o melhor na B3.
- **Sem stemming** funcionou melhor.
- Melhor precisão em notícias **negativas** que em **positivas**.

Na monografia, escreva isso como **limitação consciente**: "optamos por léxico por X, sabendo que Y".

## 5. Classificação de tema (palavras-chave)
Exemplo conceitual:
| Conceito | Palavras-chave (exemplos) |
| :-- | :-- |
| Dívida | dívida, endividamento, debêntures, empréstimo, alavancagem, rating |
| Receita | receita, faturamento, vendas |
| Lucro | lucro, resultado, ebitda, prejuízo, balanço |

- Uma notícia pode ter 0, 1 ou vários temas. Decida a regra (ex.: primeiro encontrado; ou múltiplos `abordaConceito`).
- Notícias sem tema: ou descartar ou marcar `tcc:Outros` (e documentar).

## 6. Coleta RSS (resumo prático)
- URL: `https://news.google.com/rss/search?q=<termo>&hl=pt-BR&gl=BR&ceid=BR:pt-419`.
- `feedparser.parse(url)` → `entries` com `title`, `link`, `published`.
- Termo de busca: use `"Petrobras"` ou `"Petrobras dívida"`. Para 20/empresa, rode por conceito também pode ajudar.
- **Deduplicar** por URL (e opcionalmente por título normalizado).
- Título vem com " - Veículo": separe.
- **Salve o XML bruto** em `data/raw/rss/` com data (reprodutibilidade; o feed muda a cada hora!).
- Respeite `robots`/termos e faça pausa entre requisições.

## 7. Como **avaliar** seu classificador (dá pontos na banca)
1. Selecione **50 manchetes** aleatórias.
2. **Rotule você mesmo** (sentimento e tema) numa planilha — idealmente com um colega para medir concordância.
3. Calcule **acurácia** e matriz de confusão do léxico.
4. Reporte honestamente (ex.: 62%). Mostra rigor, mesmo com resultado modesto.

## 8. Exercícios
1. Colete 20 manchetes da Vale e classifique manualmente.
2. Escreva 30 termos de léxico (15+, 15−) e teste no papel.
3. Ache 3 manchetes onde seu léxico erraria e explique por quê.

## 9. Autoavaliação
1. Por que não usar BERTimbau/LLM? (resposta curta de defesa)
2. Por que "dívida" é uma palavra traiçoeira?
3. O que é stemming e por que evitá-lo aqui?
4. Como você mediria a qualidade do seu classificador?
