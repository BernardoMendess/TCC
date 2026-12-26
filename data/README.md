# Dados Brutos (`data/`)

Esta pasta armazena os dados brutos baixados das fontes externas em `data/raw/` (ignorado pelo Git via `.gitignore` para não inflar o repositório):

- `data/raw/cvm/`: arquivos ZIP originais de ITR e DFP baixados de `https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/{ITR|DFP}/DADOS/` (ex.: `itr_cia_aberta_2024.zip`, `dfp_cia_aberta_2024.zip`, `itr_cia_aberta_2025.zip`, `dfp_cia_aberta_2025.zip`).
- `data/raw/rss/`: arquivos XML brutos datados coletados via RSS do Google News.

Os hashes SHA-256 e as datas de coleta são registrados em `docs/evidencias/` e nos metadados do pipeline ETL para garantir reprodutibilidade.
