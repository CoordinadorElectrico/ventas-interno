from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EMPTY_TEXT: Final[str] = ""

DICCIONARIO_ENTIDAD_ORIGEN_COLUMN: Final[str] = "ORIGEN"
DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN: Final[str] = "HOMOLOGADO"

DICCIONARIO_CLIENTE2_ORIGEN_COLUMN: Final[str] = schema.SEN_CLIENTE2_COLUMN
DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN: Final[str] = schema.SEN_CLIENTE_COLUMN

DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN: Final[str] = schema.SEN_CLIENTE2_COLUMN


@dataclass(frozen=True, slots=True)
class VentasSenDiccionarioData:
    """Diccionarios normalizados para completar campos derivados Ventas SEN."""

    entidades: pd.DataFrame
    clientes: pd.DataFrame
    retiro_cero: pd.DataFrame


class VentasSenDiccionarioError(ValueError):
    """Error base para aplicación de diccionario Ventas SEN."""


class MissingVentasSenDiccionarioColumnsError(VentasSenDiccionarioError):
    """Error por columnas faltantes en DATA o diccionarios Ventas SEN."""

    def __init__(
        self,
        *,
        context: str,
        missing_columns: Iterable[str],
        required_columns: Iterable[str],
    ) -> None:
        self.context = context
        self.missing_columns = tuple(missing_columns)
        self.required_columns = tuple(required_columns)

        message = (
            "Faltan columnas requeridas para aplicar diccionario Ventas SEN. "
            f"Contexto: {self.context!r}. "
            f"Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}."
        )
        super().__init__(message)


class DuplicateVentasSenDiccionarioKeysError(VentasSenDiccionarioError):
    """Error por claves duplicadas con homologaciones inconsistentes."""

    def __init__(
        self,
        *,
        context: str,
        key_column: str,
        duplicate_keys: Iterable[str],
    ) -> None:
        self.context = context
        self.key_column = key_column
        self.duplicate_keys = tuple(duplicate_keys)

        message = (
            "El diccionario Ventas SEN contiene claves duplicadas con valores "
            f"inconsistentes. Contexto: {self.context!r}. "
            f"Columna clave: {self.key_column!r}. "
            f"Claves duplicadas: {self.duplicate_keys}."
        )
        super().__init__(message)


