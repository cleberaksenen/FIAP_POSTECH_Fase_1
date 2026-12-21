"""FIAP | Olist — Etapas 1 a 4 da Gold. Execute na raiz com python -m src.build_gold."""

from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

import pyarrow.parquet as pq

import pandas as pd

from src.config import (DATASET_VERSION, SILVER_DIR, SILVER_FORMAT,
                        GOLD_DIR, GOLD_FORMAT, PARQUET_COMPRESSION)


# Contagens da Silver validada no notebook 03, específicas da versão 2.
ROWS_V2 = {
    "orders": 99441,
    "customers": 99441,
    "order_items": 112650,
    "order_payments": 103886,
    "order_reviews": 99224,
    "products": 32951,
    "sellers": 3095,
    "product_category_name_translation": 71,
    "geolocation_consolidated": 19015,
    "geolocation": 738332,
}

# A geolocalização detalhada possui múltiplas linhas por CEP.
# Conferimos seu inventário, mas não a usamos nas junções por prefixo.
KEYS = {
    "orders": ["order_id"],
    "customers": ["customer_id"],
    "order_items": ["order_id", "order_item_id"],
    "order_payments": ["order_id", "payment_sequential"],
    "order_reviews": ["review_id", "order_id"],
    "products": ["product_id"],
    "sellers": ["seller_id"],
    "product_category_name_translation": ["product_category_name"],
    "geolocation_consolidated": ["geolocation_zip_code_prefix"],
}

DATES = {
    "orders": [
        "order_purchase_timestamp", "order_approved_at",
        "order_delivered_carrier_date", "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "order_items": ["shipping_limit_date"],
    "order_reviews": ["review_answer_timestamp", "review_creation_date"],
}

NUMERIC = {
    "order_items": ["price", "freight_value"],
    "order_payments": ["payment_value"],
    "order_reviews": ["review_score"],
    "geolocation_consolidated": ["geolocation_lat", "geolocation_lng"],
}

EXTRA = {
    "orders": ["customer_id", "order_status"],
    "customers": ["customer_unique_id", "customer_state", "customer_zip_code_prefix"],
    "order_items": ["product_id", "seller_id"],
    "order_payments": ["payment_type", "payment_installments"],
    "products": ["product_category_name"],
    "sellers": ["seller_state", "seller_zip_code_prefix"],
    "product_category_name_translation": ["product_category_name_english"],
    "geolocation_consolidated": ["geolocation_state", "flag_multiple_states"],
    "geolocation": ["geolocation_zip_code_prefix", "geolocation_lat",
                    "geolocation_lng", "geolocation_city", "geolocation_state"],
}

RELATIONS = [
    ("orders", "customer_id", "customers"),
    ("order_items", "order_id", "orders"),
    ("order_items", "product_id", "products"),
    ("order_items", "seller_id", "sellers"),
    ("order_payments", "order_id", "orders"),
    ("order_reviews", "order_id", "orders"),
]


def validate_table(name: str, df: pd.DataFrame) -> None:
    """Confere o contrato mínimo de cada entrada da Gold."""
    expected = ROWS_V2[name]
    if len(df) != expected:
        raise ValueError(f"{name}: esperadas {expected} linhas, recebidas {len(df)}.")

    required = {col for spec in (KEYS, DATES, NUMERIC, EXTRA)
                for col in spec.get(name, [])}
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"{name}: faltam colunas {sorted(missing)}.")

    keys = KEYS.get(name)
    if keys and (df[keys].isna().any().any() or df.duplicated(keys).any()):
        raise ValueError(f"{name}: chave incompleta ou repetida em {keys}.")

    for col in DATES.get(name, []):
        if not pd.api.types.is_datetime64_any_dtype(df[col]):
            raise TypeError(f"{name}.{col}: esperado datetime.")

    for col in NUMERIC.get(name, []):
        if not pd.api.types.is_numeric_dtype(df[col]):
            raise TypeError(f"{name}.{col}: esperado tipo numérico.")

    for col in required:
        if col.endswith("_zip_code_prefix"):
            if not df[col].astype("string").str.fullmatch(r"[0-9]{5}", na=False).all():
                raise ValueError(f"{name}.{col}: prefixo de CEP inválido.")


