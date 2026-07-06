from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral
from typing import Final

import pandas as pd

from ventas_interno.validation.schemas_ventas_sen import (
    REGULADAS_BLOQUE_REGULADO_COLUMN,
    REGULADAS_MONTH_COLUMN,
    REGULADAS_SUMINISTRADOR_COLUMN,
    REGULADAS_VENTAR_COLUMN,
    REGULADAS_YEAR_COLUMN,
    SEN_CLAVE_COLUMN,
    SEN_CLIENTE2_COLUMN,
    SEN_CLIENTE_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN,
    SEN_ENERGIA2_COLUMN,
    SEN_ID_PC_COLUMN,
    SEN_MONTH_COLUMN,
    SEN_PUNTO_CONEXION_COLUMN,
    SEN_REGION_COLUMN,
    SEN_RETIRO_BALANCES_COLUMN,
    SEN_RETIRO_BALANCES_ORIG_COLUMN,
    SEN_RETIRO_COLUMN,
    SEN_RUT_CLIENTE_COLUMN,
    SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
    SEN_SECTOR_COLUMN,
    SEN_SUBSECTOR_COLUMN,
    SEN_TIPO_COLUMN,
    SEN_YEAR_COLUMN,
    TIPO_REGULADO,
    VENTAS_REGULADAS_REQUIRED_COLUMNS,
    VENTAS_SEN_DATA_COLUMNS,
)

_EMPTY_TEXT: Final[str] = ""


class VentasSenReguladosError(ValueError):
    """Error base para construcción de registros regulados Ventas SEN."""


class MissingVentasSenReguladosColumnsError(VentasSenReguladosError):
    """Error por columnas faltantes en la salida regulada usada como insumo."""

    def __init__(
        self,
        *,
        missing_columns: Iterable[str],
        required_columns: Iterable[str],
    ) -> None:
        self.missing_columns = tuple(missing_columns)
        self.required_columns = tuple(required_columns)

        message = (
            "Faltan columnas requeridas para construir registros regulados "
            f"Ventas SEN. Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}."
        )
        super().__init__(message)


