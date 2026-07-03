"""
Controles de validación operacional para ventas reguladas.

Este módulo pertenece a la capa VALIDATION de v0.1.

Responsabilidad:
    - Recibir el DataFrame interno resultante del flujo regulado.
    - Validar consistencia agregada por año, mes, bloque regulado y empresa.
    - Generar una tabla de alertas operacionalmente revisable.
    - Retornar siempre un DataFrame con contrato estable para hoja `alertas`.

Reglas implementadas:
    - KWH_TOTAL_NO_POSITIVO:
        alerta si el kWh Punto Suministro agregado es menor o igual a cero
        y existe físico relevante.
    - FISICO_INVERTIDO_MAYOR_KWH:
        alerta si el Físico Invertido [KWh] supera el kWh Punto Suministro.
    - DIFERENCIA_RELATIVA_MAYOR_3_PCT:
        alerta si la diferencia relativa supera el umbral operacional de 3%.

Notas:
    - La validación se realiza agregada, no fila a fila.
    - La columna `Diferencia [%]` se retorna como fracción decimal:
        0.03 representa 3%.
    - Este módulo no escribe Excel.
    - Este módulo no calcula VENTAR.
    - Este módulo no homologa datos.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final

import pandas as pd

from ventas_interno.validation.schemas_regulados import (
    ALERTA_BLOQUE_REGULADO_COLUMN,
    ALERTA_DIFERENCIA_KWH_COLUMN,
    ALERTA_DIFERENCIA_PCT_COLUMN,
    ALERTA_EMPRESA_COLUMN,
    ALERTA_FISICO_INVERTIDO_COLUMN,
    ALERTA_FISICO_KWH_COLUMN,
    ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN,
    ALERTA_MENSAJE_COLUMN,
    ALERTA_MONTH_COLUMN,
    ALERTA_REGLA_COLUMN,
    ALERTA_SEVERIDAD_COLUMN,
    ALERTA_YEAR_COLUMN,
    DEFAULT_ABSOLUTE_TOLERANCE_KWH,
    DEFAULT_MAX_DIFERENCIA_RELATIVA,
    INTERNAL_BLOQUE_REGULADO_COLUMN,
    INTERNAL_DIFERENCIA_KWH_COLUMN,
    INTERNAL_DIFERENCIA_PCT_COLUMN,
    INTERNAL_EMPRESA_COLUMN,
    INTERNAL_FISICO_INVERTIDO_COLUMN,
    INTERNAL_FISICO_KWH_COLUMN,
    INTERNAL_FISICO_TOTAL_COLUMN,
    INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN,
    INTERNAL_KWH_TOTAL_COLUMN,
    INTERNAL_MONTH_COLUMN,
    INTERNAL_YEAR_COLUMN,
    MESSAGE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
    MESSAGE_FISICO_INVERTIDO_MAYOR_KWH,
    MESSAGE_KWH_TOTAL_NO_POSITIVO,
    REGULADOS_ALERTAS_GROUP_COLUMNS,
    REGULADOS_ALERTAS_NUMERIC_COLUMNS,
    REGULADOS_ALERTAS_OUTPUT_COLUMNS,
    REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS,
    RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
    RULE_FISICO_INVERTIDO_MAYOR_KWH,
    RULE_KWH_TOTAL_NO_POSITIVO,
    SEVERIDAD_ADVERTENCIA,
    SEVERIDAD_ERROR,
)

DEFAULT_MAX_INVALID_VALUES_TO_SHOW: Final[int] = 10


class ReguladosValidationError(Exception):
    """Error base para validaciones operacionales reguladas."""


class MissingReguladosValidationColumnsError(ReguladosValidationError):
    """Error cuando faltan columnas requeridas para validar regulados."""


class ReguladosValidationNumericConversionError(ReguladosValidationError):
    """Error cuando una columna requerida no puede convertirse a numérico."""


def build_regulados_alertas_dataframe(
    df: pd.DataFrame,
    *,
    max_diferencia_relativa: float = DEFAULT_MAX_DIFERENCIA_RELATIVA,
    absolute_tolerance_kwh: float = DEFAULT_ABSOLUTE_TOLERANCE_KWH,
) -> pd.DataFrame:
    """Construye la tabla de alertas operacionales reguladas.

    Args:
        df:
            DataFrame interno del flujo regulado. Debe contener, al menos:
                - year
                - month
                - bloque_regulado
                - empresa
                - kwh_punto_suministro
                - fisico_kwh
        max_diferencia_relativa:
            Umbral máximo permitido para la diferencia relativa. Default 0.03.
        absolute_tolerance_kwh:
            Tolerancia absoluta para comparaciones en kWh.

    Returns:
        DataFrame con columnas oficiales de alerta. Si no hay alertas, retorna
        un DataFrame vacío con encabezados estables.

    Raises:
        ReguladosValidationError:
            Si la entrada no es un DataFrame.
        MissingReguladosValidationColumnsError:
            Si faltan columnas requeridas.
        ReguladosValidationNumericConversionError:
            Si columnas numéricas contienen valores no convertibles.
        ValueError:
            Si los umbrales recibidos no son válidos.
    """
    _validate_dataframe(df)
    _validate_thresholds(
        max_diferencia_relativa=max_diferencia_relativa,
        absolute_tolerance_kwh=absolute_tolerance_kwh,
    )
    _validate_required_columns(df.columns)

    if df.empty:
        return empty_regulados_alertas_dataframe()

    aggregated = _aggregate_regulados_validation_input(df)
    evaluated = _calculate_validation_metrics(aggregated)

    alert_rows: list[dict[str, object]] = []

    alert_rows.extend(
        _build_kwh_total_no_positivo_alerts(
            evaluated,
            absolute_tolerance_kwh=absolute_tolerance_kwh,
        )
    )
    alert_rows.extend(
        _build_fisico_invertido_mayor_kwh_alerts(
            evaluated,
            absolute_tolerance_kwh=absolute_tolerance_kwh,
        )
    )
    alert_rows.extend(
        _build_diferencia_relativa_mayor_umbral_alerts(
            evaluated,
            max_diferencia_relativa=max_diferencia_relativa,
            absolute_tolerance_kwh=absolute_tolerance_kwh,
        )
    )

    if not alert_rows:
        return empty_regulados_alertas_dataframe()

    result = pd.DataFrame(alert_rows, columns=list(REGULADOS_ALERTAS_OUTPUT_COLUMNS))

    return _order_and_sort_alerts(result)


def empty_regulados_alertas_dataframe() -> pd.DataFrame:
    """Retorna una tabla de alertas vacía con encabezados oficiales."""
    return pd.DataFrame(columns=list(REGULADOS_ALERTAS_OUTPUT_COLUMNS))


def get_regulados_alertas_output_columns() -> tuple[str, ...]:
    """Retorna columnas oficiales de salida de la hoja `alertas`."""
    return REGULADOS_ALERTAS_OUTPUT_COLUMNS


def get_regulados_alertas_required_columns() -> tuple[str, ...]:
    """Retorna columnas internas requeridas para validar regulados."""
    return REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS


def _validate_dataframe(df: pd.DataFrame) -> None:
    if not isinstance(df, pd.DataFrame):
        raise ReguladosValidationError(
            "build_regulados_alertas_dataframe espera un pandas.DataFrame. "
            f"Tipo recibido: {type(df).__name__}."
        )


def _validate_thresholds(
    *,
    max_diferencia_relativa: float,
    absolute_tolerance_kwh: float,
) -> None:
    if not isinstance(max_diferencia_relativa, int | float):
        raise TypeError(
            "max_diferencia_relativa debe ser numérico. "
            f"Tipo recibido: {type(max_diferencia_relativa).__name__}."
        )

    if not isinstance(absolute_tolerance_kwh, int | float):
        raise TypeError(
            "absolute_tolerance_kwh debe ser numérico. "
            f"Tipo recibido: {type(absolute_tolerance_kwh).__name__}."
        )

    if max_diferencia_relativa < 0:
        raise ValueError(
            "max_diferencia_relativa debe ser mayor o igual a cero. "
            f"Valor recibido: {max_diferencia_relativa!r}."
        )

    if absolute_tolerance_kwh < 0:
        raise ValueError(
            "absolute_tolerance_kwh debe ser mayor o igual a cero. "
            f"Valor recibido: {absolute_tolerance_kwh!r}."
        )


def _validate_required_columns(columns: Iterable[object]) -> None:
    existing = {str(column) for column in columns}
    required = set(REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS)

    missing = sorted(required - existing)

    if missing:
        missing_text = ", ".join(missing)
        existing_text = ", ".join(str(column) for column in columns)
        raise MissingReguladosValidationColumnsError(
            "Faltan columnas requeridas para validar regulados. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {existing_text}"
        )


def _aggregate_regulados_validation_input(df: pd.DataFrame) -> pd.DataFrame:
    working = df.copy(deep=True)

    for column in REGULADOS_ALERTAS_NUMERIC_COLUMNS:
        working[column] = _to_numeric_strict(
            working[column],
            column_name=column,
        )

    aggregated = working.groupby(
        list(REGULADOS_ALERTAS_GROUP_COLUMNS),
        dropna=False,
        as_index=False,
        sort=True,
    ).agg(
        **{
            INTERNAL_KWH_TOTAL_COLUMN: (
                INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN,
                _sum_with_min_count,
            ),
            INTERNAL_FISICO_TOTAL_COLUMN: (
                INTERNAL_FISICO_KWH_COLUMN,
                _sum_with_min_count,
            ),
        }
    )

    return aggregated


def _calculate_validation_metrics(aggregated: pd.DataFrame) -> pd.DataFrame:
    result = aggregated.copy(deep=True)

    result[INTERNAL_FISICO_INVERTIDO_COLUMN] = -result[INTERNAL_FISICO_TOTAL_COLUMN]
    result[INTERNAL_DIFERENCIA_KWH_COLUMN] = (
        result[INTERNAL_KWH_TOTAL_COLUMN] - result[INTERNAL_FISICO_INVERTIDO_COLUMN]
    )

    result[INTERNAL_DIFERENCIA_PCT_COLUMN] = pd.NA

    valid_kwh_mask = result[INTERNAL_KWH_TOTAL_COLUMN] > 0

    result.loc[valid_kwh_mask, INTERNAL_DIFERENCIA_PCT_COLUMN] = (
        result.loc[valid_kwh_mask, INTERNAL_DIFERENCIA_KWH_COLUMN]
        / result.loc[valid_kwh_mask, INTERNAL_KWH_TOTAL_COLUMN]
    )

    result[INTERNAL_DIFERENCIA_PCT_COLUMN] = pd.to_numeric(
        result[INTERNAL_DIFERENCIA_PCT_COLUMN],
        errors="coerce",
    )

    return result


def _build_kwh_total_no_positivo_alerts(
    evaluated: pd.DataFrame,
    *,
    absolute_tolerance_kwh: float,
) -> list[dict[str, object]]:
    kwh_non_positive = evaluated[INTERNAL_KWH_TOTAL_COLUMN].isna() | (
        evaluated[INTERNAL_KWH_TOTAL_COLUMN] <= absolute_tolerance_kwh
    )
    fisico_relevante = evaluated[INTERNAL_FISICO_INVERTIDO_COLUMN].notna() & (
        evaluated[INTERNAL_FISICO_INVERTIDO_COLUMN].abs() > absolute_tolerance_kwh
    )

    mask = kwh_non_positive & fisico_relevante

    return [
        _build_alert_row(
            row,
            severidad=SEVERIDAD_ERROR,
            regla=RULE_KWH_TOTAL_NO_POSITIVO,
            base_message=MESSAGE_KWH_TOTAL_NO_POSITIVO,
        )
        for _, row in evaluated.loc[mask].iterrows()
    ]


def _build_fisico_invertido_mayor_kwh_alerts(
    evaluated: pd.DataFrame,
    *,
    absolute_tolerance_kwh: float,
) -> list[dict[str, object]]:
    valid_kwh = evaluated[INTERNAL_KWH_TOTAL_COLUMN] > absolute_tolerance_kwh
    mask = (
        valid_kwh
        & evaluated[INTERNAL_FISICO_INVERTIDO_COLUMN].notna()
        & (
            evaluated[INTERNAL_FISICO_INVERTIDO_COLUMN]
            > evaluated[INTERNAL_KWH_TOTAL_COLUMN] + absolute_tolerance_kwh
        )
    )

    return [
        _build_alert_row(
            row,
            severidad=SEVERIDAD_ERROR,
            regla=RULE_FISICO_INVERTIDO_MAYOR_KWH,
            base_message=MESSAGE_FISICO_INVERTIDO_MAYOR_KWH,
        )
        for _, row in evaluated.loc[mask].iterrows()
    ]


def _build_diferencia_relativa_mayor_umbral_alerts(
    evaluated: pd.DataFrame,
    *,
    max_diferencia_relativa: float,
    absolute_tolerance_kwh: float,
) -> list[dict[str, object]]:
    valid_kwh = evaluated[INTERNAL_KWH_TOTAL_COLUMN] > absolute_tolerance_kwh
    mask = (
        valid_kwh
        & evaluated[INTERNAL_DIFERENCIA_PCT_COLUMN].notna()
        & (evaluated[INTERNAL_DIFERENCIA_PCT_COLUMN] > max_diferencia_relativa)
    )

    return [
        _build_alert_row(
            row,
            severidad=SEVERIDAD_ADVERTENCIA,
            regla=RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
            base_message=MESSAGE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
        )
        for _, row in evaluated.loc[mask].iterrows()
    ]


def _build_alert_row(
    row: pd.Series,
    *,
    severidad: str,
    regla: str,
    base_message: str,
) -> dict[str, object]:
    return {
        ALERTA_YEAR_COLUMN: row[INTERNAL_YEAR_COLUMN],
        ALERTA_MONTH_COLUMN: row[INTERNAL_MONTH_COLUMN],
        ALERTA_BLOQUE_REGULADO_COLUMN: row[INTERNAL_BLOQUE_REGULADO_COLUMN],
        ALERTA_EMPRESA_COLUMN: row[INTERNAL_EMPRESA_COLUMN],
        ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN: row[INTERNAL_KWH_TOTAL_COLUMN],
        ALERTA_FISICO_KWH_COLUMN: row[INTERNAL_FISICO_TOTAL_COLUMN],
        ALERTA_FISICO_INVERTIDO_COLUMN: row[INTERNAL_FISICO_INVERTIDO_COLUMN],
        ALERTA_DIFERENCIA_KWH_COLUMN: row[INTERNAL_DIFERENCIA_KWH_COLUMN],
        ALERTA_DIFERENCIA_PCT_COLUMN: row[INTERNAL_DIFERENCIA_PCT_COLUMN],
        ALERTA_SEVERIDAD_COLUMN: severidad,
        ALERTA_REGLA_COLUMN: regla,
        ALERTA_MENSAJE_COLUMN: _build_message(base_message, row),
    }


def _build_message(base_message: str, row: pd.Series) -> str:
    return (
        f"{base_message} "
        "Valores agregados: "
        f"kWh Punto Suministro={_format_number(row[INTERNAL_KWH_TOTAL_COLUMN])}; "
        f"Físico [KWh]={_format_number(row[INTERNAL_FISICO_TOTAL_COLUMN])}; "
        "Físico Invertido [KWh]="
        f"{_format_number(row[INTERNAL_FISICO_INVERTIDO_COLUMN])}; "
        f"Diferencia [KWh]={_format_number(row[INTERNAL_DIFERENCIA_KWH_COLUMN])}; "
        f"Diferencia [%]={_format_percentage(row[INTERNAL_DIFERENCIA_PCT_COLUMN])}."
    )


def _order_and_sort_alerts(df: pd.DataFrame) -> pd.DataFrame:
    result = df.loc[:, list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)].copy(deep=True)

    severity_order = {
        SEVERIDAD_ERROR: 0,
        SEVERIDAD_ADVERTENCIA: 1,
    }

    result["_severity_order"] = (
        result[ALERTA_SEVERIDAD_COLUMN].map(severity_order).fillna(99).astype(int)
    )

    result = result.sort_values(
        by=[
            ALERTA_YEAR_COLUMN,
            ALERTA_MONTH_COLUMN,
            ALERTA_BLOQUE_REGULADO_COLUMN,
            ALERTA_EMPRESA_COLUMN,
            "_severity_order",
            ALERTA_REGLA_COLUMN,
        ],
        kind="stable",
    )

    result = result.drop(columns=["_severity_order"])

    return result.reset_index(drop=True)


def _sum_with_min_count(series: pd.Series) -> float:
    return float(series.sum(min_count=1))


def _to_numeric_strict(series: pd.Series, column_name: str) -> pd.Series:
    cleaned = series.map(_prepare_numeric_value)
    converted = pd.to_numeric(cleaned, errors="coerce")

    invalid_mask = cleaned.notna() & converted.isna()

    if invalid_mask.any():
        invalid_rows = _format_invalid_rows(series, invalid_mask)
        raise ReguladosValidationNumericConversionError(
            f"No fue posible convertir la columna '{column_name}' a numérico. "
            f"Valores inválidos: {invalid_rows}"
        )

    return converted


def _prepare_numeric_value(value: object) -> object:
    if pd.isna(value):
        return value

    if not isinstance(value, str):
        return value

    cleaned = value.replace("\ufeff", "").replace("\xa0", " ").strip()

    if cleaned == "":
        return pd.NA

    return cleaned


def _format_invalid_rows(
    series: pd.Series,
    invalid_mask: pd.Series,
    max_items: int = DEFAULT_MAX_INVALID_VALUES_TO_SHOW,
) -> str:
    invalid_examples = series.loc[invalid_mask].head(max_items)

    formatted = [f"index={index}, value={value!r}" for index, value in invalid_examples.items()]

    total_invalid = int(invalid_mask.sum())

    if total_invalid > max_items:
        formatted.append(f"... {total_invalid - max_items} valores adicionales")

    return "; ".join(formatted)


def _format_number(value: object) -> str:
    if pd.isna(value):
        return "NA"

    if isinstance(value, int | float):
        return f"{float(value):,.6f}"

    return str(value)


def _format_percentage(value: object) -> str:
    if pd.isna(value):
        return "NA"

    if isinstance(value, int | float):
        return f"{float(value):.6%}"

    return str(value)


__all__ = [
    "MissingReguladosValidationColumnsError",
    "ReguladosValidationError",
    "ReguladosValidationNumericConversionError",
    "build_regulados_alertas_dataframe",
    "empty_regulados_alertas_dataframe",
    "get_regulados_alertas_output_columns",
    "get_regulados_alertas_required_columns",
]
