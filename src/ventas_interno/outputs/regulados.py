from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Final

import pandas as pd
from openpyxl.styles import Alignment, Font
from openpyxl.utils import get_column_letter

from ventas_interno.validation.checks_regulados import (
    build_regulados_alertas_dataframe,
)
from ventas_interno.validation.schemas_regulados import REGULADOS_ALERTAS_SHEET_NAME

DEFAULT_EXCEL_SHEET_NAME: Final[str] = "ventas_reguladas"
DEFAULT_SEND_SUMMARY_SHEET_NAME: Final[str] = "resumen_envio"
DEFAULT_ALERTAS_SHEET_NAME: Final[str] = REGULADOS_ALERTAS_SHEET_NAME
DEFAULT_DICTIONARY_SHEET_NAME: Final[str] = "diccionarios"
DEFAULT_SUMMARY_SHEET_NAME: Final[str] = "resumen"
DEFAULT_CSV_SEPARATOR: Final[str] = ";"
DEFAULT_CSV_ENCODING: Final[str] = "utf-8-sig"

REQUIRED_OUTPUT_COLUMNS: Final[tuple[str, ...]] = (
    "year",
    "month",
    "yymm",
    "bloque_regulado",
    "empresa",
    "grupo_empresas",
    "suministrador_origen",
    "suministrador",
    "kwh_punto_suministro",
    "porcentaje",
    "fisico_kwh",
    "monetario_clp",
    "tipo_calculo",
    "ventar_mwh",
)

OFFICIAL_COLUMN_MAPPING: Final[tuple[tuple[str, str], ...]] = (
    ("year", "AÑO"),
    ("month", "MES"),
    ("empresa", "EMPRESA"),
    ("grupo_empresas", "GRUPO_EMPRESAS"),
    ("bloque_regulado", "Bloque Regulado"),
    ("suministrador_origen", "Generador"),
    ("kwh_punto_suministro", "kWh Punto Suministro"),
    ("porcentaje", "%"),
    ("fisico_kwh", "Físico [KWh]"),
    ("monetario_clp", "Monetario [$]"),
    ("suministrador", "SUMINISTRADOR"),
    ("ventar_mwh", "VENTAR"),
    ("tipo_calculo", "Tipo Cálculo"),
)

OFFICIAL_OUTPUT_COLUMNS: Final[tuple[str, ...]] = tuple(
    official_name for _, official_name in OFFICIAL_COLUMN_MAPPING
)

ALERTAS_INPUT_FROM_OFFICIAL_MAPPING: Final[tuple[tuple[str, str], ...]] = (
    ("AÑO", "year"),
    ("MES", "month"),
    ("Bloque Regulado", "bloque_regulado"),
    ("EMPRESA", "empresa"),
    ("kWh Punto Suministro", "kwh_punto_suministro"),
    ("Físico [KWh]", "fisico_kwh"),
)

SEND_SUMMARY_ROW_COLUMN: Final[str] = "GRUPO_EMPRESAS"
SEND_SUMMARY_MONTH_COLUMN: Final[str] = "MES"
SEND_SUMMARY_VALUE_COLUMN: Final[str] = "Físico [KWh]"
SEND_SUMMARY_TOTAL_COLUMN: Final[str] = "Total general"
SEND_SUMMARY_TOTAL_ROW_LABEL: Final[str] = "Total general"

SEND_SUMMARY_INVALID_GROUP_VALUES: Final[frozenset[str]] = frozenset(
    {
        "",
        "0",
        "NAN",
        "NA",
        "N/A",
        "NONE",
        "NULL",
        "ERROR",
        "#N/A",
        "#N/D",
        "#¡N/A!",
    }
)

SEND_SUMMARY_INVALID_GROUP_PATTERNS: Final[tuple[str, ...]] = (
    "ERROR",
    "NO_HOMOLOG",
    "NO HOMOLOG",
    "NO_HOMOLOGADO",
    "NO HOMOLOGADO",
    "SIN_HOMOLOG",
    "SIN HOMOLOG",
    "SIN_HOMOLOGAR",
    "SIN HOMOLOGAR",
    "SIN_DICCIONARIO",
    "SIN DICCIONARIO",
)

TECHNICAL_OUTPUT_COLUMN_ORDER: Final[tuple[str, ...]] = (
    "year",
    "month",
    "yymm",
    "empresa",
    "grupo_empresas",
    "bloque_regulado",
    "suministrador_origen",
    "suministrador",
    "tipo_calculo",
    "ventar_mwh",
    "kwh_punto_suministro",
    "porcentaje",
    "fisico_kwh",
    "monetario_clp",
    "source_file",
    "source_sheet",
    "source_row",
)

DICTIONARY_SHEET_COLUMNS: Final[tuple[str, ...]] = (
    "DICCIONARIO",
    "LLAVE",
    "VALOR",
)

SUMMARY_COLUMNS: Final[tuple[str, ...]] = (
    "SECCION",
    "METRICA",
    "VALOR",
)

INTEGER_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "AÑO",
        "MES",
        "source_row",
        "year",
        "month",
    }
)