class VentasSenReguladosNumericConversionError(VentasSenReguladosError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        super().__init__(
            "No fue posible convertir a número una columna requerida para "
            f"Ventas SEN regulados: {column!r}."
        )


class VentasSenReguladosMonthError(VentasSenReguladosError):
    """Error por meses inválidos en parámetros o datos de entrada."""


def build_ventas_sen_regulados_dataframe(
    ventas_reguladas_df: pd.DataFrame,
    *,
    months: int | Iterable[int] | None = None,
) -> pd.DataFrame:
    """Construye filas reguladas tipo R para la hoja DATA de Ventas SEN.

    Esta función transforma la salida oficial de `ventas_reguladas_YYYY.xlsx`
    en registros base para `Ventas_SEN_YYYY.xlsx`.

    Alcance de esta capa:
    - construye registros tipo R;
    - traspasa `SUMINISTRADOR`, `Bloque Regulado` y `VENTAR`;
    - conserva el contrato oficial de columnas Ventas SEN;
    - deja vacíos los campos que dependen de diccionarios finales;
    - inicializa `RETIRO` igual a `ENERGIA2` para que los resúmenes sean
      operativos desde la etapa regulada;
    - no incorpora todavía clientes libres.

    En una etapa posterior, la regla final de diccionario podrá recalcular
    `RETIRO` como 0 para clientes excluidos y como `ENERGIA2` para el resto.
    """
    _ensure_dataframe(ventas_reguladas_df)
    _validate_required_columns(ventas_reguladas_df)

    working_df = ventas_reguladas_df.copy(deep=True)

    working_df[REGULADAS_YEAR_COLUMN] = _coerce_integer_column(
        working_df,
        REGULADAS_YEAR_COLUMN,
    )
    working_df[REGULADAS_MONTH_COLUMN] = _coerce_integer_column(
        working_df,
        REGULADAS_MONTH_COLUMN,
    )
    working_df[REGULADAS_VENTAR_COLUMN] = _coerce_numeric_column(
        working_df,
        REGULADAS_VENTAR_COLUMN,
    )

    working_df[REGULADAS_BLOQUE_REGULADO_COLUMN] = _normalize_text_column(
        working_df[REGULADAS_BLOQUE_REGULADO_COLUMN],
    )
    working_df[REGULADAS_SUMINISTRADOR_COLUMN] = _normalize_text_column(
        working_df[REGULADAS_SUMINISTRADOR_COLUMN],
    )

    month_filter = _normalize_month_filter(months)
    if month_filter is not None:
        working_df = working_df[working_df[REGULADAS_MONTH_COLUMN].isin(month_filter)].copy()

    if working_df.empty:
        return empty_ventas_sen_regulados_dataframe()

    result_df = pd.DataFrame(index=working_df.index)

    result_df[SEN_YEAR_COLUMN] = working_df[REGULADAS_YEAR_COLUMN]
    result_df[SEN_MONTH_COLUMN] = working_df[REGULADAS_MONTH_COLUMN]

    result_df[SEN_RETIRO_BALANCES_ORIG_COLUMN] = working_df[REGULADAS_SUMINISTRADOR_COLUMN]
    result_df[SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN] = _EMPTY_TEXT
    result_df[SEN_CLIENTE2_COLUMN] = working_df[REGULADAS_BLOQUE_REGULADO_COLUMN]
    result_df[SEN_RUT_CLIENTE_COLUMN] = _EMPTY_TEXT
    result_df[SEN_TIPO_COLUMN] = TIPO_REGULADO
    result_df[SEN_REGION_COLUMN] = _EMPTY_TEXT
    result_df[SEN_SECTOR_COLUMN] = _EMPTY_TEXT
    result_df[SEN_SUBSECTOR_COLUMN] = _EMPTY_TEXT
    result_df[SEN_PUNTO_CONEXION_COLUMN] = _EMPTY_TEXT
    result_df[SEN_ENERGIA2_COLUMN] = working_df[REGULADAS_VENTAR_COLUMN]

    result_df[SEN_RETIRO_BALANCES_COLUMN] = _EMPTY_TEXT
    result_df[SEN_CLIENTE_SUMINISTRADO_COLUMN] = _EMPTY_TEXT
    result_df[SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN] = _EMPTY_TEXT
    result_df[SEN_CLIENTE_COLUMN] = _EMPTY_TEXT
    result_df[SEN_RETIRO_COLUMN] = working_df[REGULADAS_VENTAR_COLUMN]
    result_df[SEN_CLAVE_COLUMN] = _EMPTY_TEXT
    result_df[SEN_ID_PC_COLUMN] = _EMPTY_TEXT

    return _order_ventas_sen_columns(result_df)


def empty_ventas_sen_regulados_dataframe() -> pd.DataFrame:
    """Retorna un DataFrame vacío con el contrato oficial Ventas SEN."""
    return pd.DataFrame(columns=list(VENTAS_SEN_DATA_COLUMNS))


def get_ventas_sen_regulados_required_columns() -> tuple[str, ...]:
    """Retorna columnas requeridas desde la salida regulada v0.1."""
    return VENTAS_REGULADAS_REQUIRED_COLUMNS


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenReguladosError("El insumo de ventas reguladas debe ser un pandas.DataFrame.")


def _validate_required_columns(df: pd.DataFrame) -> None:
    available_columns = set(df.columns)
    required_columns = tuple(VENTAS_REGULADAS_REQUIRED_COLUMNS)
    missing_columns = tuple(
        column for column in required_columns if column not in available_columns
    )

    if missing_columns:
        raise MissingVentasSenReguladosColumnsError(
            missing_columns=missing_columns,
            required_columns=required_columns,
        )


def _coerce_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    try:
        numeric = pd.to_numeric(df[column], errors="raise")
    except (TypeError, ValueError) as exc:
        raise VentasSenReguladosNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise VentasSenReguladosNumericConversionError(column=column)

    return numeric.astype(float)


def _coerce_integer_column(df: pd.DataFrame, column: str) -> pd.Series:
    numeric = _coerce_numeric_column(df, column)
    non_integral_mask = numeric.mod(1).ne(0)

    if non_integral_mask.any():
        raise VentasSenReguladosNumericConversionError(column=column)

    if column == REGULADAS_MONTH_COLUMN:
        invalid_month_mask = ~numeric.between(1, 12)

        if invalid_month_mask.any():
            raise VentasSenReguladosMonthError(
                "La columna de mes contiene valores fuera del rango 1..12."
            )

    return numeric.astype("int64")


def _normalize_text_column(series: pd.Series) -> pd.Series:
    return series.astype("string").fillna(_EMPTY_TEXT).str.strip()


def _normalize_month_filter(
    months: int | Iterable[int] | None,
) -> tuple[int, ...] | None:
    if months is None:
        return None

    if isinstance(months, bool):
        raise VentasSenReguladosMonthError("El filtro de meses debe contener enteros entre 1 y 12.")

    if isinstance(months, Integral):
        raw_months = (int(months),)
    else:
        try:
            raw_months = tuple(months)
        except TypeError as exc:
            raise VentasSenReguladosMonthError(
                "El filtro de meses debe ser un entero o un iterable de enteros."
            ) from exc

    normalized_months: list[int] = []

    for month in raw_months:
        if isinstance(month, bool) or not isinstance(month, Integral):
            raise VentasSenReguladosMonthError(
                "El filtro de meses debe contener solo enteros entre 1 y 12."
            )

        month_number = int(month)

        if month_number < 1 or month_number > 12:
            raise VentasSenReguladosMonthError(
                "El filtro de meses debe contener valores entre 1 y 12."
            )

        normalized_months.append(month_number)

    return tuple(dict.fromkeys(normalized_months))


def _order_ventas_sen_columns(df: pd.DataFrame) -> pd.DataFrame:
    ordered_df = df.reindex(columns=list(VENTAS_SEN_DATA_COLUMNS))
    return ordered_df.reset_index(drop=True)


__all__ = [
    "MissingVentasSenReguladosColumnsError",
    "VentasSenReguladosError",
    "VentasSenReguladosMonthError",
    "VentasSenReguladosNumericConversionError",
    "build_ventas_sen_regulados_dataframe",
    "empty_ventas_sen_regulados_dataframe",
    "get_ventas_sen_regulados_required_columns",
]
