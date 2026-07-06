from __future__ import annotations

from collections.abc import Iterable
from numbers import Integral, Real
from pathlib import Path
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

_EXCEL_SUFFIXES: Final[frozenset[str]] = frozenset({".xlsx", ".xlsm"})

_BALANCE_FISICO_DEFAULT_SHEET_NAME: Final[str] = "Balance Físico"
_BALANCE_FISICO_KEY_COLUMN_INDEX: Final[int] = 4
_BALANCE_FISICO_MEDIDA3_COLUMN_INDEX: Final[int] = 20
_BALANCE_FISICO_TIPO_COLUMN_INDEX: Final[int] = 23

_BALANCE_FISICO_MWH_CORRECTION_KEY_HEADER: Final[str] = "clave_medidor"
_BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_HEADER: Final[str] = "medida3"

_INVALID_TIPO_POLICY_ERROR: Final[str] = "error"
_INVALID_TIPO_POLICY_DROP_NON_LIBRES: Final[str] = "drop_non_libres"

BALANCE_FISICO_LOOKUP_KEY_COLUMN: Final[str] = schema.ENS_CLAVE_COLUMN
BALANCE_FISICO_LOOKUP_TIPO_COLUMN: Final[str] = schema.SEN_TIPO_COLUMN

BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN: Final[str] = "clave_medidor"
BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN: Final[str] = "medida3"
BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN: Final[str] = "mwh_corregido"


class BalanceFisicoError(ValueError):
    """Error base para ingesta de Balance Físico."""


class BalanceFisicoFileNotFoundError(FileNotFoundError):
    """Error cuando no existe el archivo de Balance Físico esperado."""


class BalanceFisicoInvalidFileError(BalanceFisicoError):
    """Error cuando la ruta o extensión del archivo no es válida."""


class BalanceFisicoAmbiguousFileError(BalanceFisicoError):
    """Error cuando el patrón mensual encuentra más de un archivo."""


class BalanceFisicoReadError(BalanceFisicoError):
    """Error cuando no se puede leer la hoja requerida del archivo Excel."""


class BalanceFisicoSheetStructureError(BalanceFisicoError):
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
            "La hoja de Balance Físico no tiene la estructura esperada. "
            f"Hoja: {sheet_name!r}. "
            f"Índices 1-based requeridos: {self.required_column_indexes}. "
            f"Cantidad de columnas disponibles: {available_column_count}."
        )
        super().__init__(message)


class DuplicateBalanceFisicoKeysError(BalanceFisicoError):
    """Error por claves duplicadas con clasificación inconsistente."""

    def __init__(self, *, key_column: str, duplicate_keys: Iterable[str]) -> None:
        self.key_column = key_column
        self.duplicate_keys = tuple(duplicate_keys)

        message = (
            "El Balance Físico contiene claves duplicadas con clasificación "
            f"inconsistente. Columna clave: {key_column!r}. "
            f"Claves duplicadas: {self.duplicate_keys}."
        )
        super().__init__(message)


class DuplicateBalanceFisicoMwhCorrectionKeysError(BalanceFisicoError):
    """Error por claves duplicadas con medida3 inconsistente."""

    def __init__(self, *, key_column: str, duplicate_keys: Iterable[str]) -> None:
        self.key_column = key_column
        self.duplicate_keys = tuple(duplicate_keys)

        message = (
            "El Balance Físico contiene claves duplicadas con medida3 "
            f"inconsistente. Columna clave: {key_column!r}. "
            f"Claves duplicadas: {self.duplicate_keys}."
        )
        super().__init__(message)


class BalanceFisicoTipoError(BalanceFisicoError):
    """Error por clasificación libre inválida en Balance Físico."""

    def __init__(self, *, invalid_values: Iterable[str]) -> None:
        self.invalid_values = tuple(invalid_values)
        allowed_values = tuple(sorted(_get_allowed_libre_tipos()))

        message = (
            "El Balance Físico contiene valores inválidos para la clasificación "
            f"de clientes libres. Valores inválidos: {self.invalid_values}. "
            f"Permitidos: {allowed_values}."
        )
        super().__init__(message)