MWH_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "VENTAR",
        "ventar_mwh",
    }
)

KWH_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "kWh Punto Suministro",
        "Físico [KWh]",
        "Físico Invertido [KWh]",
        "Diferencia [KWh]",
        "kwh_punto_suministro",
        "fisico_kwh",
    }
)

MONEY_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "Monetario [$]",
        "monetario_clp",
    }
)

PERCENT_COLUMNS: Final[frozenset[str]] = frozenset(
    {
        "%",
        "Diferencia [%]",
        "porcentaje",
    }
)

EXCEL_INVALID_SHEET_CHARS: Final[frozenset[str]] = frozenset(
    {
        "[",
        "]",
        ":",
        "*",
        "?",
        "/",
        "\\",
    }
)


class OutputReguladosError(RuntimeError):
    """Error de generación de salidas reguladas v0.1."""


def build_regulados_output_filename(
    year: int,
    month: int | None = None,
    *,
    suffix: str = ".xlsx",
    annual: bool = True,
    technical: bool = False,
) -> str:
    """Construye el nombre estándar de salida para regulados v0.1.

    Por defecto construye el archivo anual acumulativo oficial:

        ventas_reguladas_2026.xlsx

    Con annual=False construye una salida mensual:

        ventas_reguladas_202605.xlsx

    Con technical=True agrega sufijo técnico:

        ventas_reguladas_2026_tecnico.csv
    """
    _validate_year(year)
    normalized_suffix = _normalize_suffix(suffix)

    if annual:
        stem = f"ventas_reguladas_{year}"
    else:
        if month is None:
            raise OutputReguladosError("month es obligatorio cuando annual=False.")
        _validate_month(month)
        stem = f"ventas_reguladas_{year}{month:02d}"

    if technical:
        stem = f"{stem}_tecnico"

    return f"{stem}{normalized_suffix}"


def build_regulados_output_path(
    output_dir: str | Path,
    *,
    year: int,
    month: int | None = None,
    suffix: str = ".xlsx",
    annual: bool = True,
    technical: bool = False,
) -> Path:
    """Construye una ruta estándar de salida dentro de un directorio."""
    filename = build_regulados_output_filename(
        year,
        month,
        suffix=suffix,
        annual=annual,
        technical=technical,
    )
    return Path(output_dir) / filename