def validate_relations(tables: dict[str, pd.DataFrame]) -> None:
    """Verifica os vínculos obrigatórios sem expandir as linhas."""
    for source, key, target in RELATIONS:
        values = tables[source][key]
        invalid = values.isna() | ~values.isin(tables[target][key])
        if invalid.any():
            raise ValueError(
                f"{source}.{key}: {invalid.sum()} referências inválidas em {target}."
            )


def load_silver(directory: Path = SILVER_DIR) -> dict[str, pd.DataFrame]:
    """Carrega e valida a Silver sem alterar os arquivos de origem."""
    if DATASET_VERSION != 2:
        raise ValueError("Revise as contagens de referência para a nova versão.")

    paths = {name: directory / f"{name}.{SILVER_FORMAT}" for name in ROWS_V2}
    missing = [path.name for path in paths.values() if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"Arquivos ausentes em {directory}: {missing}")

    tables = {}
    for name, path in paths.items():
        df = pd.read_parquet(path, engine="pyarrow")
        validate_table(name, df)
        tables[name] = df
        print(f"[OK] {name:<35} | {len(df):>10,} linhas | {df.shape[1]:>2} colunas")

    validate_relations(tables)
    print(f"\n[OK] {len(tables)} tabelas e {len(RELATIONS)} relações validadas.")
    return tables


# Bloco 2 — bases analíticas em memória. Valores monetários em reais.
def cents(values: pd.Series) -> pd.Series:
    """Evita acumular erros de ponto flutuante na soma dos valores."""
    scaled = values * 100
    if (scaled - scaled.round()).abs().gt(1e-5).any():
        raise ValueError("Valor financeiro com fração de centavo.")
    return scaled.round().astype("Int64")


def money_by_order(df: pd.DataFrame, column: str) -> pd.Series:
    values = cents(df[column])
    grouped = values.groupby(df["order_id"])
    # Uma soma parcial não representa o valor completo do pedido.
    return grouped.sum(min_count=1).where(grouped.count().eq(grouped.size()))


def review_summary(reviews: pd.DataFrame) -> pd.DataFrame:
    """Em empate, mantém a nota se todas as candidatas concordarem."""
    key = "order_id"
    time = "review_answer_timestamp"
    group = reviews.groupby(key)
    summary = group.size().to_frame("review_count")
    summary["distinct_scores"] = group["review_score"].nunique()
    valid = reviews.loc[reviews["review_score"].isin([1, 2, 3, 4, 5])]
    times = valid.groupby(key)[time]
    # Uma resposta sem data pode ser a mais recente ou a primeira.
    for label, method in [("first", "min"), ("last", "max")]:
        candidate = valid[time].eq(times.transform(method)) | valid[time].isna()
        rows = valid.loc[candidate]
        scores = rows.groupby(key)["review_score"]
        summary[f"{label}_score"] = scores.first().where(scores.nunique().eq(1)).astype("Int64")
        if label == "last":
            summary["flag_review_time_uncertain"] = (
                rows.groupby(key).size().gt(1) | times.count().lt(times.size())
            )
            summary["last_review_at"] = times.max().where(times.count().eq(times.size()))
    return summary.reset_index()


