"""
FIAP | Pós-Tech — Tech Challenge — Fase 1
Case E-commerce Olist

Módulo responsável pela transformação dos dados da camada
Bronze para a camada Silver da arquitetura Medalhão.

Implementa regras de tratamento, padronização, validação
e armazenamento dos dados em formato Parquet.
"""

import pandas as pd
import numpy as np

from tempfile import TemporaryDirectory
import pyarrow.parquet as pq

from src.config import (
    BRONZE_DIR,
    SILVER_DIR,
    EXPECTED_FILES,
    DEFAULT_ENCODING,
    SILVER_FORMAT,
    PARQUET_COMPRESSION,
    DATASET_VERSION
)


# ============================================================
# 1. Configuração dos tipos de dados
# ============================================================

STRING_COLUMNS = {
    "customer_id",
    "customer_unique_id",
    "order_id",
    "product_id",
    "seller_id",
    "review_id",
    "customer_zip_code_prefix",
    "seller_zip_code_prefix",
    "geolocation_zip_code_prefix"
}


# ============================================================
# 2. Identificação das tabelas
# ============================================================

def get_table_name(filename: str) -> str:
    """Obtém o nome padronizado da tabela."""

    return (
        filename
        .removeprefix("olist_")
        .removesuffix(".csv")
        .removesuffix("_dataset")
    )


# ============================================================
# 3. Carregamento da camada Bronze
# ============================================================

def load_bronze() -> dict[str, pd.DataFrame]:
    """
    Carrega os arquivos CSV da camada Bronze.

    Preserva identificadores e prefixos de CEP como texto,
    evitando a perda de zeros à esquerda.
    """

    tables = {}

    if not BRONZE_DIR.is_dir():
        raise FileNotFoundError(
            f"Diretório Bronze não encontrado: {BRONZE_DIR}"
        )

    print("=" * 70)
    print("CARREGAMENTO DOS DADOS — CAMADA BRONZE")
    print("=" * 70)

    print(f"\nVersão do dataset: {DATASET_VERSION}")
    print(f"Arquivos esperados: {len(EXPECTED_FILES)}\n")

    for filename in EXPECTED_FILES:

        filepath = BRONZE_DIR / filename

        if not filepath.is_file():
            raise FileNotFoundError(
                f"Arquivo obrigatório não encontrado: {filename}"
            )

        if filepath.stat().st_size == 0:
            raise ValueError(
                f"Arquivo vazio: {filename}"
            )

        table_name = get_table_name(filename)

        # Identificação das colunas existentes
        columns = pd.read_csv(
            filepath,
            encoding=DEFAULT_ENCODING,
            nrows=0
        ).columns

        # Definição dos tipos de dados
        dtype_mapping = {
            column: "string"
            for column in columns
            if column in STRING_COLUMNS
        }

        # Carregamento dos dados originais
        df = pd.read_csv(
            filepath,
            encoding=DEFAULT_ENCODING,
            dtype=dtype_mapping,
            keep_default_na=False,
            na_values=[""],
            low_memory=False
        )

        if df.empty:
            raise ValueError(
                f"Tabela sem registros: {table_name}"
            )

        tables[table_name] = df

        print(
            f"[OK] {table_name:<35} | "
            f"{len(df):>10,} registros | "
            f"{df.shape[1]:>2} colunas"
        )

    total_records = sum(len(df) for df in tables.values())
    total_columns = sum(df.shape[1] for df in tables.values())

    print("\n" + "=" * 70)
    print(f"Tabelas carregadas: {len(tables)}")
    print(f"Total de registros: {total_records:,}")
    print(f"Total de atributos: {total_columns}")

    print("\n[OK] Carregamento concluído com sucesso.")

    return tables

# ============================================================
# 4. Funções auxiliares de padronização
# ============================================================

def standardize_text(series: pd.Series) -> pd.Series:
    """Padroniza espaços e converte textos para minúsculas."""

    return (
        series.astype("string")
        .str.strip()
        .str.lower()
        .str.replace(r"\s+", " ", regex=True)
        .replace("", pd.NA)
    )


def standardize_zip_code(series: pd.Series) -> pd.Series:
    """Padroniza prefixos de CEP com cinco caracteres."""

    values = series.astype("string").str.strip()

    invalid = values.notna() & ~values.str.fullmatch(r"\d{1,5}")

    if invalid.any():
        raise ValueError(
            f"Prefixos de CEP inválidos: {invalid.sum()}"
        )

    return values.str.zfill(5)