def prepare_regulados_v01_output_dataframe(
    df: pd.DataFrame,
    *,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Prepara el DataFrame oficial limpio para el reporte anual.

    La salida oficial no contiene rutas locales ni columnas técnicas. El campo
    `Generador` conserva el valor original del Balance/staging
    (`suministrador_origen`) y `SUMINISTRADOR` corresponde al resultado
    homologado por diccionario.
    """
    _ensure_dataframe(df, stage="regulados_con_ventar")
    _ensure_not_empty(df, stage="regulados_con_ventar", allow_empty=allow_empty)
    _require_columns(
        df,
        REQUIRED_OUTPUT_COLUMNS,
        stage="regulados_con_ventar",
    )

    result = pd.DataFrame(
        {
            official_column: df[internal_column]
            for internal_column, official_column in OFFICIAL_COLUMN_MAPPING
        }
    )

    return _sort_official_dataframe(result)


def prepare_regulados_v01_technical_dataframe(
    df: pd.DataFrame,
    *,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Prepara una salida técnica/auditable con trazabilidad interna.

    Esta salida no es el reporte oficial. Está pensada para revisión técnica,
    debugging y auditoría interna.
    """
    _ensure_dataframe(df, stage="regulados_con_ventar")
    _ensure_not_empty(df, stage="regulados_con_ventar", allow_empty=allow_empty)
    _require_columns(
        df,
        REQUIRED_OUTPUT_COLUMNS,
        stage="regulados_con_ventar",
    )

    result = df.copy(deep=True)
    return result[_ordered_technical_columns(result.columns)]


def prepare_regulados_v01_dictionary_dataframe(
    dictionaries: Any,
) -> pd.DataFrame:
    """Prepara hoja de diccionarios usados por el reporte anual.

    Acepta:
    - HomologationConfig;
    - HomologationDictionaries;
    - mapping con diccionarios.

    La hoja queda normalizada en tres columnas: DICCIONARIO, LLAVE, VALOR.
    """
    mappings = _coerce_dictionary_mappings(dictionaries)

    rows: list[dict[str, object]] = []
    for dictionary_name in sorted(mappings):
        mapping = mappings[dictionary_name]

        for key, value in sorted(
            mapping.items(),
            key=lambda item: (str(item[0]), str(item[1])),
        ):
            rows.append(
                {
                    "DICCIONARIO": dictionary_name,
                    "LLAVE": key,
                    "VALOR": value,
                }
            )

    return pd.DataFrame(rows, columns=DICTIONARY_SHEET_COLUMNS)


def build_regulados_v01_resumen_envio_dataframe(
    df: pd.DataFrame,
) -> pd.DataFrame:
    """Construye la hoja `resumen_envio` del Excel subible.

    Replica la tabla dinámica manual usada operacionalmente:

    - filas: GRUPO_EMPRESAS;
    - columnas: MES;
    - valores: suma de Físico [KWh];
    - total general por grupo;
    - total general por mes;
    - total general anual.

    La limpieza de grupos no válidos se aplica solo a esta hoja. El detalle
    oficial `ventas_reguladas` queda completo e intacto.
    """
    data = _coerce_or_prepare_official_dataframe(df)

    source = data.loc[
        :,
        [
            SEND_SUMMARY_ROW_COLUMN,
            SEND_SUMMARY_MONTH_COLUMN,
            SEND_SUMMARY_VALUE_COLUMN,
        ],
    ].copy(deep=True)

    source[SEND_SUMMARY_ROW_COLUMN] = (
        source[SEND_SUMMARY_ROW_COLUMN].fillna("").astype(str).str.strip()
    )
    source = _filter_resumen_envio_valid_groups(source)

    source[SEND_SUMMARY_MONTH_COLUMN] = _to_integer_series(
        source[SEND_SUMMARY_MONTH_COLUMN],
        SEND_SUMMARY_MONTH_COLUMN,
    )
    source[SEND_SUMMARY_VALUE_COLUMN] = pd.to_numeric(
        source[SEND_SUMMARY_VALUE_COLUMN],
        errors="raise",
    )

    if source.empty:
        return _empty_resumen_envio_dataframe()

    grouped = source.groupby(
        [SEND_SUMMARY_ROW_COLUMN, SEND_SUMMARY_MONTH_COLUMN],
        dropna=False,
        as_index=False,
    )[SEND_SUMMARY_VALUE_COLUMN].sum()

    pivot = grouped.pivot(
        index=SEND_SUMMARY_ROW_COLUMN,
        columns=SEND_SUMMARY_MONTH_COLUMN,
        values=SEND_SUMMARY_VALUE_COLUMN,
    ).fillna(0.0)

    month_columns = sorted(int(column) for column in pivot.columns)
    pivot = pivot.reindex(columns=month_columns)
    pivot = pivot.sort_index(kind="stable")

    pivot[SEND_SUMMARY_TOTAL_COLUMN] = pivot.sum(axis=1)

    total_row = pivot.sum(axis=0).to_frame().T
    total_row.index = [SEND_SUMMARY_TOTAL_ROW_LABEL]

    result = pd.concat([pivot, total_row], axis=0).reset_index()

    first_column = result.columns[0]
    if first_column != SEND_SUMMARY_ROW_COLUMN:
        result = result.rename(columns={first_column: SEND_SUMMARY_ROW_COLUMN})

    ordered_columns: list[str | int] = [
        SEND_SUMMARY_ROW_COLUMN,
        *month_columns,
        SEND_SUMMARY_TOTAL_COLUMN,
    ]

    return result.loc[:, ordered_columns]


def build_regulados_v01_alertas_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Construye la hoja `alertas` del Excel oficial.

    La validación operacional se ejecuta sobre el detalle anual final. Esto es
    importante en modo acumulativo: si el archivo ya contenía meses anteriores,
    la hoja `alertas` se recalcula con el estado completo del Excel anual y no
    solo con el último mes procesado.

    Acepta tanto el DataFrame interno del pipeline como el DataFrame oficial ya
    preparado para Excel. En ambos casos delega las reglas de validación a la
    capa `ventas_interno.validation`.
    """
    validation_input = _coerce_or_prepare_alertas_input_dataframe(df)

    return build_regulados_alertas_dataframe(validation_input)


def build_regulados_v01_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Construye resumen operacional desde la salida oficial limpia.

    Esta función queda disponible para control interno. No corresponde a la
    hoja `resumen_envio` del archivo subible.
    """
    data = _coerce_or_prepare_official_dataframe(df)

    rows: list[dict[str, object]] = [
        {
            "SECCION": "GENERAL",
            "METRICA": "FILAS",
            "VALOR": len(data),
        },
        {
            "SECCION": "GENERAL",
            "METRICA": "COLUMNAS",
            "VALOR": len(data.columns),
        },
        {
            "SECCION": "PERIODO",
            "METRICA": "AÑO_MIN",
            "VALOR": int(data["AÑO"].min()),
        },
        {
            "SECCION": "PERIODO",
            "METRICA": "AÑO_MAX",
            "VALOR": int(data["AÑO"].max()),
        },
        {
            "SECCION": "PERIODO",
            "METRICA": "MES_MIN",
            "VALOR": int(data["MES"].min()),
        },
        {
            "SECCION": "PERIODO",
            "METRICA": "MES_MAX",
            "VALOR": int(data["MES"].max()),
        },
        {
            "SECCION": "DOMINIO",
            "METRICA": "EMPRESAS_DISTINTAS",
            "VALOR": int(data["EMPRESA"].nunique(dropna=True)),
        },
        {
            "SECCION": "DOMINIO",
            "METRICA": "GRUPOS_DISTINTOS",
            "VALOR": int(data["GRUPO_EMPRESAS"].nunique(dropna=True)),
        },
        {
            "SECCION": "DOMINIO",
            "METRICA": "GENERADORES_DISTINTOS",
            "VALOR": int(data["Generador"].nunique(dropna=True)),
        },
        {
            "SECCION": "DOMINIO",
            "METRICA": "SUMINISTRADORES_DISTINTOS",
            "VALOR": int(data["SUMINISTRADOR"].nunique(dropna=True)),
        },
        {
            "SECCION": "DOMINIO",
            "METRICA": "TIPOS_CALCULO_DISTINTOS",
            "VALOR": int(data["Tipo Cálculo"].nunique(dropna=True)),
        },
        {
            "SECCION": "VENTAR",
            "METRICA": "SUMA_VENTAR_MWH",
            "VALOR": float(data["VENTAR"].sum()),
        },
        {
            "SECCION": "VENTAR",
            "METRICA": "MIN_VENTAR_MWH",
            "VALOR": float(data["VENTAR"].min()),
        },
        {
            "SECCION": "VENTAR",
            "METRICA": "MAX_VENTAR_MWH",
            "VALOR": float(data["VENTAR"].max()),
        },
    ]

    rows.extend(_null_summary_rows(data))
    rows.extend(_tipo_calculo_summary_rows(data))
    rows.extend(_monthly_summary_rows(data))

    return pd.DataFrame(rows, columns=SUMMARY_COLUMNS)


def write_regulados_v01_excel(
    df: pd.DataFrame,
    output_path: str | Path,
    *,
    overwrite: bool = False,
    cumulative: bool = True,
    replace_existing_periods: bool = True,
    sheet_name: str = DEFAULT_EXCEL_SHEET_NAME,
    include_resumen_envio: bool = True,
    resumen_envio_sheet_name: str = DEFAULT_SEND_SUMMARY_SHEET_NAME,
    include_alertas: bool = True,
    alertas_sheet_name: str = DEFAULT_ALERTAS_SHEET_NAME,
    dictionaries: Any | None = None,
    dictionary_sheet_name: str = DEFAULT_DICTIONARY_SHEET_NAME,
    include_summary: bool = False,
    summary_sheet_name: str = DEFAULT_SUMMARY_SHEET_NAME,
) -> Path:
    """Escribe el reporte Excel anual oficial de regulados v0.1.

    Por defecto genera/actualiza un archivo anual acumulativo. Si el archivo
    existe, conserva los meses anteriores y agrega el nuevo mes. Si el mes ya
    existía, lo reemplaza para evitar duplicados.

    Hojas subibles por defecto:
    - ventas_reguladas: detalle oficial;
    - resumen_envio: matriz equivalente a la tabla dinámica manual;
    - alertas: validaciones operacionales agregadas;
    - diccionarios: cuando el caller entrega los diccionarios usados.

    La hoja `resumen` no se escribe por defecto. Queda reservada para control
    interno, no para el archivo subible estándar.
    """
    sheet_names = [sheet_name]

    if include_resumen_envio:
        sheet_names.append(resumen_envio_sheet_name)

    if include_alertas:
        sheet_names.append(alertas_sheet_name)

    if dictionaries is not None:
        sheet_names.append(dictionary_sheet_name)

    if include_summary:
        sheet_names.append(summary_sheet_name)

    _validate_sheet_names(sheet_names)

    output = _prepare_output_path_for_excel(
        output_path,
        overwrite=overwrite,
        cumulative=cumulative,
    )
    new_data = prepare_regulados_v01_output_dataframe(df)

    if cumulative and output.exists():
        existing_data = _read_existing_official_data(
            output,
            sheet_name=sheet_name,
        )
        data = _combine_annual_official_data(
            existing_data,
            new_data,
            replace_existing_periods=replace_existing_periods,
        )
    else:
        data = new_data

    with pd.ExcelWriter(output, engine="openpyxl") as writer:
        data.to_excel(writer, sheet_name=sheet_name, index=False)
        _format_data_sheet(
            writer.sheets[sheet_name],
            data,
        )

        if include_resumen_envio:
            resumen_envio = build_regulados_v01_resumen_envio_dataframe(data)
            resumen_envio.to_excel(
                writer,
                sheet_name=resumen_envio_sheet_name,
                index=False,
            )
            _format_resumen_envio_sheet(
                writer.sheets[resumen_envio_sheet_name],
                resumen_envio,
            )

        if include_alertas:
            alertas = build_regulados_v01_alertas_dataframe(data)
            alertas.to_excel(
                writer,
                sheet_name=alertas_sheet_name,
                index=False,
            )
            _format_alertas_sheet(
                writer.sheets[alertas_sheet_name],
                alertas,
            )

        if dictionaries is not None:
            dictionary_data = prepare_regulados_v01_dictionary_dataframe(dictionaries)
            dictionary_data.to_excel(
                writer,
                sheet_name=dictionary_sheet_name,
                index=False,
            )
            _format_dictionary_sheet(
                writer.sheets[dictionary_sheet_name],
                dictionary_data,
            )

        if include_summary:
            summary = build_regulados_v01_summary(data)
            summary.to_excel(
                writer,
                sheet_name=summary_sheet_name,
                index=False,
            )
            _format_summary_sheet(
                writer.sheets[summary_sheet_name],
                summary,
            )

    return output


def write_regulados_v01_csv(
    df: pd.DataFrame,
    output_path: str | Path,
    *,
    overwrite: bool = False,
    technical: bool = False,
    separator: str = DEFAULT_CSV_SEPARATOR,
    encoding: str = DEFAULT_CSV_ENCODING,
) -> Path:
    """Escribe CSV de regulados v0.1.

    Por defecto escribe CSV oficial limpio. Con technical=True escribe una
    salida técnica con columnas internas y trazabilidad.
    """
    if not separator:
        raise OutputReguladosError("El separador CSV no puede ser vacío.")

    output = _prepare_output_path(
        output_path,
        expected_suffix=".csv",
        overwrite=overwrite,
    )

    if technical:
        data = prepare_regulados_v01_technical_dataframe(df)
    else:
        data = prepare_regulados_v01_output_dataframe(df)

    data.to_csv(
        output,
        index=False,
        sep=separator,
        encoding=encoding,
        lineterminator="\n",
    )

    return output


def _coerce_or_prepare_alertas_input_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    _ensure_dataframe(df, stage="alertas")

    if all(column in df.columns for column in OFFICIAL_OUTPUT_COLUMNS):
        official = _coerce_official_dataframe(df)

        return pd.DataFrame(
            {
                internal_column: official[official_column]
                for official_column, internal_column in ALERTAS_INPUT_FROM_OFFICIAL_MAPPING
            }
        )

    return df.copy(deep=True)


def _filter_resumen_envio_valid_groups(df: pd.DataFrame) -> pd.DataFrame:
    """Excluye grupos no válidos solo para la hoja `resumen_envio`.

    La exclusión se aplica antes de calcular la matriz y sus totales. Por eso
    el `Total general` queda limpio y no requiere filtros manuales en Excel.
    """
    normalized = df[SEND_SUMMARY_ROW_COLUMN].fillna("").astype(str).str.strip().str.upper()

    invalid_exact = normalized.isin(SEND_SUMMARY_INVALID_GROUP_VALUES)
    invalid_pattern = normalized.apply(
        lambda value: any(pattern in value for pattern in SEND_SUMMARY_INVALID_GROUP_PATTERNS)
    )

    valid_mask = ~(invalid_exact | invalid_pattern)

    return df.loc[valid_mask].copy(deep=True)


def _empty_resumen_envio_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            SEND_SUMMARY_ROW_COLUMN,
            SEND_SUMMARY_TOTAL_COLUMN,
        ]
    )


