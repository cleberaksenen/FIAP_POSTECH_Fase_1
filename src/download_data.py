"""
FIAP | Pós-Tech — Tech Challenge — Fase 1
Case E-commerce Olist

Módulo responsável pela aquisição automatizada dos dados
originais disponibilizados pela Olist no Kaggle.
"""

# ============================================================
# 1. Importação das bibliotecas
# ============================================================

from pathlib import Path
import shutil

import kagglehub


# ============================================================
# 2. Configurações do projeto
# ============================================================

# Identificação da raiz do projeto
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Diretório de armazenamento dos dados originais
RAW_DATA_DIR = PROJECT_ROOT / "data" / "raw"

# Identificador e versão do dataset no Kaggle
DATASET_ID = "olistbr/brazilian-ecommerce"
DATASET_VERSION = 2

# Referência completa para garantir a reprodutibilidade
DATASET_HANDLE = f"{DATASET_ID}/versions/{DATASET_VERSION}"


# ============================================================
# 3. Aquisição dos dados
# ============================================================

def download_data() -> None:
    """
    Realiza o download do dataset da Olist e copia os arquivos
    CSV originais para o diretório data/raw.
    """

    # Garantir a existência do diretório de destino
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)

    print("=" * 70)
    print("AQUISIÇÃO DOS DADOS — OLIST")
    print("=" * 70)

    print(f"\nDataset: {DATASET_ID}")
    print(f"Destino: {RAW_DATA_DIR}")

    # Download do dataset pelo KaggleHub
    print("\nObtendo dados do Kaggle...")

    dataset_path = Path(
        kagglehub.dataset_download(DATASET_HANDLE)
    )

    # Identificação dos arquivos CSV
    csv_files = sorted(dataset_path.glob("*.csv"))

    if not csv_files:
        raise FileNotFoundError(
            "Nenhum arquivo CSV encontrado no dataset."
        )

    # Contadores de controle
    copied_files = 0
    existing_files = 0

    print("\nProcessando arquivos:\n")

    # Cópia dos arquivos originais
    for file in csv_files:

        destination = RAW_DATA_DIR / file.name

        if destination.exists():
            print(f"[EXISTENTE] {file.name}")
            existing_files += 1
            continue

        shutil.copy2(file, destination)

        file_size = destination.stat().st_size / (1024 ** 2)

        print(
            f"[COPIADO] {file.name} "
            f"({file_size:.2f} MB)"
        )

        copied_files += 1

    # Resumo da aquisição
    print("\n" + "=" * 70)
    print("RESUMO DA AQUISIÇÃO")
    print("=" * 70)

    print(f"Arquivos encontrados: {len(csv_files)}")
    print(f"Arquivos copiados: {copied_files}")
    print(f"Arquivos já existentes: {existing_files}")

    print(f"\nDataset: {DATASET_ID}")
    print(f"Versão: {DATASET_VERSION}")
    print(f"Destino: {RAW_DATA_DIR}")

    print("\nAquisição finalizada com sucesso.")


# ============================================================
# 4. Execução do script
# ============================================================

if __name__ == "__main__":
    download_data()