def build_gold_orders(silver: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Uma linha por pedido, inclusive cancelados e pedidos sem itens."""
    items = silver["order_items"]
    payments = silver["order_payments"]
    by_item = items.groupby("order_id").agg(
        item_count=("order_item_id", "size"),
        seller_count=("seller_id", "nunique"),
        product_count=("product_id", "nunique"),
    )
    by_item["items_value"] = money_by_order(items, "price") / 100
    by_item["freight_total"] = money_by_order(items, "freight_value") / 100
    by_payment = payments.groupby("order_id").size().to_frame("payment_count")
    by_payment["payment_total"] = money_by_order(payments, "payment_value") / 100

    orders = silver["orders"].merge(
        silver["customers"], on="customer_id", how="left", validate="many_to_one"
    )
    for detail in [by_item.reset_index(), by_payment.reset_index(),
                   review_summary(silver["order_reviews"])]:
        orders = orders.merge(detail, on="order_id", how="left", validate="one_to_one")

    for col in ["item_count", "seller_count", "product_count", "payment_count",
                "review_count", "distinct_scores"]:
        orders[col] = orders[col].fillna(0).astype("Int64")

    purchase = orders["order_purchase_timestamp"]
    approved = orders["order_approved_at"]
    shipped = orders["order_delivered_carrier_date"]
    received = orders["order_delivered_customer_date"]
    promised = orders["order_estimated_delivery_date"]
    delivered = orders["order_status"].eq("delivered")
    orders["purchase_month"] = purchase.dt.to_period("M").dt.to_timestamp()
    orders["is_delivered"] = delivered
    orders["gmv_delivered"] = orders["items_value"].where(delivered)
    orders["payment_gap"] = (
        orders["payment_total"] - orders["items_value"] - orders["freight_total"]
    ).round(2)

    for col, start, end in [
        ("delivery_days", purchase, received),
        ("processing_days", approved, shipped),
        ("transport_days", shipped, received),
    ]:
        duration = (end - start).dt.total_seconds() / 86400
        orders[col] = duration.where(delivered & duration.ge(0))

    # A previsão é uma data de calendário. Horas no mesmo dia não geram atraso.
    eligible = delivered & received.notna() & promised.notna()
    eligible &= received.ge(purchase) & promised.dt.normalize().ge(purchase.dt.normalize())
    delta = (received.dt.normalize() - promised.dt.normalize()).dt.days
    orders["delivery_delta_days"] = delta.where(eligible).astype("Int64")
    orders["delay_days"] = orders["delivery_delta_days"].clip(lower=0)
    orders["is_late"] = orders["delay_days"].gt(0)
    orders["review_score"] = orders.pop("last_score").astype("Int64")
    orders["is_negative"] = orders["review_score"].le(2)
    orders["flag_review_before_delivery"] = (
        orders["last_review_at"].lt(received).astype("boolean")
        .where(orders["last_review_at"].notna() & received.notna())
    )
    return orders


def build_gold_order_items(silver: dict[str, pd.DataFrame],
                           orders: pd.DataFrame) -> pd.DataFrame:
    """Mantém apenas valores do item para evitar duplicar totais do pedido."""
    items = silver["order_items"].copy()
    context = orders[["order_id", "purchase_month", "order_status", "is_delivered",
                      "customer_state", "seller_count"]]
    for dim, key in [(context, "order_id"), (silver["products"], "product_id"),
                     (silver["sellers"], "seller_id"),
                     (silver["product_category_name_translation"], "product_category_name")]:
        items = items.merge(dim, on=key, how="left", validate="many_to_one")
    items["category_label"] = items["product_category_name_english"].fillna(
        items["product_category_name"]
    ).fillna("sem_categoria")
    items["item_gmv_delivered"] = items["price"].where(items["is_delivered"])
    return items


def validate_gold_detail(silver, orders, items) -> None:
    """Reconcilia chaves e valores com as fontes antes das agregações."""
    for name, df in [("orders", orders), ("order_items", items)]:
        keys = KEYS[name]
        source = silver[name]
        if df.duplicated(keys).any() or len(df) != len(source):
            raise ValueError(f"Granularidade incorreta em gold_{name}.")
        if not df[keys].reset_index(drop=True).equals(source[keys].reset_index(drop=True)):
            raise ValueError(f"Chaves ou ordem de origem alteradas em gold_{name}.")

    indexed = orders.set_index("order_id")
    for source, column, total in [
        (silver["order_items"], "price", "items_value"),
        (silver["order_items"], "freight_value", "freight_total"),
        (silver["order_payments"], "payment_value", "payment_total"),
    ]:
        expected = money_by_order(source, column).reindex(indexed.index)
        pd.testing.assert_series_equal(expected, cents(indexed[total]), check_names=False)

    for col in ["price", "freight_value"]:
        pd.testing.assert_series_equal(
            cents(items[col]).reset_index(drop=True),
            cents(silver["order_items"][col]).reset_index(drop=True),
        )
    expected_gmv = money_by_order(items, "item_gmv_delivered").reindex(indexed.index)
    pd.testing.assert_series_equal(expected_gmv, cents(indexed["gmv_delivered"]), check_names=False)
    for name, count in [("order_items", "item_count"), ("order_payments", "payment_count"),
                        ("order_reviews", "review_count")]:
        if orders[count].sum() != len(silver[name]):
            raise ValueError(f"Vínculos perdidos ou repetidos em {name}.")


# Bloco 3 — janela principal com sete pares de meses para comparação anual.
# Agosto de 2018 fica disponível para análise de sensibilidade.
WINDOW_START = "2017-01"
WINDOW_END = "2018-07"


def performance(orders: pd.DataFrame, key: str) -> pd.DataFrame:
    """Agrega por mês ou UF. Avaliações e frete referem-se aos entregues."""
    d = orders["is_delivered"]
    late = orders["is_late"]
    score = orders["review_score"].where(d)
    paired = d & orders["items_value"].notna() & orders["freight_total"].notna()
    base = pd.DataFrame({
        key: orders[key],
        "orders": 1,
        "open_orders": ~orders["order_status"].isin(["delivered", "canceled", "unavailable"]),
        "delivered_orders": d,
        "gmv_orders": orders["gmv_delivered"].notna(),
        "gmv_cents": cents(orders["gmv_delivered"]),
        "freight_cents": cents(orders["freight_total"].where(paired)),
        "paired_items_cents": cents(orders["items_value"].where(paired)),
        "eligible_orders": late.notna(),
        "late_orders": late.fillna(False),
        "reviewed_orders": score.notna(),
        "score_sum": score,
        "negative_orders": score.le(2).fillna(False),
        "delivery_days": orders["delivery_days"],
        "late_days": orders["delay_days"].where(late.fillna(False)),
    })
    for label, mask in [("late", late.eq(True)), ("on_time", late.eq(False))]:
        selected = score.where(mask.fillna(False))
        base[f"{label}_reviewed"] = selected.notna()
        base[f"{label}_negative"] = selected.le(2).fillna(False)

    groups = base.groupby(key, dropna=False, observed=True)
    out = groups.sum().drop(columns=["delivery_days", "late_days"])
    for col in out:
        out[col] = out[col].astype("Int64")
    out["on_time_orders"] = out["eligible_orders"] - out["late_orders"]

    def ratio(num, den, factor=1):
        return out[num].div(out[den].where(out[den].gt(0))).mul(factor)

    out["gmv_delivered"] = out.pop("gmv_cents") / 100
    out["ticket_avg"] = ratio("gmv_delivered", "gmv_orders")
    out["freight_total"] = out.pop("freight_cents") / 100
    out["paired_total"] = out.pop("paired_items_cents") / 100 + out["freight_total"]
    out["freight_share_pct"] = ratio("freight_total", "paired_total", 100)
    out["open_pct"] = ratio("open_orders", "orders", 100)
    out["delivery_coverage_pct"] = ratio("eligible_orders", "delivered_orders", 100)
    out["late_pct"] = ratio("late_orders", "eligible_orders", 100)
    out["review_coverage_pct"] = ratio("reviewed_orders", "delivered_orders", 100)
    out["review_avg"] = ratio("score_sum", "reviewed_orders")
    out["negative_pct"] = ratio("negative_orders", "reviewed_orders", 100)
    for label in ["late", "on_time"]:
        out[f"{label}_negative_pct"] = ratio(f"{label}_negative", f"{label}_reviewed", 100)
        out[f"{label}_review_coverage_pct"] = ratio(f"{label}_reviewed", f"{label}_orders", 100)
    out["negative_gap_pp"] = out["late_negative_pct"] - out["on_time_negative_pct"]
    out["delivery_days_avg"] = groups["delivery_days"].mean()
    out["delivery_days_median"] = groups["delivery_days"].median()
    out["delivery_days_p90"] = groups["delivery_days"].quantile(0.90)
    out["late_days_avg"] = groups["late_days"].mean()
    return out.reset_index()


def build_gold_performance(orders: pd.DataFrame, start=WINDOW_START, end=WINDOW_END):
    """Mantém meses de borda no diagnóstico e usa o recorte indicado por UF."""
    if orders["purchase_month"].isna().any():
        raise ValueError("Há pedidos sem mês de compra.")
    monthly = performance(orders, "purchase_month").sort_values("purchase_month")
    monthly["in_window"] = monthly["purchase_month"].between(pd.Timestamp(start), pd.Timestamp(end))
    scope = monthly.loc[monthly["in_window"]]
    calendar = pd.date_range(start, end, freq="MS")
    if calendar.empty or list(scope["purchase_month"]) != list(calendar):
        raise ValueError("Janela sem dados completos. Revise os meses de compra.")
    gmv = scope.set_index("purchase_month")["gmv_delivered"]
    for lag, col in [(1, "gmv_mom_pct"), (12, "gmv_yoy_pct")]:
        prev = gmv.shift(lag)
        growth = (gmv / prev.where(prev.gt(0)) - 1) * 100
        monthly[col] = monthly["purchase_month"].map(growth)

    selected = orders.loc[orders["purchase_month"].isin(calendar)].copy()
    selected["customer_state"] = selected["customer_state"].fillna("SEM_UF")
    regional = performance(selected, "customer_state")
    regional["window_start"] = calendar[0]
    regional["window_end"] = calendar[-1] + pd.offsets.MonthEnd(0)
    total = regional["gmv_delivered"].sum()
    regional["gmv_share_pct"] = regional["gmv_delivered"] * 100 / total if total > 0 else pd.NA

    for frame, source, key in [(monthly, orders, "purchase_month"), (regional, selected, "customer_state")]:
        if not frame[key].is_unique or frame["orders"].sum() != len(source):
            raise ValueError(f"Contagem inconsistente por {key}.")
        if cents(frame["gmv_delivered"]).sum() != cents(source["gmv_delivered"]).sum():
            raise ValueError(f"GMV inconsistente por {key}.")
    for col in ["orders", "delivered_orders", "eligible_orders", "late_orders",
                "reviewed_orders", "negative_orders", "late_reviewed", "on_time_reviewed"]:
        if scope[col].sum() != regional[col].sum():
            raise ValueError(f"Divergência entre meses e UFs em {col}.")
    return monthly, regional.sort_values("late_orders", ascending=False).reset_index(drop=True)


def show_performance(monthly, regional):
    print("\nGOLD | Diagnóstico mensal — janela principal")
    cols = ["purchase_month", "in_window", "orders", "open_pct", "delivered_orders",
            "delivery_coverage_pct", "review_coverage_pct", "late_pct", "gmv_delivered"]
    view = monthly[cols].copy()
    view["purchase_month"] = view["purchase_month"].dt.strftime("%Y-%m")
    print(view.round(2).to_string(index=False))
    print(f"\nGOLD | {len(regional)} destinos de {WINDOW_START} a {WINDOW_END}")
    print(f"Pedidos na janela: {regional['orders'].sum():,}")
    print(f"GMV da janela (R$): {regional['gmv_delivered'].sum():,.2f}")
    print("Cinco destinos com mais pedidos atrasados")
    cols = ["customer_state", "eligible_orders", "late_orders", "late_pct",
            "late_reviewed", "on_time_reviewed", "negative_gap_pp"]
    print(regional[cols].head().round(2).to_string(index=False))
    print("[OK] Meses e UFs reconciliados.")


# Bloco 4 — reconciliação final e publicação dos quatro Parquets.
GOLD_KEYS = {
    "gold_orders": ["order_id"],
    "gold_order_items": ["order_id", "order_item_id"],
    "gold_monthly_performance": ["purchase_month"],
    "gold_regional_performance": ["customer_state"],
}


def save_gold(tables: dict[str, pd.DataFrame], directory: Path = GOLD_DIR) -> pd.DataFrame:
    """Valida todos os arquivos temporários antes de publicar o conjunto."""
    if set(tables) != set(GOLD_KEYS):
        raise ValueError("Conjunto de tabelas Gold incompleto ou inesperado.")
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    inventory = []
    with TemporaryDirectory(dir=directory) as temp:
        stage = Path(temp)
        for name, keys in GOLD_KEYS.items():
            df = tables[name].reset_index(drop=True)
            if df.empty or df[keys].isna().any().any() or df.duplicated(keys).any():
                raise ValueError(f"Base vazia ou chave inválida em {name}.")
            path = stage / f"{name}.{GOLD_FORMAT}"
            df.to_parquet(path, index=False, engine="pyarrow", compression=PARQUET_COMPRESSION)
            meta = pq.read_metadata(path)
            if meta.num_rows != len(df) or meta.num_columns != len(df.columns):
                raise ValueError(f"Dimensões divergentes em {name}.")
            for i in range(meta.num_row_groups):
                rg = meta.row_group(i)
                for j in range(rg.num_columns):
                    if rg.column(j).compression.upper() != PARQUET_COMPRESSION.upper():
                        raise ValueError(f"Compressão incorreta em {name}.")
            restored = pd.read_parquet(path, engine="pyarrow")
            pd.testing.assert_frame_equal(df, restored, check_exact=True, check_dtype=False)
            inventory.append(dict(arquivo=path.name, linhas=len(df), colunas=len(df.columns),
                                  bytes=path.stat().st_size))

        # Cada troca ocorre no mesmo volume. Restaurar a versão anterior se houver falha.
        backup = stage / "previous"
        backup.mkdir()
        published = []
        try:
            for record in inventory:
                dest = directory / record["arquivo"]
                if dest.exists():
                    copy2(dest, backup / dest.name)
                (stage / dest.name).replace(dest)
                published.append(dest)
        except OSError:
            for dest in reversed(published):
                old = backup / dest.name
                if old.exists():
                    old.replace(dest)
                else:
                    dest.unlink(missing_ok=True)
            raise
    return pd.DataFrame(inventory)


def finalize_gold(orders, items, monthly, regional):
    """Compara o recorte das tabelas de detalhe com os dois agregados."""
    tables = {"gold_orders": orders, "gold_order_items": items,
              "gold_monthly_performance": monthly, "gold_regional_performance": regional}
    months = monthly.loc[monthly["in_window"], "purchase_month"]
    for df in [orders, items]:
        df["in_window"] = df["purchase_month"].isin(months)
    window = orders.loc[orders["in_window"]]
    scoped_items = items.loc[items["in_window"]]
    if window["item_count"].sum() != len(scoped_items):
        raise ValueError("Quantidade de itens divergente no recorte.")
    totals = [
        cents(window["gmv_delivered"]).sum(),
        cents(scoped_items["item_gmv_delivered"]).sum(),
        cents(monthly.loc[monthly["in_window"], "gmv_delivered"]).sum(),
        cents(regional["gmv_delivered"]).sum(),
    ]
    if len(set(totals)) != 1:
        raise ValueError(f"GMV divergente na janela (centavos): {totals}")
    print(f"[OK] GMV nas quatro tabelas para {len(months)} meses: R$ {totals[0]/100:,.2f}")
    return tables


def main() -> None:
    print(f"OLIST | Validação da Silver v{DATASET_VERSION} para a Gold\n")
    silver = load_silver()
    orders = build_gold_orders(silver)
    items = build_gold_order_items(silver, orders)
    validate_gold_detail(silver, orders, items)
    print("\nGOLD | Bases em memória")
    print(f"gold_orders: {len(orders):,} pedidos")
    print(f"gold_order_items: {len(items):,} itens")
    print(f"Pedidos entregues: {orders['is_delivered'].sum():,}")
    print(f"Pedidos sem avaliação: {orders['review_count'].eq(0).sum():,}")
    print(f"Pedidos com múltiplas avaliações: {orders['review_count'].gt(1).sum():,}")
    print(f"Pedidos com notas divergentes: {orders['distinct_scores'].gt(1).sum():,}")
    print(f"Pedidos elegíveis para pontualidade: {orders['is_late'].count():,}")
    print(f"Entregues sem valor de itens: {(orders.is_delivered & orders.items_value.isna()).sum():,}")
    print(f"GMV entregue sem frete (R$): {orders['gmv_delivered'].sum():,.2f}")
    print("[OK] Chaves, vínculos e valores reconciliados.")

    monthly, regional = build_gold_performance(orders)
    show_performance(monthly, regional)
    tables = finalize_gold(orders, items, monthly, regional)
    inventory = save_gold(tables)
    print(f"\nGOLD | Arquivos publicados em {GOLD_DIR}")
    print(inventory.to_string(index=False))
    print(f"[OK] {len(inventory)} arquivos validados | {inventory['bytes'].sum()/1e6:.2f} MB")


if __name__ == "__main__":
    main()
