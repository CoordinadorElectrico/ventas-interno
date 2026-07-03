"""
Normalización de datos regulados desde la ingesta de Balance Asignación DX.

Este módulo pertenece a la capa STAGING de v0.1.

Responsabilidad:
    - Recibir la salida cruda de `read_asignacion_dx()`.
    - Validar que existan las columnas crudas esperadas.
    - Renombrar columnas a nombres internos estandarizados.
    - Limpiar campos de texto básicos.
    - Convertir columnas numéricas críticas.
    - Preservar metadatos de trazabilidad.
    - Entregar un DataFrame staging listo para reglas posteriores.

Fuera de alcance:
    - No calcula VENTAR.
    - No aplica excepción Mataquito.
    - No homologa empresa.
    - No homologa grupo de empresas.
    - No homologa suministrador.
    - No genera reportes.
    - No compara contra "Ventas Reguladas.xlsx".

La salida esperada de este módulo es el dataset `stg_regulados`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

import pandas as pd

RAW_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (
    "Bloque Regulado",
    "Suministrador",
    "kWh Punto Suministro 1",
    "%",
    "Físico [KWh]",
    "Monetario [$]",
    "source_file",
    "source_path",
    "source_sheet",
    "source_row",
    "year",
    "month",
    "yymm",
)

RAW_TO_STAGING_COLUMN_MAP: Final[dict[str, str]] = {
    "Bloque Regulado": "bloque_regulado",
    "Suministrador": "suministrador_origen",
    "kWh Punto Suministro 1": "kwh_punto_suministro",
    "%": "porcentaje",
    "Físico [KWh]": "fisico_kwh",
    "Monetario [$]": "monetario_clp",
    "source_file": "source_file",
    "source_path": "source_path",
    "source_sheet": "source_sheet",
    "source_row": "source_row",
    "year": "year",
    "month": "month",
    "yymm": "yymm",
}

STAGING_COLUMNS: Final[tuple[str, ...]] = (
    "year",
    "month",
    "yymm",
    "bloque_regulado",
    "suministrador_origen",
    "kwh_punto_suministro",
    "porcentaje",
    "fisico_kwh",
    "monetario_clp",
    "source_file",
    "source_path",
    "source_sheet",
    "source_row",
)

TEXT_COLUMNS: Final[tuple[str, ...]] = (
    "bloque_regulado",
    "suministrador_origen",
    "source_file",
    "source_path",
    "source_sheet",
    "yymm",
)

NUMERIC_COLUMNS: Final[tuple[str, ...]] = (
    "kwh_punto_suministro",
    "porcentaje",
    "fisico_kwh",
    "monetario_clp",
)

INTEGER_COLUMNS: Final[tuple[str, ...]] = (
    "year",
    "month",
    "source_row",
)

FORBIDDEN_STAGING_COLUMNS: Final[tuple[str, ...]] = (
    "empresa",
    "grupo_empresas",
    "suministrador",
    "tipo_calculo",
    "ventar_mwh",
)


class ReguladosStagingError(Exception):
    """Error base para problemas de normalización staging de regulados."""


class MissingRawColumnsError(ReguladosStagingError):
    """Error cuando faltan columnas crudas requeridas."""


class NumericConversionError(ReguladosStagingError):
    """Error cuando una columna crítica no puede convertirse a numérico."""


class IntegerConversionError(ReguladosStagingError):
    """Error cuando una columna crítica no puede convertirse a entero."""


class ForbiddenStagingColumnError(ReguladosStagingError):
    """Error cuando aparecen columnas que pertenecen a etapas posteriores."""


@dataclass(frozen=True)
class ReguladosStagingConfig:
    """
    Configuración de normalización para regulados.

    Attributes:
        strip_text:
            Si es True, limpia espacios exteriores y caracteres invisibles en campos de texto.
        convert_numeric:
            Si es True, convierte las columnas numéricas críticas.
        convert_integer_metadata:
            Si es True, convierte metadatos enteros (`year`, `month`, `source_row`).
        preserve_extra_columns:
            Si es True, mantiene columnas adicionales al final.
            Por defecto es False para que staging tenga contrato estricto.
    """

    strip_text: bool = True
    convert_numeric: bool = True
    convert_integer_metadata: bool = True
    preserve_extra_columns: bool = False


def normalize_regulados(
    raw_df: pd.DataFrame,
    config: ReguladosStagingConfig | None = None,
) -> pd.DataFrame:
    """
    Normaliza datos crudos de Asignación DX hacia el dataset `stg_regulados`.

    Args:
        raw_df:
            DataFrame crudo generado por `read_asignacion_dx()`.
        config:
            Configuración opcional de normalización.

    Returns:
        DataFrame staging con columnas internas estandarizadas:
            - year
            - month
            - yymm
            - bloque_regulado
            - suministrador_origen
            - kwh_punto_suministro
            - porcentaje
            - fisico_kwh
            - monetario_clp
            - source_file
            - source_path
            - source_sheet
            - source_row

    Raises:
        MissingRawColumnsError:
            Si falta una columna cruda requerida.
        NumericConversionError:
            Si una columna numérica crítica contiene valores no convertibles.
        IntegerConversionError:
            Si un metadato entero contiene valores no convertibles.
        ForbiddenStagingColumnError:
            Si aparecen columnas propias de etapas posteriores.

    Notes:
        Esta función no calcula `VENTAR` y no debe agregar campos de negocio posteriores
        como `empresa`, `grupo_empresas`, `tipo_calculo` o `ventar_mwh`.
    """
    config = config or ReguladosStagingConfig()

    _validate_dataframe(raw_df)
    _validate_no_forbidden_columns(raw_df.columns)
    _validate_raw_required_columns(raw_df.columns)

    staging_df = _rename_raw_columns(raw_df)

    if config.strip_text:
        staging_df = _clean_text_columns(staging_df)

    if config.convert_numeric:
        staging_df = _convert_numeric_columns(staging_df)

    if config.convert_integer_metadata:
        staging_df = _convert_integer_columns(staging_df)

    _validate_no_forbidden_columns(staging_df.columns)

    staging_df = _order_staging_columns(
        staging_df,
        preserve_extra_columns=config.preserve_extra_columns,
    )

    return staging_df.reset_index(drop=True)


def get_staging_columns() -> tuple[str, ...]:
    """
    Retorna el contrato de columnas del dataset `stg_regulados`.

    Returns:
        Tupla de columnas staging en orden oficial.
    """
    return STAGING_COLUMNS


def get_raw_required_columns() -> tuple[str, ...]:
    """
    Retorna las columnas crudas requeridas desde la ingesta.

    Returns:
        Tupla de columnas requeridas.
    """
    return RAW_REQUIRED_COLUMNS


def _validate_dataframe(raw_df: pd.DataFrame) -> None:
    """
    Valida que la entrada sea un DataFrame.

    Args:
        raw_df:
            Objeto recibido.

    Raises:
        ReguladosStagingError:
            Si la entrada no es un DataFrame.
    """
    if not isinstance(raw_df, pd.DataFrame):
        raise ReguladosStagingError(
            f"normalize_regulados espera un pandas.DataFrame. "
            f"Tipo recibido: {type(raw_df).__name__}"
        )


def _validate_raw_required_columns(columns: pd.Index | list[str] | tuple[str, ...]) -> None:
    """
    Valida existencia de columnas crudas requeridas.

    Args:
        columns:
            Columnas presentes en el DataFrame crudo.

    Raises:
        MissingRawColumnsError:
            Si faltan columnas requeridas.
    """
    existing = set(str(column) for column in columns)
    missing = [column for column in RAW_REQUIRED_COLUMNS if column not in existing]

    if missing:
        missing_text = ", ".join(missing)
        existing_text = ", ".join(str(column) for column in columns)
        raise MissingRawColumnsError(
            "Faltan columnas requeridas para normalizar regulados. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {existing_text}"
        )


def _validate_no_forbidden_columns(columns: pd.Index | list[str] | tuple[str, ...]) -> None:
    """
    Evita que staging incorpore campos propios de etapas posteriores.

    Args:
        columns:
            Columnas presentes.

    Raises:
        ForbiddenStagingColumnError:
            Si aparecen columnas prohibidas para esta etapa.
    """
    existing = set(str(column) for column in columns)
    forbidden = [column for column in FORBIDDEN_STAGING_COLUMNS if column in existing]

    if forbidden:
        forbidden_text = ", ".join(forbidden)
        raise ForbiddenStagingColumnError(
            "El dataset de normalización no debe contener campos de etapas posteriores. "
            f"Columnas no permitidas en staging: {forbidden_text}"
        )


def _rename_raw_columns(raw_df: pd.DataFrame) -> pd.DataFrame:
    """
    Renombra columnas crudas a columnas internas.

    Args:
        raw_df:
            DataFrame crudo validado.

    Returns:
        DataFrame con columnas renombradas.
    """
    result = raw_df.rename(columns=RAW_TO_STAGING_COLUMN_MAP).copy()
    return result


def _clean_text_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Limpia columnas de texto de staging.

    La limpieza es deliberadamente conservadora:
        - Convierte strings vacíos o espacios a string vacío.
        - Remueve BOM.
        - Reemplaza espacios no separables.
        - Recorta espacios exteriores.
        - No cambia mayúsculas/minúsculas.
        - No homologa nombres.
        - No elimina espacios internos legítimos.

    Args:
        df:
            DataFrame staging.

    Returns:
        DataFrame con textos limpiados.
    """
    result = df.copy()

    for column in TEXT_COLUMNS:
        if column not in result.columns:
            continue

        result[column] = result[column].map(_clean_text_value)

    return result