class BalanceFisicoNumericConversionError(BalanceFisicoError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column

        message = (
            "No fue posible convertir a número una columna requerida de "
            f"Balance Físico: {column!r}."
        )
        super().__init__(message)


class BalanceFisicoPeriodError(BalanceFisicoError):
    """Error por identificador de periodo inválido."""


def find_balance_fisico_file(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
) -> Path:
    """Busca el archivo mensual de Balance Físico por periodo.

    Esta función se mantiene para compatibilidad con flujos por patrón. En Ventas
    SEN v0.2, el flujo oficial usa el manifiesto mensual del run-config.
    """
    directory = _normalize_directory_path(inputs_dir)
    period = _normalize_yymm(yymm)
    matches = _find_period_matches(directory, period)

    if not matches:
        patterns = _get_balance_fisico_glob_patterns(period)
        raise BalanceFisicoFileNotFoundError(
            "No se encontró archivo de Balance Físico para el periodo "
            f"{period!r} en {str(directory)!r}. Patrones usados: {patterns}."
        )

    if len(matches) > 1:
        raise BalanceFisicoAmbiguousFileError(
            "Se encontró más de un archivo de Balance Físico para el periodo "
            f"{period!r}. Archivos encontrados: {matches}."
        )

    return matches[0]


def read_balance_fisico(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
    invalid_tipo_policy: str = _INVALID_TIPO_POLICY_DROP_NON_LIBRES,
) -> pd.DataFrame:
    """Lee y prepara el lookup `Clave -> TIPO` desde Balance Físico.

    Regla operacional para Ventas SEN:
    - `Clave`: columna D del Balance Físico.
    - `TIPO`: columna W del Balance Físico.
    - Para Ventas SEN solo se conserva `L` y `L_D`.

    El Balance Físico real contiene otros tipos operacionales como `G`, `R`,
    `T`, `C_FIN`, `C_FIS`, `N`, etc. Esos tipos no deben bloquear la corrida
    de Ventas SEN; se descartan en la lectura operacional.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)

    try:
        raw_df = pd.read_excel(path, sheet_name=resolved_sheet_name, dtype=object)
    except Exception as exc:
        raise BalanceFisicoReadError(
            "No fue posible leer la hoja requerida desde el archivo de "
            f"Balance Físico: {str(path)!r}. Hoja: {resolved_sheet_name!r}."
        ) from exc

    return prepare_balance_fisico_dataframe(
        raw_df,
        sheet_name=resolved_sheet_name,
        invalid_tipo_policy=invalid_tipo_policy,
    )


def read_balance_fisico_file(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
    invalid_tipo_policy: str = _INVALID_TIPO_POLICY_DROP_NON_LIBRES,
) -> pd.DataFrame:
    """Alias explícito para lectura directa desde archivo."""
    return read_balance_fisico(
        file_path,
        sheet_name=sheet_name,
        invalid_tipo_policy=invalid_tipo_policy,
    )


def read_balance_fisico_for_period(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
    sheet_name: str | None = None,
    invalid_tipo_policy: str = _INVALID_TIPO_POLICY_DROP_NON_LIBRES,
) -> pd.DataFrame:
    """Busca y lee el Balance Físico correspondiente a `yymm`."""
    file_path = find_balance_fisico_file(inputs_dir, yymm=yymm)
    return read_balance_fisico(
        file_path,
        sheet_name=sheet_name,
        invalid_tipo_policy=invalid_tipo_policy,
    )


def read_balance_fisico_mwh_correction(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Lee lookup correctivo `clave_medidor -> medida3 -> mwh_corregido`.

    Esta lectura se usa para corregir casos especiales donde `MWh` en ENS
    Mercado Libre no es numéricamente convertible. La corrección oficial se
    obtiene desde la misma hoja `Balance Físico`:

    - `clave_medidor`: columna D;
    - `medida3`: columna T;
    - `mwh_corregido = medida3 / (-1000)`.

    No reemplaza la lectura principal `Clave -> TIPO`; es un lookup auxiliar
    para corrección trazable de energía.
    """
    path = _normalize_file_path(file_path)
    _validate_file_path(path)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)

    try:
        raw_df = pd.read_excel(path, sheet_name=resolved_sheet_name, dtype=object)
    except Exception as exc:
        raise BalanceFisicoReadError(
            "No fue posible leer la hoja requerida desde el archivo de "
            f"Balance Físico: {str(path)!r}. Hoja: {resolved_sheet_name!r}."
        ) from exc

    return prepare_balance_fisico_mwh_correction_dataframe(
        raw_df,
        sheet_name=resolved_sheet_name,
    )