def _combine_annual_official_data(
    existing_data: pd.DataFrame,
    new_data: pd.DataFrame,
    *,
    replace_existing_periods: bool,
) -> pd.DataFrame:
    existing = _coerce_official_dataframe(existing_data)
    new = _coerce_official_dataframe(new_data)

    new_periods = _extract_periods(new)
    existing_periods = _extract_periods(existing)
    overlapping_periods = existing_periods.intersection(new_periods)

    if overlapping_periods and not replace_existing_periods:
        periods = ", ".join(f"{year}-{month:02d}" for year, month in sorted(overlapping_periods))
        raise OutputReguladosError(
            "El archivo anual ya contiene registros para el periodo "
            f"{periods}. Usa replace_existing_periods=True para reemplazarlos."
        )

    if overlapping_periods:
        existing = _drop_periods(existing, overlapping_periods)

    combined = pd.concat([existing, new], ignore_index=True)

    return _sort_official_dataframe(combined)


def _read_existing_official_data(
    output_path: Path,
    *,
    sheet_name: str,
) -> pd.DataFrame:
    try:
        data = pd.read_excel(output_path, sheet_name=sheet_name)
    except ValueError as exc:
        raise OutputReguladosError(
            f"El archivo existente no contiene la hoja oficial `{sheet_name}`: {output_path}"
        ) from exc

    return _coerce_official_dataframe(data)