def _clean_text_value(value: object) -> object:
    """
    Limpia un valor textual conservando nulos.

    Args:
        value:
            Valor original.

    Returns:
        Valor limpiado si es string; valor original en otros casos.
    """
    if pd.isna(value):
        return value

    if not isinstance(value, str):
        return value

    return value.replace("\ufeff", "").replace("\xa0", " ").strip()


def _convert_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte columnas numéricas críticas.

    Args:
        df:
            DataFrame staging.

    Returns:
        DataFrame con columnas numéricas convertidas.

    Raises:
        NumericConversionError:
            Si algún valor no nulo no puede convertirse.
    """
    result = df.copy()

    for column in NUMERIC_COLUMNS:
        result[column] = _to_numeric_strict(result[column], column_name=column)

    return result


def _to_numeric_strict(series: pd.Series, column_name: str) -> pd.Series:
    """
    Convierte una serie a numérico fallando si existen valores no convertibles.

    Args:
        series:
            Serie original.
        column_name:
            Nombre de la columna para mensajes de error.

    Returns:
        Serie numérica.

    Raises:
        NumericConversionError:
            Si hay valores no nulos no convertibles.
    """
    cleaned = series.map(_prepare_numeric_value)
    converted = pd.to_numeric(cleaned, errors="coerce")

    invalid_mask = cleaned.notna() & converted.isna()

    if invalid_mask.any():
        invalid_rows = _format_invalid_rows(
            series=series,
            invalid_mask=invalid_mask,
        )
        raise NumericConversionError(
            f"No fue posible convertir la columna '{column_name}' a numérico. "
            f"Valores inválidos: {invalid_rows}"
        )

    return converted


def _prepare_numeric_value(value: object) -> object:
    """
    Prepara un valor antes de convertirlo a numérico.

    La regla es conservadora:
        - Conserva nulos.
        - Si es string, limpia espacios exteriores, BOM y separador no separable.
        - Si queda string vacío, se considera nulo.
        - No interpreta separadores de miles de forma automática para evitar errores
          silenciosos entre formatos locales e internacionales.

    Args:
        value:
            Valor original.

    Returns:
        Valor preparado para `pd.to_numeric`.
    """
    if pd.isna(value):
        return value

    if not isinstance(value, str):
        return value

    cleaned = value.replace("\ufeff", "").replace("\xa0", " ").strip()

    if cleaned == "":
        return pd.NA

    return cleaned


def _convert_integer_columns(df: pd.DataFrame) -> pd.DataFrame:
    """
    Convierte metadatos enteros críticos.

    Args:
        df:
            DataFrame staging.

    Returns:
        DataFrame con columnas enteras convertidas.

    Raises:
        IntegerConversionError:
            Si algún valor no nulo no puede convertirse a entero exacto.
    """
    result = df.copy()

    for column in INTEGER_COLUMNS:
        result[column] = _to_integer_strict(result[column], column_name=column)

    return result


def _to_integer_strict(series: pd.Series, column_name: str) -> pd.Series:
    """
    Convierte una serie a entero nullable de pandas.

    La conversión exige que los valores sean enteros exactos. Por ejemplo, `2026.0`
    es aceptado, pero `2026.5` no.

    Args:
        series:
            Serie original.
        column_name:
            Nombre de columna para mensajes de error.

    Returns:
        Serie con dtype `Int64`.

    Raises:
        IntegerConversionError:
            Si hay valores no convertibles o con decimales no enteros.
    """
    cleaned = series.map(_prepare_numeric_value)
    converted = pd.to_numeric(cleaned, errors="coerce")

    invalid_mask = cleaned.notna() & converted.isna()

    if invalid_mask.any():
        invalid_rows = _format_invalid_rows(
            series=series,
            invalid_mask=invalid_mask,
        )
        raise IntegerConversionError(
            f"No fue posible convertir la columna '{column_name}' a entero. "
            f"Valores inválidos: {invalid_rows}"
        )

    non_integer_mask = converted.notna() & (converted % 1 != 0)

    if non_integer_mask.any():
        invalid_rows = _format_invalid_rows(
            series=series,
            invalid_mask=non_integer_mask,
        )
        raise IntegerConversionError(
            f"La columna '{column_name}' contiene valores no enteros. "
            f"Valores inválidos: {invalid_rows}"
        )

    return converted.astype("Int64")


def _format_invalid_rows(series: pd.Series, invalid_mask: pd.Series, max_items: int = 10) -> str:
    """
    Formatea filas inválidas para mensajes de error.

    Args:
        series:
            Serie original.
        invalid_mask:
            Máscara booleana de valores inválidos.
        max_items:
            Máximo de ejemplos a incluir.

    Returns:
        Texto con índice y valor inválido.
    """
    invalid_examples = series.loc[invalid_mask].head(max_items)

    formatted = [f"index={index}, value={value!r}" for index, value in invalid_examples.items()]

    total_invalid = int(invalid_mask.sum())

    if total_invalid > max_items:
        formatted.append(f"... {total_invalid - max_items} valores adicionales")

    return "; ".join(formatted)


def _order_staging_columns(
    df: pd.DataFrame,
    *,
    preserve_extra_columns: bool,
) -> pd.DataFrame:
    """
    Ordena columnas según contrato staging.

    Args:
        df:
            DataFrame staging.
        preserve_extra_columns:
            Si es True, mantiene columnas no contractuales al final.

    Returns:
        DataFrame con orden de columnas definido.
    """
    result = df.copy()

    base_columns = [column for column in STAGING_COLUMNS if column in result.columns]

    if preserve_extra_columns:
        extra_columns = [column for column in result.columns if column not in base_columns]
        return result.loc[:, [*base_columns, *extra_columns]]

    return result.loc[:, base_columns]
