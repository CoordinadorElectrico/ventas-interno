from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral, Real
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EMPTY_TEXT: Final[str] = ""
_MIN_OPERATIONAL_YEAR: Final[int] = 2000
_MAX_OPERATIONAL_YEAR: Final[int] = 2100

_ENS_TIPO_LIBRE: Final[str] = "LIBRE"
_ENS_TIPO_REGULADO: Final[str] = "REGULADO"
_ENS_TIPO_ALLOWED_VALUES: Final[frozenset[str]] = frozenset(
    {
        _ENS_TIPO_LIBRE,
        _ENS_TIPO_REGULADO,
    }
)


class VentasSenLibresError(ValueError):
    """Error base para construcción de registros libres Ventas SEN."""


class DuplicateVentasSenLibresColumnsError(VentasSenLibresError):
    """Error por columnas duplicadas después de normalizar encabezados."""

    def __init__(self, *, duplicate_columns: Iterable[str]) -> None:
        self.duplicate_columns = tuple(duplicate_columns)

        message = (
            "El insumo ENS Mercado Libre contiene columnas duplicadas después "
            f"de normalizar encabezados: {self.duplicate_columns}."
        )
        super().__init__(message)


class MissingVentasSenLibresColumnsError(VentasSenLibresError):
    """Error por columnas faltantes en el insumo ENS Mercado Libre."""

    def __init__(
        self,
        *,
        missing_columns: Iterable[str],
        required_columns: Iterable[str],
    ) -> None:
        self.missing_columns = tuple(missing_columns)
        self.required_columns = tuple(required_columns)

        message = (
            "Faltan columnas requeridas para construir registros libres "
            f"Ventas SEN. Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}."
        )
        super().__init__(message)