def _coerce_or_prepare_official_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    if all(column in df.columns for column in OFFICIAL_OUTPUT_COLUMNS):
        return _coerce_official_dataframe(df)

    return prepare_regulados_v01_output_dataframe(df)


def _coerce_official_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    _ensure_dataframe(df, stage="reporte_oficial")
    _ensure_not_empty(df, stage="reporte_oficial", allow_empty=False)
    _require_columns(
        df,
        OFFICIAL_OUTPUT_COLUMNS,
        stage="reporte_oficial",
    )

    result = df.loc[:, list(OFFICIAL_OUTPUT_COLUMNS)].copy(deep=True)

    result["AÑO"] = _to_integer_series(result["AÑO"], "AÑO")
    result["MES"] = _to_integer_series(result["MES"], "MES")

    _validate_month_values(result["MES"])

    numeric_columns = (
        "kWh Punto Suministro",
        "%",
        "Físico [KWh]",
        "Monetario [$]",
        "VENTAR",
    )

    for column in numeric_columns:
        result[column] = pd.to_numeric(result[column], errors="raise")

    return _sort_official_dataframe(result)


def _coerce_dictionary_mappings(
    dictionaries: Any,
) -> dict[str, Mapping[object, object]]:
    source = getattr(dictionaries, "dictionaries", dictionaries)

    expected_names = (
        "empresa_by_bloque_regulado",
        "grupo_by_bloque_regulado",
        "suministrador_by_origen",
    )

    if isinstance(source, Mapping):
        result = {name: source[name] for name in expected_names if name in source}
    else:
        result = {name: getattr(source, name) for name in expected_names if hasattr(source, name)}

    missing = [name for name in expected_names if name not in result]
    if missing:
        raise OutputReguladosError(
            f"No se pudieron resolver todos los diccionarios requeridos: {missing}"
        )

    for name, mapping in result.items():
        if not isinstance(mapping, Mapping):
            raise TypeError(
                f"El diccionario `{name}` debe ser Mapping. "
                f"Tipo recibido: {type(mapping).__name__}."
            )

    return result


