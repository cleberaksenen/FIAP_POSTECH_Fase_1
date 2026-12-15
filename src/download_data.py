"""
FIAP | Pós-Tech — Tech Challenge — Fase 1
Case E-commerce Olist

Módulo responsável pela aquisição automatizada dos dados
originais disponibilizados pela Olist no Kaggle.

Camada de destino: Bronze.
"""

# ============================================================
# 1. Importação das bibliotecas
# ============================================================

from pathlib import Path
import shutil

import kagglehub

from src.config import (
    BRONZE_DIR,
    DATASET_ID,
    DATASET_VERSION,
    DATASET_HANDLE,
    EXPECTED_FILES,
)


# ============================================================
# 2. Validação dos arquivos de origem
# ============================================================

def validate_source_files(dataset_path: Path) -> None:
    """
    Verifica a presença dos arquivos CSV esperados
    no diretório de origem do KaggleHub.
    """

    expected_files = set(EXPECTED_FILES)

    available_files = {
        file.name
        for file in dataset_path.glob("*.csv")
        if file.is_file()
    }

    # Identificação de divergências
    missing_files = expected_files - available_files
    unexpected_files = available_files - expected_files

    if missing_files:
        raise FileNotFoundError(
            f"Arquivos ausentes na origem: {sorted(missing_files)}"
        )

    if unexpected_files:
        raise ValueError(
            f"Arquivos inesperados na origem: {sorted(unexpected_files)}"
        )

    # Identificação de arquivos vazios
    empty_files = [
        filename
        for filename in EXPECTED_FILES
        if (dataset_path / filename).stat().st_size == 0
    ]

    if empty_files:
        raise ValueError(
            f"Arquivos vazios na origem: {empty_files}"
        )

    print("[OK] Arquivos de origem validados.")


# ============================================================
# 3. Aquisição dos dados — Camada Bronze
# ============================================================

def download_data() -> None:
    """
    Realiza a aquisição automatizada do dataset da Olist
    e armazena os arquivos originais na camada Bronze.

    Arquivos existentes são preservados para evitar
    sobrescritas desnecessárias.
    """

    # Garantir a existência do diretório de destino
    BRONZE_DIR.mkdir(parents=True, exist_ok=True)

    # Identificação do processo
    print("=" * 70)
    print("AQUISIÇÃO DOS DADOS — OLIST")
    print("=" * 70)

    print(f"\nDataset: {DATASET_ID}")
    print(f"Versão: {DATASET_VERSION}")
    print("Camada: BRONZE")
    print(f"Destino: {BRONZE_DIR}")

    # Obtenção dos dados
    print("\nObtendo dados do Kaggle...")

    dataset_path = Path(
        kagglehub.dataset_download(DATASET_HANDLE)
    )

    # Validação dos arquivos de referência
    validate_source_files(dataset_path)

    # Contadores de controle
    copied_files = 0
    existing_files = 0

    print("\nProcessando arquivos:\n")

    # Processamento dos arquivos esperados
    for filename in EXPECTED_FILES:

        source = dataset_path / filename
        destination = BRONZE_DIR / filename

        # Preservação dos arquivos existentes
        if destination.exists():

            if not destination.is_file():
                raise ValueError(
                    f"Destino inválido: {filename}"
                )

            if destination.stat().st_size != source.stat().st_size:
                raise ValueError(
                    f"Tamanho divergente na camada Bronze: {filename}"
                )

            print(f"[EXISTENTE] {filename}")

            existing_files += 1
            continue

        # Cópia do arquivo original
        shutil.copy2(source, destination)

        # Identificação do tamanho em MB
        file_size = destination.stat().st_size / 1_000_000

        print(
            f"[COPIADO] {filename} "
            f"({file_size:.4f} MB)"
        )

        copied_files += 1

    # ========================================================
    # Resumo da aquisição
    # ========================================================

    total_size = sum(
        (BRONZE_DIR / filename).stat().st_size
        for filename in EXPECTED_FILES
    )

    print("\n" + "=" * 70)
    print("RESUMO DA AQUISIÇÃO")
    print("=" * 70)

    print(f"Arquivos esperados: {len(EXPECTED_FILES)}")
    print(f"Arquivos copiados: {copied_files}")
    print(f"Arquivos já existentes: {existing_files}")
    print(f"Volume total: {total_size / 1_000_000:.2f} MB")

    print("\n[OK] Aquisição finalizada com sucesso.")


# ============================================================
# 4. Execução do módulo
# ============================================================

if __name__ == "__main__":
    download_data()