class VentasSenLibresNumericConversionError(VentasSenLibresError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        super().__init__(
            "No fue posible convertir a número una columna requerida para "
            f"Ventas SEN libres: {column!r}."
        )


class VentasSenLibresPeriodError(VentasSenLibresError):
    """Error por periodo inválido o inconsistente en clientes libres."""


class VentasSenLibresTipoError(VentasSenLibresError):
    """Error por valores inválidos en la columna fuente `Tipo` del ENS."""


def build_ventas_sen_libres_dataframe(
    ens_mercado_libre_df: pd.DataFrame,
    *,
    year: int | None = None,
    month: int | None = None,
    yymm: str | int | None = None,
) -> pd.DataFrame:
    """Construye filas candidatas de clientes libres para Ventas SEN.

    Esta función transforma el insumo `ENS Mercado Libre` al contrato base de la
    hoja DATA de `Ventas_SEN_YYYY.xlsx`.

    Regla de esta etapa:
    - se toman solamente las filas donde la columna fuente `Tipo` es `LIBRE`;
    - las filas `REGULADO` se excluyen, porque los regulados entran por el flujo
      de ventas reguladas;
    - valores distintos de `LIBRE` o `REGULADO` se consideran error de fuente;
    - no se clasifica aquí en `L` / `L_D`.

    La clasificación final `L` o `L_D` corresponde a un enriquecimiento posterior
    del pipeline, usando la fuente operacional definida para esa clasificación.
    Por eso esta capa deja `TIPO = LIBRE` como marca fuente temporal.
    """
    _ensure_dataframe(ens_mercado_libre_df)

    working_df = ens_mercado_libre_df.copy(deep=True)
    normalized_columns = _normalize_columns(working_df.columns)

    _validate_no_duplicate_columns(normalized_columns)

    working_df.columns = normalized_columns
    _validate_required_columns(working_df)

    if working_df.empty:
        return empty_ventas_sen_libres_dataframe()

    working_df = _drop_empty_source_rows(working_df)

    if working_df.empty:
        return empty_ventas_sen_libres_dataframe()

    resolved_year, resolved_month = _resolve_period(
        working_df,
        year=year,
        month=month,
        yymm=yymm,
    )

    working_df[schema.ENS_TIPO_COLUMN] = _normalize_tipo_source_column(
        working_df[schema.ENS_TIPO_COLUMN],
    )

    _validate_tipo_source_column(working_df)

    working_df = _filter_libre_rows(working_df)

    if working_df.empty:
        return empty_ventas_sen_libres_dataframe()

    working_df[schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN] = _normalize_text_column(
        working_df[schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN],
    )
    working_df[schema.ENS_RZ_SOC_CLIENTE_COLUMN] = _normalize_text_column(
        working_df[schema.ENS_RZ_SOC_CLIENTE_COLUMN],
    )
    working_df[schema.ENS_RUT_CLIENTE_COLUMN] = _normalize_text_column(
        working_df[schema.ENS_RUT_CLIENTE_COLUMN],
    )
    working_df[schema.ENS_CLAVE_COLUMN] = _normalize_text_column(
        working_df[schema.ENS_CLAVE_COLUMN],
    )
    working_df[schema.ENS_MWH_COLUMN] = _coerce_numeric_column(
        working_df,
        schema.ENS_MWH_COLUMN,
    )

    result_df = pd.DataFrame(index=working_df.index)

    result_df[schema.SEN_YEAR_COLUMN] = resolved_year
    result_df[schema.SEN_MONTH_COLUMN] = resolved_month

    result_df[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] = working_df[
        schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN
    ]
    result_df[schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN] = working_df[
        schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN
    ]
    result_df[schema.SEN_CLIENTE2_COLUMN] = working_df[schema.ENS_RZ_SOC_CLIENTE_COLUMN]
    result_df[schema.SEN_RUT_CLIENTE_COLUMN] = working_df[schema.ENS_RUT_CLIENTE_COLUMN]

    result_df[schema.SEN_TIPO_COLUMN] = _ENS_TIPO_LIBRE

    result_df[schema.SEN_REGION_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_SECTOR_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_SUBSECTOR_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_PUNTO_CONEXION_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_ENERGIA2_COLUMN] = working_df[schema.ENS_MWH_COLUMN]

    result_df[schema.SEN_RETIRO_BALANCES_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_CLIENTE_SUMINISTRADO_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_CLIENTE_COLUMN] = _EMPTY_TEXT
    result_df[schema.SEN_RETIRO_COLUMN] = working_df[schema.ENS_MWH_COLUMN]
    result_df[schema.SEN_CLAVE_COLUMN] = working_df[schema.ENS_CLAVE_COLUMN]
    result_df[schema.SEN_ID_PC_COLUMN] = _EMPTY_TEXT

    return _order_ventas_sen_columns(result_df)


def empty_ventas_sen_libres_dataframe() -> pd.DataFrame:
    """Retorna un DataFrame vacío con el contrato oficial Ventas SEN."""
    return pd.DataFrame(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))


def get_ventas_sen_libres_required_columns() -> tuple[str, ...]:
    """Retorna columnas requeridas desde ENS Mercado Libre."""
    return schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenLibresError("El insumo ENS Mercado Libre debe ser un pandas.DataFrame.")


def _normalize_columns(columns: Iterable[object]) -> list[str]:
    normalized_columns: list[str] = []

    for column in columns:
        normalized_column = str(column).replace("\ufeff", "").strip()
        normalized_columns.append(normalized_column)

    return normalized_columns


def _validate_no_duplicate_columns(columns: Iterable[str]) -> None:
    seen_columns: set[str] = set()
    duplicate_columns: list[str] = []

    for column in columns:
        if column in seen_columns and column not in duplicate_columns:
            duplicate_columns.append(column)

        seen_columns.add(column)

    if duplicate_columns:
        raise DuplicateVentasSenLibresColumnsError(
            duplicate_columns=duplicate_columns,
        )


def _validate_required_columns(df: pd.DataFrame) -> None:
    available_columns = set(df.columns)
    required_columns = tuple(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS)
    missing_columns = tuple(
        column for column in required_columns if column not in available_columns
    )

    if missing_columns:
        raise MissingVentasSenLibresColumnsError(
            missing_columns=missing_columns,
            required_columns=required_columns,
        )