def _extract_periods(df: pd.DataFrame) -> set[tuple[int, int]]:
    return {(int(year), int(month)) for year, month in zip(df["AÑO"], df["MES"], strict=True)}


def _drop_periods(
    df: pd.DataFrame,
    periods: set[tuple[int, int]],
) -> pd.DataFrame:
    keep_mask = [
        (int(year), int(month)) not in periods
        for year, month in zip(df["AÑO"], df["MES"], strict=True)
    ]

    return df.loc[keep_mask].copy(deep=True)


def _sort_official_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    sort_columns = [
        "AÑO",
        "MES",
        "EMPRESA",
        "GRUPO_EMPRESAS",
        "Bloque Regulado",
        "Generador",
        "SUMINISTRADOR",
        "Tipo Cálculo",
    ]

    existing_sort_columns = [column for column in sort_columns if column in df.columns]

    return (
        df.loc[:, list(OFFICIAL_OUTPUT_COLUMNS)]
        .sort_values(existing_sort_columns, kind="stable")
        .reset_index(drop=True)
    )


def _ordered_technical_columns(columns: Sequence[str]) -> list[str]:
    available = list(columns)

    ordered = [column for column in TECHNICAL_OUTPUT_COLUMN_ORDER if column in available]
    extras = [column for column in available if column not in TECHNICAL_OUTPUT_COLUMN_ORDER]

    return ordered + extras


