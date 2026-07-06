from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from numbers import Integral, Real
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})
_DUPLICATE_POLICY_ERROR: Final[str] = "error"
_DUPLICATE_POLICY_FIRST: Final[str] = "first"

BARRAS_LOOKUP_KEY_COLUMN: Final[str] = schema.ENS_BARRA_F_COLUMN
BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN: Final[str] = schema.SEN_PUNTO_CONEXION_COLUMN
BARRAS_LOOKUP_REGION_COLUMN: Final[str] = schema.SEN_REGION_COLUMN

CLIENTES_LOOKUP_KEY_COLUMN: Final[str] = schema.ENS_CLAVE_COLUMN
CLIENTES_LOOKUP_SECTOR_COLUMN: Final[str] = schema.SEN_SECTOR_COLUMN
CLIENTES_LOOKUP_SUBSECTOR_COLUMN: Final[str] = schema.SEN_SUBSECTOR_COLUMN


class TablasConversionError(ValueError):
    """Error base para ingesta de Tablas de Conversión."""


class TablasConversionFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo de Tablas de Conversión esperado."""


class TablasConversionInvalidFileError(TablasConversionError):
    """Error cuando la ruta o extensión del archivo no es válida."""


class TablasConversionAmbiguousFileError(TablasConversionError):
    """Error cuando el patrón mensual encuentra más de un archivo."""


class TablasConversionReadError(TablasConversionError):
    """Error cuando no se puede leer una hoja requerida del archivo Excel."""


class TablasConversionSheetStructureError(TablasConversionError):
    """Error cuando una hoja no tiene las columnas posicionales esperadas."""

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
            "La hoja de Tablas de Conversión no tiene la estructura esperada. "
            f"Hoja: {sheet_name!r}. "
            f"Índices 1-based requeridos: {self.required_column_indexes}. "
            f"Cantidad de columnas disponibles: {available_column_count}."
        )
        super().__init__(message)


class DuplicateTablasConversionKeysError(TablasConversionError):
    """Error por claves duplicadas con mapeos inconsistentes."""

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
            "La tabla de conversión contiene claves duplicadas con valores "
            f"inconsistentes. Contexto: {context!r}. "
            f"Columna clave: {key_column!r}. "
            f"Claves duplicadas: {self.duplicate_keys}."
        )
        super().__init__(message)


class TablasConversionPeriodError(TablasConversionError):
    """Error por identificador de periodo inválido."""


@dataclass(frozen=True, slots=True)
class TablasConversionData:
    """Tablas de conversión normalizadas para enriquecimiento de Ventas SEN."""

    barras: pd.DataFrame
    clientes_pto_ret: pd.DataFrame


def find_tablas_conversion_file(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
) -> Path:
    """Busca el archivo mensual de Tablas de Conversión por periodo.

    Ejemplo esperado para mayo 2026:
    `*Tablas_conversión_2605.xlsm`.

    Esta función se mantiene para compatibilidad con flujos por patrón. En Ventas
    SEN v0.2, el flujo oficial debe preferir el manifiesto mensual del run-config.
    """
    directory = _normalize_directory_path(inputs_dir)
    period = _normalize_yymm(yymm)
    pattern = schema.TABLAS_CONVERSION_GLOB_PATTERN_TEMPLATE.format(yymm=period)
    matches = tuple(sorted(directory.glob(pattern)))

    if not matches:
        raise TablasConversionFileNotFoundError(
            "No se encontró archivo de Tablas de Conversión para el periodo "
            f"{period!r} en {str(directory)!r} con patrón {pattern!r}."
        )

    if len(matches) > 1:
        raise TablasConversionAmbiguousFileError(
            "Se encontró más de un archivo de Tablas de Conversión para el "
            f"periodo {period!r}. Archivos encontrados: {matches}."
        )

    return matches[0]


def read_tablas_conversion(
    file_path: str | Path,
    *,
    barras_sheet_name: str = schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME,
    clientes_sheet_name: str = schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME,
) -> TablasConversionData:
    """Lee y prepara las hojas relevantes de `01_Tablas_conversión_YYMM.xlsm`.

    Hojas usadas:
    - `Barras`: columna A como clave `BarraF`, columna B como punto de conexión
      y columna D como región.
    - `CLIENTES_pto_ret`: columna A como clave `Clave`, columna E como sector
      y columna F como subsector.

    Criterio de duplicados:
    - `Barras` queda estricto: una barra con valores inconsistentes bloquea.
    - `CLIENTES_pto_ret` queda tolerante: si una `Clave` aparece más de una vez
      con sector/subsector distinto, se conserva la primera ocurrencia del archivo.
      Esto evita bloquear Ventas SEN por duplicados históricos de una tabla auxiliar.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    try:
        barras_raw_df = pd.read_excel(path, sheet_name=barras_sheet_name, dtype=object)
        clientes_raw_df = pd.read_excel(
            path,
            sheet_name=clientes_sheet_name,
            dtype=object,
        )
    except Exception as exc:
        raise TablasConversionReadError(
            "No fue posible leer las hojas requeridas desde el archivo de "
            f"Tablas de Conversión: {str(path)!r}."
        ) from exc

    return TablasConversionData(
        barras=prepare_barras_conversion_dataframe(
            barras_raw_df,
            sheet_name=barras_sheet_name,
        ),
        clientes_pto_ret=prepare_clientes_pto_ret_conversion_dataframe(
            clientes_raw_df,
            sheet_name=clientes_sheet_name,
        ),
    )