def _drop_empty_source_rows(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = tuple(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS)

    empty_mask = pd.Series(True, index=df.index)

    for column in required_columns:
        normalized_series = df[column].map(_normalize_text_value)
        empty_mask &= normalized_series.eq(_EMPTY_TEXT)

    return df.loc[~empty_mask].copy()


def _resolve_period(
    df: pd.DataFrame,
    *,
    year: int | None,
    month: int | None,
    yymm: str | int | None,
) -> tuple[int, int]:
    explicit_period = _normalize_optional_yymm(yymm)
    explicit_year = _normalize_optional_year(year)
    explicit_month = _normalize_optional_month(month)
    data_period = _extract_single_data_period(df)

    if explicit_period is not None:
        explicit_period_year, explicit_period_month = explicit_period

        if explicit_year is not None and explicit_year != explicit_period_year:
            raise VentasSenLibresPeriodError(
                "El año explícito no coincide con el periodo yymm declarado."
            )

        if explicit_month is not None and explicit_month != explicit_period_month:
            raise VentasSenLibresPeriodError(
                "El mes explícito no coincide con el periodo yymm declarado."
            )

        explicit_year = explicit_period_year
        explicit_month = explicit_period_month

    resolved_year = explicit_year
    resolved_month = explicit_month

    if data_period is not None:
        data_year, data_month = data_period

        if resolved_year is not None and resolved_year != data_year:
            raise VentasSenLibresPeriodError(
                "El año configurado no coincide con la columna Clave Año_Mes."
            )

        if resolved_month is not None and resolved_month != data_month:
            raise VentasSenLibresPeriodError(
                "El mes configurado no coincide con la columna Clave Año_Mes."
            )

        resolved_year = data_year if resolved_year is None else resolved_year
        resolved_month = data_month if resolved_month is None else resolved_month

    if resolved_year is None or resolved_month is None:
        raise VentasSenLibresPeriodError(
            "No fue posible resolver el año y mes de clientes libres. "
            "Entrega year/month, yymm o una columna Clave Año_Mes válida."
        )

    return resolved_year, resolved_month


def _extract_single_data_period(df: pd.DataFrame) -> tuple[int, int] | None:
    period_values = tuple(
        dict.fromkeys(
            value
            for value in (
                _normalize_text_value(raw_value)
                for raw_value in df[schema.ENS_CLAVE_ANIO_MES_COLUMN]
            )
            if value
        )
    )

    if not period_values:
        return None

    parsed_periods = tuple(_parse_yymm(value) for value in period_values)
    unique_periods = tuple(dict.fromkeys(parsed_periods))

    if len(unique_periods) > 1:
        raise VentasSenLibresPeriodError(
            "El insumo ENS Mercado Libre contiene más de un periodo en "
            f"Clave Año_Mes: {period_values}."
        )

    return unique_periods[0]


def _normalize_optional_yymm(yymm: str | int | None) -> tuple[int, int] | None:
    if yymm is None:
        return None

    return _parse_yymm(yymm)


def _parse_yymm(yymm: str | int) -> tuple[int, int]:
    if isinstance(yymm, bool):
        raise VentasSenLibresPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    if isinstance(yymm, Integral):
        period = f"{int(yymm):04d}"
    elif isinstance(yymm, str):
        period = yymm.strip()
    else:
        raise VentasSenLibresPeriodError(
            "El periodo yymm debe ser str o int con formato de cuatro dígitos."
        )

    if len(period) != 4 or not period.isdigit():
        raise VentasSenLibresPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    month = int(period[2:4])
    if month < 1 or month > 12:
        raise VentasSenLibresPeriodError("El periodo yymm contiene un mes fuera del rango 01..12.")

    year = 2000 + int(period[:2])

    return year, month


def _normalize_optional_year(year: int | None) -> int | None:
    if year is None:
        return None

    if isinstance(year, bool) or not isinstance(year, Integral):
        raise VentasSenLibresPeriodError("El año de clientes libres debe ser un entero válido.")

    normalized_year = int(year)

    if normalized_year < _MIN_OPERATIONAL_YEAR or normalized_year > _MAX_OPERATIONAL_YEAR:
        raise VentasSenLibresPeriodError(
            "El año de clientes libres debe estar en el rango operacional 2000..2100."
        )

    return normalized_year


def _normalize_optional_month(month: int | None) -> int | None:
    if month is None:
        return None

    if isinstance(month, bool) or not isinstance(month, Integral):
        raise VentasSenLibresPeriodError(
            "El mes de clientes libres debe ser un entero válido entre 1 y 12."
        )

    normalized_month = int(month)

    if normalized_month < 1 or normalized_month > 12:
        raise VentasSenLibresPeriodError("El mes de clientes libres debe estar en el rango 1..12.")

    return normalized_month


def _normalize_text_column(series: pd.Series) -> pd.Series:
    return series.map(_normalize_text_value)


def _normalize_tipo_source_column(series: pd.Series) -> pd.Series:
    return series.map(_normalize_tipo_source_value)


def _normalize_tipo_source_value(value: object) -> str:
    text = _normalize_text_value(value).upper().replace("-", "_").replace(" ", "_")

    while "__" in text:
        text = text.replace("__", "_")

    return text


def _normalize_text_value(value: object) -> str:
    if _is_null_like(value):
        return _EMPTY_TEXT

    if isinstance(value, bool):
        return str(value).strip()

    if isinstance(value, Integral):
        return str(int(value))

    if isinstance(value, Real):
        numeric_value = float(value)

        if numeric_value.is_integer():
            return str(int(numeric_value))

    return str(value).replace("\ufeff", "").strip()


def _coerce_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    normalized = df[column].map(_normalize_numeric_source_value)

    try:
        numeric = pd.to_numeric(normalized, errors="raise")
    except (TypeError, ValueError) as exc:
        raise VentasSenLibresNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise VentasSenLibresNumericConversionError(column=column)

    return numeric.astype(float)


def _normalize_numeric_source_value(value: object) -> object:
    if _is_null_like(value):
        return pd.NA

    if not isinstance(value, str):
        return value

    text = value.replace("\ufeff", "").strip().replace(" ", "")

    if "," in text and "." in text:
        last_comma_position = text.rfind(",")
        last_dot_position = text.rfind(".")

        if last_comma_position > last_dot_position:
            return text.replace(".", "").replace(",", ".")

        return text.replace(",", "")

    if "," in text:
        return text.replace(",", ".")

    return text


def _validate_tipo_source_column(df: pd.DataFrame) -> None:
    invalid_tipo_mask = ~df[schema.ENS_TIPO_COLUMN].isin(_ENS_TIPO_ALLOWED_VALUES)

    if invalid_tipo_mask.any():
        invalid_values = tuple(
            sorted(
                value
                for value in df.loc[invalid_tipo_mask, schema.ENS_TIPO_COLUMN]
                .drop_duplicates()
                .tolist()
            )
        )
        raise VentasSenLibresTipoError(
            "La columna Tipo de ENS Mercado Libre contiene valores inválidos. "
            f"Valores inválidos: {invalid_values}. "
            f"Permitidos como fuente: {tuple(sorted(_ENS_TIPO_ALLOWED_VALUES))}."
        )


def _filter_libre_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df.loc[df[schema.ENS_TIPO_COLUMN].eq(_ENS_TIPO_LIBRE)].copy()


def _is_null_like(value: object) -> bool:
    if value is None:
        return True

    try:
        if pd.isna(value):
            return True
    except TypeError:
        return False

    text = str(value).replace("\ufeff", "").strip().upper()
    return text in schema.VENTAS_SEN_NULL_STRINGS


def _order_ventas_sen_columns(df: pd.DataFrame) -> pd.DataFrame:
    ordered_df = df.reindex(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))
    return ordered_df.reset_index(drop=True)


__all__ = [
    "DuplicateVentasSenLibresColumnsError",
    "MissingVentasSenLibresColumnsError",
    "VentasSenLibresError",
    "VentasSenLibresNumericConversionError",
    "VentasSenLibresPeriodError",
    "VentasSenLibresTipoError",
    "build_ventas_sen_libres_dataframe",
    "empty_ventas_sen_libres_dataframe",
    "get_ventas_sen_libres_required_columns",
]
