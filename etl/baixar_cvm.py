"""Download e extração controlada dos arquivos oficiais ITR/DFP da CVM (2024-2025).

Funcionalidades:
- Baixa os 4 ZIPs definidos na decisão D2 (ITR/DFP 2024 e 2025) para data/raw/cvm/.
- Reutiliza ZIP já existente se válido (a menos que --force seja especificado).
- Extrai apenas BPA_con, BPP_con e DRE_con para data/raw/cvm/extracted/.
- Registra data/hora UTC, URL, cabeçalhos HTTP, tamanho e SHA-256 em manifesto_cvm.json.

Uso:
    python -m etl.baixar_cvm
    python -m etl.baixar_cvm --force
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List

import requests

from etl.config import (
    CVM_ARCHIVES,
    CVM_DEMONSTRATIVOS,
    DATA_RAW_CVM_DIR,
    DATA_RAW_CVM_EXTRACTED_DIR,
    USER_AGENT,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("etl.baixar_cvm")


def sha256_file(path: Path, chunk_size: int = 1024 * 1024) -> str:
    """Calcula o hash SHA-256 hexadecimal de um arquivo em streaming."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
    return digest.hexdigest()


def is_valid_zip(path: Path) -> bool:
    """Verifica se o arquivo existe e pode ser aberto como ZIP íntegro."""
    if not path.is_file() or path.stat().st_size == 0:
        return False
    try:
        with zipfile.ZipFile(path, "r") as zf:
            return zf.testzip() is None
    except zipfile.BadZipFile:
        return False


def download_zip(url: str, dest: Path, force: bool = False) -> Dict[str, object]:
    """Baixa um arquivo ZIP da CVM com gravação atômica (.part) e retorna metadados."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    reused = False
    http_status = None
    last_modified = None
    etag = None

    if not force and is_valid_zip(dest):
        reused = True
        logger.info("Reutilizando ZIP íntegro já presente em disco: %s", dest.name)
    else:
        logger.info("Baixando %s -> %s", url, dest)
        tmp_dest = dest.with_suffix(dest.suffix + ".part")
        with requests.get(
            url,
            headers={"User-Agent": USER_AGENT},
            stream=True,
            timeout=120,
        ) as resp:
            resp.raise_for_status()
            http_status = resp.status_code
            last_modified = resp.headers.get("Last-Modified")
            etag = resp.headers.get("ETag")
            with tmp_dest.open("wb") as out_fh:
                for chunk in resp.iter_content(chunk_size=1024 * 256):
                    if chunk:
                        out_fh.write(chunk)
        tmp_dest.replace(dest)
        if not is_valid_zip(dest):
            raise RuntimeError(f"Arquivo baixado está corrompido: {dest}")
        logger.info("Download concluído: %s (%d bytes)", dest.name, dest.stat().st_size)

    return {
        "filename": dest.name,
        "url": url,
        "reused_local": reused,
        "http_status": http_status,
        "last_modified": last_modified,
        "etag": etag,
        "size_bytes": dest.stat().st_size,
        "sha256": sha256_file(dest),
        "verified_at_utc": datetime.now(timezone.utc).isoformat(),
    }


def extract_selected_csvs(zip_path: Path, dest_dir: Path) -> List[Dict[str, object]]:
    """Extrai apenas BPA_con, BPP_con e DRE_con de um ZIP da CVM."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    extracted_records: List[Dict[str, object]] = []

    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in sorted(zf.namelist()):
            if not member.lower().endswith(".csv"):
                continue
            if not any(f"_{dem}_" in member for dem in CVM_DEMONSTRATIVOS):
                continue

            out_path = dest_dir / Path(member).name
            with zf.open(member, "r") as src, out_path.open("wb") as dst:
                dst.write(src.read())

            rec = {
                "csv_name": out_path.name,
                "source_zip": zip_path.name,
                "size_bytes": out_path.stat().st_size,
                "sha256": sha256_file(out_path),
            }
            extracted_records.append(rec)
            logger.info("Extraído %s (%d bytes)", out_path.name, rec["size_bytes"])

    if len(extracted_records) != len(CVM_DEMONSTRATIVOS):
        raise RuntimeError(
            f"Esperados {len(CVM_DEMONSTRATIVOS)} CSVs consolidados em {zip_path.name}, "
            f"encontrados {len(extracted_records)}"
        )

    return extracted_records


def run(force: bool = False) -> Path:
    """Executa download + extração dos 4 ZIPs e grava manifesto_cvm.json."""
    DATA_RAW_CVM_DIR.mkdir(parents=True, exist_ok=True)
    DATA_RAW_CVM_EXTRACTED_DIR.mkdir(parents=True, exist_ok=True)

    manifest: Dict[str, object] = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "source_portal": "https://dados.cvm.gov.br/dataset/cia_aberta-doc-itr",
        "archives": [],
        "extracted_csvs": [],
    }

    archives_list: List[Dict[str, object]] = []
    csvs_list: List[Dict[str, object]] = []

    for item in CVM_ARCHIVES:
        zip_path = DATA_RAW_CVM_DIR / str(item["filename"])
        meta = download_zip(str(item["url"]), zip_path, force=force)
        meta["doc"] = item["doc"]
        meta["ano"] = item["ano"]
        archives_list.append(meta)
        csvs_list.extend(extract_selected_csvs(zip_path, DATA_RAW_CVM_EXTRACTED_DIR))

    manifest["archives"] = archives_list
    manifest["extracted_csvs"] = csvs_list

    manifest_path = DATA_RAW_CVM_DIR / "manifesto_cvm.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("Manifesto gravado em %s", manifest_path)
    return manifest_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Baixa e extrai ZIPs ITR/DFP da CVM (2024-2025).")
    parser.add_argument(
        "--force",
        action="store_true",
        help="Força novo download mesmo se o ZIP já existir localmente.",
    )
    args = parser.parse_args()
    run(force=args.force)


if __name__ == "__main__":
    main()
