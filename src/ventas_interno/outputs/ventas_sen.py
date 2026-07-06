from __future__ import annotations

from collections.abc import Iterable, Sequence
from numbers import Integral, Real
from pathlib import Path
from typing import Final

import pandas as pd
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.axis import ChartLines
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from ventas_interno.validation import schemas_ventas_sen as schema
from ventas_interno.validation.checks_ventas_sen import VENTAS_SEN_ALERT_COLUMNS

_TOTAL_GENERAL_LABEL: Final[str] = "Total general"
_EMPTY_TEXT: Final[str] = ""

_WORKSHEET_ZOOM_SCALE: Final[int] = 80
_CHART_SOURCE_START_COLUMN: Final[int] = 13

_DICTIONARY_PUBLICATION_COLUMNS: Final[tuple[str, ...]] = (
    "bloque",
    "origen",
    "homologado",
    "cliente2",
    "cliente",
)

_MONTH_LABELS: Final[dict[int, str]] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

_HEADER_FILL: Final[PatternFill] = PatternFill(
    fill_type="solid",
    fgColor="1F4E78",
)
_HEADER_FONT: Final[Font] = Font(
    bold=True,
    color="FFFFFF",
)
_THIN_BORDER: Final[Border] = Border(
    left=Side(style="thin", color="D9E2F3"),
    right=Side(style="thin", color="D9E2F3"),
    top=Side(style="thin", color="D9E2F3"),
    bottom=Side(style="thin", color="D9E2F3"),
)

_TEXT_COLUMNS: Final[tuple[str, ...]] = tuple(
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

_NUMERIC_FORMAT_COLUMNS: Final[tuple[str, ...]] = (
    schema.SEN_ENERGIA2_COLUMN,
    schema.SEN_RETIRO_COLUMN,
)


class VentasSenOutputError(ValueError):
    """Error base para generación de salidas Ventas SEN."""


class VentasSenOutputReadError(VentasSenOutputError):
    """Error al leer una salida Ventas SEN existente."""


class VentasSenOutputPathError(VentasSenOutputError):
    """Error asociado a la ruta de salida Ventas SEN."""


class MissingVentasSenOutputColumnsError(VentasSenOutputError):
    """Error por columnas faltantes en el DataFrame Ventas SEN."""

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
            "Faltan columnas requeridas para generar Ventas SEN. "
            f"Faltantes: {self.missing_columns}. "
            f"Requeridas: {self.required_columns}. "
            f"Disponibles: {self.available_columns}."
        )
        super().__init__(message)


class VentasSenOutputNumericConversionError(VentasSenOutputError):
    """Error por valores no convertibles a número en columnas críticas."""

    def __init__(self, *, column: str) -> None:
        self.column = column
        message = (
            f"No fue posible convertir a número una columna requerida para Ventas SEN: {column!r}."
        )
        super().__init__(message)


class VentasSenOutputMonthError(VentasSenOutputError):
    """Error por meses inválidos o inconsistentes en la salida Ventas SEN."""


class VentasSenOutputTipoError(VentasSenOutputError):
    """Error por valores inválidos en la columna TIPO final."""


def write_ventas_sen_excel(
    ventas_sen_df: pd.DataFrame,
    output_path: str | Path,
    *,
    months: int | Iterable[int] | None = None,
    rebuild: bool = False,
    include_summaries: bool = True,
    alertas_df: pd.DataFrame | None = None,
    dictionary_df: pd.DataFrame | None = None,
) -> Path:
    """Escribe `Ventas_SEN_YYYY.xlsx` con DATA, reportes y auditoría.

    Hojas generadas:
    - `DATA`: contrato final oficial Ventas SEN.
    - `resumen_tipo_mes`: suma RETIRO por MES y TIPO, con gráfico de columnas
      apiladas.
    - `resumen_detallado`: suma RETIRO por reconocedor, TIPO, CLIENTE y MES.
    - `alertas`: errores/advertencias generadas por validaciones.
    - `diccionario`: publicación del diccionario operacional usado.

    La hoja histórica `TD` no se escribe porque duplicaba funcionalmente a
    `resumen_detallado`.

    Este módulo escribe la salida final. Por eso `TIPO` debe venir ya resuelto
    como `R`, `L` o `L_D`. No acepta valores fuente/intermedios como `LIBRE`.
    """
    path = _normalize_output_path(output_path)
    new_df = prepare_ventas_sen_output_dataframe(ventas_sen_df)

    final_df = _build_final_output_dataframe(
        new_df,
        output_path=path,
        months=months,
        rebuild=rebuild,
    )

    _write_workbook(
        final_df,
        path,
        include_summaries=include_summaries,
        alertas_df=alertas_df,
        dictionary_df=dictionary_df,
    )

    return path


