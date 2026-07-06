from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral, Real
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})


class EnsMercadoLibreError(ValueError):
    """Error base para ingesta de ENS Mercado Libre."""


class EnsMercadoLibreFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo ENS Mercado Libre esperado."""


class EnsMercadoLibreInvalidFileError(EnsMercadoLibreError):
    """Error cuando la ruta o extensión del archivo ENS no es válida."""


class EnsMercadoLibreAmbiguousFileError(EnsMercadoLibreError):
    """Error cuando el patrón mensual ENS encuentra más de un archivo."""


class EnsMercadoLibreReadError(EnsMercadoLibreError):
    """Error cuando no se puede leer la hoja requerida del archivo ENS."""


class DuplicateEnsMercadoLibreColumnsError(EnsMercadoLibreError):
    """Error por encabezados duplicados después de normalizar columnas."""

    def __init__(self, *, duplicate_columns: Iterable[str]) -> None:
        self.duplicate_columns = tuple(duplicate_columns)

        message = (
            "El archivo ENS Mercado Libre contiene columnas duplicadas después "
            f"de normalizar encabezados: {self.duplicate_columns}."
        )
        super().__init__(message)


class MissingEnsMercadoLibreColumnsError(EnsMercadoLibreError):
    """Error por columnas faltantes en ENS Mercado Libre."""

    def __init__(
        self,
        *,
        missing_columns: Iterable[str],
        required_columns: Iterable[str],
        available_columns: Iterable[str],
    ) -> None:
        self.missing_columns = tuple(missing_columns)
        self.required_columns = tuple(required_columns)
        self.available_columns = tuple(available_columns)

        message = (
            "Faltan columnas requeridas en ENS Mercado Libre. "
            f"Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}. "
            f"Disponibles: {self.available_columns}."
        )
        super().__init__(message)


class EnsMercadoLibreNumericConversionError(EnsMercadoLibreError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        super().__init__(
            "No fue posible convertir a número una columna requerida de "
            f"ENS Mercado Libre: {column!r}."
        )


class EnsMercadoLibrePeriodError(EnsMercadoLibreError):
    """Error por identificador de periodo inválido."""


def find_ens_mercado_libre_file(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
) -> Path:
    """Busca el archivo mensual ENS Mercado Libre usando el patrón oficial.

    Ejemplo esperado para mayo 2026:
    `*ENS_Mercado_Libre_2605.xlsx`.
    """
    directory = _normalize_directory_path(inputs_dir)
    period = _normalize_yymm(yymm)
    pattern = schema.ENS_MERCADO_LIBRE_GLOB_PATTERN_TEMPLATE.format(yymm=period)
    matches = tuple(sorted(directory.glob(pattern)))

    if not matches:
        raise EnsMercadoLibreFileNotFoundError(
            "No se encontró archivo ENS Mercado Libre para el periodo "
            f"{period!r} en {str(directory)!r} con patrón {pattern!r}."
        )

    if len(matches) > 1:
        raise EnsMercadoLibreAmbiguousFileError(
            "Se encontró más de un archivo ENS Mercado Libre para el periodo "
            f"{period!r}. Archivos encontrados: {matches}."
        )

    return matches[0]


def read_ens_mercado_libre(
    file_path: str | Path,
    *,
    sheet_name: str = schema.ENS_MERCADO_LIBRE_SHEET_NAME,
    strict_mwh_numeric: bool = True,
) -> pd.DataFrame:
    """Lee y prepara el archivo mensual ENS Mercado Libre.

    Responsabilidades de esta capa:
    - validar existencia y extensión del archivo;
    - leer la hoja `DATA`;
    - normalizar encabezados, incluyendo BOM en `Clave Año_Mes`;
    - validar el contrato mínimo de columnas;
    - normalizar texto operativo;
    - convertir `MWh` a número cuando `strict_mwh_numeric=True`.

    El modo `strict_mwh_numeric=False` existe para flujos que deben corregir
    valores `MWh` inválidos usando otra fuente oficial antes de la conversión
    final, por ejemplo Balance Físico. En ese modo, `MWh` queda normalizado
    como valor fuente, pero no se convierte ni se valida numéricamente todavía.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    try:
        df = pd.read_excel(path, sheet_name=sheet_name)
    except Exception as exc:
        raise EnsMercadoLibreReadError(
            f"No fue posible leer la hoja {sheet_name!r} desde {str(path)!r}."
        ) from exc

    return prepare_ens_mercado_libre_dataframe(
        df,
        strict_mwh_numeric=strict_mwh_numeric,
    )