def _null_summary_rows(df: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    for column in OFFICIAL_OUTPUT_COLUMNS:
        rows.append(
            {
                "SECCION": "NULOS",
                "METRICA": column,
                "VALOR": int(df[column].isna().sum()),
            }
        )

    return rows


def _tipo_calculo_summary_rows(df: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    grouped = df.groupby("Tipo Cálculo", dropna=False)["VENTAR"].agg(["count", "sum"]).reset_index()

    for _, row in grouped.iterrows():
        tipo_calculo = str(row["Tipo Cálculo"])

        rows.append(
            {
                "SECCION": "TIPO_CALCULO",
                "METRICA": f"{tipo_calculo}_FILAS",
                "VALOR": int(row["count"]),
            }
        )
        rows.append(
            {
                "SECCION": "TIPO_CALCULO",
                "METRICA": f"{tipo_calculo}_VENTAR_MWH",
                "VALOR": float(row["sum"]),
            }
        )

    return rows


def _monthly_summary_rows(df: pd.DataFrame) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []

    grouped = (
        df.groupby(["AÑO", "MES"], dropna=False)["VENTAR"]
        .agg(["count", "sum"])
        .reset_index()
        .sort_values(["AÑO", "MES"], kind="stable")
    )

    for _, row in grouped.iterrows():
        year = int(row["AÑO"])
        month = int(row["MES"])
        period = f"{year}-{month:02d}"

        rows.append(
            {
                "SECCION": "PERIODO_MENSUAL",
                "METRICA": f"{period}_FILAS",
                "VALOR": int(row["count"]),
            }
        )
        rows.append(
            {
                "SECCION": "PERIODO_MENSUAL",
                "METRICA": f"{period}_VENTAR_MWH",
                "VALOR": float(row["sum"]),
            }
        )

    return rows


def _prepare_output_path_for_excel(
    output_path: str | Path,
    *,
    overwrite: bool,
    cumulative: bool,
) -> Path:
    output = Path(output_path)

    if output.exists() and output.is_dir():
        raise IsADirectoryError(f"La ruta de salida es un directorio: {output}")

    if output.suffix.lower() != ".xlsx":
        raise OutputReguladosError(f"La salida debe tener extensión .xlsx. Ruta recibida: {output}")

    if output.exists() and not cumulative and not overwrite:
        raise FileExistsError(f"El archivo de salida ya existe y overwrite=False: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)

    return output


def _prepare_output_path(
    output_path: str | Path,
    *,
    expected_suffix: str,
    overwrite: bool,
) -> Path:
    output = Path(output_path)

    if output.exists() and output.is_dir():
        raise IsADirectoryError(f"La ruta de salida es un directorio: {output}")

    if output.suffix.lower() != expected_suffix:
        raise OutputReguladosError(
            f"La salida debe tener extensión {expected_suffix}. Ruta recibida: {output}"
        )

    if output.exists() and not overwrite:
        raise FileExistsError(f"El archivo de salida ya existe y overwrite=False: {output}")

    output.parent.mkdir(parents=True, exist_ok=True)

    return output


def _normalize_suffix(suffix: str) -> str:
    if not suffix:
        raise OutputReguladosError("El sufijo de salida no puede ser vacío.")

    normalized = suffix if suffix.startswith(".") else f".{suffix}"

    if normalized.lower() not in {".xlsx", ".csv"}:
        raise OutputReguladosError(
            f"El sufijo de salida debe ser .xlsx o .csv. Sufijo recibido: {suffix}"
        )

    return normalized.lower()


def _format_data_sheet(worksheet, df: pd.DataFrame) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_column_widths(worksheet, df)
    _format_number_columns(worksheet, df.columns)


def _format_resumen_envio_sheet(worksheet, df: pd.DataFrame) -> None:
    worksheet.freeze_panes = "B2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_column_widths(worksheet, df)
    _format_resumen_envio_number_columns(worksheet, df.columns)


def _format_resumen_envio_number_columns(
    worksheet,
    columns: Sequence[str | int],
) -> None:
    for column_index, column_name in enumerate(columns, start=1):
        if column_name == SEND_SUMMARY_ROW_COLUMN:
            continue

        column_letter = get_column_letter(column_index)

        for cell in worksheet[column_letter][1:]:
            cell.number_format = "#,##0"


def _format_alertas_sheet(worksheet, df: pd.DataFrame) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_column_widths(worksheet, df)
    _format_number_columns(worksheet, df.columns)


def _format_dictionary_sheet(worksheet, df: pd.DataFrame) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_column_widths(worksheet, df)


def _format_summary_sheet(worksheet, df: pd.DataFrame) -> None:
    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_column_widths(worksheet, df)
    _format_number_columns(worksheet, df.columns)


def _format_header_row(worksheet) -> None:
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )


def _format_column_widths(
    worksheet,
    df: pd.DataFrame,
    *,
    min_width: int = 10,
    max_width: int = 60,
    sample_rows: int = 1000,
) -> None:
    """Ajusta anchos de columnas de forma robusta para Excel.

    No asume que los valores del DataFrame sean texto. Esto es relevante para
    hojas como `alertas`, donde conviven columnas de texto, enteros, floats,
    nulos y porcentajes.

    El cálculo se hace sobre una muestra acotada para evitar costos innecesarios
    en archivos grandes.
    """
    if min_width < 0:
        raise ValueError(f"min_width debe ser mayor o igual a 0. Valor: {min_width}")

    if max_width < min_width:
        raise ValueError(
            "max_width debe ser mayor o igual que min_width. "
            f"Valores: min_width={min_width}, max_width={max_width}"
        )

    if sample_rows <= 0:
        raise ValueError(f"sample_rows debe ser mayor que 0. Valor recibido: {sample_rows}")

    for column_index, column_name in enumerate(df.columns, start=1):
        column_letter = get_column_letter(column_index)

        header_width = _excel_display_length(column_name) + 2
        data_width = _max_excel_display_width(
            df[column_name],
            sample_rows=sample_rows,
        )

        width = min(max(header_width, data_width + 2, min_width), max_width)
        worksheet.column_dimensions[column_letter].width = width


def _max_excel_display_width(
    series: pd.Series,
    *,
    sample_rows: int,
) -> int:
    """Calcula el ancho máximo visible de una serie para estimar ancho Excel."""
    if series.empty:
        return 0

    sample = series.head(sample_rows)
    widths = sample.map(_excel_display_length)
    max_width = widths.max()

    if pd.isna(max_width):
        return 0

    return int(max_width)


def _excel_display_length(value: object) -> int:
    """Retorna largo seguro de un valor para estimar ancho de columna Excel."""
    if pd.isna(value):
        return 0

    return len(str(value))


def _format_number_columns(
    worksheet,
    columns: Sequence[str],
) -> None:
    for column_index, column_name in enumerate(columns, start=1):
        number_format = _excel_number_format(column_name)

        if number_format is None:
            continue

        column_letter = get_column_letter(column_index)

        for cell in worksheet[column_letter][1:]:
            cell.number_format = number_format


def _excel_number_format(column_name: str) -> str | None:
    if column_name in INTEGER_COLUMNS:
        return "0"

    if column_name in MWH_COLUMNS:
        return "#,##0.000000"

    if column_name in KWH_COLUMNS:
        return "#,##0.000000"

    if column_name in MONEY_COLUMNS:
        return "#,##0"

    if column_name in PERCENT_COLUMNS:
        return "0.000000"

    return None


def _validate_sheet_names(sheet_names: Sequence[str]) -> None:
    for sheet_name in sheet_names:
        _validate_sheet_name(sheet_name)

    duplicated = sorted(
        {sheet_name for sheet_name in sheet_names if sheet_names.count(sheet_name) > 1}
    )
    if duplicated:
        raise OutputReguladosError(
            f"Los nombres de hoja deben ser únicos. Duplicados: {duplicated}"
        )


def _validate_sheet_name(sheet_name: str) -> None:
    if not isinstance(sheet_name, str):
        raise TypeError(
            f"El nombre de hoja debe ser str. Tipo recibido: {type(sheet_name).__name__}."
        )

    if not sheet_name.strip():
        raise OutputReguladosError("El nombre de hoja no puede ser vacío.")

    if len(sheet_name) > 31:
        raise OutputReguladosError(
            f"El nombre de hoja Excel no puede superar 31 caracteres. Nombre recibido: {sheet_name}"
        )

    invalid_chars = sorted(EXCEL_INVALID_SHEET_CHARS.intersection(sheet_name))
    if invalid_chars:
        raise OutputReguladosError(
            "El nombre de hoja Excel contiene caracteres inválidos: "
            f"{invalid_chars}. Nombre recibido: {sheet_name}"
        )


def _ensure_dataframe(value: object, *, stage: str) -> None:
    if not isinstance(value, pd.DataFrame):
        raise TypeError(
            f"La etapa {stage} debe recibir un pandas.DataFrame. "
            f"Tipo recibido: {type(value).__name__}."
        )


def _ensure_not_empty(
    dataframe: pd.DataFrame,
    *,
    stage: str,
    allow_empty: bool,
) -> None:
    if not allow_empty and dataframe.empty:
        raise OutputReguladosError(f"La etapa {stage} recibió un DataFrame vacío.")


def _require_columns(
    dataframe: pd.DataFrame,
    required_columns: Sequence[str],
    *,
    stage: str,
) -> None:
    missing = [column for column in required_columns if column not in dataframe.columns]

    if missing:
        missing_text = ", ".join(missing)
        available_text = ", ".join(map(str, dataframe.columns))
        raise OutputReguladosError(
            f"La etapa {stage} no contiene columnas requeridas: {missing_text}. "
            f"Columnas disponibles: {available_text}"
        )


def _to_integer_series(series: pd.Series, column_name: str) -> pd.Series:
    numeric = pd.to_numeric(series, errors="raise")

    invalid_mask = numeric.isna()
    if invalid_mask.any():
        raise OutputReguladosError(f"La columna {column_name} contiene valores nulos.")

    non_integer_mask = numeric % 1 != 0
    if non_integer_mask.any():
        invalid_values = series.loc[non_integer_mask].head(10).tolist()
        raise OutputReguladosError(
            f"La columna {column_name} contiene valores no enteros: {invalid_values}"
        )

    return numeric.astype("int64")


def _validate_year(year: int) -> None:
    if not isinstance(year, int):
        raise TypeError(f"year debe ser int. Tipo recibido: {type(year).__name__}.")

    if year < 2000 or year > 2100:
        raise ValueError(f"year fuera de rango operacional esperado: {year}")


def _validate_month(month: int) -> None:
    if not isinstance(month, int):
        raise TypeError(f"month debe ser int. Tipo recibido: {type(month).__name__}.")

    if month < 1 or month > 12:
        raise ValueError(f"month debe estar entre 1 y 12. Valor recibido: {month}")


def _validate_month_values(series: pd.Series) -> None:
    invalid_mask = (series < 1) | (series > 12)

    if invalid_mask.any():
        invalid_values = series.loc[invalid_mask].head(10).tolist()
        raise OutputReguladosError(
            f"La columna MES contiene valores fuera de rango 1..12: {invalid_values}"
        )


def _validate_period(*, year: int, month: int) -> None:
    _validate_year(year)
    _validate_month(month)


__all__ = [
    "DEFAULT_CSV_ENCODING",
    "DEFAULT_ALERTAS_SHEET_NAME",
    "DEFAULT_CSV_SEPARATOR",
    "DEFAULT_DICTIONARY_SHEET_NAME",
    "DEFAULT_EXCEL_SHEET_NAME",
    "DEFAULT_SEND_SUMMARY_SHEET_NAME",
    "DEFAULT_SUMMARY_SHEET_NAME",
    "DICTIONARY_SHEET_COLUMNS",
    "OFFICIAL_OUTPUT_COLUMNS",
    "OutputReguladosError",
    "REQUIRED_OUTPUT_COLUMNS",
    "SEND_SUMMARY_INVALID_GROUP_PATTERNS",
    "SEND_SUMMARY_INVALID_GROUP_VALUES",
    "SEND_SUMMARY_MONTH_COLUMN",
    "SEND_SUMMARY_ROW_COLUMN",
    "SEND_SUMMARY_TOTAL_COLUMN",
    "SEND_SUMMARY_TOTAL_ROW_LABEL",
    "SEND_SUMMARY_VALUE_COLUMN",
    "TECHNICAL_OUTPUT_COLUMN_ORDER",
    "build_regulados_output_filename",
    "build_regulados_output_path",
    "build_regulados_v01_alertas_dataframe",
    "build_regulados_v01_resumen_envio_dataframe",
    "build_regulados_v01_summary",
    "prepare_regulados_v01_dictionary_dataframe",
    "prepare_regulados_v01_output_dataframe",
    "prepare_regulados_v01_technical_dataframe",
    "write_regulados_v01_csv",
    "write_regulados_v01_excel",
]
