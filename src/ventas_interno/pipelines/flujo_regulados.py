from __future__ import annotations

import inspect
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

import pandas as pd

from ventas_interno.business.homologacion import (
    homologate_regulados as _homologate_regulados_default,
)
from ventas_interno.business.ventar import (
    calculate_ventar as _calculate_ventar_default,
)
from ventas_interno.ingestion.balance_asignacion_dx import (
    read_asignacion_dx as _read_asignacion_dx_default,
)
from ventas_interno.staging.regulados import (
    normalize_regulados as _normalize_regulados_default,
)

REQUIRED_STAGING_COLUMNS: tuple[str, ...] = (
    "year",
    "month",
    "yymm",
    "bloque_regulado",
    "suministrador_origen",
    "kwh_punto_suministro",
    "porcentaje",
    "fisico_kwh",
    "monetario_clp",
)

REQUIRED_HOMOLOGATED_COLUMNS: tuple[str, ...] = (
    "empresa",
    "grupo_empresas",
    "suministrador",
)

REQUIRED_VENTAR_COLUMNS: tuple[str, ...] = (
    "tipo_calculo",
    "ventar_mwh",
)


class FlujoReguladosError(RuntimeError):
    """Error de orquestación del flujo regulado v0.1."""


def build_regulados_v01_from_staging(
    stg_regulados: pd.DataFrame,
    *,
    homologation_config: Any,
    ventar_config: Any | None = None,
    homologate_regulados_fn: Callable[..., pd.DataFrame] | None = None,
    calculate_ventar_fn: Callable[..., pd.DataFrame] | None = None,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Ejecuta el flujo regulado v0.1 desde el dataset normalizado.

    Esta función es pura respecto de I/O: no lee archivos, no escribe archivos,
    no genera salidas y no depende de rutas locales. Solo integra dos etapas
    de negocio ya existentes:

        stg_regulados
        -> homologate_regulados()
        -> calculate_ventar()
        -> regulados_con_ventar
    """
    _ensure_dataframe(stg_regulados, stage="stg_regulados")
    _ensure_not_empty(stg_regulados, stage="stg_regulados", allow_empty=allow_empty)
    _require_columns(
        stg_regulados,
        REQUIRED_STAGING_COLUMNS,
        stage="stg_regulados",
    )

    homologate_fn = homologate_regulados_fn or _homologate_regulados_default
    ventar_fn = calculate_ventar_fn or _calculate_ventar_default

    regulados_homologados = _call_stage_with_config(
        homologate_fn,
        stg_regulados.copy(deep=True),
        config=homologation_config,
        config_parameter_names=(
            "config",
            "homologation_config",
            "homologacion_config",
        ),
        stage="homologate_regulados",
    )

    _ensure_dataframe(regulados_homologados, stage="regulados_homologados")
    _ensure_not_empty(
        regulados_homologados,
        stage="regulados_homologados",
        allow_empty=allow_empty,
    )
    _require_columns(
        regulados_homologados,
        REQUIRED_HOMOLOGATED_COLUMNS,
        stage="regulados_homologados",
    )

    regulados_con_ventar = _call_stage_with_config(
        ventar_fn,
        regulados_homologados.copy(deep=True),
        config=ventar_config,
        config_parameter_names=(
            "config",
            "ventar_config",
            "reglas_ventar_config",
        ),
        stage="calculate_ventar",
    )

    _ensure_dataframe(regulados_con_ventar, stage="regulados_con_ventar")
    _ensure_not_empty(
        regulados_con_ventar,
        stage="regulados_con_ventar",
        allow_empty=allow_empty,
    )
    _require_columns(
        regulados_con_ventar,
        REQUIRED_HOMOLOGATED_COLUMNS,
        stage="regulados_con_ventar",
    )
    _require_columns(
        regulados_con_ventar,
        REQUIRED_VENTAR_COLUMNS,
        stage="regulados_con_ventar",
    )

    return regulados_con_ventar


def run_flujo_regulados_mes_v01(
    balance_path: str | Path,
    *,
    year: int,
    month: int,
    homologation_config: Any,
    ventar_config: Any | None = None,
    sheet_name: str = "Asignación DX",
    read_asignacion_dx_fn: Callable[..., pd.DataFrame] | None = None,
    normalize_regulados_fn: Callable[..., pd.DataFrame] | None = None,
    homologate_regulados_fn: Callable[..., pd.DataFrame] | None = None,
    calculate_ventar_fn: Callable[..., pd.DataFrame] | None = None,
    allow_empty: bool = False,
) -> pd.DataFrame:
    """Ejecuta el flujo regulado v0.1 para un mes desde el Balance.

    Esta función integra las etapas ya desarrolladas. No define reglas de
    negocio, no escribe salidas, no compara contra archivos manuales y no
    guarda datos reales dentro del repositorio.

    Flujo ejecutado:

        Balance mensual
        -> read_asignacion_dx()
        -> normalize_regulados()
        -> homologate_regulados()
        -> calculate_ventar()
        -> regulados_con_ventar
    """
    balance = Path(balance_path)
    if not balance.exists():
        raise FileNotFoundError(f"No existe el Balance mensual: {balance}")

    _validate_period(year=year, month=month)

    read_fn = read_asignacion_dx_fn or _read_asignacion_dx_default
    normalize_fn = normalize_regulados_fn or _normalize_regulados_default

    raw_asignacion_dx = _call_read_asignacion_dx(
        read_fn,
        balance_path=balance,
        year=year,
        month=month,
        sheet_name=sheet_name,
    )

    _ensure_dataframe(raw_asignacion_dx, stage="raw_asignacion_dx")
    _ensure_not_empty(
        raw_asignacion_dx,
        stage="raw_asignacion_dx",
        allow_empty=allow_empty,
    )

    stg_regulados = _call_normalize_regulados(
        normalize_fn,
        raw_asignacion_dx,
        year=year,
        month=month,
    )

    _ensure_dataframe(stg_regulados, stage="stg_regulados")
    _ensure_not_empty(stg_regulados, stage="stg_regulados", allow_empty=allow_empty)
    _require_columns(
        stg_regulados,
        REQUIRED_STAGING_COLUMNS,
        stage="stg_regulados",
    )

    return build_regulados_v01_from_staging(
        stg_regulados,
        homologation_config=homologation_config,
        ventar_config=ventar_config,
        homologate_regulados_fn=homologate_regulados_fn,
        calculate_ventar_fn=calculate_ventar_fn,
        allow_empty=allow_empty,
    )


def _call_read_asignacion_dx(
    function: Callable[..., pd.DataFrame],
    *,
    balance_path: Path,
    year: int,
    month: int,
    sheet_name: str,
) -> pd.DataFrame:
    semantic_kwargs: dict[str, Any] = {
        "balance_path": balance_path,
        "file_path": balance_path,
        "path": balance_path,
        "excel_path": balance_path,
        "workbook_path": balance_path,
        "year": year,
        "anio": year,
        "año": year,
        "month": month,
        "mes": month,
        "yymm": f"{year % 100:02d}{month:02d}",
        "sheet_name": sheet_name,
        "sheet": sheet_name,
        "worksheet": sheet_name,
    }

    try:
        return _call_with_supported_kwargs(
            function,
            semantic_kwargs=semantic_kwargs,
            stage="read_asignacion_dx",
        )
    except TypeError as keyword_error:
        try:
            return function(balance_path, year, month)
        except TypeError as positional_error:
            raise FlujoReguladosError(
                "No se pudo invocar read_asignacion_dx(). "
                "Revisa la firma real de la función "
                "`ventas_interno.ingestion.balance_asignacion_dx.read_asignacion_dx` "
                "y ajusta `_call_read_asignacion_dx()`."
            ) from positional_error or keyword_error


def _call_normalize_regulados(
    function: Callable[..., pd.DataFrame],
    raw_asignacion_dx: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    semantic_kwargs: dict[str, Any] = {
        "raw_df": raw_asignacion_dx,
        "raw_dataframe": raw_asignacion_dx,
        "raw_asignacion_dx": raw_asignacion_dx,
        "asignacion_dx": raw_asignacion_dx,
        "dataframe": raw_asignacion_dx,
        "df": raw_asignacion_dx,
        "data": raw_asignacion_dx,
        "year": year,
        "anio": year,
        "año": year,
        "month": month,
        "mes": month,
        "yymm": f"{year % 100:02d}{month:02d}",
    }

    try:
        return _call_with_supported_kwargs(
            function,
            semantic_kwargs=semantic_kwargs,
            stage="normalize_regulados",
        )
    except TypeError as keyword_error:
        try:
            return function(raw_asignacion_dx, year, month)
        except TypeError:
            try:
                return function(raw_asignacion_dx)
            except TypeError as positional_error:
                raise FlujoReguladosError(
                    "No se pudo invocar normalize_regulados(). "
                    "Revisa la firma real de la función "
                    "`ventas_interno.staging.regulados.normalize_regulados` "
                    "y ajusta `_call_normalize_regulados()`."
                ) from positional_error or keyword_error


def _call_stage_with_config(
    function: Callable[..., pd.DataFrame],
    dataframe: pd.DataFrame,
    *,
    config: Any | None,
    config_parameter_names: Sequence[str],
    stage: str,
) -> pd.DataFrame:
    if config is None:
        try:
            return function(dataframe)
        except TypeError as exc:
            raise FlujoReguladosError(
                f"No se pudo invocar {stage} sin configuración explícita. "
                "Revisa si la función requiere un objeto de configuración."
            ) from exc

    signature = inspect.signature(function)

    for parameter_name in config_parameter_names:
        if parameter_name in signature.parameters:
            return function(dataframe, **{parameter_name: config})

    try:
        return function(dataframe, config)
    except TypeError as exc:
        accepted = ", ".join(config_parameter_names)
        raise FlujoReguladosError(
            f"No se pudo invocar {stage} con configuración. "
            f"Parámetros de configuración soportados por el pipeline: {accepted}. "
            "Revisa la firma real de la función."
        ) from exc


def _call_with_supported_kwargs(
    function: Callable[..., pd.DataFrame],
    *,
    semantic_kwargs: Mapping[str, Any],
    stage: str,
) -> pd.DataFrame:
    signature = inspect.signature(function)
    parameters = signature.parameters

    accepts_var_keyword = any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD for parameter in parameters.values()
    )

    if accepts_var_keyword:
        kwargs = dict(semantic_kwargs)
    else:
        kwargs = {name: value for name, value in semantic_kwargs.items() if name in parameters}

    if not kwargs:
        raise TypeError(f"{stage} no acepta parámetros compatibles.")

    return function(**kwargs)


def _ensure_dataframe(value: Any, *, stage: str) -> None:
    if not isinstance(value, pd.DataFrame):
        raise TypeError(
            f"La etapa {stage} debe producir un pandas.DataFrame. "
            f"Tipo recibido: {type(value).__name__}."
        )


def _ensure_not_empty(
    dataframe: pd.DataFrame,
    *,
    stage: str,
    allow_empty: bool,
) -> None:
    if not allow_empty and dataframe.empty:
        raise FlujoReguladosError(f"La etapa {stage} produjo un DataFrame vacío.")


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
        raise FlujoReguladosError(
            f"La etapa {stage} no contiene columnas requeridas: {missing_text}. "
            f"Columnas disponibles: {available_text}"
        )


def _validate_period(*, year: int, month: int) -> None:
    if not isinstance(year, int):
        raise TypeError(f"year debe ser int. Tipo recibido: {type(year).__name__}.")

    if not isinstance(month, int):
        raise TypeError(f"month debe ser int. Tipo recibido: {type(month).__name__}.")

    if year < 2000 or year > 2100:
        raise ValueError(f"year fuera de rango operacional esperado: {year}")

    if month < 1 or month > 12:
        raise ValueError(f"month debe estar entre 1 y 12. Valor recibido: {month}")