def read_balance_fisico_mwh_correction_file(
    file_path: str | Path,
    *,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Alias explícito para lectura del lookup correctivo de MWh."""
    return read_balance_fisico_mwh_correction(
        file_path,
        sheet_name=sheet_name,
    )


def read_balance_fisico_mwh_correction_for_period(
    inputs_dir: str | Path,
    *,
    yymm: str | int,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Busca y lee el lookup correctivo de MWh para `yymm`."""
    file_path = find_balance_fisico_file(inputs_dir, yymm=yymm)

    return read_balance_fisico_mwh_correction(
        file_path,
        sheet_name=sheet_name,
    )


def prepare_balance_fisico_dataframe(
    df: pd.DataFrame,
    *,
    sheet_name: str | None = None,
    invalid_tipo_policy: str = _INVALID_TIPO_POLICY_ERROR,
) -> pd.DataFrame:
    """Prepara lookup `Clave -> TIPO` desde una hoja ya leída.

    La selección es posicional según el archivo histórico:
    - columna D: `Clave`;
    - columna W: clasificación.

    Políticas:
    - `error`: exige que todas las filas con clave tengan TIPO `L` o `L_D`.
    - `drop_non_libres`: conserva solo filas con TIPO `L` o `L_D`.
    """
    _ensure_dataframe(df)
    _validate_invalid_tipo_policy(invalid_tipo_policy)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)
    selected_df = _select_columns_by_indexes(
        df,
        sheet_name=resolved_sheet_name,
        indexes=(
            _get_balance_fisico_key_column_index(),
            _get_balance_fisico_tipo_column_index(),
        ),
    )
    selected_df.columns = [
        BALANCE_FISICO_LOOKUP_KEY_COLUMN,
        BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
    ]

    prepared_df = selected_df.copy(deep=True)
    prepared_df[BALANCE_FISICO_LOOKUP_KEY_COLUMN] = prepared_df[
        BALANCE_FISICO_LOOKUP_KEY_COLUMN
    ].map(_normalize_text_value)
    prepared_df[BALANCE_FISICO_LOOKUP_TIPO_COLUMN] = prepared_df[
        BALANCE_FISICO_LOOKUP_TIPO_COLUMN
    ].map(_normalize_tipo_value)

    prepared_df = prepared_df[prepared_df[BALANCE_FISICO_LOOKUP_KEY_COLUMN] != ""].copy()

    if prepared_df.empty:
        return _empty_balance_fisico_dataframe()

    if invalid_tipo_policy == _INVALID_TIPO_POLICY_ERROR:
        _validate_tipo_column(prepared_df)
    else:
        prepared_df = _filter_allowed_tipos(prepared_df)

    if prepared_df.empty:
        return _empty_balance_fisico_dataframe()

    return _deduplicate_lookup_dataframe(prepared_df)


def prepare_balance_fisico_mwh_correction_dataframe(
    df: pd.DataFrame,
    *,
    sheet_name: str | None = None,
) -> pd.DataFrame:
    """Prepara lookup correctivo de energía desde Balance Físico.

    Contrato de salida:
    - `clave_medidor`: clave usada para cruzar contra ENS Mercado Libre `Clave`;
    - `medida3`: valor original convertido a número;
    - `mwh_corregido`: `medida3 / (-1000)`.

    La función intenta seleccionar por encabezados normalizados
    `clave_medidor` y `medida3`. Si no están disponibles, usa la posición
    histórica de la hoja: columna D y columna T.
    """
    _ensure_dataframe(df)

    resolved_sheet_name = _resolve_sheet_name(sheet_name)
    selected_df = _select_mwh_correction_columns(
        df,
        sheet_name=resolved_sheet_name,
    )
    selected_df.columns = [
        BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN,
        BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN,
    ]

    prepared_df = selected_df.copy(deep=True)
    prepared_df[BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN] = prepared_df[
        BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN
    ].map(_normalize_text_value)

    prepared_df = prepared_df[prepared_df[BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN] != ""].copy()

    if prepared_df.empty:
        return _empty_balance_fisico_mwh_correction_dataframe()

    prepared_df[BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN] = _coerce_required_numeric_series(
        prepared_df[BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN],
        column=BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN,
    )
    prepared_df[BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN] = (
        prepared_df[BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN].astype(float) / -1000.0
    )

    return _deduplicate_mwh_correction_dataframe(prepared_df)


