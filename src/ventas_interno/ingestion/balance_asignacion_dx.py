"""
Ingesta de la hoja "Asignación DX" desde el Balance mensual definitivo.

Este módulo pertenece a la etapa de INGESTA de v0.1.

Responsabilidad:
    - Abrir un archivo Balance_YYMMD.xlsm.
    - Validar que exista la hoja "Asignación DX".
    - Leer encabezados desde la fila 4.
    - Extraer columnas requeridas para ventas reguladas.
    - Descartar filas completamente vacías.
    - Preservar metadatos mínimos de trazabilidad.

Fuera de alcance:
    - No normaliza nombres de columnas a snake_case.
    - No homologa empresa, grupo ni suministrador.
    - No calcula VENTAR.
    - No aplica excepción Mataquito.
    - No genera salidas finales.
    - No compara contra "Ventas Reguladas.xlsx".

La normalización y las reglas de negocio se implementan en ramas/módulos posteriores.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from openpyxl import load_workbook

DEFAULT_SHEET_NAME = "Asignación DX"
DEFAULT_HEADER_ROW = 4

DEFAULT_REQUIRED_COLUMNS: tuple[str, ...] = (
    "Bloque Regulado",
    "Suministrador",
    "kWh Punto Suministro 1",
    "%",
    "Físico [KWh]",
    "Monetario [$]",
)


class AsignacionDxIngestionError(Exception):
    """Error base para problemas de ingesta de la hoja Asignación DX."""


class BalanceFileNotFoundError(AsignacionDxIngestionError):
    """Error cuando el archivo Balance no existe."""


class BalanceSheetNotFoundError(AsignacionDxIngestionError):
    """Error cuando no existe la hoja requerida en el Balance."""


class RequiredColumnsMissingError(AsignacionDxIngestionError):
    """Error cuando faltan columnas obligatorias en la hoja Asignación DX."""


class InvalidPeriodError(AsignacionDxIngestionError):
    """Error cuando el año o mes de proceso es inválido."""


@dataclass(frozen=True)
class AsignacionDxIngestionConfig:
    """
    Configuración de ingesta para la hoja Asignación DX.

    Attributes:
        sheet_name:
            Nombre exacto esperado de la hoja Excel.
        header_row:
            Fila Excel donde se encuentran los encabezados.
            La numeración es la de Excel, por lo tanto la fila 4 se indica como 4.
        required_columns:
            Columnas mínimas requeridas para la ingesta de regulados.
        preserve_source_row:
            Si es True, agrega la fila original del Excel como `source_row`.
    """

    sheet_name: str = DEFAULT_SHEET_NAME
    header_row: int = DEFAULT_HEADER_ROW
    required_columns: tuple[str, ...] = DEFAULT_REQUIRED_COLUMNS
    preserve_source_row: bool = True


@dataclass(frozen=True)
class BalanceSourceMetadata:
    """
    Metadatos mínimos del archivo Balance procesado.

    Attributes:
        source_file:
            Nombre del archivo de origen.
        source_path:
            Ruta absoluta del archivo de origen.
        source_sheet:
            Hoja leída.
        year:
            Año de proceso.
        month:
            Mes de proceso.
        yymm:
            Periodo en formato YYMM.
    """

    source_file: str
    source_path: str
    source_sheet: str
    year: int
    month: int
    yymm: str


def format_yymm(year: int, month: int) -> str:
    """
    Convierte año y mes a formato YYMM.

    Examples:
        >>> format_yymm(2026, 5)
        '2605'
    """
    _validate_period(year=year, month=month)
    return f"{year % 100:02d}{month:02d}"


def read_asignacion_dx(
    balance_path: str | Path,
    year: int,
    month: int,
    config: AsignacionDxIngestionConfig | None = None,
) -> pd.DataFrame:
    """
    Lee la hoja "Asignación DX" desde un Balance mensual definitivo.

    Args:
        balance_path:
            Ruta del archivo Balance_YYMMD.xlsm.
        year:
            Año de proceso, por ejemplo 2026.
        month:
            Mes de proceso, entre 1 y 12.
        config:
            Configuración opcional de ingesta. Si no se entrega, usa valores estándar.

    Returns:
        DataFrame con columnas crudas requeridas y metadatos de trazabilidad:
            - Bloque Regulado
            - Suministrador
            - kWh Punto Suministro 1
            - %
            - Físico [KWh]
            - Monetario [$]
            - source_file
            - source_path
            - source_sheet
            - source_row
            - year
            - month
            - yymm

    Raises:
        BalanceFileNotFoundError:
            Si el archivo no existe.
        BalanceSheetNotFoundError:
            Si la hoja requerida no existe.
        RequiredColumnsMissingError:
            Si faltan columnas obligatorias.
        InvalidPeriodError:
            Si año o mes son inválidos.
        AsignacionDxIngestionError:
            Para otros errores controlados de ingesta.

    Notes:
        Esta función no calcula VENTAR ni normaliza nombres de columnas. Eso corresponde
        a módulos posteriores.
    """
    config = config or AsignacionDxIngestionConfig()
    balance_file = _resolve_balance_path(balance_path)
    _validate_period(year=year, month=month)

    _validate_sheet_exists(
        workbook_path=balance_file,
        sheet_name=config.sheet_name,
    )

    raw_df = _read_excel_sheet_with_header(
        workbook_path=balance_file,
        sheet_name=config.sheet_name,
        header_row=config.header_row,
    )

    column_mapping = _build_required_column_mapping(
        actual_columns=raw_df.columns,
        required_columns=config.required_columns,
    )

    df = _select_required_columns(
        raw_df=raw_df,
        column_mapping=column_mapping,
        required_columns=config.required_columns,
    )

    if config.preserve_source_row:
        df = _add_source_row(
            df=df,
            raw_index=raw_df.index,
            header_row=config.header_row,
        )

    df = _drop_fully_empty_required_rows(
        df=df,
        required_columns=config.required_columns,
    )

    metadata = BalanceSourceMetadata(
        source_file=balance_file.name,
        source_path=str(balance_file.resolve()),
        source_sheet=config.sheet_name,
        year=year,
        month=month,
        yymm=format_yymm(year, month),
    )

    df = _add_source_metadata(df=df, metadata=metadata)

    return df.reset_index(drop=True)


def validate_asignacion_dx_structure(
    balance_path: str | Path,
    config: AsignacionDxIngestionConfig | None = None,
) -> None:
    """
    Valida que el archivo Balance tenga la hoja y columnas obligatorias.

    Esta función no retorna datos. Sirve cuando solo se quiere validar estructura.

    Args:
        balance_path:
            Ruta del archivo Balance_YYMMD.xlsm.
        config:
            Configuración opcional.

    Raises:
        BalanceFileNotFoundError:
            Si el archivo no existe.
        BalanceSheetNotFoundError:
            Si la hoja requerida no existe.
        RequiredColumnsMissingError:
            Si faltan columnas obligatorias.
    """
    config = config or AsignacionDxIngestionConfig()
    balance_file = _resolve_balance_path(balance_path)

    _validate_sheet_exists(
        workbook_path=balance_file,
        sheet_name=config.sheet_name,
    )

    raw_df = _read_excel_sheet_with_header(
        workbook_path=balance_file,
        sheet_name=config.sheet_name,
        header_row=config.header_row,
    )

    _build_required_column_mapping(
        actual_columns=raw_df.columns,
        required_columns=config.required_columns,
    )


def _resolve_balance_path(balance_path: str | Path) -> Path:
    """
    Resuelve y valida la existencia del archivo Balance.

    Args:
        balance_path:
            Ruta como string o Path.

    Returns:
        Path validado.

    Raises:
        BalanceFileNotFoundError:
            Si el archivo no existe o no es archivo.
    """
    path = Path(balance_path)

    if not path.exists():
        raise BalanceFileNotFoundError(f"No existe el archivo Balance: {path}")

    if not path.is_file():
        raise BalanceFileNotFoundError(f"La ruta no corresponde a un archivo: {path}")

    return path


def _validate_period(year: int, month: int) -> None:
    """
    Valida año y mes de proceso.

    Args:
        year:
            Año de proceso.
        month:
            Mes de proceso.

    Raises:
        InvalidPeriodError:
            Si el año o mes no son válidos.
    """
    if not isinstance(year, int):
        raise InvalidPeriodError(f"El año debe ser entero. Valor recibido: {year!r}")

    if not isinstance(month, int):
        raise InvalidPeriodError(f"El mes debe ser entero. Valor recibido: {month!r}")

    if year < 2000 or year > 2100:
        raise InvalidPeriodError(
            f"Año fuera de rango esperado para el proceso: {year}"
        )

    if month < 1 or month > 12:
        raise InvalidPeriodError(
            f"Mes inválido. Debe estar entre 1 y 12. Valor recibido: {month}"
        )


def _validate_sheet_exists(workbook_path: Path, sheet_name: str) -> None:
    """
    Valida que exista la hoja requerida en el workbook.

    Usa openpyxl en modo read_only para inspeccionar nombres de hojas sin cargar
    innecesariamente todo el archivo.

    Args:
        workbook_path:
            Ruta del workbook.
        sheet_name:
            Hoja esperada.

    Raises:
        BalanceSheetNotFoundError:
            Si no existe la hoja.
        AsignacionDxIngestionError:
            Si el workbook no puede abrirse.
    """
    try:
        workbook = load_workbook(
            filename=workbook_path,
            read_only=True,
            data_only=True,
            keep_links=False,
        )
    except Exception as exc:
        raise AsignacionDxIngestionError(
            f"No fue posible abrir el archivo Balance: {workbook_path}. "
            f"Detalle: {exc}"
        ) from exc

    try:
        sheet_names = workbook.sheetnames
    finally:
        workbook.close()

    if sheet_name not in sheet_names:
        available = ", ".join(sheet_names)
        raise BalanceSheetNotFoundError(
            f"No existe la hoja requerida '{sheet_name}' en {workbook_path.name}. "
            f"Hojas disponibles: {available}"
        )


def _read_excel_sheet_with_header(
    workbook_path: Path,
    sheet_name: str,
    header_row: int,
) -> pd.DataFrame:
    """
    Lee una hoja Excel usando una fila específica como encabezado.

    Args:
        workbook_path:
            Ruta del workbook.
        sheet_name:
            Nombre de la hoja.
        header_row:
            Fila Excel donde están los encabezados. Ejemplo: 4.

    Returns:
        DataFrame crudo leído por pandas.

    Raises:
        AsignacionDxIngestionError:
            Si falla la lectura.
    """
    if header_row < 1:
        raise AsignacionDxIngestionError(
            f"header_row debe ser una fila Excel válida. Valor recibido: {header_row}"
        )

    try:
        df = pd.read_excel(
            workbook_path,
            sheet_name=sheet_name,
            header=header_row - 1,
            engine="openpyxl",
            dtype=object,
        )
    except Exception as exc:
        raise AsignacionDxIngestionError(
            f"No fue posible leer la hoja '{sheet_name}' desde {workbook_path.name}. "
            f"Detalle: {exc}"
        ) from exc

    if df.empty:
        raise AsignacionDxIngestionError(
            f"La hoja '{sheet_name}' en {workbook_path.name} fue leída sin filas de datos."
        )

    return df


def _build_required_column_mapping(
    actual_columns: Iterable[object],
    required_columns: Sequence[str],
) -> dict[str, str]:
    """
    Construye el mapeo entre columnas requeridas y columnas reales del Excel.

    El match intenta primero equivalencia exacta. Si no existe, usa una comparación
    normalizada para tolerar espacios duplicados, BOM, diferencias menores de acentos
    y mayúsculas/minúsculas.

    Args:
        actual_columns:
            Columnas reales leídas desde Excel.
        required_columns:
            Columnas obligatorias esperadas.

    Returns:
        Diccionario {columna_requerida: columna_real}.

    Raises:
        RequiredColumnsMissingError:
            Si una o más columnas requeridas no existen.
    """
    actual_as_str = [str(column) for column in actual_columns]

    exact_lookup = {column: column for column in actual_as_str}
    normalized_lookup: dict[str, str] = {}

    for column in actual_as_str:
        normalized = _normalize_header(column)
        normalized_lookup.setdefault(normalized, column)

    mapping: dict[str, str] = {}
    missing: list[str] = []

    for required in required_columns:
        if required in exact_lookup:
            mapping[required] = exact_lookup[required]
            continue

        normalized_required = _normalize_header(required)
        actual_match = normalized_lookup.get(normalized_required)

        if actual_match is None:
            missing.append(required)
        else:
            mapping[required] = actual_match

    if missing:
        available = ", ".join(actual_as_str)
        missing_text = ", ".join(missing)
        raise RequiredColumnsMissingError(
            "Faltan columnas obligatorias en la hoja Asignación DX. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {available}"
        )

    return mapping


def _select_required_columns(
    raw_df: pd.DataFrame,
    column_mapping: dict[str, str],
    required_columns: Sequence[str],
) -> pd.DataFrame:
    """
    Selecciona columnas requeridas y las deja con el nombre esperado.

    Args:
        raw_df:
            DataFrame original leído desde Excel.
        column_mapping:
            Mapeo {columna_requerida: columna_real}.
        required_columns:
            Orden de columnas requerido.

    Returns:
        DataFrame solo con columnas requeridas y nombres esperados.
    """
    selected = pd.DataFrame(index=raw_df.index)

    for required in required_columns:
        actual = column_mapping[required]
        selected[required] = raw_df[actual]

    return selected


def _add_source_row(
    df: pd.DataFrame,
    raw_index: pd.Index,
    header_row: int,
) -> pd.DataFrame:
    """
    Agrega la fila original de Excel.

    Si los encabezados están en la fila 4, el primer registro leído por pandas
    corresponde a la fila 5 del Excel.

    Args:
        df:
            DataFrame seleccionado.
        raw_index:
            Índice original del DataFrame leído por pandas.
        header_row:
            Fila de encabezado en numeración Excel.

    Returns:
        DataFrame con columna `source_row`.
    """
    result = df.copy()

    source_rows = pd.Series(raw_index, index=df.index).astype(int) + header_row + 1
    result.insert(0, "source_row", source_rows)

    return result


def _drop_fully_empty_required_rows(
    df: pd.DataFrame,
    required_columns: Sequence[str],
) -> pd.DataFrame:
    """
    Elimina filas donde todas las columnas requeridas están vacías.

    Una fila con ceros numéricos no se considera vacía.

    Args:
        df:
            DataFrame con columnas requeridas.
        required_columns:
            Columnas que definen si una fila tiene datos útiles.

    Returns:
        DataFrame filtrado.
    """
    required_subset = df.loc[:, list(required_columns)]

    is_fully_empty = required_subset.apply(
        lambda row: all(_is_blank_cell(value) for value in row),
        axis=1,
    )

    return df.loc[~is_fully_empty].copy()


def _add_source_metadata(
    df: pd.DataFrame,
    metadata: BalanceSourceMetadata,
) -> pd.DataFrame:
    """
    Agrega metadatos de origen y periodo.

    Args:
        df:
            DataFrame de ingesta.
        metadata:
            Metadatos del archivo fuente.

    Returns:
        DataFrame con metadatos.
    """
    result = df.copy()

    result["source_file"] = metadata.source_file
    result["source_path"] = metadata.source_path
    result["source_sheet"] = metadata.source_sheet
    result["year"] = metadata.year
    result["month"] = metadata.month
    result["yymm"] = metadata.yymm

    # Orden preferido: metadatos de trazabilidad al final, excepto source_row
    preferred_order = [
        *DEFAULT_REQUIRED_COLUMNS,
        "source_file",
        "source_path",
        "source_sheet",
        "source_row",
        "year",
        "month",
        "yymm",
    ]

    existing_order = [column for column in preferred_order if column in result.columns]
    remaining = [column for column in result.columns if column not in existing_order]

    return result.loc[:, [*existing_order, *remaining]]


def _is_blank_cell(value: object) -> bool:
    """
    Determina si una celda debe considerarse vacía.

    Args:
        value:
            Valor de celda.

    Returns:
        True si el valor es nulo o string vacío; False en caso contrario.
    """
    if pd.isna(value):
        return True

    if isinstance(value, str):
        cleaned = value.replace("\ufeff", "").strip()
        return cleaned == ""

    return False


def _normalize_header(value: object) -> str:
    """
    Normaliza encabezados para comparación robusta.

    Normalizaciones aplicadas:
        - Convierte a string.
        - Elimina BOM.
        - Recorta espacios.
        - Colapsa espacios múltiples.
        - Convierte a minúsculas.
        - Elimina acentos.

    Args:
        value:
            Encabezado original.

    Returns:
        Encabezado normalizado.
    """
    text = str(value)
    text = text.replace("\ufeff", "")
    text = text.replace("\xa0", " ")
    text = text.strip()
    text = re.sub(r"\s+", " ", text)
    text = text.lower()
    text = _strip_accents(text)
    return text


def _strip_accents(value: str) -> str:
    """
    Elimina acentos de un string usando normalización Unicode.

    Args:
        value:
            Texto original.

    Returns:
        Texto sin marcas diacríticas.
    """
    normalized = unicodedata.normalize("NFKD", value)
    return "".join(character for character in normalized if not unicodedata.combining(character))