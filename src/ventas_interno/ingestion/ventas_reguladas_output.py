from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.validation.schemas_ventas_sen import (
    REGULADAS_MONTH_COLUMN,
    REGULADAS_VENTAR_COLUMN,
    REGULADAS_YEAR_COLUMN,
    VENTAS_REGULADAS_INPUT_SHEET_NAME,
    VENTAS_REGULADAS_REQUIRED_COLUMNS,
)

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})


class VentasReguladasOutputError(ValueError):
    """Error base para lectura de salida regulada usada por Ventas SEN."""


class VentasReguladasOutputFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo de ventas reguladas."""


class VentasReguladasOutputInvalidFileError(VentasReguladasOutputError):
    """Error cuando el archivo de entrada no tiene extensión Excel válida."""


class VentasReguladasOutputReadError(VentasReguladasOutputError):
    """Error cuando no se puede leer la hoja requerida del archivo Excel."""


class MissingVentasReguladasOutputColumnsError(VentasReguladasOutputError):
    """Error por columnas faltantes en la salida de ventas reguladas."""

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
            "Faltan columnas requeridas en la salida de ventas reguladas. "
            f"Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}. "
            f"Disponibles: {self.available_columns}."
        )
        super().__init__(message)


class VentasReguladasOutputNumericConversionError(VentasReguladasOutputError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        super().__init__(
            "No fue posible convertir a número una columna requerida de "
            f"ventas reguladas: {column!r}."
        )


class VentasReguladasOutputMonthError(VentasReguladasOutputError):
    """Error por meses inválidos en datos o filtros."""


def read_ventas_reguladas_output(
    file_path: str | Path,
    *,
    sheet_name: str = VENTAS_REGULADAS_INPUT_SHEET_NAME,
    months: int | Iterable[int] | None = None,
) -> pd.DataFrame:
    """Lee la salida oficial `ventas_reguladas_YYYY.xlsx`.

    Este lector es el punto de entrada de la etapa `Ventas SEN v0.2` para los
    registros regulados tipo `R`.

    Responsabilidades:
    - validar existencia y extensión del archivo;
    - leer la hoja oficial `ventas_reguladas`;
    - normalizar encabezados;
    - validar columnas mínimas requeridas;
    - convertir `AÑO`, `MES` y `VENTAR` a tipos numéricos controlados;
    - filtrar meses, si se solicita.

    No aplica reglas de negocio de Ventas SEN. Esa transformación ocurre en
    `business.ventas_sen_regulados`.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    try:
        df = pd.read_excel(path, sheet_name=sheet_name)
    except Exception as exc:
        raise VentasReguladasOutputReadError(
            f"No fue posible leer la hoja {sheet_name!r} desde {str(path)!r}."
        ) from exc

    return prepare_ventas_reguladas_output_dataframe(df, months=months)


def prepare_ventas_reguladas_output_dataframe(
    df: pd.DataFrame,
    *,
    months: int | Iterable[int] | None = None,
) -> pd.DataFrame:
    """Prepara un DataFrame ya leído desde la salida regulada.

    Esta función existe para facilitar pruebas unitarias sin depender de archivos
    Excel reales.
    """
    _ensure_dataframe(df)

    prepared_df = df.copy(deep=True)
    prepared_df.columns = _normalize_columns(prepared_df.columns)

    _validate_required_columns(prepared_df)

    prepared_df[REGULADAS_YEAR_COLUMN] = _coerce_integer_column(
        prepared_df,
        REGULADAS_YEAR_COLUMN,
    )
    prepared_df[REGULADAS_MONTH_COLUMN] = _coerce_integer_column(
        prepared_df,
        REGULADAS_MONTH_COLUMN,
    )
    prepared_df[REGULADAS_VENTAR_COLUMN] = _coerce_numeric_column(
        prepared_df,
        REGULADAS_VENTAR_COLUMN,
    )

    _validate_month_column(prepared_df)

    month_filter = _normalize_month_filter(months)
    if month_filter is not None:
        prepared_df = prepared_df[prepared_df[REGULADAS_MONTH_COLUMN].isin(month_filter)].copy()

    return prepared_df.reset_index(drop=True)