def read_ens_mercado_libre_for_period(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
    sheet_name: str = schema.ENS_MERCADO_LIBRE_SHEET_NAME,
    strict_mwh_numeric: bool = True,
) -> pd.DataFrame:
    """Busca y lee el archivo ENS Mercado Libre correspondiente a `yymm`."""
    file_path = find_ens_mercado_libre_file(inputs_dir, yymm=yymm)

    return read_ens_mercado_libre(
        file_path,
        sheet_name=sheet_name,
        strict_mwh_numeric=strict_mwh_numeric,
    )


def prepare_ens_mercado_libre_dataframe(
    df: pd.DataFrame,
    *,
    strict_mwh_numeric: bool = True,
) -> pd.DataFrame:
    """Prepara un DataFrame ya leído desde ENS Mercado Libre.

    Esta función permite probar la ingesta sin depender de archivos Excel
    reales.

    Por defecto mantiene el contrato histórico estricto: `MWh` debe ser
    convertible a número. Si `strict_mwh_numeric=False`, la columna `MWh` se
    conserva como valor fuente normalizado para que una etapa posterior pueda
    corregirla con una fuente externa y luego forzar la conversión final.
    """
    _ensure_dataframe(df)

    prepared_df = df.copy(deep=True)
    normalized_columns = _normalize_columns(prepared_df.columns)

    _validate_no_duplicate_columns(normalized_columns)

    prepared_df.columns = normalized_columns

    _validate_required_columns(prepared_df)
    prepared_df = _order_required_then_extra_columns(prepared_df)

    for column in _get_text_columns():
        prepared_df[column] = prepared_df[column].map(_normalize_text_value)

    if strict_mwh_numeric:
        prepared_df[schema.ENS_MWH_COLUMN] = _coerce_required_numeric_column(
            prepared_df,
            schema.ENS_MWH_COLUMN,
        )
    else:
        prepared_df[schema.ENS_MWH_COLUMN] = prepared_df[schema.ENS_MWH_COLUMN].map(
            _normalize_numeric_source_value
        )

    return prepared_df.reset_index(drop=True)


def coerce_ens_mercado_libre_mwh_column(df: pd.DataFrame) -> pd.DataFrame:
    """Retorna una copia del ENS con `MWh` convertido estrictamente a float.

    Esta función es útil después de corregir valores fuente inválidos mediante
    una regla externa, manteniendo una validación final equivalente al modo
    estricto histórico.
    """
    _ensure_dataframe(df)

    result_df = df.copy(deep=True)
    _validate_columns_present(
        result_df,
        required_columns=(schema.ENS_MWH_COLUMN,),
    )

    result_df[schema.ENS_MWH_COLUMN] = _coerce_required_numeric_column(
        result_df,
        schema.ENS_MWH_COLUMN,
    )

    return result_df.reset_index(drop=True)


def get_ens_mercado_libre_mwh_invalid_mask(df: pd.DataFrame) -> pd.Series:
    """Identifica filas cuyo `MWh` no puede convertirse a número.

    La máscara incluye valores nulos, vacíos o textos no convertibles. El índice
    de salida conserva el índice del DataFrame recibido para facilitar trazas y
    alertas operacionales.
    """
    _ensure_dataframe(df)
    _validate_columns_present(
        df,
        required_columns=(schema.ENS_MWH_COLUMN,),
    )

    normalized = df[schema.ENS_MWH_COLUMN].map(_normalize_numeric_source_value)
    numeric = pd.to_numeric(normalized, errors="coerce")

    return pd.Series(numeric.isna(), index=df.index)


def get_ens_mercado_libre_required_columns() -> tuple[str, ...]:
    """Retorna columnas mínimas requeridas desde ENS Mercado Libre."""
    return schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        normalized_value = file_path.strip()

        if not normalized_value:
            raise EnsMercadoLibreInvalidFileError(
                "La ruta del archivo ENS Mercado Libre no puede estar vacía."
            )

        return Path(normalized_value)

    raise EnsMercadoLibreInvalidFileError(
        "La ruta del archivo ENS Mercado Libre debe ser str o pathlib.Path."
    )