class VentasSenDiccionarioNumericConversionError(VentasSenDiccionarioError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        super().__init__(
            "No fue posible convertir a número una columna requerida para "
            f"aplicar diccionario Ventas SEN: {column!r}."
        )


def apply_ventas_sen_diccionario(
    ventas_sen_df: pd.DataFrame,
    *,
    dictionary_data: VentasSenDiccionarioData,
) -> pd.DataFrame:
    """Aplica diccionario histórico y calcula campos derivados de Ventas SEN.

    Reglas implementadas:
    - `RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS`:
      lookup del campo `_O` contra diccionario de entidades.
    - `CLIENTE SUMINISTRADO POR`:
      si `CLIENTE SUMINISTRADO POR_O` viene vacío, usa el `RECONOCE`
      homologado; si no, homologa `CLIENTE SUMINISTRADO POR_O`.
    - `RUTCLIENTEPUNTO DE CONEXIÓN`:
      concatena `RUTCLIENTE` + `PUNTO DE CONEXIÓN`.
    - `CLIENTE`:
      lookup de `CLIENTE2` en diccionario de clientes; si no encuentra, usa
      `CLIENTE2`.
    - `RETIRO`:
      si `CLIENTE2` está en diccionario de retiro cero, usa 0; si no, usa
      `ENERGIA2`.

    La función no muta el DataFrame original ni los diccionarios recibidos.
    """
    _ensure_dataframe(ventas_sen_df, context="DATA")
    _ensure_dictionary_data(dictionary_data)

    entidades_df = prepare_diccionario_entidades_dataframe(dictionary_data.entidades)
    clientes_df = prepare_diccionario_clientes_dataframe(dictionary_data.clientes)
    retiro_cero_df = prepare_diccionario_retiro_cero_dataframe(dictionary_data.retiro_cero)

    _validate_required_columns(
        ventas_sen_df,
        required_columns=_get_required_data_columns(),
        context="DATA",
    )

    result_df = ventas_sen_df.copy(deep=True)

    _normalize_text_columns_inplace(result_df)
    result_df[schema.SEN_ENERGIA2_COLUMN] = _coerce_numeric_column(
        result_df,
        schema.SEN_ENERGIA2_COLUMN,
    )

    entidades_lookup = _build_lookup_mapping(
        entidades_df,
        key_column=DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
        value_column=DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,
    )
    clientes_lookup = _build_lookup_mapping(
        clientes_df,
        key_column=DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
        value_column=DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,
    )
    retiro_cero_keys = _build_key_set(
        retiro_cero_df,
        key_column=DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN,
    )

    result_df[schema.SEN_RETIRO_BALANCES_COLUMN] = result_df[
        schema.SEN_RETIRO_BALANCES_ORIG_COLUMN
    ].map(lambda value: _lookup_or_source(value, entidades_lookup))

    result_df[schema.SEN_CLIENTE_SUMINISTRADO_COLUMN] = result_df.apply(
        lambda row: _resolve_cliente_suministrado(row, entidades_lookup),
        axis=1,
    )

    result_df[schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN] = (
        result_df[schema.SEN_RUT_CLIENTE_COLUMN] + result_df[schema.SEN_PUNTO_CONEXION_COLUMN]
    )

    result_df[schema.SEN_CLIENTE_COLUMN] = result_df[schema.SEN_CLIENTE2_COLUMN].map(
        lambda value: _lookup_or_source(value, clientes_lookup)
    )

    result_df[schema.SEN_RETIRO_COLUMN] = result_df.apply(
        lambda row: _resolve_retiro(row, retiro_cero_keys),
        axis=1,
    )

    return _order_ventas_sen_columns(result_df)


def build_ventas_sen_diccionario_data(
    *,
    entidades_df: pd.DataFrame,
    clientes_df: pd.DataFrame,
    retiro_cero_df: pd.DataFrame,
) -> VentasSenDiccionarioData:
    """Construye el objeto de diccionarios normalizados Ventas SEN."""
    return VentasSenDiccionarioData(
        entidades=prepare_diccionario_entidades_dataframe(entidades_df),
        clientes=prepare_diccionario_clientes_dataframe(clientes_df),
        retiro_cero=prepare_diccionario_retiro_cero_dataframe(retiro_cero_df),
    )


def prepare_diccionario_entidades_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza lookup de entidades: origen -> homologado."""
    return _prepare_lookup_dataframe(
        df,
        required_columns=get_diccionario_entidades_columns(),
        key_column=DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
        value_columns=(DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,),
        context="diccionario_entidades",
    )


def prepare_diccionario_clientes_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza lookup de clientes: CLIENTE2 -> CLIENTE."""
    return _prepare_lookup_dataframe(
        df,
        required_columns=get_diccionario_clientes_columns(),
        key_column=DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
        value_columns=(DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,),
        context="diccionario_clientes",
    )


def prepare_diccionario_retiro_cero_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Normaliza diccionario de CLIENTE2 cuyo RETIRO debe quedar en cero."""
    _ensure_dataframe(df, context="diccionario_retiro_cero")
    _validate_required_columns(
        df,
        required_columns=get_diccionario_retiro_cero_columns(),
        context="diccionario_retiro_cero",
    )

    prepared_df = df.loc[:, list(get_diccionario_retiro_cero_columns())].copy()
    prepared_df[DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN] = prepared_df[
        DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN
    ].map(_normalize_text_value)

    prepared_df = prepared_df[
        prepared_df[DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN] != _EMPTY_TEXT
    ].copy()

    return prepared_df.drop_duplicates().reset_index(drop=True)


def get_diccionario_entidades_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del diccionario de entidades."""
    return (
        DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
        DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,
    )


def get_diccionario_clientes_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del diccionario de clientes."""
    return (
        DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
        DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,
    )


def get_diccionario_retiro_cero_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del diccionario de retiro cero."""
    return (DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN,)


def _ensure_dataframe(value: object, *, context: str) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenDiccionarioError(
            "El insumo para diccionario Ventas SEN debe ser un pandas.DataFrame. "
            f"Contexto: {context!r}."
        )


def _ensure_dictionary_data(value: object) -> None:
    if not isinstance(value, VentasSenDiccionarioData):
        raise VentasSenDiccionarioError(
            "dictionary_data debe ser una instancia de VentasSenDiccionarioData."
        )


def _get_required_data_columns() -> tuple[str, ...]:
    return tuple(
        getattr(
            schema,
            "VENTAS_SEN_REQUIRED_DATA_COLUMNS",
            schema.VENTAS_SEN_DATA_COLUMNS,
        )
    )


def _validate_required_columns(
    df: pd.DataFrame,
    *,
    required_columns: Iterable[str],
    context: str,
) -> None:
    available_columns = set(df.columns)
    required = tuple(required_columns)
    missing_columns = tuple(column for column in required if column not in available_columns)

    if missing_columns:
        raise MissingVentasSenDiccionarioColumnsError(
            context=context,
            missing_columns=missing_columns,
            required_columns=required,
        )


def _prepare_lookup_dataframe(
    df: pd.DataFrame,
    *,
    required_columns: tuple[str, ...],
    key_column: str,
    value_columns: tuple[str, ...],
    context: str,
) -> pd.DataFrame:
    _ensure_dataframe(df, context=context)
    _validate_required_columns(
        df,
        required_columns=required_columns,
        context=context,
    )

    prepared_df = df.loc[:, list(required_columns)].copy()

    for column in required_columns:
        prepared_df[column] = prepared_df[column].map(_normalize_text_value)

    prepared_df = prepared_df[prepared_df[key_column] != _EMPTY_TEXT].copy()

    if prepared_df.empty:
        return prepared_df.reset_index(drop=True)

    return _deduplicate_lookup_dataframe(
        prepared_df,
        key_column=key_column,
        value_columns=value_columns,
        context=context,
    )


def _deduplicate_lookup_dataframe(
    df: pd.DataFrame,
    *,
    key_column: str,
    value_columns: tuple[str, ...],
    context: str,
) -> pd.DataFrame:
    working_df = df.copy(deep=True)
    working_df["_lookup_key"] = working_df[key_column].map(_normalize_lookup_key)

    conflicting_keys: list[str] = []
    result_rows: list[pd.Series] = []

    grouped_df = working_df.groupby("_lookup_key", dropna=False, sort=False)

    for _, group_df in grouped_df:
        unique_values_df = group_df.loc[:, list(value_columns)].drop_duplicates()

        if len(unique_values_df) > 1:
            conflicting_keys.append(str(group_df[key_column].iloc[0]))
            continue

        result_rows.append(group_df.iloc[0].drop(labels=["_lookup_key"]))

    if conflicting_keys:
        raise DuplicateVentasSenDiccionarioKeysError(
            context=context,
            key_column=key_column,
            duplicate_keys=conflicting_keys,
        )

    if not result_rows:
        return pd.DataFrame(columns=list(df.columns))

    result_df = pd.DataFrame(result_rows)
    return result_df.loc[:, list(df.columns)].reset_index(drop=True)


def _normalize_text_columns_inplace(df: pd.DataFrame) -> None:
    text_columns = tuple(
        column
        for column in schema.VENTAS_SEN_DATA_COLUMNS
        if column
        not in {
            schema.SEN_YEAR_COLUMN,
            schema.SEN_MONTH_COLUMN,
            schema.SEN_ENERGIA2_COLUMN,
            schema.SEN_RETIRO_COLUMN,
        }
    )

    for column in text_columns:
        df[column] = df[column].map(_normalize_text_value)


def _build_lookup_mapping(
    df: pd.DataFrame,
    *,
    key_column: str,
    value_column: str,
) -> dict[str, str]:
    lookup: dict[str, str] = {}

    for _, row in df.iterrows():
        key = _normalize_lookup_key(row[key_column])

        if key:
            lookup[key] = _normalize_text_value(row[value_column])

    return lookup


def _build_key_set(df: pd.DataFrame, *, key_column: str) -> frozenset[str]:
    return frozenset(
        key for key in (_normalize_lookup_key(value) for value in df[key_column]) if key
    )


def _lookup_or_source(value: object, lookup: dict[str, str]) -> str:
    source_value = _normalize_text_value(value)

    if not source_value:
        return _EMPTY_TEXT

    lookup_key = _normalize_lookup_key(source_value)
    mapped_value = lookup.get(lookup_key)

    if mapped_value is None:
        return source_value

    return mapped_value


def _resolve_cliente_suministrado(
    row: pd.Series,
    entidades_lookup: dict[str, str],
) -> str:
    source_value = _normalize_text_value(row[schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN])

    if not source_value:
        return _normalize_text_value(row[schema.SEN_RETIRO_BALANCES_COLUMN])

    return _lookup_or_source(source_value, entidades_lookup)


def _resolve_retiro(row: pd.Series, retiro_cero_keys: frozenset[str]) -> float:
    cliente2_key = _normalize_lookup_key(row[schema.SEN_CLIENTE2_COLUMN])

    if cliente2_key in retiro_cero_keys:
        return 0.0

    return float(row[schema.SEN_ENERGIA2_COLUMN])


def _coerce_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    normalized = df[column].map(_normalize_numeric_source_value)

    try:
        numeric = pd.to_numeric(normalized, errors="raise")
    except (TypeError, ValueError) as exc:
        raise VentasSenDiccionarioNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise VentasSenDiccionarioNumericConversionError(column=column)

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


def _normalize_lookup_key(value: object) -> str:
    return " ".join(_normalize_text_value(value).upper().split())


def _is_null_like(value: object) -> bool:
    if value is None:
        return True

    try:
        is_missing = pd.isna(value)
    except TypeError:
        return False

    if isinstance(is_missing, bool):
        if is_missing:
            return True
    else:
        return False

    text = str(value).replace("\ufeff", "").strip().upper()
    return text in schema.VENTAS_SEN_NULL_STRINGS


def _order_ventas_sen_columns(df: pd.DataFrame) -> pd.DataFrame:
    ordered_df = df.reindex(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))
    return ordered_df.reset_index(drop=True)


__all__ = [
    "DICCIONARIO_CLIENTE2_ORIGEN_COLUMN",
    "DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN",
    "DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN",
    "DICCIONARIO_ENTIDAD_ORIGEN_COLUMN",
    "DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN",
    "DuplicateVentasSenDiccionarioKeysError",
    "MissingVentasSenDiccionarioColumnsError",
    "VentasSenDiccionarioData",
    "VentasSenDiccionarioError",
    "VentasSenDiccionarioNumericConversionError",
    "apply_ventas_sen_diccionario",
    "build_ventas_sen_diccionario_data",
    "get_diccionario_clientes_columns",
    "get_diccionario_entidades_columns",
    "get_diccionario_retiro_cero_columns",
    "prepare_diccionario_clientes_dataframe",
    "prepare_diccionario_entidades_dataframe",
    "prepare_diccionario_retiro_cero_dataframe",
]