def convert_dates(
    df: pd.DataFrame,
    columns: list[str]
) -> pd.DataFrame:
    """Converte atributos temporais para datetime."""

    for column in columns:

        df[column] = pd.to_datetime(
            df[column],
            errors="raise"
        )

    return df


# ============================================================
# 5. Tratamento de clientes e vendedores
# ============================================================

def transform_locations(
    df: pd.DataFrame,
    prefix: str
) -> pd.DataFrame:
    """Padroniza informações cadastrais de localização."""

    df = df.copy()

    zip_column = f"{prefix}_zip_code_prefix"
    city_column = f"{prefix}_city"
    state_column = f"{prefix}_state"

    df[zip_column] = standardize_zip_code(df[zip_column])

    df[city_column] = standardize_text(df[city_column])

    df[state_column] = (
        df[state_column]
        .astype("string")
        .str.strip()
        .str.upper()
    )

    return df


# ============================================================
# 6. Tratamento da geolocalização
# ============================================================

def transform_geolocation(
    df: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Remove duplicidades integrais e consolida uma referência
    geográfica por prefixo de CEP.
    """

    df = df.drop_duplicates().copy()

    df = transform_locations(df, "geolocation")

    zip_col = "geolocation_zip_code_prefix"
    state_col = "geolocation_state"

    # Frequência das UFs por prefixo
    state_frequency = (
        df.groupby([zip_col, state_col])
        .size()
        .reset_index(name="total_registros")
        .sort_values(
            [zip_col, "total_registros", state_col],
            ascending=[True, False, True]
        )
    )

    # Identificação da UF predominante
    dominant_state = (
        state_frequency
        .drop_duplicates(subset=[zip_col])
        [[zip_col, state_col]]
    )

    # Quantidade de UFs por prefixo
    state_count = (
        df.groupby(zip_col)[state_col]
        .nunique()
        .rename("total_ufs")
        .reset_index()
    )

    # Seleção das coordenadas da UF predominante
    reference = df.merge(
        dominant_state,
        on=[zip_col, state_col],
        how="inner",
        validate="many_to_one"
    )

    # Consolidação das coordenadas pela mediana
    consolidated = (
        reference
        .groupby([zip_col, state_col], as_index=False)
        .agg(
            geolocation_lat=("geolocation_lat", "median"),
            geolocation_lng=("geolocation_lng", "median"),
            total_referencias=("geolocation_lat", "size")
        )
    )

    consolidated = consolidated.merge(
        state_count,
        on=zip_col,
        how="left",
        validate="one_to_one"
    )

    consolidated["flag_multiple_states"] = (
        consolidated["total_ufs"] > 1
    )

    return df.reset_index(drop=True), consolidated


# ============================================================
# 7. Tratamento dos pedidos
# ============================================================

def transform_orders(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza pedidos e identifica inconsistências temporais."""

    df = df.copy()

    date_columns = [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date"
    ]

    df = convert_dates(df, date_columns)

    df["order_status"] = standardize_text(df["order_status"])

    df["flag_shipping_before_purchase"] = (
        df["order_delivered_carrier_date"]
        < df["order_purchase_timestamp"]
    )

    df["flag_shipping_before_approval"] = (
        df["order_delivered_carrier_date"]
        < df["order_approved_at"]
    )

    df["flag_delivery_before_shipping"] = (
        df["order_delivered_customer_date"]
        < df["order_delivered_carrier_date"]
    )

    df["flag_delivered_without_date"] = (
        df["order_status"].eq("delivered")
        & df["order_delivered_customer_date"].isna()
    )

    df["flag_canceled_with_delivery"] = (
        df["order_status"].eq("canceled")
        & df["order_delivered_customer_date"].notna()
    )

    return df


# ============================================================
# 8. Tratamento dos itens dos pedidos
# ============================================================

def transform_order_items(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza datas e valida valores financeiros."""

    df = df.copy()

    df = convert_dates(df, ["shipping_limit_date"])

    df["flag_invalid_price"] = df["price"] <= 0

    df["flag_negative_freight"] = df["freight_value"] < 0

    return df


# ============================================================
# 9. Tratamento dos pagamentos
# ============================================================

def transform_payments(df: pd.DataFrame) -> pd.DataFrame:
    """Identifica ocorrências financeiras atípicas."""

    df = df.copy()

    df["payment_type"] = standardize_text(df["payment_type"])

    df["flag_zero_payment"] = df["payment_value"] == 0

    df["flag_negative_payment"] = df["payment_value"] < 0

    df["flag_invalid_installments"] = (
        df["payment_installments"] <= 0
    )

    df["flag_undefined_payment_type"] = (
        df["payment_type"].eq("not_defined")
    )

    return df


# ============================================================
# 10. Tratamento das avaliações
# ============================================================

def transform_reviews(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza avaliações e preserva seus relacionamentos."""

    df = df.copy()

    df = convert_dates(
        df,
        [
            "review_creation_date",
            "review_answer_timestamp"
        ]
    )

    for column in [
        "review_comment_title",
        "review_comment_message"
    ]:

        df[column] = (
            df[column]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

    df["has_review_title"] = (
        df["review_comment_title"].notna()
    )

    df["has_review_comment"] = (
        df["review_comment_message"].notna()
    )

    df["flag_invalid_score"] = (
        ~df["review_score"].isin([1, 2, 3, 4, 5])
    )

    return df


# ============================================================
# 11. Tratamento dos produtos
# ============================================================

def transform_products(
    df: pd.DataFrame,
    translation: pd.DataFrame
) -> pd.DataFrame:
    """Padroniza os atributos cadastrais e físicos."""

    df = df.copy()

    # Correção dos nomes de atributos na origem
    df = df.rename(columns={
        "product_name_lenght": "product_name_length",
        "product_description_lenght": "product_description_length"
    })

    df["product_category_name"] = standardize_text(
        df["product_category_name"]
    )

    integer_columns = [
        "product_name_length",
        "product_description_length",
        "product_photos_qty"
    ]

    for column in integer_columns:

        df[column] = df[column].astype("Int64")

    physical_columns = [
        "product_weight_g",
        "product_length_cm",
        "product_height_cm",
        "product_width_cm"
    ]

    df["flag_missing_category"] = (
        df["product_category_name"].isna()
    )

    df["flag_missing_translation"] = (
        df["product_category_name"].notna()
        & ~df["product_category_name"].isin(
            translation["product_category_name"]
        )
    )

    df["flag_missing_physical_data"] = (
        df[physical_columns].isna().any(axis=1)
    )

    df["flag_invalid_weight"] = (
        df["product_weight_g"] <= 0
    )

    return df


# ============================================================
# 12. Tratamento das traduções
# ============================================================

def transform_translation(df: pd.DataFrame) -> pd.DataFrame:
    """Padroniza as categorias em português e inglês."""

    df = df.copy()

    for column in [
        "product_category_name",
        "product_category_name_english"
    ]:

        df[column] = standardize_text(df[column])

    return df


# ============================================================
# 13. Orquestração das transformações
# ============================================================

def transform_bronze_to_silver(
    bronze: dict[str, pd.DataFrame]
) -> dict[str, pd.DataFrame]:
    """Executa as transformações da camada Silver."""

    silver = {}

    print("\n" + "=" * 70)
    print("TRANSFORMAÇÃO DOS DADOS — CAMADA SILVER")
    print("=" * 70 + "\n")

    silver["customers"] = transform_locations(
        bronze["customers"], "customer"
    )

    silver["sellers"] = transform_locations(
        bronze["sellers"], "seller"
    )

    (
        silver["geolocation"],
        silver["geolocation_consolidated"]
    ) = transform_geolocation(bronze["geolocation"])

    silver["orders"] = transform_orders(
        bronze["orders"]
    )

    silver["order_items"] = transform_order_items(
        bronze["order_items"]
    )

    silver["order_payments"] = transform_payments(
        bronze["order_payments"]
    )

    silver["order_reviews"] = transform_reviews(
        bronze["order_reviews"]
    )

    silver["product_category_name_translation"] = (
        transform_translation(
            bronze["product_category_name_translation"]
        )
    )

    silver["products"] = transform_products(
        bronze["products"],
        silver["product_category_name_translation"]
    )

    for name, df in silver.items():

        print(
            f"[OK] {name:<35} | "
            f"{len(df):>10,} registros | "
            f"{df.shape[1]:>2} colunas"
        )

    print("\n" + "=" * 70)
    print(f"Tabelas geradas: {len(silver)}")

    print("\n[OK] Transformações concluídas com sucesso.")

    return silver

# ============================================================
# 14. Validação estrutural da camada Silver
# ============================================================

def validate_silver(
    bronze: dict[str, pd.DataFrame],
    silver: dict[str, pd.DataFrame]
) -> None:
    """Valida registros, chaves e integridade referencial."""

    print("\n" + "=" * 70)
    print("VALIDAÇÃO DA CAMADA SILVER")
    print("=" * 70 + "\n")

    # Validação das tabelas esperadas
    expected_tables = set(bronze) | {"geolocation_consolidated"}

    if set(silver) != expected_tables:
        raise ValueError("Conjunto de tabelas Silver inconsistente.")

    # Reconciliação dos registros
    for name, df in silver.items():

        if name == "geolocation":

            expected = len(
                bronze["geolocation"].drop_duplicates()
            )

        elif name == "geolocation_consolidated":

            expected = silver["geolocation"][
                "geolocation_zip_code_prefix"
            ].nunique()

        else:

            expected = len(bronze[name])

        if len(df) != expected:
            raise ValueError(
                f"{name}: esperados {expected} registros, "
                f"encontrados {len(df)}."
            )

        print(f"[OK] {name:<35} | {len(df):>10,} registros")

    print("\n[OK] Quantidades reconciliadas.")

    # Definição das chaves
    primary_keys = {
        "customers": ["customer_id"],
        "sellers": ["seller_id"],
        "orders": ["order_id"],
        "order_items": ["order_id", "order_item_id"],
        "order_payments": ["order_id", "payment_sequential"],
        "order_reviews": ["review_id", "order_id"],
        "products": ["product_id"],
        "product_category_name_translation": [
            "product_category_name"
        ],
        "geolocation_consolidated": [
            "geolocation_zip_code_prefix"
        ]
    }

    # Validação de unicidade e completude
    for name, keys in primary_keys.items():

        df = silver[name]

        if df[keys].isna().any().any():
            raise ValueError(
                f"Chave incompleta na tabela {name}."
            )

        if df.duplicated(subset=keys).any():
            raise ValueError(
                f"Chave duplicada na tabela {name}."
            )

    print("[OK] Unicidade das chaves validada.")
    print("[OK] Completude das chaves validada.")

    # Integridade referencial transacional
    relationships = [
        ("orders", "customer_id", "customers"),
        ("order_items", "order_id", "orders"),
        ("order_items", "product_id", "products"),
        ("order_items", "seller_id", "sellers"),
        ("order_payments", "order_id", "orders"),
        ("order_reviews", "order_id", "orders")
    ]

    for source, key, target in relationships:

        invalid = ~silver[source][key].isin(
            silver[target][key]
        )

        if invalid.any():
            raise ValueError(
                f"{source}.{key}: "
                f"{invalid.sum()} referências inválidas."
            )

    print("[OK] Integridade referencial transacional validada.")

    # Validação dos prefixos de CEP
    zip_columns = {
        "customers": "customer_zip_code_prefix",
        "sellers": "seller_zip_code_prefix",
        "geolocation": "geolocation_zip_code_prefix",
        "geolocation_consolidated": "geolocation_zip_code_prefix"
    }

    for name, column in zip_columns.items():

        valid = silver[name][column].str.fullmatch(
            r"\d{5}",
            na=False
        )

        if not valid.all():
            raise ValueError(
                f"Prefixos de CEP inválidos em {name}."
            )

    print("[OK] Formatação dos prefixos de CEP validada.")

    print("\n[OK] Validações concluídas com sucesso.")


# ============================================================
# 15. Indicadores de qualidade
# ============================================================

def quality_summary(
    silver: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Consolida os indicadores de qualidade da camada Silver."""

    results = []

    for name, df in silver.items():

        flag_columns = [
            column
            for column in df.columns
            if column.startswith("flag_")
        ]

        for column in flag_columns:

            occurrences = int(df[column].sum())

            results.append({
                "tabela": name,
                "indicador": column,
                "registros": len(df),
                "ocorrencias": occurrences,
                "percentual": round(
                    occurrences / len(df) * 100, 4
                )
            })

    summary = pd.DataFrame(results)

    print("\n" + "=" * 70)
    print("INDICADORES DE QUALIDADE — CAMADA SILVER")
    print("=" * 70 + "\n")

    print(summary.to_string(index=False))

    return summary


# ============================================================
# 16. Exportação e validação dos arquivos Parquet
# ============================================================

def save_silver(
    silver: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """
    Exporta as tabelas em Parquet com compressão Snappy.

    Valida os arquivos temporários antes de substituir
    os arquivos existentes na camada Silver.
    """

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    inventory = []

    print("\n" + "=" * 70)
    print("ARMAZENAMENTO DOS DADOS — CAMADA SILVER")
    print("=" * 70 + "\n")

    with TemporaryDirectory(dir=SILVER_DIR) as temp_dir:

        from pathlib import Path

        temp_path = Path(temp_dir)

        for name, df in silver.items():

            filename = f"{name}.{SILVER_FORMAT}"

            filepath = temp_path / filename

            # Exportação em Parquet
            df.to_parquet(
                filepath,
                engine="pyarrow",
                compression=PARQUET_COMPRESSION,
                index=False
            )

            # Validação dos metadados
            metadata = pq.read_metadata(filepath)

            if metadata.num_rows != len(df):
                raise ValueError(
                    f"Quantidade de registros inválida em {filename}."
                )

            if metadata.num_columns != len(df.columns):
                raise ValueError(
                    f"Quantidade de colunas inválida em {filename}."
                )

            # Validação da compressão
            for group in range(metadata.num_row_groups):

                row_group = metadata.row_group(group)

                for column in range(row_group.num_columns):

                    compression = row_group.column(column).compression

                    if compression.upper() != PARQUET_COMPRESSION.upper():
                        raise ValueError(
                            f"Compressão incorreta em {filename}."
                        )

            # Validação do conteúdo após leitura
            restored = pd.read_parquet(
                filepath,
                engine="pyarrow"
            )

            pd.testing.assert_frame_equal(
                df.reset_index(drop=True),
                restored,
                check_dtype=False,
                check_exact=True
            )

            file_size = filepath.stat().st_size

            inventory.append({
                "arquivo": filename,
                "registros": len(df),
                "colunas": len(df.columns),
                "tamanho_bytes": file_size,
                "tamanho_mb": round(file_size / 1_000_000, 4)
            })

            print(
                f"[OK] {filename:<43} | "
                f"{file_size / 1_000_000:>8.4f} MB"
            )

            del restored

        # Publicação após validação de todos os arquivos
        for item in inventory:

            filename = item["arquivo"]

            (temp_path / filename).replace(
                SILVER_DIR / filename
            )

    df_inventory = pd.DataFrame(inventory)

    print("\n" + "=" * 70)
    print("RESUMO DO ARMAZENAMENTO")
    print("=" * 70)

    print(f"\nDiretório: {SILVER_DIR}")
    print(f"Formato: {SILVER_FORMAT.upper()}")
    print(f"Compressão: {PARQUET_COMPRESSION.upper()}")
    print(f"Arquivos gerados: {len(df_inventory)}")

    print(
        f"Volume total: "
        f"{df_inventory['tamanho_bytes'].sum() / 1_000_000:.2f} MB"
    )

    print("\n[OK] Arquivos Parquet gravados e validados.")

    return df_inventory


# ============================================================
# 17. Execução do pipeline de transformação
# ============================================================

def main() -> None:
    """Executa o pipeline completo da camada Silver."""

    print("=" * 70)
    print("PIPELINE DE TRANSFORMAÇÃO — BRONZE PARA SILVER")
    print("=" * 70)

    # Carregamento
    bronze_tables = load_bronze()

    # Transformação
    silver_tables = transform_bronze_to_silver(bronze_tables)

    # Validação
    validate_silver(bronze_tables, silver_tables)

    # Indicadores de qualidade
    quality_summary(silver_tables)

    # Armazenamento
    save_silver(silver_tables)

    print("\n" + "=" * 70)
    print("[OK] PIPELINE SILVER CONCLUÍDO COM SUCESSO.")
    print("=" * 70)


if __name__ == "__main__":

    main()