def prepare_ventas_sen_output_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Valida, normaliza y ordena un DataFrame final Ventas SEN."""
    _ensure_dataframe(df)

    prepared_df = df.copy(deep=True)
    prepared_df.columns = _normalize_columns(prepared_df.columns)

    _validate_no_duplicate_columns(prepared_df.columns)
    _validate_required_columns(prepared_df)

    prepared_df = prepared_df.loc[:, list(schema.VENTAS_SEN_DATA_COLUMNS)].copy()

    for column in _TEXT_COLUMNS:
        prepared_df[column] = prepared_df[column].map(_normalize_text_value)

    prepared_df[schema.SEN_TIPO_COLUMN] = prepared_df[schema.SEN_TIPO_COLUMN].map(
        _normalize_tipo_value
    )

    prepared_df[schema.SEN_YEAR_COLUMN] = _coerce_required_integer_column(
        prepared_df,
        schema.SEN_YEAR_COLUMN,
    )
    prepared_df[schema.SEN_MONTH_COLUMN] = _coerce_required_integer_column(
        prepared_df,
        schema.SEN_MONTH_COLUMN,
    )
    prepared_df[schema.SEN_ENERGIA2_COLUMN] = _coerce_required_numeric_column(
        prepared_df,
        schema.SEN_ENERGIA2_COLUMN,
    )
    prepared_df[schema.SEN_RETIRO_COLUMN] = _coerce_required_numeric_column(
        prepared_df,
        schema.SEN_RETIRO_COLUMN,
    )

    _validate_month_column(prepared_df)
    _validate_tipo_column(prepared_df)

    return _order_ventas_sen_columns(prepared_df)


def empty_ventas_sen_output_dataframe() -> pd.DataFrame:
    """Retorna un DataFrame vacío con contrato oficial Ventas SEN."""
    return pd.DataFrame(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))


def get_ventas_sen_output_columns() -> tuple[str, ...]:
    """Retorna columnas oficiales de salida Ventas SEN."""
    return schema.VENTAS_SEN_DATA_COLUMNS


def merge_incremental_ventas_sen_data(
    existing_df: pd.DataFrame,
    new_df: pd.DataFrame,
    *,
    months: int | Iterable[int] | None = None,
) -> pd.DataFrame:
    """Fusiona DATA existente con DATA nueva reemplazando meses procesados."""
    prepared_existing_df = prepare_ventas_sen_output_dataframe(existing_df)
    prepared_new_df = prepare_ventas_sen_output_dataframe(new_df)

    month_filter = _normalize_month_filter(months)
    if month_filter is None:
        month_filter = _infer_months_from_dataframe(prepared_new_df)

    _validate_new_months_match_filter(prepared_new_df, month_filter)

    preserved_df = prepared_existing_df[
        ~prepared_existing_df[schema.SEN_MONTH_COLUMN].isin(month_filter)
    ].copy()

    merged_df = pd.concat(
        [preserved_df, prepared_new_df],
        ignore_index=True,
    )

    return _sort_ventas_sen_data(merged_df)


def build_resumen_tipo_mes_dataframe(ventas_sen_df: pd.DataFrame) -> pd.DataFrame:
    """Construye resumen reproducible MES x TIPO con suma de RETIRO."""
    df = prepare_ventas_sen_output_dataframe(ventas_sen_df)

    ordered_columns = [
        schema.SEN_MONTH_COLUMN,
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        _TOTAL_GENERAL_LABEL,
    ]

    if df.empty:
        return pd.DataFrame(columns=ordered_columns)

    summary_df = pd.pivot_table(
        df,
        index=schema.SEN_MONTH_COLUMN,
        columns=schema.SEN_TIPO_COLUMN,
        values=schema.SEN_RETIRO_COLUMN,
        aggfunc="sum",
        fill_value=0.0,
        margins=True,
        margins_name=_TOTAL_GENERAL_LABEL,
    ).reset_index()

    summary_df.columns.name = None

    for tipo in (
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
    ):
        if tipo not in summary_df.columns:
            summary_df[tipo] = 0.0

    if _TOTAL_GENERAL_LABEL not in summary_df.columns:
        value_columns = [
            schema.TIPO_REGULADO,
            schema.TIPO_LIBRE,
            schema.TIPO_LIBRE_DISTRIBUIDORA,
        ]
        summary_df[_TOTAL_GENERAL_LABEL] = summary_df[value_columns].sum(axis=1)

    return summary_df.loc[:, ordered_columns]


def build_resumen_detallado_dataframe(ventas_sen_df: pd.DataFrame) -> pd.DataFrame:
    """Construye resumen por reconocedor, TIPO, CLIENTE y MES."""
    df = prepare_ventas_sen_output_dataframe(ventas_sen_df)
    index_columns = _get_resumen_detallado_index_columns()

    if df.empty:
        return pd.DataFrame(columns=[*index_columns, _TOTAL_GENERAL_LABEL])

    return _build_monthly_wide_summary(
        df,
        index_columns=index_columns,
    )


def build_td_report_dataframe(ventas_sen_df: pd.DataFrame) -> pd.DataFrame:
    """Alias legacy del resumen detallado.

    Se conserva para compatibilidad con código y tests existentes, pero el
    workbook final ya no escribe una hoja `TD` porque duplica a
    `resumen_detallado`.
    """
    return build_resumen_detallado_dataframe(ventas_sen_df)


def _build_monthly_wide_summary(
    df: pd.DataFrame,
    *,
    index_columns: Sequence[str],
) -> pd.DataFrame:
    working_df = df.copy(deep=True)
    working_df["_month_label"] = working_df[schema.SEN_MONTH_COLUMN].map(
        lambda month: f"MES_{int(month):02d}"
    )

    summary_df = pd.pivot_table(
        working_df,
        index=list(index_columns),
        columns="_month_label",
        values=schema.SEN_RETIRO_COLUMN,
        aggfunc="sum",
        fill_value=0.0,
    ).reset_index()

    summary_df.columns.name = None

    month_columns = sorted(
        column
        for column in summary_df.columns
        if isinstance(column, str) and column.startswith("MES_")
    )

    summary_df[_TOTAL_GENERAL_LABEL] = summary_df[month_columns].sum(axis=1)

    ordered_columns = [
        *index_columns,
        *month_columns,
        _TOTAL_GENERAL_LABEL,
    ]

    return (
        summary_df.loc[:, ordered_columns]
        .sort_values(
            by=list(index_columns),
            kind="stable",
        )
        .reset_index(drop=True)
    )


def _build_final_output_dataframe(
    new_df: pd.DataFrame,
    *,
    output_path: Path,
    months: int | Iterable[int] | None,
    rebuild: bool,
) -> pd.DataFrame:
    explicit_month_filter = _normalize_month_filter(months)

    if explicit_month_filter is not None:
        _validate_new_months_match_filter(new_df, explicit_month_filter)

    if rebuild or not output_path.exists():
        return _sort_ventas_sen_data(new_df)

    existing_df = _read_existing_ventas_sen_data(output_path)

    return merge_incremental_ventas_sen_data(
        existing_df,
        new_df,
        months=explicit_month_filter,
    )


def _read_existing_ventas_sen_data(output_path: Path) -> pd.DataFrame:
    try:
        existing_df = pd.read_excel(
            output_path,
            sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME,
            dtype=object,
        )
    except Exception as exc:
        raise VentasSenOutputReadError(
            "No fue posible leer la hoja DATA del archivo Ventas SEN existente: "
            f"{str(output_path)!r}."
        ) from exc

    return prepare_ventas_sen_output_dataframe(existing_df)


def _write_workbook(
    final_df: pd.DataFrame,
    output_path: Path,
    *,
    include_summaries: bool,
    alertas_df: pd.DataFrame | None,
    dictionary_df: pd.DataFrame | None,
) -> None:
    output_path.parent.mkdir(parents=True, exist_ok=True)

    alertas_output_df = _normalize_alertas_dataframe(alertas_df)
    dictionary_output_df = _normalize_dictionary_dataframe(dictionary_df)

    with pd.ExcelWriter(output_path, engine="openpyxl") as writer:
        final_df.to_excel(
            writer,
            sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME,
            index=False,
        )

        if include_summaries:
            build_resumen_tipo_mes_dataframe(final_df).to_excel(
                writer,
                sheet_name=schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME,
                index=False,
            )
            build_resumen_detallado_dataframe(final_df).to_excel(
                writer,
                sheet_name=schema.VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME,
                index=False,
            )
        else:
            _empty_resumen_tipo_mes_dataframe().to_excel(
                writer,
                sheet_name=schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME,
                index=False,
            )
            _empty_resumen_detallado_dataframe().to_excel(
                writer,
                sheet_name=schema.VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME,
                index=False,
            )

        alertas_output_df.to_excel(
            writer,
            sheet_name=schema.VENTAS_SEN_ALERTAS_SHEET_NAME,
            index=False,
        )
        dictionary_output_df.to_excel(
            writer,
            sheet_name=schema.VENTAS_SEN_DICTIONARY_SHEET_NAME,
            index=False,
        )

        _format_workbook(writer)
        _add_resumen_tipo_mes_chart(writer)


def _empty_resumen_tipo_mes_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            schema.SEN_MONTH_COLUMN,
            schema.TIPO_REGULADO,
            schema.TIPO_LIBRE,
            schema.TIPO_LIBRE_DISTRIBUIDORA,
            _TOTAL_GENERAL_LABEL,
        ]
    )


def _empty_resumen_detallado_dataframe() -> pd.DataFrame:
    return pd.DataFrame(
        columns=[
            *_get_resumen_detallado_index_columns(),
            _TOTAL_GENERAL_LABEL,
        ]
    )


def _normalize_alertas_dataframe(alertas_df: pd.DataFrame | None) -> pd.DataFrame:
    if alertas_df is None:
        return pd.DataFrame(columns=list(VENTAS_SEN_ALERT_COLUMNS))

    _ensure_dataframe(alertas_df)

    normalized_df = alertas_df.copy(deep=True)
    normalized_df.columns = _normalize_columns(normalized_df.columns)

    for column in VENTAS_SEN_ALERT_COLUMNS:
        if column not in normalized_df.columns:
            normalized_df[column] = _EMPTY_TEXT

    return normalized_df.loc[:, list(VENTAS_SEN_ALERT_COLUMNS)].copy()


def _normalize_dictionary_dataframe(dictionary_df: pd.DataFrame | None) -> pd.DataFrame:
    if dictionary_df is None:
        return pd.DataFrame(columns=list(_DICTIONARY_PUBLICATION_COLUMNS))

    _ensure_dataframe(dictionary_df)

    normalized_df = dictionary_df.copy(deep=True)
    normalized_df.columns = _normalize_columns(normalized_df.columns)

    for column in _DICTIONARY_PUBLICATION_COLUMNS:
        if column not in normalized_df.columns:
            normalized_df[column] = _EMPTY_TEXT

    normalized_df = normalized_df.loc[:, list(_DICTIONARY_PUBLICATION_COLUMNS)].copy()

    for column in _DICTIONARY_PUBLICATION_COLUMNS:
        normalized_df[column] = normalized_df[column].map(_normalize_text_value)

    return normalized_df


def _format_workbook(writer: pd.ExcelWriter) -> None:
    workbook = writer.book

    for worksheet in workbook.worksheets:
        worksheet.sheet_view.showGridLines = False
        worksheet.sheet_view.zoomScale = _WORKSHEET_ZOOM_SCALE
        worksheet.sheet_view.zoomScaleNormal = _WORKSHEET_ZOOM_SCALE
        _format_worksheet(worksheet)


def _add_resumen_tipo_mes_chart(writer: pd.ExcelWriter) -> None:
    """Agrega gráfico de columnas apiladas a `resumen_tipo_mes`.

    El gráfico usa una fuente auxiliar oculta para mostrar meses como nombres
    (`Enero`, `Febrero`, etc.) sin alterar la tabla visible. La tabla visible
    mantiene `MES` como valor numérico operacional.
    """
    workbook = writer.book
    sheet_name = schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME

    if sheet_name not in workbook.sheetnames:
        return

    worksheet = workbook[sheet_name]

    if worksheet.max_row < 2:
        return

    header_to_column = _get_header_to_column_index(worksheet)
    required_headers = (
        schema.SEN_MONTH_COLUMN,
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
    )

    if any(header not in header_to_column for header in required_headers):
        return

    first_data_row = 2
    last_data_row = _get_last_resumen_tipo_mes_chart_data_row(
        worksheet,
        month_column_index=header_to_column[schema.SEN_MONTH_COLUMN],
    )

    if last_data_row < first_data_row:
        return

    chart_source = _write_resumen_tipo_mes_chart_source(
        worksheet,
        header_to_column=header_to_column,
        first_data_row=first_data_row,
        last_data_row=last_data_row,
    )

    chart = BarChart()
    chart.type = "col"
    chart.grouping = "stacked"
    chart.overlap = 100
    chart.title = "Suma de RETIRO por MES y TIPO"
    chart.y_axis.title = "Suma de RETIRO"
    chart.height = 14
    chart.width = 25
    chart.legend.position = "r"
    chart.visible_cells_only = False

    chart.x_axis.delete = False
    chart.y_axis.delete = False
    chart.x_axis.tickLblPos = "low"
    chart.y_axis.tickLblPos = "nextTo"
    chart.x_axis.majorTickMark = "out"
    chart.y_axis.majorTickMark = "out"
    chart.y_axis.numFmt = "#,##0"
    chart.y_axis.scaling.min = 0
    chart.y_axis.majorGridlines = ChartLines()

    data = Reference(
        worksheet,
        min_col=chart_source["first_value_column"],
        max_col=chart_source["last_value_column"],
        min_row=1,
        max_row=chart_source["last_row"],
    )
    categories = Reference(
        worksheet,
        min_col=chart_source["month_label_column"],
        min_row=2,
        max_row=chart_source["last_row"],
    )

    chart.add_data(data, titles_from_data=True)
    chart.set_categories(categories)

    for serie, color in zip(chart.series, ("5B9BD5", "ED7D31", "A5A5A5"), strict=False):
        serie.graphicalProperties.solidFill = color
        serie.graphicalProperties.line.solidFill = color

    worksheet.add_chart(chart, "G2")


def _write_resumen_tipo_mes_chart_source(
    worksheet: Worksheet,
    *,
    header_to_column: dict[str, int],
    first_data_row: int,
    last_data_row: int,
) -> dict[str, int]:
    """Escribe fuente auxiliar para graficar meses con nombres.

    La fuente se deja en columnas ocultas y el gráfico se configura con
    `visible_cells_only = False` para usarla sin ensuciar la vista principal.
    """
    start_column = _CHART_SOURCE_START_COLUMN
    month_label_column = start_column
    first_value_column = start_column + 1
    last_value_column = start_column + 3

    source_headers = (
        "MES_GRAFICO",
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
    )

    for offset, header in enumerate(source_headers):
        worksheet.cell(row=1, column=start_column + offset, value=header)

    output_row = 2

    for source_row in range(first_data_row, last_data_row + 1):
        month_value = worksheet.cell(
            row=source_row,
            column=header_to_column[schema.SEN_MONTH_COLUMN],
        ).value

        worksheet.cell(
            row=output_row,
            column=month_label_column,
            value=_format_month_label(month_value),
        )
        worksheet.cell(
            row=output_row,
            column=first_value_column,
            value=worksheet.cell(
                row=source_row,
                column=header_to_column[schema.TIPO_REGULADO],
            ).value,
        )
        worksheet.cell(
            row=output_row,
            column=first_value_column + 1,
            value=worksheet.cell(
                row=source_row,
                column=header_to_column[schema.TIPO_LIBRE],
            ).value,
        )
        worksheet.cell(
            row=output_row,
            column=last_value_column,
            value=worksheet.cell(
                row=source_row,
                column=header_to_column[schema.TIPO_LIBRE_DISTRIBUIDORA],
            ).value,
        )
        output_row += 1

    for column_index in range(start_column, last_value_column + 1):
        worksheet.column_dimensions[get_column_letter(column_index)].hidden = True

    return {
        "month_label_column": month_label_column,
        "first_value_column": first_value_column,
        "last_value_column": last_value_column,
        "last_row": output_row - 1,
    }


def _format_month_label(value: object) -> str:
    try:
        month_number = int(value)
    except (TypeError, ValueError):
        return _normalize_text_value(value)

    return _MONTH_LABELS.get(month_number, _normalize_text_value(value))


def _get_header_to_column_index(worksheet: Worksheet) -> dict[str, int]:
    return {
        str(worksheet.cell(row=1, column=column_index).value).strip(): column_index
        for column_index in range(1, worksheet.max_column + 1)
        if worksheet.cell(row=1, column=column_index).value is not None
    }


def _get_last_resumen_tipo_mes_chart_data_row(
    worksheet: Worksheet,
    *,
    month_column_index: int,
) -> int:
    last_data_row = 1

    for row_index in range(2, worksheet.max_row + 1):
        value = worksheet.cell(row=row_index, column=month_column_index).value

        if _normalize_text_value(value) == _TOTAL_GENERAL_LABEL:
            break

        if _normalize_text_value(value) != _EMPTY_TEXT:
            last_data_row = row_index

    return last_data_row


def _format_worksheet(worksheet: Worksheet) -> None:
    if worksheet.max_row < 1 or worksheet.max_column < 1:
        return

    worksheet.freeze_panes = "A2"
    worksheet.auto_filter.ref = worksheet.dimensions

    _format_header_row(worksheet)
    _format_body_cells(worksheet)
    _format_column_widths(worksheet)


def _format_header_row(worksheet: Worksheet) -> None:
    for cell in worksheet[1]:
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        cell.alignment = Alignment(
            horizontal="center",
            vertical="center",
            wrap_text=True,
        )
        cell.border = _THIN_BORDER


def _format_body_cells(worksheet: Worksheet) -> None:
    if worksheet.max_row < 2:
        return

    header_by_column_index = {
        column_index: worksheet.cell(row=1, column=column_index).value
        for column_index in range(1, worksheet.max_column + 1)
    }

    for row in worksheet.iter_rows(
        min_row=2,
        max_row=worksheet.max_row,
        min_col=1,
        max_col=worksheet.max_column,
    ):
        for cell in row:
            cell.border = _THIN_BORDER
            cell.alignment = Alignment(
                vertical="center",
                wrap_text=False,
            )

            header_value = header_by_column_index.get(cell.column)
            if _is_numeric_report_header(header_value):
                cell.number_format = "#,##0.000000"


def _is_numeric_report_header(header_value: object) -> bool:
    if header_value in _NUMERIC_FORMAT_COLUMNS:
        return True

    if not isinstance(header_value, str):
        return False

    return header_value.startswith("MES_") or header_value in {
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        _TOTAL_GENERAL_LABEL,
    }


def _format_column_widths(
    worksheet: Worksheet,
    *,
    min_width: int = 10,
    max_width: int = 60,
    sample_rows: int = 1000,
) -> None:
    for column_index in range(1, worksheet.max_column + 1):
        column_letter = get_column_letter(column_index)
        header_value = worksheet.cell(row=1, column=column_index).value
        max_length = _excel_display_length(header_value)

        max_sample_row = min(worksheet.max_row, sample_rows + 1)

        for row_index in range(2, max_sample_row + 1):
            cell_value = worksheet.cell(row=row_index, column=column_index).value
            max_length = max(max_length, _excel_display_length(cell_value))

        width = min(max(max_length + 2, min_width), max_width)
        worksheet.column_dimensions[column_letter].width = width


def _excel_display_length(value: object) -> int:
    if value is None:
        return 0

    try:
        if pd.isna(value):
            return 0
    except TypeError:
        return len(str(value))

    return len(str(value))


def _normalize_output_path(output_path: str | Path) -> Path:
    if isinstance(output_path, Path):
        path = output_path
    elif isinstance(output_path, str):
        normalized_output_path = output_path.strip()

        if not normalized_output_path:
            raise VentasSenOutputPathError("La ruta de salida Ventas SEN no puede estar vacía.")

        path = Path(normalized_output_path)
    else:
        raise VentasSenOutputPathError("La ruta de salida Ventas SEN debe ser str o pathlib.Path.")

    if path.suffix.lower() != ".xlsx":
        raise VentasSenOutputPathError(
            "El archivo de salida Ventas SEN debe tener extensión .xlsx. "
            f"Ruta recibida: {str(path)!r}."
        )

    return path


def _ensure_dataframe(value: object) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenOutputError("El insumo Ventas SEN debe ser un pandas.DataFrame.")


def _normalize_columns(columns: Iterable[object]) -> list[str]:
    return [str(column).replace("\ufeff", "").strip() for column in columns]


def _validate_no_duplicate_columns(columns: Iterable[str]) -> None:
    seen_columns: set[str] = set()
    duplicated_columns: list[str] = []

    for column in columns:
        if column in seen_columns and column not in duplicated_columns:
            duplicated_columns.append(column)

        seen_columns.add(column)

    if duplicated_columns:
        raise VentasSenOutputError(
            "El DataFrame Ventas SEN contiene columnas duplicadas después de "
            f"normalizar encabezados: {tuple(duplicated_columns)}."
        )


def _validate_required_columns(df: pd.DataFrame) -> None:
    available_columns = tuple(str(column) for column in df.columns)
    available_column_set = set(available_columns)
    required_columns = tuple(schema.VENTAS_SEN_DATA_COLUMNS)

    missing_columns = tuple(
        column for column in required_columns if column not in available_column_set
    )

    if missing_columns:
        raise MissingVentasSenOutputColumnsError(
            missing_columns=missing_columns,
            required_columns=required_columns,
            available_columns=available_columns,
        )


def _coerce_required_numeric_column(df: pd.DataFrame, column: str) -> pd.Series:
    normalized = df[column].map(_normalize_numeric_source_value)
    numeric = pd.to_numeric(normalized, errors="coerce")

    if numeric.isna().any():
        raise VentasSenOutputNumericConversionError(column=column)

    return numeric.astype(float)


def _coerce_required_integer_column(df: pd.DataFrame, column: str) -> pd.Series:
    numeric = _coerce_required_numeric_column(df, column)
    non_integer_mask = numeric.mod(1).ne(0)

    if non_integer_mask.any():
        raise VentasSenOutputNumericConversionError(column=column)

    return numeric.astype("int64")


def _normalize_numeric_source_value(value: object) -> object:
    if _is_null_like(value):
        return pd.NA

    if isinstance(value, str):
        text = value.replace("\ufeff", "").strip().replace(" ", "")

        if not text:
            return pd.NA

        if "," in text and "." in text:
            last_comma_position = text.rfind(",")
            last_dot_position = text.rfind(".")

            if last_comma_position > last_dot_position:
                return text.replace(".", "").replace(",", ".")

            return text.replace(",", "")

        if "," in text:
            return text.replace(",", ".")

        return text

    return value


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


def _normalize_tipo_value(value: object) -> str:
    text = _normalize_text_value(value).upper().replace("-", "_").replace(" ", "_")

    while "__" in text:
        text = text.replace("__", "_")

    return text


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


def _validate_month_column(df: pd.DataFrame) -> None:
    invalid_month_mask = ~df[schema.SEN_MONTH_COLUMN].between(1, 12)

    if invalid_month_mask.any():
        raise VentasSenOutputMonthError(
            "La columna MES de Ventas SEN contiene valores fuera del rango 1..12."
        )


def _validate_tipo_column(df: pd.DataFrame) -> None:
    allowed_tipos = _get_allowed_tipos()
    invalid_tipo_mask = ~df[schema.SEN_TIPO_COLUMN].isin(allowed_tipos)

    if invalid_tipo_mask.any():
        invalid_values = tuple(sorted(df.loc[invalid_tipo_mask, schema.SEN_TIPO_COLUMN].unique()))
        raise VentasSenOutputTipoError(
            "La columna TIPO contiene valores inválidos para la salida final "
            "Ventas SEN. "
            f"Valores inválidos: {invalid_values}. "
            f"Permitidos: {tuple(sorted(allowed_tipos))}."
        )


def _get_allowed_tipos() -> frozenset[str]:
    configured_tipos = getattr(
        schema,
        "VENTAS_SEN_ALLOWED_TIPOS",
        {
            schema.TIPO_REGULADO,
            *schema.VENTAS_SEN_TIPOS_LIBRES,
        },
    )

    return frozenset(_normalize_tipo_value(tipo) for tipo in configured_tipos)


def _normalize_month_filter(
    months: int | Iterable[int] | None,
) -> tuple[int, ...] | None:
    if months is None:
        return None

    if isinstance(months, bool):
        raise VentasSenOutputMonthError("El filtro de meses debe contener enteros entre 1 y 12.")

    if isinstance(months, Integral):
        raw_months = (int(months),)
    else:
        try:
            raw_months = tuple(months)
        except TypeError as exc:
            raise VentasSenOutputMonthError(
                "El filtro de meses debe ser un entero o un iterable de enteros."
            ) from exc

    normalized_months: list[int] = []

    for month in raw_months:
        if isinstance(month, bool) or not isinstance(month, Integral):
            raise VentasSenOutputMonthError(
                "El filtro de meses debe contener solo enteros entre 1 y 12."
            )

        month_number = int(month)

        if month_number < 1 or month_number > 12:
            raise VentasSenOutputMonthError(
                "El filtro de meses debe contener valores entre 1 y 12."
            )

        normalized_months.append(month_number)

    return tuple(dict.fromkeys(normalized_months))


def _infer_months_from_dataframe(df: pd.DataFrame) -> tuple[int, ...]:
    if df.empty:
        raise VentasSenOutputMonthError(
            "No se puede inferir el mes a reemplazar desde un DataFrame vacío. "
            "Indica explícitamente el parámetro months."
        )

    return tuple(int(month) for month in sorted(df[schema.SEN_MONTH_COLUMN].unique()))


def _validate_new_months_match_filter(
    new_df: pd.DataFrame,
    month_filter: tuple[int, ...],
) -> None:
    if new_df.empty:
        return

    declared_months = set(month_filter)
    actual_months = set(int(month) for month in new_df[schema.SEN_MONTH_COLUMN].unique())

    if not actual_months.issubset(declared_months):
        raise VentasSenOutputMonthError(
            "Los meses del DataFrame nuevo no coinciden con el filtro declarado. "
            f"Meses en datos: {tuple(sorted(actual_months))}. "
            f"Meses declarados: {tuple(sorted(declared_months))}."
        )


def _order_ventas_sen_columns(df: pd.DataFrame) -> pd.DataFrame:
    ordered_df = df.reindex(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))
    return ordered_df.reset_index(drop=True)


def _sort_ventas_sen_data(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return _order_ventas_sen_columns(df)

    sort_columns = [
        schema.SEN_YEAR_COLUMN,
        schema.SEN_MONTH_COLUMN,
        schema.SEN_TIPO_COLUMN,
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
        schema.SEN_CLIENTE2_COLUMN,
        schema.SEN_CLAVE_COLUMN,
    ]

    sorted_df = df.sort_values(sort_columns, kind="stable", na_position="last")
    return _order_ventas_sen_columns(sorted_df)


def _get_resumen_detallado_index_columns() -> tuple[str, ...]:
    return tuple(
        getattr(
            schema,
            "RESUMEN_DETALLADO_INDEX_COLUMNS",
            (
                schema.SEN_RETIRO_BALANCES_COLUMN,
                schema.SEN_TIPO_COLUMN,
                schema.SEN_CLIENTE_COLUMN,
            ),
        )
    )


__all__ = [
    "MissingVentasSenOutputColumnsError",
    "VentasSenOutputError",
    "VentasSenOutputMonthError",
    "VentasSenOutputNumericConversionError",
    "VentasSenOutputPathError",
    "VentasSenOutputReadError",
    "VentasSenOutputTipoError",
    "build_resumen_detallado_dataframe",
    "build_resumen_tipo_mes_dataframe",
    "build_td_report_dataframe",
    "empty_ventas_sen_output_dataframe",
    "get_ventas_sen_output_columns",
    "merge_incremental_ventas_sen_data",
    "prepare_ventas_sen_output_dataframe",
    "write_ventas_sen_excel",
]