def _normalize_directory_path(inputs_dir: str | Path) -> Path:
    directory = _normalize_file_path(inputs_dir)

    if not directory.exists():
        raise EnsMercadoLibreFileNotFoundError(
            f"No existe el directorio de insumos ENS Mercado Libre: {str(directory)!r}."
        )

    if not directory.is_dir():
        raise EnsMercadoLibreInvalidFileError(
            "La ruta de insumos ENS Mercado Libre debe ser un directorio. "
            f"Ruta recibida: {str(directory)!r}."
        )

    return directory


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise EnsMercadoLibreFileNotFoundError(
            f"No existe el archivo ENS Mercado Libre: {str(path)!r}."
        )

    if not path.is_file():
        raise EnsMercadoLibreInvalidFileError(
            f"La ruta ENS Mercado Libre no corresponde a un archivo. Ruta recibida: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise EnsMercadoLibreInvalidFileError(
            "El archivo ENS Mercado Libre debe tener extensión .xlsx o .xlsm. "
            f"Ruta recibida: {str(path)!r}."
        )


def _normalize_yymm(yymm: str | int) -> str:
    if isinstance(yymm, bool):
        raise EnsMercadoLibrePeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    if isinstance(yymm, Integral):
        period = f"{int(yymm):04d}"
    elif isinstance(yymm, str):
        period = yymm.strip()
    else:
        raise EnsMercadoLibrePeriodError(
            "El periodo yymm debe ser str o int con formato de cuatro dígitos."
        )

    if len(period) != 4 or not period.isdigit():
        raise EnsMercadoLibrePeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    month = int(period[2:4])
    if month < 1 or month > 12:
        raise EnsMercadoLibrePeriodError("El periodo yymm contiene un mes fuera del rango 01..12.")

    return period


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise EnsMercadoLibreError("El insumo ENS Mercado Libre debe ser un pandas.DataFrame.")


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
        raise DuplicateEnsMercadoLibreColumnsError(
            duplicate_columns=duplicate_columns,
        )


def _validate_required_columns(df: pd.DataFrame) -> None:
    _validate_columns_present(
        df,
        required_columns=tuple(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS),
    )


def _validate_columns_present(
    df: pd.DataFrame,
    *,
    required_columns: Iterable[str],
) -> None:
    available_columns = tuple(str(column) for column in df.columns)
    available_column_set = set(available_columns)
    required_columns_tuple = tuple(required_columns)

    missing_columns = tuple(
        column for column in required_columns_tuple if column not in available_column_set
    )

    if missing_columns:
        raise MissingEnsMercadoLibreColumnsError(
            missing_columns=missing_columns,
            required_columns=required_columns_tuple,
            available_columns=available_columns,
        )


def _order_required_then_extra_columns(df: pd.DataFrame) -> pd.DataFrame:
    required_columns = list(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS)
    extra_columns = [
        column for column in df.columns if column not in schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
    ]

    return df.loc[:, [*required_columns, *extra_columns]].copy()


def _get_text_columns() -> tuple[str, ...]:
    return tuple(
        column
        for column in schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
        if column != schema.ENS_MWH_COLUMN
    )


def _coerce_required_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    normalized = df[column].map(_normalize_numeric_source_value)

    try:
        numeric = pd.to_numeric(normalized, errors="raise")
    except (TypeError, ValueError) as exc:
        raise EnsMercadoLibreNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise EnsMercadoLibreNumericConversionError(column=column)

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
        return ""

    if isinstance(value, bool):
        return str(value).strip()

    if isinstance(value, Integral):
        return str(int(value))

    if isinstance(value, Real):
        numeric_value = float(value)

        if numeric_value.is_integer():
            return str(int(numeric_value))

    return str(value).replace("\ufeff", "").strip()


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


__all__ = [
    "DuplicateEnsMercadoLibreColumnsError",
    "EnsMercadoLibreAmbiguousFileError",
    "EnsMercadoLibreError",
    "EnsMercadoLibreFileNotFoundError",
    "EnsMercadoLibreInvalidFileError",
    "EnsMercadoLibreNumericConversionError",
    "EnsMercadoLibrePeriodError",
    "EnsMercadoLibreReadError",
    "MissingEnsMercadoLibreColumnsError",
    "coerce_ens_mercado_libre_mwh_column",
    "find_ens_mercado_libre_file",
    "get_ens_mercado_libre_mwh_invalid_mask",
    "get_ens_mercado_libre_required_columns",
    "prepare_ens_mercado_libre_dataframe",
    "read_ens_mercado_libre",
    "read_ens_mercado_libre_for_period",
]