def get_ventas_reguladas_output_required_columns() -> tuple[str, ...]:
    """Retorna columnas mínimas requeridas desde la salida regulada v0.1."""
    return VENTAS_REGULADAS_REQUIRED_COLUMNS


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        return Path(file_path)

    raise VentasReguladasOutputInvalidFileError(
        "La ruta del archivo de ventas reguladas debe ser str o pathlib.Path."
    )


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise VentasReguladasOutputFileNotFoundError(
            f"No existe el archivo de ventas reguladas: {str(path)!r}."
        )

    if not path.is_file():
        raise VentasReguladasOutputInvalidFileError(
            f"La ruta de ventas reguladas no corresponde a un archivo: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise VentasReguladasOutputInvalidFileError(
            "El archivo de ventas reguladas debe tener extensión .xlsx o .xlsm. "
            f"Ruta recibida: {str(path)!r}."
        )


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasReguladasOutputError(
            "El insumo de ventas reguladas debe ser un pandas.DataFrame."
        )


def _normalize_columns(columns: Iterable[object]) -> list[str]:
    normalized_columns: list[str] = []

    for column in columns:
        normalized_column = str(column).replace("\ufeff", "").strip()
        normalized_columns.append(normalized_column)

    return normalized_columns


def _validate_required_columns(df: pd.DataFrame) -> None:
    available_columns = tuple(str(column) for column in df.columns)
    available_column_set = set(available_columns)
    required_columns = tuple(VENTAS_REGULADAS_REQUIRED_COLUMNS)

    missing_columns = tuple(
        column for column in required_columns if column not in available_column_set
    )

    if missing_columns:
        raise MissingVentasReguladasOutputColumnsError(
            missing_columns=missing_columns,
            required_columns=required_columns,
            available_columns=available_columns,
        )


def _coerce_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    try:
        numeric = pd.to_numeric(df[column], errors="raise")
    except (TypeError, ValueError) as exc:
        raise VentasReguladasOutputNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise VentasReguladasOutputNumericConversionError(column=column)

    return numeric.astype(float)


def _coerce_integer_column(df: pd.DataFrame, column: str) -> pd.Series:
    numeric = _coerce_numeric_column(df, column)
    non_integer_mask = numeric.mod(1).ne(0)

    if non_integer_mask.any():
        raise VentasReguladasOutputNumericConversionError(column=column)

    return numeric.astype("int64")


def _validate_month_column(df: pd.DataFrame) -> None:
    invalid_month_mask = ~df[REGULADAS_MONTH_COLUMN].between(1, 12)

    if invalid_month_mask.any():
        raise VentasReguladasOutputMonthError(
            "La columna MES de ventas reguladas contiene valores fuera del rango 1..12."
        )


def _normalize_month_filter(
    months: int | Iterable[int] | None,
) -> tuple[int, ...] | None:
    if months is None:
        return None

    if isinstance(months, bool):
        raise VentasReguladasOutputMonthError(
            "El filtro de meses debe contener enteros entre 1 y 12."
        )

    if isinstance(months, Integral):
        raw_months = (int(months),)
    else:
        try:
            raw_months = tuple(months)
        except TypeError as exc:
            raise VentasReguladasOutputMonthError(
                "El filtro de meses debe ser un entero o un iterable de enteros."
            ) from exc

    normalized_months: list[int] = []

    for month in raw_months:
        if isinstance(month, bool) or not isinstance(month, Integral):
            raise VentasReguladasOutputMonthError(
                "El filtro de meses debe contener solo enteros entre 1 y 12."
            )

        month_number = int(month)

        if month_number < 1 or month_number > 12:
            raise VentasReguladasOutputMonthError(
                "El filtro de meses debe contener valores entre 1 y 12."
            )

        normalized_months.append(month_number)

    return tuple(dict.fromkeys(normalized_months))


__all__ = [
    "MissingVentasReguladasOutputColumnsError",
    "VentasReguladasOutputError",
    "VentasReguladasOutputFileNotFoundError",
    "VentasReguladasOutputInvalidFileError",
    "VentasReguladasOutputMonthError",
    "VentasReguladasOutputNumericConversionError",
    "VentasReguladasOutputReadError",
    "get_ventas_reguladas_output_required_columns",
    "prepare_ventas_reguladas_output_dataframe",
    "read_ventas_reguladas_output",
]
