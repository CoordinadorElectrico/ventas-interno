from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral, Real
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})

_DEFAULT_SHEET_NAME: Final[str] = "CLAVES_CONTRATOS"
_DEFAULT_KEY_COLUMN_INDEX: Final[int] = 2
_DEFAULT_ID_PC_COLUMN_INDEX: Final[int] = 7

FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN: Final[str] = schema.SEN_CLAVE_COLUMN
FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN: Final[str] = schema.SEN_ID_PC_COLUMN

_ID_PC_EMPTY_STRINGS: Final[frozenset[str]] = frozenset(
    {
        "",
        "0",
        "0.0",
        "0,0",
        "NA",
        "N/A",
        "NAN",
        "NULL",
        "NONE",
        "SIN DATO",
        "S/D",
        "#N/A",
        "#N/D",
        "#REF!",
        "#VALUE!",
        "#¡VALOR!",
        "#DIV/0!",
        "#NAME?",
        "#¿NOMBRE?",
        "#NULL!",
        "#¡NULO!",
        "#NUM!",
        "#¡NUM!",
        "ERROR",
    }
)


class FormatoClientesContratosDxError(ValueError):
    """Error base para ingesta de Formato Clientes Contratos Dx."""


class FormatoClientesContratosDxFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo esperado."""


class FormatoClientesContratosDxInvalidFileError(FormatoClientesContratosDxError):
    """Error cuando la ruta, extensión o configuración del archivo no es válida."""


class FormatoClientesContratosDxAmbiguousFileError(FormatoClientesContratosDxError):
    """Error cuando el patrón mensual encuentra más de un archivo."""


class FormatoClientesContratosDxReadError(FormatoClientesContratosDxError):
    """Error cuando no se puede leer la hoja requerida del archivo Excel."""


class FormatoClientesContratosDxSheetStructureError(FormatoClientesContratosDxError):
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
            "La hoja de Formato Clientes Contratos Dx no tiene la estructura "
            f"esperada. Hoja: {sheet_name!r}. "
            f"Índices 1-based requeridos: {self.required_column_indexes}. "
            f"Cantidad de columnas disponibles: {available_column_count}."
        )
        super().__init__(message)


class DuplicateFormatoClientesContratosDxKeysError(
    FormatoClientesContratosDxError,
):
    """Error por claves duplicadas con ID_PC inconsistente."""

    def __init__(self, *, key_column: str, duplicate_keys: Iterable[str]) -> None:
        self.key_column = key_column
        self.duplicate_keys = tuple(duplicate_keys)

        message = (
            "El Formato Clientes Contratos Dx contiene claves duplicadas con "
            f"ID_PC inconsistente. Columna clave: {key_column!r}. "
            f"Claves duplicadas: {self.duplicate_keys}."
        )
        super().__init__(message)


class FormatoClientesContratosDxPeriodError(FormatoClientesContratosDxError):
    """Error por identificador de periodo inválido."""


def find_formato_clientes_contratos_dx_file(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
) -> Path:
    """Busca el archivo mensual de Formato Clientes Contratos Dx por periodo."""
    directory = _normalize_directory_path(inputs_dir)
    period = _normalize_yymm(yymm)
    matches = _find_period_matches(directory, period)

    if not matches:
        patterns = _get_glob_patterns(period)
        raise FormatoClientesContratosDxFileNotFoundError(
            "No se encontró archivo de Formato Clientes Contratos Dx para el "
            f"periodo {period!r} en {str(directory)!r}. "
            f"Patrones usados: {patterns}."
        )

    if len(matches) > 1:
        raise FormatoClientesContratosDxAmbiguousFileError(
            "Se encontró más de un archivo de Formato Clientes Contratos Dx "
            f"para el periodo {period!r}. Archivos encontrados: {matches}."
        )

    return matches[0]


def read_formato_clientes_contratos_dx(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Lee y prepara el lookup `clave -> ID_PC`.

    Regla operacional:
    - hoja: `CLAVES_CONTRATOS`;
    - clave: columna B;
    - ID_PC: columna G;
    - si ID_PC viene 0, vacío, nulo o error Excel, se normaliza a vacío.

    Esta capa solo entrega un lookup limpio. La aplicación sobre la DATA final
    de Ventas SEN corresponde a la capa de negocio posterior.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)

    try:
        raw_df = pd.read_excel(path, sheet_name=resolved_sheet_name, dtype=object)
    except Exception as exc:
        raise FormatoClientesContratosDxReadError(
            "No fue posible leer la hoja requerida desde el archivo Formato "
            f"Clientes Contratos Dx: {str(path)!r}. "
            f"Hoja: {resolved_sheet_name!r}."
        ) from exc

    return prepare_formato_clientes_contratos_dx_dataframe(
        raw_df,
        sheet_name=resolved_sheet_name,
    )


def read_formato_clientes_contratos_dx_for_period(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Busca y lee el Formato Clientes Contratos Dx correspondiente a `yymm`."""
    file_path = find_formato_clientes_contratos_dx_file(inputs_dir, yymm=yymm)
    return read_formato_clientes_contratos_dx(file_path, sheet_name=sheet_name)


