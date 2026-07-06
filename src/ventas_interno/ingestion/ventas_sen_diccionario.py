from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.business.ventas_sen_diccionario import (
    DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
    DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,
    DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,
    DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
    DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN,
    VentasSenDiccionarioData,
    build_ventas_sen_diccionario_data,
)
from ventas_interno.validation import schemas_ventas_sen as schema

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})

_DEFAULT_DICCIONARIO_SHEET_NAME: Final[str] = "diccionario"

_DEFAULT_ENTIDADES_KEY_COLUMN_INDEX: Final[int] = 2
_DEFAULT_ENTIDADES_VALUE_COLUMN_INDEX: Final[int] = 4
_DEFAULT_CLIENTES_KEY_COLUMN_INDEX: Final[int] = 8
_DEFAULT_CLIENTES_VALUE_COLUMN_INDEX: Final[int] = 9
_DEFAULT_RETIRO_CERO_KEY_COLUMN_INDEX: Final[int] = 11


class VentasSenDiccionarioIngestionError(ValueError):
    """Error base para ingesta del diccionario Ventas SEN."""


class VentasSenDiccionarioFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo maestro de diccionario."""


class VentasSenDiccionarioInvalidFileError(VentasSenDiccionarioIngestionError):
    """Error cuando la ruta, extensión o configuración del archivo no es válida."""


class VentasSenDiccionarioReadError(VentasSenDiccionarioIngestionError):
    """Error cuando no se puede leer la hoja de diccionario desde Excel."""


class VentasSenDiccionarioSheetStructureError(
    VentasSenDiccionarioIngestionError,
):
    """Error cuando la hoja no tiene las columnas posicionales esperadas."""

    def __init__(
        self,
        *,
        sheet_name: str,
        required_column_indexes: Iterable[int],
        available_column_count: int,
    ) -> None:
        self.sheet_name = sheet_name
        self.required_column_indexes = tuple(required_column_indexes)
        self.available_column_count = available_column_count

        message = (
            "La hoja de diccionario Ventas SEN no tiene la estructura esperada. "
            f"Hoja: {sheet_name!r}. "
            f"Índices 1-based requeridos: {self.required_column_indexes}. "
            f"Cantidad de columnas disponibles: {available_column_count}."
        )
        super().__init__(message)


def read_ventas_sen_diccionario(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
    header: int | None = 0,
) -> VentasSenDiccionarioData:
    """Lee el archivo maestro de diccionario Ventas SEN.

    Esta función espera una fuente explícita de diccionario, no el archivo final
    `Ventas_SEN_YYYY.xlsx` generado por el proceso.

    Contrato posicional de la hoja:
    - columna B: clave de entidad original;
    - columna D: entidad homologada;
    - columna H: CLIENTE2 original;
    - columna I: CLIENTE homologado;
    - columna K: CLIENTE2 con RETIRO forzado a cero.

    El parámetro `header` queda explícito porque la fuente real puede venir con
    encabezado Excel estándar (`header=0`) o como matriz cruda (`header=None`).
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)

    try:
        raw_df = pd.read_excel(
            path,
            sheet_name=resolved_sheet_name,
            dtype=object,
            header=header,
        )
    except Exception as exc:
        raise VentasSenDiccionarioReadError(
            "No fue posible leer la hoja de diccionario Ventas SEN desde el "
            f"archivo {str(path)!r}. Hoja: {resolved_sheet_name!r}."
        ) from exc

    return prepare_ventas_sen_diccionario_data_from_sheet(
        raw_df,
        sheet_name=resolved_sheet_name,
    )


def prepare_ventas_sen_diccionario_data_from_sheet(
    df: pd.DataFrame,
    *,
    sheet_name: str | None = None,
) -> VentasSenDiccionarioData:
    """Extrae las tablas normalizadas desde la hoja `diccionario`.

    La función no aplica reglas de negocio sobre DATA. Solo separa la hoja
    fuente en los insumos formales que consume `ventas_sen_diccionario.py`.
    """
    _ensure_dataframe(df)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)
    _validate_sheet_structure(df, sheet_name=resolved_sheet_name)

    entidades_df = _extract_entidades_dataframe(df)
    clientes_df = _extract_clientes_dataframe(df)
    retiro_cero_df = _extract_retiro_cero_dataframe(df)

    return build_ventas_sen_diccionario_data(
        entidades_df=entidades_df,
        clientes_df=clientes_df,
        retiro_cero_df=retiro_cero_df,
    )


def get_ventas_sen_diccionario_sheet_column_indexes() -> tuple[int, ...]:
    """Retorna los índices 1-based requeridos desde la hoja `diccionario`."""
    return (
        _get_entidades_key_column_index(),
        _get_entidades_value_column_index(),
        _get_clientes_key_column_index(),
        _get_clientes_value_column_index(),
        _get_retiro_cero_key_column_index(),
    )


def get_ventas_sen_diccionario_sheet_name() -> str:
    """Retorna el nombre de hoja esperado para el diccionario Ventas SEN."""
    return _resolve_sheet_name(None)