def read_tablas_conversion_for_period(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
    barras_sheet_name: str = schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME,
    clientes_sheet_name: str = schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME,
) -> TablasConversionData:
    """Busca y lee las Tablas de Conversión correspondientes a `yymm`."""
    file_path = find_tablas_conversion_file(inputs_dir, yymm=yymm)

    return read_tablas_conversion(
        file_path,
        barras_sheet_name=barras_sheet_name,
        clientes_sheet_name=clientes_sheet_name,
    )


def prepare_barras_conversion_dataframe(
    df: pd.DataFrame,
    *,
    sheet_name: str = schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME,
) -> pd.DataFrame:
    """Prepara lookup `BarraF -> región / punto de conexión`.

    La selección es posicional según el archivo histórico:
    - columna A: clave `BarraF`;
    - columna B: `PUNTO DE CONEXIÓN`;
    - columna D: `REGION`.

    Esta tabla se mantiene estricta ante duplicados inconsistentes.
    """
    _ensure_dataframe(df)

    selected_df = _select_columns_by_indexes(
        df,
        sheet_name=sheet_name,
        indexes=(
            schema.BARRAS_KEY_COLUMN_INDEX,
            schema.BARRAS_PUNTO_CONEXION_COLUMN_INDEX,
            schema.BARRAS_REGION_COLUMN_INDEX,
        ),
    )
    selected_df.columns = [
        BARRAS_LOOKUP_KEY_COLUMN,
        BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
        BARRAS_LOOKUP_REGION_COLUMN,
    ]

    return _prepare_lookup_dataframe(
        selected_df,
        key_column=BARRAS_LOOKUP_KEY_COLUMN,
        value_columns=(
            BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
            BARRAS_LOOKUP_REGION_COLUMN,
        ),
        context=sheet_name,
        duplicate_policy=_DUPLICATE_POLICY_ERROR,
    )