def prepare_formato_clientes_contratos_dx_dataframe(
    df: pd.DataFrame,
    *,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Prepara lookup `clave -> ID_PC` desde una hoja ya leída.

    La selección es posicional según el archivo histórico:
    - columna B: `clave`;
    - columna G: `ID_PC`.
    """
    _ensure_dataframe(df)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)
    selected_df = _select_columns_by_indexes(
        df,
        sheet_name=resolved_sheet_name,
        indexes=(
            _get_key_column_index(),
            _get_id_pc_column_index(),
        ),
    )
    selected_df.columns = [
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    ]

    prepared_df = selected_df.copy(deep=True)
    prepared_df[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] = prepared_df[
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN
    ].map(_normalize_key_value)
    prepared_df[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] = prepared_df[
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN
    ].map(_normalize_id_pc_value)

    prepared_df = prepared_df[
        prepared_df[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] != ""
    ].copy()

    if prepared_df.empty:
        return prepared_df.reset_index(drop=True)

    return _deduplicate_lookup_dataframe(prepared_df)


def get_formato_clientes_contratos_dx_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del lookup Formato Clientes Contratos Dx."""
    return (
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    )


def _resolve_sheet_name(sheet_name: str | None) -> str:
    if sheet_name is not None:
        normalized_sheet_name = sheet_name.strip()

        if not normalized_sheet_name:
            raise FormatoClientesContratosDxInvalidFileError(
                "El nombre de hoja de Formato Clientes Contratos Dx no puede estar vacío."
            )

        return normalized_sheet_name

    return str(
        getattr(
            schema,
            "FORMATO_CLIENTES_CONTRATOS_DX_SHEET_NAME",
            _DEFAULT_SHEET_NAME,
        )
    )


def _get_key_column_index() -> int:
    return int(
        getattr(
            schema,
            "FORMATO_CLIENTES_CONTRATOS_DX_KEY_COLUMN_INDEX",
            _DEFAULT_KEY_COLUMN_INDEX,
        )
    )


def _get_id_pc_column_index() -> int:
    return int(
        getattr(
            schema,
            "FORMATO_CLIENTES_CONTRATOS_DX_ID_PC_COLUMN_INDEX",
            _DEFAULT_ID_PC_COLUMN_INDEX,
        )
    )


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        normalized_value = file_path.strip()

        if not normalized_value:
            raise FormatoClientesContratosDxInvalidFileError(
                "La ruta del archivo Formato Clientes Contratos Dx no puede estar vacía."
            )

        return Path(normalized_value)

    raise FormatoClientesContratosDxInvalidFileError(
        "La ruta del archivo Formato Clientes Contratos Dx debe ser str o pathlib.Path."
    )


def _normalize_directory_path(inputs_dir: str | Path) -> Path:
    directory = _normalize_file_path(inputs_dir)

    if not directory.exists():
        raise FormatoClientesContratosDxFileNotFoundError(
            f"No existe el directorio de insumos Formato Clientes Contratos Dx: {str(directory)!r}."
        )

    if not directory.is_dir():
        raise FormatoClientesContratosDxInvalidFileError(
            "La ruta de insumos Formato Clientes Contratos Dx debe ser un "
            f"directorio. Ruta recibida: {str(directory)!r}."
        )

    return directory


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise FormatoClientesContratosDxFileNotFoundError(
            f"No existe el archivo Formato Clientes Contratos Dx: {str(path)!r}."
        )

    if not path.is_file():
        raise FormatoClientesContratosDxInvalidFileError(
            "La ruta Formato Clientes Contratos Dx no corresponde a un archivo. "
            f"Ruta recibida: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise FormatoClientesContratosDxInvalidFileError(
            "El archivo Formato Clientes Contratos Dx debe tener extensión "
            f".xlsx o .xlsm. Ruta recibida: {str(path)!r}."
        )


def _normalize_yymm(yymm: str | int) -> str:
    if isinstance(yymm, bool):
        raise FormatoClientesContratosDxPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    if isinstance(yymm, Integral):
        period = f"{int(yymm):04d}"
    elif isinstance(yymm, str):
        period = yymm.strip()
    else:
        raise FormatoClientesContratosDxPeriodError(
            "El periodo yymm debe ser str o int con formato de cuatro dígitos."
        )

    if len(period) != 4 or not period.isdigit():
        raise FormatoClientesContratosDxPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    month = int(period[2:4])
    if month < 1 or month > 12:
        raise FormatoClientesContratosDxPeriodError(
            "El periodo yymm contiene un mes fuera del rango 01..12."
        )

    return period


def _get_glob_patterns(period: str) -> tuple[str, ...]:
    configured_pattern = getattr(
        schema,
        "FORMATO_CLIENTES_CONTRATOS_DX_GLOB_PATTERN_TEMPLATE",
        None,
    )

    if isinstance(configured_pattern, str) and configured_pattern.strip():
        return (configured_pattern.format(yymm=period),)

    return (
        f"*Formato*Clientes*Contratos*Dx*{period}*.xlsx",
        f"*Formato*Clientes*Contratos*Dx*{period}*.xlsm",
        f"*Formato_Clientes_Contratos_Dx_{period}.xlsx",
        f"*Formato_Clientes_Contratos_Dx_{period}.xlsm",
        f"*Clientes*Contratos*Dx*{period}*.xlsx",
        f"*Clientes*Contratos*Dx*{period}*.xlsm",
        f"*CLAVES*CONTRATOS*{period}*.xlsx",
        f"*CLAVES*CONTRATOS*{period}*.xlsm",
    )


def _find_period_matches(directory: Path, period: str) -> tuple[Path, ...]:
    matches: list[Path] = []

    for pattern in _get_glob_patterns(period):
        for candidate in directory.glob(pattern):
            if candidate.is_file() and candidate.suffix.lower() in _EXCEL_SUFFIXES:
                matches.append(candidate)

    return tuple(sorted(dict.fromkeys(matches)))


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise FormatoClientesContratosDxError(
            "El insumo Formato Clientes Contratos Dx debe ser un pandas.DataFrame."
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
        raise FormatoClientesContratosDxSheetStructureError(
            sheet_name=sheet_name,
            required_column_indexes=indexes,
            available_column_count=available_column_count,
        )

    zero_based_indexes = [index - 1 for index in indexes]
    return df.iloc[:, zero_based_indexes].copy()


def _deduplicate_lookup_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    relevant_columns = (
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    )
    unique_rows_df = df.loc[:, list(relevant_columns)].drop_duplicates()

    conflicting_keys: list[str] = []
    grouped_df = unique_rows_df.groupby(
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
        dropna=False,
        sort=False,
    )

    for key, group_df in grouped_df:
        if len(group_df) > 1:
            conflicting_keys.append(str(key))

    if conflicting_keys:
        raise DuplicateFormatoClientesContratosDxKeysError(
            key_column=FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
            duplicate_keys=conflicting_keys,
        )

    return unique_rows_df.reset_index(drop=True)


def _normalize_key_value(value: object) -> str:
    return _normalize_text_value(value)


def _normalize_id_pc_value(value: object) -> str:
    if _is_null_like(value):
        return ""

    if isinstance(value, bool):
        return str(value).strip()

    if isinstance(value, Integral):
        integer_value = int(value)

        if integer_value == 0:
            return ""

        return str(integer_value)

    if isinstance(value, Real):
        numeric_value = float(value)

        if numeric_value == 0:
            return ""

        if numeric_value.is_integer():
            return str(int(numeric_value))

    text = str(value).replace("\ufeff", "").strip()

    if _is_empty_or_error_id_pc_text(text):
        return ""

    normalized_numeric_text = _normalize_numeric_text(text)

    if normalized_numeric_text is not None:
        numeric_value = float(normalized_numeric_text)

        if numeric_value == 0:
            return ""

        if numeric_value.is_integer():
            return str(int(numeric_value))

    return text


def _normalize_numeric_text(text: str) -> str | None:
    compact_text = text.replace(" ", "")

    if not compact_text:
        return None

    if "," in compact_text and "." in compact_text:
        last_comma_position = compact_text.rfind(",")
        last_dot_position = compact_text.rfind(".")

        if last_comma_position > last_dot_position:
            return compact_text.replace(".", "").replace(",", ".")

        return compact_text.replace(",", "")

    if "," in compact_text:
        return compact_text.replace(",", ".")

    try:
        float(compact_text)
    except ValueError:
        return None

    return compact_text


def _is_empty_or_error_id_pc_text(text: str) -> bool:
    normalized_text = text.replace("\ufeff", "").strip().upper()

    if normalized_text in _ID_PC_EMPTY_STRINGS:
        return True

    return normalized_text in schema.VENTAS_SEN_NULL_STRINGS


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
    "FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN",
    "FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN",
    "DuplicateFormatoClientesContratosDxKeysError",
    "FormatoClientesContratosDxAmbiguousFileError",
    "FormatoClientesContratosDxError",
    "FormatoClientesContratosDxFileNotFoundError",
    "FormatoClientesContratosDxInvalidFileError",
    "FormatoClientesContratosDxPeriodError",
    "FormatoClientesContratosDxReadError",
    "FormatoClientesContratosDxSheetStructureError",
    "find_formato_clientes_contratos_dx_file",
    "get_formato_clientes_contratos_dx_columns",
    "prepare_formato_clientes_contratos_dx_dataframe",
    "read_formato_clientes_contratos_dx",
    "read_formato_clientes_contratos_dx_for_period",
]
