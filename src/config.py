"""
FIAP | Pós-Tech — Tech Challenge — Fase 1
Case E-commerce Olist

Módulo central de configurações do projeto.

Responsável pela definição dos diretórios, das camadas
da arquitetura Medalhão e dos parâmetros de aquisição
dos dados.
"""

from pathlib import Path


# ============================================================
# 1. Diretório raiz do projeto
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[1]


# ============================================================
# 2. Arquitetura Medalhão
# ============================================================

DATA_DIR = PROJECT_ROOT / "data"

# Bronze: dados originais
BRONZE_DIR = DATA_DIR / "bronze"

# Silver: dados tratados e padronizados
SILVER_DIR = DATA_DIR / "silver"

# Gold: dados analíticos e indicadores de negócio
GOLD_DIR = DATA_DIR / "gold"


# ============================================================
# 3. Diretórios auxiliares
# ============================================================

SRC_DIR = PROJECT_ROOT / "src"

NOTEBOOKS_DIR = PROJECT_ROOT / "notebooks"

DOCS_DIR = PROJECT_ROOT / "docs"

REPORTS_DIR = PROJECT_ROOT / "reports"

FIGURES_DIR = REPORTS_DIR / "figures"

PRESENTATION_DIR = REPORTS_DIR / "presentation"


# ============================================================
# 4. Configurações do dataset
# ============================================================

DATASET_ID = "olistbr/brazilian-ecommerce"

DATASET_VERSION = 2

DATASET_HANDLE = f"{DATASET_ID}/versions/{DATASET_VERSION}"


# ============================================================
# 5. Arquivos esperados na camada Bronze
# ============================================================

EXPECTED_FILES = (
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv"
)


# ============================================================
# 6. Parâmetros de armazenamento
# ============================================================

BRONZE_FORMAT = "csv"

SILVER_FORMAT = "parquet"

GOLD_FORMAT = "parquet"

PARQUET_COMPRESSION = "snappy"

DEFAULT_ENCODING = "utf-8"


# ============================================================
# 7. Validação das configurações
# ============================================================

if __name__ == "__main__":

    print("=" * 70)
    print("CONFIGURAÇÕES DO PROJETO — FIAP | OLIST")
    print("=" * 70)

    print(f"\nRaiz do projeto: {PROJECT_ROOT}")

    print("\nARQUITETURA MEDALHÃO")

    directories = {
        "Bronze": BRONZE_DIR,
        "Silver": SILVER_DIR,
        "Gold": GOLD_DIR
    }

    for layer, directory in directories.items():

        status = "OK" if directory.is_dir() else "AUSENTE"

        print(f"[{status}] {layer:<10} | {directory}")

    print("\nCONFIGURAÇÕES DO DATASET")

    print(f"Dataset: {DATASET_ID}")
    print(f"Versão: {DATASET_VERSION}")
    print(f"Referência: {DATASET_HANDLE}")
    print(f"Arquivos esperados: {len(EXPECTED_FILES)}")

    print("\nFORMATOS DE ARMAZENAMENTO")

    print(f"Bronze: {BRONZE_FORMAT.upper()}")
    print(f"Silver: {SILVER_FORMAT.upper()}")
    print(f"Gold: {GOLD_FORMAT.upper()}")
    print(f"Compressão Parquet: {PARQUET_COMPRESSION}")

    print("\n" + "=" * 70)