def _extract_entidades_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    key_series = _select_column_by_index(df, _get_entidades_key_column_index())
    value_series = _select_column_by_index(df, _get_entidades_value_column_index())

    return pd.DataFrame(
        {
            DICCIONARIO_ENTIDAD_ORIGEN_COLUMN: key_series,
            DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN: value_series,
        }
    )


def _extract_clientes_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    key_series = _select_column_by_index(df, _get_clientes_key_column_index())
    value_series = _select_column_by_index(df, _get_clientes_value_column_index())

    return pd.DataFrame(
        {
            DICCIONARIO_CLIENTE2_ORIGEN_COLUMN: key_series,
            DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN: value_series,
        }
    )


def _extract_retiro_cero_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    key_series = _select_column_by_index(df, _get_retiro_cero_key_column_index())

    return pd.DataFrame(
        {
            DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN: key_series,
        }
    )


def _resolve_sheet_name(sheet_name: str | None) -> str:
    if sheet_name is not None:
        normalized_sheet_name = sheet_name.strip()

        if not normalized_sheet_name:
            raise VentasSenDiccionarioInvalidFileError(
                "El nombre de hoja del diccionario Ventas SEN no puede estar vacío."
            )

        return normalized_sheet_name

    return str(
        getattr(
            schema,
            "VENTAS_SEN_DICTIONARY_SHEET_NAME",
            _DEFAULT_DICCIONARIO_SHEET_NAME,
        )
    )


def _get_entidades_key_column_index() -> int:
    return int(
        getattr(
            schema,
            "DICCIONARIO_ENTIDADES_KEY_COLUMN_INDEX",
            _DEFAULT_ENTIDADES_KEY_COLUMN_INDEX,
        )
    )


def _get_entidades_value_column_index() -> int:
    return int(
        getattr(
            schema,
            "DICCIONARIO_ENTIDADES_VALUE_COLUMN_INDEX",
            _DEFAULT_ENTIDADES_VALUE_COLUMN_INDEX,
        )
    )


def _get_clientes_key_column_index() -> int:
    return int(
        getattr(
            schema,
            "DICCIONARIO_CLIENTES_KEY_COLUMN_INDEX",
            _DEFAULT_CLIENTES_KEY_COLUMN_INDEX,
        )
    )


def _get_clientes_value_column_index() -> int:
    return int(
        getattr(
            schema,
            "DICCIONARIO_CLIENTES_VALUE_COLUMN_INDEX",
            _DEFAULT_CLIENTES_VALUE_COLUMN_INDEX,
        )
    )


def _get_retiro_cero_key_column_index() -> int:
    return int(
        getattr(
            schema,
            "DICCIONARIO_RETIRO_CERO_KEY_COLUMN_INDEX",
            _DEFAULT_RETIRO_CERO_KEY_COLUMN_INDEX,
        )
    )


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        normalized_value = file_path.strip()

        if not normalized_value:
            raise VentasSenDiccionarioInvalidFileError(
                "La ruta del archivo maestro de diccionario Ventas SEN no puede estar vacía."
            )

        return Path(normalized_value)

    raise VentasSenDiccionarioInvalidFileError(
        "La ruta del archivo maestro de diccionario Ventas SEN debe ser str o pathlib.Path."
    )


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise VentasSenDiccionarioFileNotFoundError(
            f"No existe el archivo maestro de diccionario Ventas SEN: {str(path)!r}."
        )

    if not path.is_file():
        raise VentasSenDiccionarioInvalidFileError(
            "La ruta del diccionario Ventas SEN no corresponde a un archivo. "
            f"Ruta recibida: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise VentasSenDiccionarioInvalidFileError(
            "El archivo maestro de diccionario Ventas SEN debe tener extensión "
            f".xlsx o .xlsm. Ruta recibida: {str(path)!r}."
        )


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenDiccionarioIngestionError(
            "La hoja de diccionario Ventas SEN debe ser un pandas.DataFrame."
        )


def _validate_sheet_structure(df: pd.DataFrame, *, sheet_name: str) -> None:
    required_indexes = get_ventas_sen_diccionario_sheet_column_indexes()
    max_required_index = max(required_indexes)
    available_column_count = len(df.columns)

    if available_column_count < max_required_index:
        raise VentasSenDiccionarioSheetStructureError(
            sheet_name=sheet_name,
            required_column_indexes=required_indexes,
            available_column_count=available_column_count,
        )


def _select_column_by_index(df: pd.DataFrame, column_index: int) -> pd.Series:
    zero_based_index = column_index - 1
    return df.iloc[:, zero_based_index].copy()


__all__ = [
    "VentasSenDiccionarioFileNotFoundError",
    "VentasSenDiccionarioIngestionError",
    "VentasSenDiccionarioInvalidFileError",
    "VentasSenDiccionarioReadError",
    "VentasSenDiccionarioSheetStructureError",
    "get_ventas_sen_diccionario_sheet_column_indexes",
    "get_ventas_sen_diccionario_sheet_name",
    "prepare_ventas_sen_diccionario_data_from_sheet",
    "read_ventas_sen_diccionario",
]