def prepare_clientes_pto_ret_conversion_dataframe(
    df: pd.DataFrame,
    *,
    sheet_name: str = schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME,
) -> pd.DataFrame:
    """Prepara lookup `Clave -> sector / subsector`.

    La selección es posicional según el archivo histórico:
    - columna A: clave `Clave`;
    - columna E: `SECTOR`;
    - columna F: `SUBSECTOR`.

    Esta tabla se usa como lookup auxiliar para Ventas SEN. En datos reales puede
    traer claves repetidas con sector/subsector distinto. Para no bloquear la
    corrida por duplicados históricos, se conserva la primera ocurrencia de cada
    `Clave`, respetando el orden original de la fuente.
    """
    _ensure_dataframe(df)

    selected_df = _select_columns_by_indexes(
        df,
        sheet_name=sheet_name,
        indexes=(
            schema.CLIENTES_PTO_RET_KEY_COLUMN_INDEX,
            schema.CLIENTES_PTO_RET_SECTOR_COLUMN_INDEX,
            schema.CLIENTES_PTO_RET_SUBSECTOR_COLUMN_INDEX,
        ),
    )
    selected_df.columns = [
        CLIENTES_LOOKUP_KEY_COLUMN,
        CLIENTES_LOOKUP_SECTOR_COLUMN,
        CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
    ]

    return _prepare_lookup_dataframe(
        selected_df,
        key_column=CLIENTES_LOOKUP_KEY_COLUMN,
        value_columns=(
            CLIENTES_LOOKUP_SECTOR_COLUMN,
            CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
        ),
        context=sheet_name,
        duplicate_policy=_DUPLICATE_POLICY_FIRST,
    )


def get_barras_conversion_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del lookup de barras."""
    return (
        BARRAS_LOOKUP_KEY_COLUMN,
        BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
        BARRAS_LOOKUP_REGION_COLUMN,
    )


def get_clientes_pto_ret_conversion_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del lookup de clientes por punto retiro."""
    return (
        CLIENTES_LOOKUP_KEY_COLUMN,
        CLIENTES_LOOKUP_SECTOR_COLUMN,
        CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
    )


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        normalized_value = file_path.strip()

        if not normalized_value:
            raise TablasConversionInvalidFileError(
                "La ruta del archivo de Tablas de Conversión no puede estar vacía."
            )

        return Path(normalized_value)

    raise TablasConversionInvalidFileError(
        "La ruta del archivo de Tablas de Conversión debe ser str o pathlib.Path."
    )


def _normalize_directory_path(inputs_dir: str | Path) -> Path:
    directory = _normalize_file_path(inputs_dir)

    if not directory.exists():
        raise TablasConversionFileNotFoundError(
            f"No existe el directorio de insumos de Tablas de Conversión: {str(directory)!r}."
        )

    if not directory.is_dir():
        raise TablasConversionInvalidFileError(
            "La ruta de insumos de Tablas de Conversión debe ser un directorio. "
            f"Ruta recibida: {str(directory)!r}."
        )

    return directory


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise TablasConversionFileNotFoundError(
            f"No existe el archivo de Tablas de Conversión: {str(path)!r}."
        )

    if not path.is_file():
        raise TablasConversionInvalidFileError(
            "La ruta de Tablas de Conversión no corresponde a un archivo. "
            f"Ruta recibida: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise TablasConversionInvalidFileError(
            "El archivo de Tablas de Conversión debe tener extensión .xlsx o .xlsm. "
            f"Ruta recibida: {str(path)!r}."
        )


def _normalize_yymm(yymm: str | int) -> str:
    if isinstance(yymm, bool):
        raise TablasConversionPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    if isinstance(yymm, Integral):
        period = f"{int(yymm):04d}"
    elif isinstance(yymm, str):
        period = yymm.strip()
    else:
        raise TablasConversionPeriodError(
            "El periodo yymm debe ser str o int con formato de cuatro dígitos."
        )

    if len(period) != 4 or not period.isdigit():
        raise TablasConversionPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    month = int(period[2:4])
    if month < 1 or month > 12:
        raise TablasConversionPeriodError("El periodo yymm contiene un mes fuera del rango 01..12.")

    return period


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise TablasConversionError(
            "El insumo de Tablas de Conversión debe ser un pandas.DataFrame."
        )