def get_balance_fisico_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del lookup de Balance Físico."""
    return (
        BALANCE_FISICO_LOOKUP_KEY_COLUMN,
        BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
    )


def get_balance_fisico_mwh_correction_columns() -> tuple[str, ...]:
    """Retorna columnas normalizadas del lookup correctivo de MWh."""
    return (
        BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN,
        BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN,
        BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN,
    )


def _resolve_sheet_name(sheet_name: str | None) -> str:
    if sheet_name is not None:
        normalized_sheet_name = sheet_name.strip()

        if not normalized_sheet_name:
            raise BalanceFisicoInvalidFileError(
                "El nombre de hoja de Balance Físico no puede estar vacío."
            )

        return normalized_sheet_name

    return str(
        getattr(
            schema,
            "BALANCE_FISICO_SHEET_NAME",
            _BALANCE_FISICO_DEFAULT_SHEET_NAME,
        )
    )


def _get_balance_fisico_key_column_index() -> int:
    return int(
        getattr(
            schema,
            "BALANCE_FISICO_KEY_COLUMN_INDEX",
            _BALANCE_FISICO_KEY_COLUMN_INDEX,
        )
    )


def _get_balance_fisico_medida3_column_index() -> int:
    return int(
        getattr(
            schema,
            "BALANCE_FISICO_MEDIDA3_COLUMN_INDEX",
            _BALANCE_FISICO_MEDIDA3_COLUMN_INDEX,
        )
    )


def _get_balance_fisico_tipo_column_index() -> int:
    return int(
        getattr(
            schema,
            "BALANCE_FISICO_TIPO_COLUMN_INDEX",
            _BALANCE_FISICO_TIPO_COLUMN_INDEX,
        )
    )


def _get_allowed_libre_tipos() -> frozenset[str]:
    configured_values = getattr(
        schema,
        "VENTAS_SEN_TIPOS_LIBRES",
        frozenset({"L", "L_D"}),
    )

    return frozenset(_normalize_tipo_value(value) for value in configured_values)


def _validate_invalid_tipo_policy(invalid_tipo_policy: str) -> None:
    if invalid_tipo_policy not in {
        _INVALID_TIPO_POLICY_ERROR,
        _INVALID_TIPO_POLICY_DROP_NON_LIBRES,
    }:
        raise BalanceFisicoError(
            f"Política de TIPO inválida para Balance Físico: {invalid_tipo_policy!r}."
        )


def _filter_allowed_tipos(df: pd.DataFrame) -> pd.DataFrame:
    allowed_tipos = _get_allowed_libre_tipos()
    tipo_series = df[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].map(_normalize_tipo_value)
    return df.loc[tipo_series.isin(allowed_tipos)].copy()


def _normalize_file_path(file_path: str | Path) -> Path:
    if isinstance(file_path, Path):
        return file_path

    if isinstance(file_path, str):
        normalized_value = file_path.strip()

        if not normalized_value:
            raise BalanceFisicoInvalidFileError(
                "La ruta del archivo de Balance Físico no puede estar vacía."
            )

        return Path(normalized_value)

    raise BalanceFisicoInvalidFileError(
        "La ruta del archivo de Balance Físico debe ser str o pathlib.Path."
    )


def _normalize_directory_path(inputs_dir: str | Path) -> Path:
    directory = _normalize_file_path(inputs_dir)

    if not directory.exists():
        raise BalanceFisicoFileNotFoundError(
            f"No existe el directorio de insumos de Balance Físico: {str(directory)!r}."
        )

    if not directory.is_dir():
        raise BalanceFisicoInvalidFileError(
            "La ruta de insumos de Balance Físico debe ser un directorio. "
            f"Ruta recibida: {str(directory)!r}."
        )

    return directory


def _validate_file_path(path: Path) -> None:
    if not path.exists():
        raise BalanceFisicoFileNotFoundError(
            f"No existe el archivo de Balance Físico: {str(path)!r}."
        )

    if not path.is_file():
        raise BalanceFisicoInvalidFileError(
            f"La ruta de Balance Físico no corresponde a un archivo. Ruta recibida: {str(path)!r}."
        )

    if path.suffix.lower() not in _EXCEL_SUFFIXES:
        raise BalanceFisicoInvalidFileError(
            "El archivo de Balance Físico debe tener extensión .xlsx o .xlsm. "
            f"Ruta recibida: {str(path)!r}."
        )


def _normalize_yymm(yymm: str | int) -> str:
    if isinstance(yymm, bool):
        raise BalanceFisicoPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    if isinstance(yymm, Integral):
        period = f"{int(yymm):04d}"
    elif isinstance(yymm, str):
        period = yymm.strip()
    else:
        raise BalanceFisicoPeriodError(
            "El periodo yymm debe ser str o int con formato de cuatro dígitos."
        )

    if len(period) != 4 or not period.isdigit():
        raise BalanceFisicoPeriodError(
            "El periodo yymm debe tener formato de cuatro dígitos, por ejemplo 2605."
        )

    month = int(period[2:4])
    if month < 1 or month > 12:
        raise BalanceFisicoPeriodError("El periodo yymm contiene un mes fuera del rango 01..12.")

    return period


def _get_balance_fisico_glob_patterns(period: str) -> tuple[str, ...]:
    configured_pattern = getattr(schema, "BALANCE_FISICO_GLOB_PATTERN_TEMPLATE", None)

    patterns: list[str] = []

    if isinstance(configured_pattern, str) and configured_pattern.strip():
        patterns.append(configured_pattern.format(yymm=period))

    patterns.extend(
        [
            f"*Balance*Fisico*{period}*.xlsx",
            f"*Balance*Físico*{period}*.xlsx",
            f"*Balance_Fisico_{period}.xlsx",
            f"*Balance_Físico_{period}.xlsx",
            f"*Balance*Fisico*{period}*.xlsm",
            f"*Balance*Físico*{period}*.xlsm",
            f"*Balance_Fisico_{period}.xlsm",
            f"*Balance_Físico_{period}.xlsm",
            f"*Balance*{period}*.xlsx",
            f"*Balance*{period}*.xlsm",
        ]
    )

    return tuple(dict.fromkeys(patterns))


def _find_period_matches(directory: Path, period: str) -> tuple[Path, ...]:
    matches: list[Path] = []

    for pattern in _get_balance_fisico_glob_patterns(period):
        for candidate in directory.glob(pattern):
            if candidate.is_file() and candidate.suffix.lower() in _EXCEL_SUFFIXES:
                matches.append(candidate)

    return tuple(sorted(dict.fromkeys(matches)))


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise BalanceFisicoError("El insumo de Balance Físico debe ser un pandas.DataFrame.")


def _select_columns_by_indexes(
    df: pd.DataFrame,
    *,
    sheet_name: str,
    indexes: tuple[int, ...],
) -> pd.DataFrame:
    max_required_index = max(indexes)
    available_column_count = len(df.columns)

    if available_column_count < max_required_index:
        raise BalanceFisicoSheetStructureError(
            sheet_name=sheet_name,
            required_column_indexes=indexes,
            available_column_count=available_column_count,
        )

    zero_based_indexes = [index - 1 for index in indexes]
    return df.iloc[:, zero_based_indexes].copy()


def _select_mwh_correction_columns(
    df: pd.DataFrame,
    *,
    sheet_name: str,
) -> pd.DataFrame:
    key_column = _find_column_by_normalized_header(
        df,
        _BALANCE_FISICO_MWH_CORRECTION_KEY_HEADER,
    )
    medida3_column = _find_column_by_normalized_header(
        df,
        _BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_HEADER,
    )

    if key_column is not None and medida3_column is not None:
        return df.loc[:, [key_column, medida3_column]].copy()

    return _select_columns_by_indexes(
        df,
        sheet_name=sheet_name,
        indexes=(
            _get_balance_fisico_key_column_index(),
            _get_balance_fisico_medida3_column_index(),
        ),
    )


def _find_column_by_normalized_header(
    df: pd.DataFrame,
    expected_header: str,
) -> object | None:
    expected_key = _normalize_header_key(expected_header)

    for column in df.columns:
        if _normalize_header_key(column) == expected_key:
            return column

    return None


def _validate_tipo_column(df: pd.DataFrame) -> None:
    allowed_tipos = _get_allowed_libre_tipos()
    invalid_tipo_mask = ~df[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].isin(allowed_tipos)

    if invalid_tipo_mask.any():
        invalid_values = tuple(
            sorted(
                df.loc[
                    invalid_tipo_mask,
                    BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
                ].unique()
            )
        )
        raise BalanceFisicoTipoError(invalid_values=invalid_values)


def _deduplicate_lookup_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    relevant_columns = (
        BALANCE_FISICO_LOOKUP_KEY_COLUMN,
        BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
    )
    unique_rows_df = df.loc[:, list(relevant_columns)].drop_duplicates(keep="first")

    conflicting_keys: list[str] = []
    grouped_df = unique_rows_df.groupby(
        BALANCE_FISICO_LOOKUP_KEY_COLUMN,
        dropna=False,
        sort=False,
    )

    for key, group_df in grouped_df:
        if len(group_df) > 1:
            conflicting_keys.append(str(key))

    if conflicting_keys:
        raise DuplicateBalanceFisicoKeysError(
            key_column=BALANCE_FISICO_LOOKUP_KEY_COLUMN,
            duplicate_keys=conflicting_keys,
        )

    return unique_rows_df.reset_index(drop=True)


def _deduplicate_mwh_correction_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    relevant_columns = (
        BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN,
        BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN,
        BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN,
    )
    unique_rows_df = df.loc[:, list(relevant_columns)].drop_duplicates(keep="first")

    conflicting_keys: list[str] = []
    grouped_df = unique_rows_df.groupby(
        BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN,
        dropna=False,
        sort=False,
    )

    for key, group_df in grouped_df:
        if len(group_df) > 1:
            conflicting_keys.append(str(key))

    if conflicting_keys:
        raise DuplicateBalanceFisicoMwhCorrectionKeysError(
            key_column=BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN,
            duplicate_keys=conflicting_keys,
        )

    return unique_rows_df.reset_index(drop=True)


def _empty_balance_fisico_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=list(get_balance_fisico_columns()))


def _empty_balance_fisico_mwh_correction_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=list(get_balance_fisico_mwh_correction_columns()))


def _coerce_required_numeric_series(series: pd.Series, *, column: str) -> pd.Series:
    normalized = series.map(_normalize_numeric_source_value)

    try:
        numeric = pd.to_numeric(normalized, errors="raise")
    except (TypeError, ValueError) as exc:
        raise BalanceFisicoNumericConversionError(column=column) from exc

    if numeric.isna().any():
        raise BalanceFisicoNumericConversionError(column=column)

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


def _normalize_tipo_value(value: object) -> str:
    text = _normalize_text_value(value).upper().replace("-", "_").replace(" ", "_")

    while "__" in text:
        text = text.replace("__", "_")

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


def _normalize_header_key(value: object) -> str:
    return str(value).replace("\ufeff", "").strip().casefold()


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
    "BALANCE_FISICO_LOOKUP_KEY_COLUMN",
    "BALANCE_FISICO_LOOKUP_TIPO_COLUMN",
    "BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN",
    "BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN",
    "BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN",
    "BalanceFisicoAmbiguousFileError",
    "BalanceFisicoError",
    "BalanceFisicoFileNotFoundError",
    "BalanceFisicoInvalidFileError",
    "BalanceFisicoNumericConversionError",
    "BalanceFisicoPeriodError",
    "BalanceFisicoReadError",
    "BalanceFisicoSheetStructureError",
    "BalanceFisicoTipoError",
    "DuplicateBalanceFisicoKeysError",
    "DuplicateBalanceFisicoMwhCorrectionKeysError",
    "find_balance_fisico_file",
    "get_balance_fisico_columns",
    "get_balance_fisico_mwh_correction_columns",
    "prepare_balance_fisico_dataframe",
    "prepare_balance_fisico_mwh_correction_dataframe",
    "read_balance_fisico",
    "read_balance_fisico_file",
    "read_balance_fisico_for_period",
    "read_balance_fisico_mwh_correction",
    "read_balance_fisico_mwh_correction_file",
    "read_balance_fisico_mwh_correction_for_period",
]