def _select_columns_by_indexes(
    df: pd.DataFrame,
    *,
    sheet_name: str,
    indexes: tuple[int, ...],
) -> pd.DataFrame:
    max_required_index = max(indexes)
    available_column_count = len(df.columns)

    if available_column_count < max_required_index:
        raise TablasConversionSheetStructureError(
            sheet_name=sheet_name,
            required_column_indexes=indexes,
            available_column_count=available_column_count,
        )

    zero_based_indexes = [index - 1 for index in indexes]
    return df.iloc[:, zero_based_indexes].copy()


def _prepare_lookup_dataframe(
    df: pd.DataFrame,
    *,
    key_column: str,
    value_columns: tuple[str, ...],
    context: str,
    duplicate_policy: str,
) -> pd.DataFrame:
    if duplicate_policy not in {_DUPLICATE_POLICY_ERROR, _DUPLICATE_POLICY_FIRST}:
        raise TablasConversionError(f"Política de duplicados no soportada: {duplicate_policy!r}.")

    prepared_df = df.copy(deep=True)

    for column in prepared_df.columns:
        prepared_df[column] = prepared_df[column].map(_normalize_text_value)

    prepared_df = prepared_df[prepared_df[key_column] != ""].copy()

    if prepared_df.empty:
        return prepared_df.reset_index(drop=True)

    return _deduplicate_lookup_dataframe(
        prepared_df,
        key_column=key_column,
        value_columns=value_columns,
        context=context,
        duplicate_policy=duplicate_policy,
    )


def _deduplicate_lookup_dataframe(
    df: pd.DataFrame,
    *,
    key_column: str,
    value_columns: tuple[str, ...],
    context: str,
    duplicate_policy: str,
) -> pd.DataFrame:
    relevant_columns = (key_column, *value_columns)
    unique_rows_df = df.loc[:, list(relevant_columns)].drop_duplicates(keep="first")

    conflicting_keys = _find_conflicting_keys(
        unique_rows_df,
        key_column=key_column,
    )

    if conflicting_keys and duplicate_policy == _DUPLICATE_POLICY_ERROR:
        raise DuplicateTablasConversionKeysError(
            context=context,
            key_column=key_column,
            duplicate_keys=conflicting_keys,
        )

    if duplicate_policy == _DUPLICATE_POLICY_FIRST:
        return unique_rows_df.drop_duplicates(subset=[key_column], keep="first").reset_index(
            drop=True
        )

    return unique_rows_df.reset_index(drop=True)


def _find_conflicting_keys(
    df: pd.DataFrame,
    *,
    key_column: str,
) -> tuple[str, ...]:
    conflicting_keys: list[str] = []
    grouped_df = df.groupby(key_column, dropna=False, sort=False)

    for key, group_df in grouped_df:
        if len(group_df) > 1:
            conflicting_keys.append(str(key))

    return tuple(conflicting_keys)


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
    "BARRAS_LOOKUP_KEY_COLUMN",
    "BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN",
    "BARRAS_LOOKUP_REGION_COLUMN",
    "CLIENTES_LOOKUP_KEY_COLUMN",
    "CLIENTES_LOOKUP_SECTOR_COLUMN",
    "CLIENTES_LOOKUP_SUBSECTOR_COLUMN",
    "DuplicateTablasConversionKeysError",
    "TablasConversionAmbiguousFileError",
    "TablasConversionData",
    "TablasConversionError",
    "TablasConversionFileNotFoundError",
    "TablasConversionInvalidFileError",
    "TablasConversionPeriodError",
    "TablasConversionReadError",
    "TablasConversionSheetStructureError",
    "find_tablas_conversion_file",
    "get_barras_conversion_columns",
    "get_clientes_pto_ret_conversion_columns",
    "prepare_barras_conversion_dataframe",
    "prepare_clientes_pto_ret_conversion_dataframe",
    "read_tablas_conversion",
    "read_tablas_conversion_for_period",
]
