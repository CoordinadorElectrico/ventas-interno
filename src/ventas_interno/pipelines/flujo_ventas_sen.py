from __future__ import annotations

import inspect
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final

import pandas as pd

from ventas_interno.business.ventas_sen_diccionario import (
    DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
    DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,
    DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,
    DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
    DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN,
    VentasSenDiccionarioData,
    apply_ventas_sen_diccionario,
    build_ventas_sen_diccionario_data,
)
from ventas_interno.business.ventas_sen_libres import build_ventas_sen_libres_dataframe
from ventas_interno.business.ventas_sen_regulados import (
    build_ventas_sen_regulados_dataframe,
)
from ventas_interno.ingestion import balance_fisico as balance_fisico_ingestion
from ventas_interno.ingestion import ens_mercado_libre as ens_mercado_libre_ingestion
from ventas_interno.ingestion import (
    formato_clientes_contratos_dx as formato_clientes_contratos_dx_ingestion,
)
from ventas_interno.ingestion import tablas_conversion as tablas_conversion_ingestion
from ventas_interno.outputs.ventas_sen import write_ventas_sen_excel
from ventas_interno.validation import schemas_ventas_sen as schema
from ventas_interno.validation.checks_ventas_sen import (
    ALERT_CLAVE_COLUMN,
    ALERT_CODE_COLUMN,
    ALERT_DATA_COLUMN_COLUMN,
    ALERT_MESSAGE_COLUMN,
    ALERT_MONTH_COLUMN,
    ALERT_ROW_INDEX_COLUMN,
    ALERT_SEVERITY_COLUMN,
    ALERT_TIPO_COLUMN,
    ALERT_VALUE_COLUMN,
    ALERT_YEAR_COLUMN,
    SEVERITY_WARNING,
    VENTAS_SEN_ALERT_COLUMNS,
    build_alertas_dataframe,
    validate_ventas_sen_dataframe,
)

_EMPTY_TEXT: Final[str] = ""
_ENS_TIPO_LIBRE: Final[str] = getattr(schema, "ENS_TIPO_LIBRE_VALUE", "LIBRE")
_DICTIONARY_BLOCK_SUMINISTRADOR: Final[str] = "SUMINISTRADOR"
_DICTIONARY_BLOCK_CLIENTES: Final[str] = "CLIENTES"
_DICTIONARY_BLOCK_RETIRO_CERO: Final[str] = "RETIRO_CERO"
_ENS_MWH_CORRECTION_ALERT_CODE: Final[str] = "ENS_MWH_CORRECTED_FROM_BALANCE_FISICO_MEDIDA3"
_BALANCE_FISICO_TIPO_NOT_FOUND_ALERT_CODE: Final[str] = "BALANCE_FISICO_TIPO_NOT_FOUND_RECORD_HELD"
_UNCLASSIFIED_FREE_BALANCE_FISICO_SHEET_NAME: Final[str] = "libres_sin_tipo_balance"


class VentasSenPipelineError(RuntimeError):
    """Error base del pipeline Ventas SEN."""


class VentasSenPipelineConfigError(VentasSenPipelineError):
    """Error de configuración del pipeline Ventas SEN."""


class VentasSenPipelineDataError(VentasSenPipelineError):
    """Error de datos del pipeline Ventas SEN."""


class VentasSenPipelineDuplicateMonthError(VentasSenPipelineError):
    """Error cuando se intenta duplicar un mes ya generado sin rebuild."""


@dataclass(frozen=True, slots=True)
class VentasSenMonthInputManifest:
    """Manifiesto explícito de archivos fuente para un mes Ventas SEN."""

    month: int
    yymm: str
    enabled: bool
    status: str
    input_dir: Path
    ens_mercado_libre_file: Path
    tablas_conversion_file: Path
    balance_fisico_file: Path
    formato_clientes_contratos_dx_file: Path


@dataclass(frozen=True, slots=True)
class VentasSenPipelineConfig:
    """Configuración resuelta del flujo Ventas SEN."""

    year: int
    inputs_dir: Path
    outputs_dir: Path
    output_file: Path
    ventas_reguladas_file: Path
    monthly_manifests: dict[int, VentasSenMonthInputManifest]
    dictionary_data: VentasSenDiccionarioData
    dictionary_publication_df: pd.DataFrame
    include_summaries: bool
    strict_missing_inputs: bool
    warn_filename_month_mismatch: bool


@dataclass(frozen=True, slots=True)
class VentasSenPipelineMonthResult:
    """Resultado de procesamiento de un mes Ventas SEN."""

    month: int
    yymm: str
    regulated_rows: int
    free_rows: int
    total_rows: int


@dataclass(frozen=True, slots=True)
class VentasSenPipelineAlert:
    """Alerta operacional generada por el pipeline Ventas SEN."""

    severity: str
    code: str
    message: str
    row_index: int | str | None = None
    column: str | None = None
    value: object | None = None
    year: int | str | None = None
    month: int | str | None = None
    tipo: str | None = None
    clave: str | None = None

    def to_record(self) -> dict[str, object]:
        """Convierte la alerta a registro compatible con hoja `alertas`."""
        return {
            ALERT_SEVERITY_COLUMN: self.severity,
            ALERT_CODE_COLUMN: self.code,
            ALERT_MESSAGE_COLUMN: self.message,
            ALERT_ROW_INDEX_COLUMN: _empty_if_none(self.row_index),
            ALERT_DATA_COLUMN_COLUMN: _empty_if_none(self.column),
            ALERT_VALUE_COLUMN: _empty_if_none(self.value),
            ALERT_YEAR_COLUMN: _empty_if_none(self.year),
            ALERT_MONTH_COLUMN: _empty_if_none(self.month),
            ALERT_TIPO_COLUMN: _empty_if_none(self.tipo),
            ALERT_CLAVE_COLUMN: _empty_if_none(self.clave),
        }


@dataclass(frozen=True, slots=True)
class VentasSenPipelineResult:
    """Resultado final del pipeline Ventas SEN."""

    year: int
    months: tuple[int, ...]
    output_file: Path
    total_rows: int
    month_results: tuple[VentasSenPipelineMonthResult, ...]


def run_ventas_sen_pipeline(
    *,
    run_config_path: str | Path,
    month: int | None = None,
    from_month: int | None = None,
    to_month: int | None = None,
    rebuild: bool = False,
    debug: bool = False,
) -> VentasSenPipelineResult:
    """Ejecuta el flujo completo Ventas SEN.

    Secuencia por mes:
    1. Lee ventas reguladas anuales y filtra mes.
    2. Construye registros regulados `R`.
    3. Lee ENS Mercado Libre desde el manifiesto mensual en modo tolerante
       para permitir correcciones auditables de `MWh`.
    4. Lee Tablas Conversión desde el manifiesto mensual.
    5. Lee Balance Físico desde el manifiesto mensual.
    6. Corrige casos especiales de `MWh` inválido en ENS usando
       `Balance Físico.clave_medidor -> medida3 / (-1000)`.
    7. Lee Formato Clientes Contratos Dx desde el manifiesto mensual.
    8. Construye registros candidatos de clientes libres desde ENS, filtrando
       solo filas `Tipo = LIBRE`.
    9. Enriquece REGION, SECTOR, SUBSECTOR y PUNTO DE CONEXIÓN.
    10. Reemplaza `TIPO = LIBRE` por clasificación final `L` o `L_D` desde
        Balance Físico.
    11. Separa en una hoja auxiliar los registros libres sin clasificación en
        Balance Físico, dejando `TIPO` vacío y registrando alerta.
    12. Completa ID_PC desde Formato Clientes Contratos Dx.
    13. Concatena `R + L + L_D` para DATA oficial.
    14. Aplica diccionarios y campos derivados.
    15. Valida mínimos estructurales.
    16. Escribe workbook anual reproducible y hoja auxiliar de revisión.
    """
    config = load_ventas_sen_pipeline_config(run_config_path)
    months = resolve_month_range(month=month, from_month=from_month, to_month=to_month)

    regulated_source_df = _read_ventas_reguladas_source(config.ventas_reguladas_file)

    month_results: list[VentasSenPipelineMonthResult] = []
    generated_frames: list[pd.DataFrame] = []
    pipeline_alerts: list[VentasSenPipelineAlert] = []
    unclassified_free_frames: list[pd.DataFrame] = []

    for current_month in months:
        manifest = _get_month_manifest(config, current_month, debug=debug)

        if debug:
            print(f"[Ventas SEN] Procesando mes {current_month:02d} ({manifest.yymm})")

        monthly_df = _build_month_dataframe(
            config=config,
            regulated_source_df=regulated_source_df,
            manifest=manifest,
            pipeline_alerts=pipeline_alerts,
            unclassified_free_frames=unclassified_free_frames,
        )

        _validate_month_dataframe(
            monthly_df,
            year=config.year,
            month=current_month,
        )

        validation_result = validate_ventas_sen_dataframe(
            monthly_df,
            expected_year=config.year,
            expected_months=(current_month,),
            free_tipo_from_balance_fisico_applied=True,
        )
        validation_result.raise_for_errors()

        regulated_rows = int((monthly_df[schema.SEN_TIPO_COLUMN] == schema.TIPO_REGULADO).sum())
        free_rows = int(
            monthly_df[schema.SEN_TIPO_COLUMN]
            .map(_normalize_tipo_value)
            .isin(_get_allowed_free_tipos())
            .sum()
        )

        month_results.append(
            VentasSenPipelineMonthResult(
                month=current_month,
                yymm=manifest.yymm,
                regulated_rows=regulated_rows,
                free_rows=free_rows,
                total_rows=len(monthly_df),
            )
        )
        generated_frames.append(monthly_df)

    generated_df = _concat_dataframes(generated_frames)
    annual_df = _merge_with_existing_output(
        output_file=config.output_file,
        generated_df=generated_df,
        months=months,
        rebuild=rebuild,
    )

    _validate_annual_dataframe(annual_df, year=config.year)

    annual_validation_result = validate_ventas_sen_dataframe(
        annual_df,
        expected_year=config.year,
        free_tipo_from_balance_fisico_applied=True,
    )
    annual_validation_result.raise_for_errors()

    validation_alertas_df = build_alertas_dataframe(annual_validation_result)
    pipeline_alertas_df = _build_pipeline_alertas_dataframe(pipeline_alerts)
    alertas_df = _combine_alertas_dataframes(validation_alertas_df, pipeline_alertas_df)

    generated_unclassified_free_df = _concat_dataframes(unclassified_free_frames)
    if not generated_unclassified_free_df.empty:
        generated_unclassified_free_df = apply_ventas_sen_diccionario(
            generated_unclassified_free_df,
            dictionary_data=config.dictionary_data,
        )
        generated_unclassified_free_df = _order_ventas_sen_columns(generated_unclassified_free_df)

    unclassified_free_df = _merge_with_existing_unclassified_free_output(
        output_file=config.output_file,
        generated_df=generated_unclassified_free_df,
        months=months,
        rebuild=rebuild,
    )

    write_ventas_sen_excel(
        annual_df,
        config.output_file,
        rebuild=True,
        include_summaries=config.include_summaries,
        alertas_df=alertas_df,
        dictionary_df=config.dictionary_publication_df,
    )
    _write_unclassified_free_balance_fisico_sheet(
        config.output_file,
        unclassified_free_df,
    )

    return VentasSenPipelineResult(
        year=config.year,
        months=months,
        output_file=config.output_file,
        total_rows=len(annual_df),
        month_results=tuple(month_results),
    )


def run_from_config(
    run_config_path: str | Path,
    *,
    month: int | None = None,
    from_month: int | None = None,
    to_month: int | None = None,
    rebuild: bool = False,
    debug: bool = False,
) -> VentasSenPipelineResult:
    """Alias estable para la CLI."""
    return run_ventas_sen_pipeline(
        run_config_path=run_config_path,
        month=month,
        from_month=from_month,
        to_month=to_month,
        rebuild=rebuild,
        debug=debug,
    )


def run_pipeline(
    run_config_path: str | Path,
    *,
    month: int | None = None,
    from_month: int | None = None,
    to_month: int | None = None,
    rebuild: bool = False,
    debug: bool = False,
) -> VentasSenPipelineResult:
    """Alias compatible para tests o CLI existentes."""
    return run_from_config(
        run_config_path,
        month=month,
        from_month=from_month,
        to_month=to_month,
        rebuild=rebuild,
        debug=debug,
    )


def load_ventas_sen_pipeline_config(
    run_config_path: str | Path,
) -> VentasSenPipelineConfig:
    """Lee y resuelve la configuración operacional del flujo Ventas SEN."""
    config_path = _normalize_existing_file_path(run_config_path)
    raw_config = _read_toml_file(config_path)

    year = _resolve_year(raw_config, config_path=config_path)
    base_dir = _resolve_base_dir(raw_config, config_path=config_path)

    inputs_dir = _resolve_path(
        raw_config,
        candidates=(
            "paths.inputs_dir",
            "paths.input_dir",
            "inputs.dir",
            "inputs.inputs_dir",
            "input.dir",
        ),
        default=base_dir / "inputs" / str(year),
        config_path=config_path,
    )
    outputs_dir = _resolve_path(
        raw_config,
        candidates=(
            "paths.outputs_dir",
            "paths.output_dir",
            "outputs.dir",
            "output.dir",
        ),
        default=base_dir / "outputs" / str(year),
        config_path=config_path,
    )
    output_file = _resolve_path(
        raw_config,
        candidates=(
            "paths.output_path",
            "output.file",
            "outputs.file",
            "ventas_sen.output_file",
            "ventas_sen.file",
            "files.ventas_sen",
        ),
        default=outputs_dir / f"Ventas_SEN_{year}.xlsx",
        config_path=config_path,
    )
    ventas_reguladas_file = _resolve_path(
        raw_config,
        candidates=(
            "paths.ventas_reguladas_path",
            "ventas_reguladas.file",
            "ventas_reguladas.output_file",
            "inputs.ventas_reguladas_file",
            "files.ventas_reguladas",
        ),
        default=outputs_dir / f"ventas_reguladas_{year}.xlsx",
        config_path=config_path,
    )

    monthly_manifests = _load_monthly_manifests(
        raw_config,
        year=year,
        default_inputs_dir=inputs_dir,
        config_path=config_path,
    )
    dictionary_data, dictionary_publication_df = _load_dictionary_from_config(
        raw_config,
        config_path=config_path,
    )

    return VentasSenPipelineConfig(
        year=year,
        inputs_dir=inputs_dir,
        outputs_dir=outputs_dir,
        output_file=output_file,
        ventas_reguladas_file=ventas_reguladas_file,
        monthly_manifests=monthly_manifests,
        dictionary_data=dictionary_data,
        dictionary_publication_df=dictionary_publication_df,
        include_summaries=_resolve_bool_option(
            raw_config,
            "include_summaries",
            default=True,
        ),
        strict_missing_inputs=_resolve_bool_option(
            raw_config,
            "strict_missing_inputs",
            default=True,
        ),
        warn_filename_month_mismatch=_resolve_bool_option(
            raw_config,
            "warn_filename_month_mismatch",
            default=True,
        ),
    )


def resolve_month_range(
    *,
    month: int | None = None,
    from_month: int | None = None,
    to_month: int | None = None,
) -> tuple[int, ...]:
    """Resuelve meses objetivo del flujo."""
    if month is not None:
        resolved_month = _validate_month(month)
        if from_month is not None or to_month is not None:
            raise VentasSenPipelineConfigError(
                "No se puede usar `month` junto con `from_month` o `to_month`."
            )
        return (resolved_month,)

    start_month = 1 if from_month is None else _validate_month(from_month)
    end_month = start_month if to_month is None else _validate_month(to_month)

    if start_month > end_month:
        raise VentasSenPipelineConfigError("`from_month` no puede ser mayor que `to_month`.")

    return tuple(range(start_month, end_month + 1))


def _build_month_dataframe(
    *,
    config: VentasSenPipelineConfig,
    regulated_source_df: pd.DataFrame,
    manifest: VentasSenMonthInputManifest,
    pipeline_alerts: list[VentasSenPipelineAlert] | None = None,
    unclassified_free_frames: list[pd.DataFrame] | None = None,
) -> pd.DataFrame:
    regulated_df = _build_regulated_month_dataframe(
        regulated_source_df=regulated_source_df,
        year=config.year,
        month=manifest.month,
    )
    free_df = _call_build_free_month_dataframe(
        manifest=manifest,
        pipeline_alerts=pipeline_alerts,
        unclassified_free_frames=unclassified_free_frames,
    )

    monthly_df = _concat_dataframes([regulated_df, free_df])
    monthly_df = apply_ventas_sen_diccionario(
        monthly_df,
        dictionary_data=config.dictionary_data,
    )

    return _order_ventas_sen_columns(monthly_df)


def _call_build_free_month_dataframe(
    *,
    manifest: VentasSenMonthInputManifest,
    pipeline_alerts: list[VentasSenPipelineAlert] | None,
    unclassified_free_frames: list[pd.DataFrame] | None,
) -> pd.DataFrame:
    """Llama el constructor de libres manteniendo compatibilidad con tests.

    El flujo real acepta `pipeline_alerts` para registrar alertas operacionales.
    Algunos tests históricos sustituyen `_build_free_month_dataframe` con un
    fake que solo acepta `manifest`. Esta envoltura permite ambos contratos sin
    degradar el comportamiento productivo.
    """
    try:
        signature = inspect.signature(_build_free_month_dataframe)
    except (TypeError, ValueError):
        return _build_free_month_dataframe(manifest=manifest)

    supported_kwargs: dict[str, object] = {"manifest": manifest}

    if "pipeline_alerts" in signature.parameters:
        supported_kwargs["pipeline_alerts"] = pipeline_alerts

    if "unclassified_free_frames" in signature.parameters:
        supported_kwargs["unclassified_free_frames"] = unclassified_free_frames

    return _build_free_month_dataframe(**supported_kwargs)


def _build_regulated_month_dataframe(
    *,
    regulated_source_df: pd.DataFrame,
    year: int,
    month: int,
) -> pd.DataFrame:
    monthly_regulated_source_df = _filter_regulated_source_by_month(
        regulated_source_df,
        year=year,
        month=month,
    )

    if monthly_regulated_source_df.empty:
        return _empty_ventas_sen_dataframe()

    regulated_df = build_ventas_sen_regulados_dataframe(monthly_regulated_source_df)
    return _order_ventas_sen_columns(regulated_df)


def _build_free_month_dataframe(
    *,
    manifest: VentasSenMonthInputManifest,
    pipeline_alerts: list[VentasSenPipelineAlert] | None = None,
    unclassified_free_frames: list[pd.DataFrame] | None = None,
) -> pd.DataFrame:
    ens_df = _read_ens_mercado_libre_file(
        manifest.ens_mercado_libre_file,
        yymm=manifest.yymm,
    )
    conversion_data = _read_tablas_conversion_file(
        manifest.tablas_conversion_file,
        yymm=manifest.yymm,
    )
    balance_fisico_df = _read_balance_fisico_file(
        manifest.balance_fisico_file,
        yymm=manifest.yymm,
    )

    if _has_ens_libre_mwh_invalid_rows(ens_df):
        balance_fisico_mwh_correction_df = _read_balance_fisico_mwh_correction_file(
            manifest.balance_fisico_file,
            yymm=manifest.yymm,
        )
        ens_df = _apply_ens_mwh_corrections_from_balance_fisico(
            ens_df,
            balance_fisico_mwh_correction_df=balance_fisico_mwh_correction_df,
            year=_year_from_yymm(manifest.yymm),
            month=manifest.month,
            pipeline_alerts=pipeline_alerts,
        )

    formato_clientes_contratos_dx_df = _read_formato_clientes_contratos_dx_file(
        manifest.formato_clientes_contratos_dx_file,
        yymm=manifest.yymm,
    )

    free_df = build_ventas_sen_libres_dataframe(ens_df, yymm=manifest.yymm)
    ens_libre_df = _filter_ens_libre_rows_for_alignment(ens_df)

    free_df = _seed_punto_conexion_from_ens_if_needed(free_df, ens_libre_df)
    free_df = _apply_tablas_conversion(free_df, conversion_data=conversion_data)

    month_unclassified_free_frames: list[pd.DataFrame] = []
    free_df = _apply_balance_fisico_tipo(
        free_df,
        balance_fisico_df=balance_fisico_df,
        year=_year_from_yymm(manifest.yymm),
        month=manifest.month,
        pipeline_alerts=pipeline_alerts,
        unclassified_free_frames=month_unclassified_free_frames,
    )
    free_df = _apply_formato_clientes_contratos_dx_id_pc(
        free_df,
        formato_clientes_contratos_dx_df=formato_clientes_contratos_dx_df,
    )

    if unclassified_free_frames is not None:
        for unclassified_df in month_unclassified_free_frames:
            unclassified_with_id_pc_df = _apply_formato_clientes_contratos_dx_id_pc(
                unclassified_df,
                formato_clientes_contratos_dx_df=formato_clientes_contratos_dx_df,
            )
            unclassified_free_frames.append(_order_ventas_sen_columns(unclassified_with_id_pc_df))

    return _order_ventas_sen_columns(free_df)


def _read_ens_mercado_libre_file(file_path: Path, *, yymm: str) -> pd.DataFrame:
    del yymm
    reader = _get_file_reader(
        ens_mercado_libre_ingestion,
        reader_names=("read_ens_mercado_libre", "read_ens_mercado_libre_file"),
        context="ENS Mercado Libre",
    )

    return _call_reader_with_supported_kwargs(
        reader,
        file_path,
        optional_kwargs={"strict_mwh_numeric": False},
    )


def _read_tablas_conversion_file(file_path: Path, *, yymm: str):
    del yymm
    reader = _get_file_reader(
        tablas_conversion_ingestion,
        reader_names=("read_tablas_conversion", "read_tablas_conversion_file"),
        context="Tablas Conversión",
    )
    return reader(file_path)


def _read_balance_fisico_file(file_path: Path, *, yymm: str) -> pd.DataFrame:
    del yymm
    reader = _get_file_reader(
        balance_fisico_ingestion,
        reader_names=("read_balance_fisico", "read_balance_fisico_file"),
        context="Balance Físico",
    )
    return reader(file_path)


def _read_balance_fisico_mwh_correction_file(file_path: Path, *, yymm: str) -> pd.DataFrame:
    del yymm
    reader = _get_file_reader(
        balance_fisico_ingestion,
        reader_names=(
            "read_balance_fisico_mwh_correction",
            "read_balance_fisico_mwh_correction_file",
        ),
        context="Balance Físico / corrección MWh",
    )
    return reader(file_path)


def _read_formato_clientes_contratos_dx_file(
    file_path: Path,
    *,
    yymm: str,
) -> pd.DataFrame:
    del yymm
    reader = _get_file_reader(
        formato_clientes_contratos_dx_ingestion,
        reader_names=(
            "read_formato_clientes_contratos_dx",
            "read_formato_clientes_contratos_dx_file",
        ),
        context="Formato Clientes Contratos Dx",
    )
    return reader(file_path)


def _get_file_reader(
    module: object,
    *,
    reader_names: tuple[str, ...],
    context: str,
):
    for reader_name in reader_names:
        reader = getattr(module, reader_name, None)

        if callable(reader):
            return reader

    raise VentasSenPipelineConfigError(
        f"No existe lector directo por archivo para {context}. Lectores esperados: {reader_names}."
    )


def _call_reader_with_supported_kwargs(
    reader,
    file_path: Path,
    *,
    optional_kwargs: dict[str, object],
):
    """Llama un lector pasando solo kwargs soportados por su firma."""
    try:
        signature = inspect.signature(reader)
    except (TypeError, ValueError):
        return reader(file_path)

    accepts_var_keyword = any(
        parameter.kind is inspect.Parameter.VAR_KEYWORD
        for parameter in signature.parameters.values()
    )

    if accepts_var_keyword:
        return reader(file_path, **optional_kwargs)

    supported_kwargs = {
        key: value for key, value in optional_kwargs.items() if key in signature.parameters
    }

    return reader(file_path, **supported_kwargs)


def _has_ens_libre_mwh_invalid_rows(ens_df: pd.DataFrame) -> bool:
    """Indica si existen filas `Tipo = LIBRE` con `MWh` no convertible."""
    _validate_required_columns(
        ens_df,
        required_columns=(
            schema.ENS_TIPO_COLUMN,
            schema.ENS_MWH_COLUMN,
        ),
        context="ENS Mercado Libre antes de corrección MWh",
    )

    invalid_mwh_mask = ens_mercado_libre_ingestion.get_ens_mercado_libre_mwh_invalid_mask(ens_df)
    libre_mask = ens_df[schema.ENS_TIPO_COLUMN].map(_normalize_tipo_value).eq(_ENS_TIPO_LIBRE)

    return bool((invalid_mwh_mask & libre_mask).any())


def _apply_ens_mwh_corrections_from_balance_fisico(
    ens_df: pd.DataFrame,
    *,
    balance_fisico_mwh_correction_df: pd.DataFrame,
    year: int | None = None,
    month: int | None = None,
    pipeline_alerts: list[VentasSenPipelineAlert] | None = None,
) -> pd.DataFrame:
    """Corrige `MWh` inválido en ENS usando `Balance Físico.medida3`.

    Regla operacional:
    - se corrigen solo filas ENS con `Tipo = LIBRE` y `MWh` no convertible;
    - el cruce es exacto por `ENS.Clave == Balance Físico.clave_medidor`;
    - el valor reemplazado es `mwh_corregido = medida3 / (-1000)`;
    - cada reemplazo genera una alerta auditable en la hoja `alertas`.
    """
    _validate_required_columns(
        ens_df,
        required_columns=(
            schema.ENS_CLAVE_COLUMN,
            schema.ENS_TIPO_COLUMN,
            schema.ENS_MWH_COLUMN,
        ),
        context="ENS Mercado Libre antes de corrección MWh",
    )

    result_df = ens_df.copy(deep=True)
    invalid_mwh_mask = ens_mercado_libre_ingestion.get_ens_mercado_libre_mwh_invalid_mask(result_df)
    libre_mask = result_df[schema.ENS_TIPO_COLUMN].map(_normalize_tipo_value).eq(_ENS_TIPO_LIBRE)
    correction_mask = invalid_mwh_mask & libre_mask

    if not correction_mask.any():
        return result_df.reset_index(drop=True)

    correction_lookup_df = _prepare_balance_fisico_mwh_correction_lookup_dataframe(
        balance_fisico_mwh_correction_df,
    )

    key_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN
    medida3_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN
    mwh_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN

    lookup_by_key = correction_lookup_df.set_index(key_column)

    source_keys = result_df.loc[correction_mask, schema.ENS_CLAVE_COLUMN].map(_normalize_text_value)
    original_mwh_values = result_df.loc[correction_mask, schema.ENS_MWH_COLUMN].map(
        _normalize_text_value
    )

    empty_key_mask = source_keys.eq(_EMPTY_TEXT)
    if empty_key_mask.any():
        row_indexes = tuple(int(index) for index in source_keys[empty_key_mask].index)
        raise VentasSenPipelineDataError(
            "ENS Mercado Libre contiene filas LIBRE con MWh inválido y Clave vacía. "
            "No es posible corregirlas desde Balance Físico. "
            f"Filas índice: {row_indexes}."
        )

    corrected_mwh = source_keys.map(lookup_by_key[mwh_column])
    corrected_medida3 = source_keys.map(lookup_by_key[medida3_column])

    missing_correction_mask = corrected_mwh.isna()
    if missing_correction_mask.any():
        missing_keys = tuple(sorted(set(source_keys[missing_correction_mask].tolist())))
        raise VentasSenPipelineDataError(
            "ENS Mercado Libre contiene filas LIBRE con MWh inválido que no tienen "
            "corrección en Balance Físico. Se requiere cruce exacto "
            "ENS.Clave = Balance Físico.clave_medidor para usar medida3 / (-1000). "
            f"Claves: {missing_keys}."
        )

    result_df.loc[correction_mask, schema.ENS_MWH_COLUMN] = corrected_mwh.astype(float).to_numpy()

    for row_index in source_keys.index:
        source_key = source_keys.loc[row_index]
        original_mwh = original_mwh_values.loc[row_index]
        medida3 = corrected_medida3.loc[row_index]
        mwh_corregido = corrected_mwh.loc[row_index]
        source_tipo = result_df.loc[row_index, schema.ENS_TIPO_COLUMN]

        _append_pipeline_alert(
            pipeline_alerts,
            severity=SEVERITY_WARNING,
            code=_ENS_MWH_CORRECTION_ALERT_CODE,
            message=(
                "MWh inválido en ENS Mercado Libre corregido desde Balance Físico. "
                "La fila fuente tenía un valor no convertible; se reemplazó por "
                "Balance Físico.medida3 / (-1000). Revisar el archivo ENS fuente."
            ),
            row_index=row_index,
            column=schema.ENS_MWH_COLUMN,
            value=(
                f"ENS_MWh_original={original_mwh} | "
                f"clave_medidor={source_key} | "
                f"Balance Físico.medida3={medida3} | "
                f"MWh_corregido={mwh_corregido}"
            ),
            year=year,
            month=month,
            tipo=source_tipo,
            clave=source_key,
        )

    return result_df.reset_index(drop=True)


def _prepare_balance_fisico_mwh_correction_lookup_dataframe(
    df: pd.DataFrame,
) -> pd.DataFrame:
    key_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_KEY_COLUMN
    medida3_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_MEDIDA3_COLUMN
    mwh_column = balance_fisico_ingestion.BALANCE_FISICO_MWH_CORRECTION_MWH_COLUMN

    _validate_required_columns(
        df,
        required_columns=(key_column, medida3_column),
        context="Balance Físico / corrección MWh",
    )

    working_df = df.loc[:, [key_column, medida3_column]].copy()
    working_df[key_column] = working_df[key_column].map(_normalize_text_value)
    working_df = working_df[working_df[key_column].ne(_EMPTY_TEXT)].copy()

    if working_df.empty:
        return pd.DataFrame(columns=[key_column, medida3_column, mwh_column])

    working_df[medida3_column] = _coerce_required_numeric_series(
        working_df[medida3_column],
        column=medida3_column,
        context="Balance Físico / corrección MWh",
    )

    if mwh_column in df.columns:
        working_df[mwh_column] = _coerce_required_numeric_series(
            df.loc[working_df.index, mwh_column],
            column=mwh_column,
            context="Balance Físico / corrección MWh",
        )
    else:
        working_df[mwh_column] = working_df[medida3_column].astype(float) / -1000.0

    working_df = working_df.drop_duplicates(keep="first")

    duplicated_keys = (
        working_df.groupby(key_column, dropna=False, sort=False)
        .filter(lambda group: len(group) > 1)[key_column]
        .drop_duplicates()
        .tolist()
    )

    if duplicated_keys:
        raise VentasSenPipelineDataError(
            "Balance Físico / corrección MWh contiene claves duplicadas "
            "inconsistentes. La corrección se bloquea para evitar reemplazos "
            "ambiguos de energía. "
            f"Columna clave: {key_column!r}. Claves: {tuple(duplicated_keys)}."
        )

    return working_df.reset_index(drop=True)


def _filter_ens_libre_rows_for_alignment(ens_df: pd.DataFrame) -> pd.DataFrame:
    """Replica el filtro `Tipo = LIBRE` para alinear columnas auxiliares del ENS."""
    if schema.ENS_TIPO_COLUMN not in ens_df.columns:
        return ens_df.iloc[0:0].copy().reset_index(drop=True)

    tipo_series = ens_df[schema.ENS_TIPO_COLUMN].map(_normalize_tipo_value)
    return ens_df.loc[tipo_series.eq(_ENS_TIPO_LIBRE)].copy().reset_index(drop=True)


def _seed_punto_conexion_from_ens_if_needed(
    ventas_sen_df: pd.DataFrame,
    ens_libre_df: pd.DataFrame,
) -> pd.DataFrame:
    """Usa `BarraF` como llave temporal para Tablas Conversión si está disponible."""
    result_df = ventas_sen_df.copy(deep=True)

    if result_df.empty:
        return result_df

    if schema.ENS_BARRA_F_COLUMN not in ens_libre_df.columns:
        return result_df

    if len(result_df) != len(ens_libre_df):
        raise VentasSenPipelineDataError(
            "No fue posible alinear las filas libres ENS con la DATA libre "
            "intermedia. Revise el filtro Tipo = LIBRE y el orden de filas."
        )

    current_punto = result_df[schema.SEN_PUNTO_CONEXION_COLUMN].map(_normalize_text_value)
    barra_f = ens_libre_df[schema.ENS_BARRA_F_COLUMN].map(_normalize_text_value)
    empty_mask = current_punto.eq(_EMPTY_TEXT)

    result_df.loc[empty_mask, schema.SEN_PUNTO_CONEXION_COLUMN] = barra_f[empty_mask].to_numpy()

    return result_df


def _apply_tablas_conversion(
    ventas_sen_df: pd.DataFrame,
    *,
    conversion_data,
) -> pd.DataFrame:
    """Aplica cruces de Tablas Conversión sobre filas libres."""
    _validate_required_columns(
        ventas_sen_df,
        required_columns=(
            schema.SEN_PUNTO_CONEXION_COLUMN,
            schema.SEN_CLAVE_COLUMN,
            schema.SEN_REGION_COLUMN,
            schema.SEN_SECTOR_COLUMN,
            schema.SEN_SUBSECTOR_COLUMN,
        ),
        context="DATA libre antes de Tablas Conversión",
    )
    _validate_required_columns(
        conversion_data.barras,
        required_columns=(
            tablas_conversion_ingestion.BARRAS_LOOKUP_KEY_COLUMN,
            tablas_conversion_ingestion.BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
            tablas_conversion_ingestion.BARRAS_LOOKUP_REGION_COLUMN,
        ),
        context="Tablas Conversión / Barras",
    )
    _validate_required_columns(
        conversion_data.clientes_pto_ret,
        required_columns=(
            tablas_conversion_ingestion.CLIENTES_LOOKUP_KEY_COLUMN,
            tablas_conversion_ingestion.CLIENTES_LOOKUP_SECTOR_COLUMN,
            tablas_conversion_ingestion.CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
        ),
        context="Tablas Conversión / CLIENTES_pto_ret",
    )

    result_df = ventas_sen_df.copy(deep=True)

    if result_df.empty:
        return _order_ventas_sen_columns(result_df)

    barras_lookup_df = _prepare_lookup_dataframe(
        conversion_data.barras,
        key_column=tablas_conversion_ingestion.BARRAS_LOOKUP_KEY_COLUMN,
        value_columns=(
            tablas_conversion_ingestion.BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
            tablas_conversion_ingestion.BARRAS_LOOKUP_REGION_COLUMN,
        ),
        context="Tablas Conversión / Barras",
    )
    clientes_lookup_df = _prepare_lookup_dataframe(
        conversion_data.clientes_pto_ret,
        key_column=tablas_conversion_ingestion.CLIENTES_LOOKUP_KEY_COLUMN,
        value_columns=(
            tablas_conversion_ingestion.CLIENTES_LOOKUP_SECTOR_COLUMN,
            tablas_conversion_ingestion.CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
        ),
        context="Tablas Conversión / CLIENTES_pto_ret",
    )

    barras_by_key = barras_lookup_df.set_index(tablas_conversion_ingestion.BARRAS_LOOKUP_KEY_COLUMN)
    clientes_by_key = clientes_lookup_df.set_index(
        tablas_conversion_ingestion.CLIENTES_LOOKUP_KEY_COLUMN
    )

    barra_keys = result_df[schema.SEN_PUNTO_CONEXION_COLUMN].map(_normalize_text_value)
    matched_punto = barra_keys.map(
        barras_by_key[tablas_conversion_ingestion.BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN]
    )
    matched_region = barra_keys.map(
        barras_by_key[tablas_conversion_ingestion.BARRAS_LOOKUP_REGION_COLUMN]
    )

    punto_mask = matched_punto.notna()
    region_mask = matched_region.notna()

    result_df.loc[punto_mask, schema.SEN_PUNTO_CONEXION_COLUMN] = matched_punto[
        punto_mask
    ].to_numpy()
    result_df.loc[region_mask, schema.SEN_REGION_COLUMN] = matched_region[region_mask].to_numpy()

    clave_keys = result_df[schema.SEN_CLAVE_COLUMN].map(_normalize_text_value)
    matched_sector = clave_keys.map(
        clientes_by_key[tablas_conversion_ingestion.CLIENTES_LOOKUP_SECTOR_COLUMN]
    )
    matched_subsector = clave_keys.map(
        clientes_by_key[tablas_conversion_ingestion.CLIENTES_LOOKUP_SUBSECTOR_COLUMN]
    )

    sector_mask = matched_sector.notna()
    subsector_mask = matched_subsector.notna()

    result_df.loc[sector_mask, schema.SEN_SECTOR_COLUMN] = matched_sector[sector_mask].to_numpy()
    result_df.loc[subsector_mask, schema.SEN_SUBSECTOR_COLUMN] = matched_subsector[
        subsector_mask
    ].to_numpy()

    return _order_ventas_sen_columns(result_df)


def _apply_balance_fisico_tipo(
    ventas_sen_df: pd.DataFrame,
    *,
    balance_fisico_df: pd.DataFrame,
    year: int | None = None,
    month: int | None = None,
    pipeline_alerts: list[VentasSenPipelineAlert] | None = None,
    unclassified_free_frames: list[pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """Reemplaza `TIPO = LIBRE` por clasificación final `L` o `L_D`.

    El cruce principal es exacto y sensible a mayúsculas/minúsculas. Si una
    clave libre no cruza de forma exacta, se ejecuta una búsqueda especial
    limitada a esa clave, sin sensibilidad a mayúsculas/minúsculas. Cuando esa
    búsqueda especial resuelve el caso, el pipeline agrega una alerta auditable
    en la hoja `alertas`.

    Esta regla evita normalizar masivamente todas las claves y mantiene visibles
    las discrepancias operacionales entre fuentes.
    """
    balance_key_column = balance_fisico_ingestion.BALANCE_FISICO_LOOKUP_KEY_COLUMN
    balance_tipo_column = balance_fisico_ingestion.BALANCE_FISICO_LOOKUP_TIPO_COLUMN

    _validate_required_columns(
        ventas_sen_df,
        required_columns=(schema.SEN_CLAVE_COLUMN, schema.SEN_TIPO_COLUMN),
        context="DATA libre antes de Balance Físico",
    )
    _validate_required_columns(
        balance_fisico_df,
        required_columns=(balance_key_column, balance_tipo_column),
        context="Balance Físico",
    )

    result_df = ventas_sen_df.copy(deep=True)

    if result_df.empty:
        return _order_ventas_sen_columns(result_df)

    result_df[schema.SEN_TIPO_COLUMN] = result_df[schema.SEN_TIPO_COLUMN].map(_normalize_tipo_value)

    allowed_free_tipos = _get_allowed_free_tipos()
    tipo_series = result_df[schema.SEN_TIPO_COLUMN]
    pending_libre_mask = tipo_series.eq(_ENS_TIPO_LIBRE)
    already_classified_mask = tipo_series.isin(allowed_free_tipos)
    invalid_source_mask = ~(pending_libre_mask | already_classified_mask)

    if invalid_source_mask.any():
        invalid_values = tuple(
            sorted(set(result_df.loc[invalid_source_mask, schema.SEN_TIPO_COLUMN]))
        )
        raise VentasSenPipelineDataError(
            "DATA libre contiene TIPO incompatible antes de Balance Físico. "
            f"Valores: {invalid_values}. Esperado: LIBRE, L o L_D."
        )

    if not pending_libre_mask.any():
        return _order_ventas_sen_columns(result_df)

    lookup_df = _prepare_lookup_dataframe(
        balance_fisico_df,
        key_column=balance_key_column,
        value_columns=(balance_tipo_column,),
        context="Balance Físico",
    )
    lookup_df[balance_tipo_column] = lookup_df[balance_tipo_column].map(_normalize_tipo_value)

    invalid_lookup_mask = ~lookup_df[balance_tipo_column].isin(allowed_free_tipos)

    if invalid_lookup_mask.any():
        invalid_values = tuple(sorted(set(lookup_df.loc[invalid_lookup_mask, balance_tipo_column])))
        raise VentasSenPipelineDataError(
            "Balance Físico contiene clasificaciones no permitidas para libres. "
            f"Valores: {invalid_values}. Permitidos: {tuple(sorted(allowed_free_tipos))}."
        )

    lookup = lookup_df.set_index(balance_key_column)[balance_tipo_column]

    clave_series = result_df[schema.SEN_CLAVE_COLUMN].map(_normalize_text_value)
    mapped_tipo = clave_series.map(lookup)

    missing_exact_mask = pending_libre_mask & mapped_tipo.isna()
    if missing_exact_mask.any():
        mapped_tipo = _apply_balance_fisico_special_key_lookup(
            result_df,
            mapped_tipo=mapped_tipo,
            missing_mask=missing_exact_mask,
            lookup_df=lookup_df,
            balance_key_column=balance_key_column,
            balance_tipo_column=balance_tipo_column,
            year=year,
            month=month,
            pipeline_alerts=pipeline_alerts,
        )

    missing_final_mask = pending_libre_mask & mapped_tipo.isna()
    if missing_final_mask.any():
        _register_unclassified_balance_fisico_tipo_records(
            result_df,
            missing_mask=missing_final_mask,
            year=year,
            month=month,
            pipeline_alerts=pipeline_alerts,
            unclassified_free_frames=unclassified_free_frames,
        )

    classified_pending_mask = pending_libre_mask & ~missing_final_mask
    if classified_pending_mask.any():
        result_df.loc[classified_pending_mask, schema.SEN_TIPO_COLUMN] = (
            mapped_tipo[classified_pending_mask].map(_normalize_tipo_value).to_numpy()
        )

    if missing_final_mask.any():
        result_df = result_df.loc[~missing_final_mask].copy()

    if result_df.empty:
        return _order_ventas_sen_columns(result_df)

    final_invalid_mask = ~result_df[schema.SEN_TIPO_COLUMN].isin(allowed_free_tipos)
    if final_invalid_mask.any():
        invalid_values = tuple(
            sorted(set(result_df.loc[final_invalid_mask, schema.SEN_TIPO_COLUMN]))
        )
        raise VentasSenPipelineDataError(
            "DATA libre contiene TIPO no permitido después de Balance Físico. "
            f"Valores: {invalid_values}."
        )

    return _order_ventas_sen_columns(result_df)


def _register_unclassified_balance_fisico_tipo_records(
    ventas_sen_df: pd.DataFrame,
    *,
    missing_mask: pd.Series,
    year: int | None,
    month: int | None,
    pipeline_alerts: list[VentasSenPipelineAlert] | None,
    unclassified_free_frames: list[pd.DataFrame] | None,
) -> None:
    """Registra filas libres sin clasificación en Balance Físico.

    Estas filas no pueden entrar a DATA oficial porque no tienen `TIPO` final
    `L` o `L_D`. Se conservan completas en una hoja auxiliar con `TIPO` vacío
    para revisión/corrección manual de la fuente, y se reportan en `alertas`.
    """
    missing_df = ventas_sen_df.loc[missing_mask].copy()

    if missing_df.empty:
        return

    for row_index, row in missing_df.iterrows():
        clave = _normalize_text_value(row.get(schema.SEN_CLAVE_COLUMN, _EMPTY_TEXT))
        cliente2 = _normalize_text_value(row.get(schema.SEN_CLIENTE2_COLUMN, _EMPTY_TEXT))
        energia2 = row.get(schema.SEN_ENERGIA2_COLUMN, _EMPTY_TEXT)
        retiro = row.get(schema.SEN_RETIRO_COLUMN, _EMPTY_TEXT)

        _append_pipeline_alert(
            pipeline_alerts,
            severity=SEVERITY_WARNING,
            code=_BALANCE_FISICO_TIPO_NOT_FOUND_ALERT_CODE,
            message=(
                "Cliente libre del ENS no tiene clasificación L/L_D en Balance "
                "Físico. El registro no se incorpora a DATA oficial y queda "
                f"disponible para revisión en la hoja "
                f"{_UNCLASSIFIED_FREE_BALANCE_FISICO_SHEET_NAME!r}, con TIPO vacío."
            ),
            row_index=row_index,
            column=schema.SEN_TIPO_COLUMN,
            value=(
                f"Clave={clave} | CLIENTE2={cliente2} | "
                f"ENERGIA2={energia2} | RETIRO={retiro} | "
                "Motivo=sin match de TIPO L/L_D en Balance Físico"
            ),
            year=year,
            month=month,
            tipo=_ENS_TIPO_LIBRE,
            clave=clave,
        )

    if unclassified_free_frames is None:
        return

    missing_df[schema.SEN_TIPO_COLUMN] = _EMPTY_TEXT
    unclassified_free_frames.append(_order_ventas_sen_columns(missing_df))


def _apply_formato_clientes_contratos_dx_id_pc(
    ventas_sen_df: pd.DataFrame,
    *,
    formato_clientes_contratos_dx_df: pd.DataFrame,
) -> pd.DataFrame:
    """Completa ID_PC desde Formato Clientes Contratos Dx."""
    _validate_required_columns(
        ventas_sen_df,
        required_columns=(schema.SEN_CLAVE_COLUMN, schema.SEN_ID_PC_COLUMN),
        context="DATA libre antes de Formato Clientes Contratos Dx",
    )
    _validate_required_columns(
        formato_clientes_contratos_dx_df,
        required_columns=(
            formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
            formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
        ),
        context="Formato Clientes Contratos Dx",
    )

    result_df = ventas_sen_df.copy(deep=True)

    if result_df.empty:
        return _order_ventas_sen_columns(result_df)

    lookup_df = _prepare_lookup_dataframe(
        formato_clientes_contratos_dx_df,
        key_column=(
            formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN
        ),
        value_columns=(
            formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
        ),
        context="Formato Clientes Contratos Dx",
    )
    lookup = lookup_df.set_index(
        formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN
    )[formato_clientes_contratos_dx_ingestion.FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN]

    clave_series = result_df[schema.SEN_CLAVE_COLUMN].map(_normalize_text_value)
    mapped_id_pc = clave_series.map(lookup)

    result_df[schema.SEN_ID_PC_COLUMN] = mapped_id_pc.fillna(_EMPTY_TEXT)

    return _order_ventas_sen_columns(result_df)


def _prepare_lookup_dataframe(
    df: pd.DataFrame,
    *,
    key_column: str,
    value_columns: tuple[str, ...],
    context: str,
) -> pd.DataFrame:
    required_columns = (key_column, *value_columns)
    prepared_df = df.loc[:, list(required_columns)].copy()

    for column in required_columns:
        prepared_df[column] = prepared_df[column].map(_normalize_text_value)

    prepared_df = prepared_df[prepared_df[key_column] != _EMPTY_TEXT]
    prepared_df = prepared_df.drop_duplicates(keep="first")

    duplicated_keys = (
        prepared_df.groupby(key_column, dropna=False, sort=False)
        .filter(lambda group: len(group) > 1)[key_column]
        .drop_duplicates()
        .tolist()
    )

    if duplicated_keys:
        raise VentasSenPipelineDataError(
            f"{context} contiene claves duplicadas inconsistentes. "
            f"Columna clave: {key_column!r}. "
            f"Claves: {tuple(duplicated_keys)}."
        )

    return prepared_df.reset_index(drop=True)


def _apply_balance_fisico_special_key_lookup(
    ventas_sen_df: pd.DataFrame,
    *,
    mapped_tipo: pd.Series,
    missing_mask: pd.Series,
    lookup_df: pd.DataFrame,
    balance_key_column: str,
    balance_tipo_column: str,
    year: int | None,
    month: int | None,
    pipeline_alerts: list[VentasSenPipelineAlert] | None,
) -> pd.Series:
    """Resuelve casos puntuales por llave case-insensitive y registra alerta."""
    resolved_tipo = mapped_tipo.copy()

    missing_keys = ventas_sen_df.loc[missing_mask, schema.SEN_CLAVE_COLUMN].map(
        _normalize_text_value
    )
    target_canonical_keys = frozenset(
        _normalize_special_lookup_key(key) for key in missing_keys if key != _EMPTY_TEXT
    )

    if not target_canonical_keys:
        return resolved_tipo

    special_lookup_df = _build_special_lookup_dataframe(
        lookup_df,
        key_column=balance_key_column,
        value_column=balance_tipo_column,
        target_canonical_keys=target_canonical_keys,
        context="Balance Físico",
    )

    if special_lookup_df.empty:
        return resolved_tipo

    for row_index, source_key in missing_keys.items():
        canonical_key = _normalize_special_lookup_key(source_key)

        if canonical_key not in special_lookup_df.index:
            continue

        matched_row = special_lookup_df.loc[canonical_key]
        matched_key = str(matched_row["_matched_key"])
        matched_tipo = _normalize_tipo_value(matched_row[balance_tipo_column])

        resolved_tipo.loc[row_index] = matched_tipo

        _append_pipeline_alert(
            pipeline_alerts,
            severity=SEVERITY_WARNING,
            code="BALANCE_FISICO_CLAVE_MATCH_CASE_INSENSITIVE",
            message=(
                "Cliente libre clasificado mediante búsqueda especial en Balance "
                "Físico sin sensibilidad a mayúsculas/minúsculas. Revisar si la "
                "clave debe homologarse en las fuentes."
            ),
            row_index=row_index,
            column=schema.SEN_CLAVE_COLUMN,
            value=f"ENS={source_key} | Balance Físico={matched_key} | TIPO={matched_tipo}",
            year=year,
            month=month,
            tipo=matched_tipo,
            clave=source_key,
        )

    return resolved_tipo


def _build_special_lookup_dataframe(
    lookup_df: pd.DataFrame,
    *,
    key_column: str,
    value_column: str,
    target_canonical_keys: frozenset[str],
    context: str,
) -> pd.DataFrame:
    """Construye lookup especial solo para claves faltantes del cruce exacto."""
    working_df = lookup_df.loc[:, [key_column, value_column]].copy()
    working_df[key_column] = working_df[key_column].map(_normalize_text_value)
    working_df[value_column] = working_df[value_column].map(_normalize_tipo_value)
    working_df["_canonical_key"] = working_df[key_column].map(_normalize_special_lookup_key)

    working_df = working_df[
        working_df["_canonical_key"].isin(target_canonical_keys)
        & working_df["_canonical_key"].ne(_EMPTY_TEXT)
    ].copy()

    if working_df.empty:
        return pd.DataFrame(columns=["_canonical_key", "_matched_key", value_column])

    records: list[dict[str, str]] = []
    conflicts: list[str] = []

    for canonical_key, group in working_df.groupby("_canonical_key", sort=False):
        distinct_values = tuple(sorted(set(group[value_column].tolist())))
        original_keys = tuple(group[key_column].drop_duplicates().tolist())

        if len(distinct_values) > 1:
            conflicts.append(
                f"{canonical_key}: originales={original_keys}, valores={distinct_values}"
            )
            continue

        records.append(
            {
                "_canonical_key": canonical_key,
                "_matched_key": original_keys[0],
                value_column: distinct_values[0],
            }
        )

    if conflicts:
        raise VentasSenPipelineDataError(
            f"{context} contiene claves ambiguas para búsqueda especial "
            "case-insensitive. La corrección automática se bloquea porque una "
            "misma clave normalizada tiene más de una clasificación. "
            f"Conflictos: {tuple(conflicts)}."
        )

    if not records:
        return pd.DataFrame(columns=["_canonical_key", "_matched_key", value_column])

    return pd.DataFrame.from_records(records).set_index("_canonical_key")


def _append_pipeline_alert(
    alerts: list[VentasSenPipelineAlert] | None,
    *,
    severity: str,
    code: str,
    message: str,
    row_index: object | None = None,
    column: str | None = None,
    value: object | None = None,
    year: object | None = None,
    month: object | None = None,
    tipo: object | None = None,
    clave: object | None = None,
) -> None:
    if alerts is None:
        return

    alerts.append(
        VentasSenPipelineAlert(
            severity=severity,
            code=code,
            message=message,
            row_index=_normalize_alert_scalar(row_index),
            column=column,
            value=_empty_if_none(value),
            year=_normalize_alert_scalar(year),
            month=_normalize_alert_scalar(month),
            tipo=_normalize_text_value(tipo),
            clave=_normalize_text_value(clave),
        )
    )


def _build_pipeline_alertas_dataframe(
    alerts: list[VentasSenPipelineAlert],
) -> pd.DataFrame:
    if not alerts:
        return pd.DataFrame(columns=list(VENTAS_SEN_ALERT_COLUMNS))

    return pd.DataFrame(
        [alert.to_record() for alert in alerts],
        columns=list(VENTAS_SEN_ALERT_COLUMNS),
    )


def _combine_alertas_dataframes(*dataframes: pd.DataFrame) -> pd.DataFrame:
    normalized_frames: list[pd.DataFrame] = []

    for dataframe in dataframes:
        if dataframe.empty:
            continue

        working_df = dataframe.copy(deep=True)

        for column in VENTAS_SEN_ALERT_COLUMNS:
            if column not in working_df.columns:
                working_df[column] = _EMPTY_TEXT

        normalized_frames.append(working_df.loc[:, list(VENTAS_SEN_ALERT_COLUMNS)])

    if not normalized_frames:
        return pd.DataFrame(columns=list(VENTAS_SEN_ALERT_COLUMNS))

    return pd.concat(normalized_frames, ignore_index=True)


def _normalize_special_lookup_key(value: object) -> str:
    """Normaliza una clave solo para búsqueda especial case-insensitive."""
    text = _normalize_text_value(value)

    if text == _EMPTY_TEXT:
        return _EMPTY_TEXT

    return " ".join(text.split()).casefold()


def _filter_regulated_source_by_month(
    regulated_source_df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> pd.DataFrame:
    _validate_required_columns(
        regulated_source_df,
        required_columns=(
            schema.SEN_YEAR_COLUMN,
            schema.SEN_MONTH_COLUMN,
        ),
        context="ventas reguladas fuente",
    )

    year_series = pd.to_numeric(
        regulated_source_df[schema.SEN_YEAR_COLUMN],
        errors="raise",
    )
    month_series = pd.to_numeric(
        regulated_source_df[schema.SEN_MONTH_COLUMN],
        errors="raise",
    )

    mask = (year_series.astype(int) == year) & (month_series.astype(int) == month)
    return regulated_source_df.loc[mask].copy().reset_index(drop=True)


def _read_ventas_reguladas_source(file_path: Path) -> pd.DataFrame:
    if not file_path.exists():
        raise VentasSenPipelineConfigError(
            f"No existe el archivo de ventas reguladas configurado: {str(file_path)!r}."
        )

    if file_path.suffix.lower() not in {".xlsx", ".xlsm"}:
        raise VentasSenPipelineConfigError(
            "El archivo de ventas reguladas debe ser .xlsx o .xlsm. "
            f"Ruta recibida: {str(file_path)!r}."
        )

    sheet_name = getattr(
        schema,
        "VENTAS_REGULADAS_INPUT_SHEET_NAME",
        "ventas_reguladas",
    )

    try:
        return pd.read_excel(file_path, sheet_name=sheet_name, dtype=object)
    except Exception as exc:
        raise VentasSenPipelineDataError(
            "No fue posible leer el archivo de ventas reguladas. "
            f"Ruta: {str(file_path)!r}. Hoja: {sheet_name!r}."
        ) from exc


def _merge_with_existing_output(
    *,
    output_file: Path,
    generated_df: pd.DataFrame,
    months: tuple[int, ...],
    rebuild: bool,
) -> pd.DataFrame:
    generated_df = _order_ventas_sen_columns(generated_df)

    if not output_file.exists():
        return generated_df

    existing_df = _read_existing_output_data(output_file)
    existing_months = set(
        pd.to_numeric(existing_df[schema.SEN_MONTH_COLUMN], errors="raise").astype(int).tolist()
    )
    target_months = set(months)
    duplicated_months = tuple(sorted(existing_months & target_months))

    if duplicated_months and not rebuild:
        raise VentasSenPipelineDuplicateMonthError(
            "El archivo anual ya contiene meses que se intentan generar. "
            f"Meses duplicados: {duplicated_months}. "
            "Use rebuild=True para reemplazarlos."
        )

    if rebuild:
        existing_df = existing_df[
            ~pd.to_numeric(existing_df[schema.SEN_MONTH_COLUMN], errors="raise")
            .astype(int)
            .isin(target_months)
        ].copy()

    merged_df = _concat_dataframes([existing_df, generated_df])
    merged_df = merged_df.sort_values(
        by=[schema.SEN_MONTH_COLUMN, schema.SEN_TIPO_COLUMN],
        kind="stable",
    )

    return _order_ventas_sen_columns(merged_df)


def _read_existing_output_data(output_file: Path) -> pd.DataFrame:
    sheet_name = schema.VENTAS_SEN_DATA_SHEET_NAME

    try:
        existing_df = pd.read_excel(output_file, sheet_name=sheet_name, dtype=object)
    except Exception as exc:
        raise VentasSenPipelineDataError(
            "No fue posible leer la hoja DATA del archivo anual existente. "
            f"Ruta: {str(output_file)!r}. Hoja: {sheet_name!r}."
        ) from exc

    _validate_required_columns(
        existing_df,
        required_columns=schema.VENTAS_SEN_DATA_COLUMNS,
        context="DATA anual existente",
    )

    return _order_ventas_sen_columns(existing_df)


def _merge_with_existing_unclassified_free_output(
    *,
    output_file: Path,
    generated_df: pd.DataFrame,
    months: tuple[int, ...],
    rebuild: bool,
) -> pd.DataFrame:
    generated_df = _order_ventas_sen_columns(generated_df)

    if not output_file.exists():
        return generated_df

    existing_df = _read_existing_optional_ventas_sen_sheet(
        output_file,
        sheet_name=_UNCLASSIFIED_FREE_BALANCE_FISICO_SHEET_NAME,
    )

    if existing_df.empty:
        return generated_df

    if rebuild:
        existing_df = existing_df[
            ~pd.to_numeric(existing_df[schema.SEN_MONTH_COLUMN], errors="coerce")
            .astype("Int64")
            .isin(set(months))
        ].copy()

    merged_df = _concat_dataframes([existing_df, generated_df])

    if merged_df.empty:
        return _empty_ventas_sen_dataframe()

    merged_df = merged_df.sort_values(
        by=[schema.SEN_MONTH_COLUMN, schema.SEN_CLAVE_COLUMN],
        kind="stable",
    )

    return _order_ventas_sen_columns(merged_df)


def _read_existing_optional_ventas_sen_sheet(
    output_file: Path,
    *,
    sheet_name: str,
) -> pd.DataFrame:
    try:
        existing_df = pd.read_excel(output_file, sheet_name=sheet_name, dtype=object)
    except ValueError:
        return _empty_ventas_sen_dataframe()
    except Exception as exc:
        raise VentasSenPipelineDataError(
            "No fue posible leer una hoja auxiliar del archivo anual existente. "
            f"Ruta: {str(output_file)!r}. Hoja: {sheet_name!r}."
        ) from exc

    for column in schema.VENTAS_SEN_DATA_COLUMNS:
        if column not in existing_df.columns:
            existing_df[column] = _EMPTY_TEXT

    return _order_ventas_sen_columns(existing_df)


def _write_unclassified_free_balance_fisico_sheet(
    output_file: Path,
    unclassified_free_df: pd.DataFrame,
) -> None:
    sheet_df = _order_ventas_sen_columns(unclassified_free_df)

    try:
        with pd.ExcelWriter(
            output_file,
            engine="openpyxl",
            mode="a",
            if_sheet_exists="replace",
        ) as writer:
            sheet_df.to_excel(
                writer,
                sheet_name=_UNCLASSIFIED_FREE_BALANCE_FISICO_SHEET_NAME,
                index=False,
            )
    except Exception as exc:
        raise VentasSenPipelineDataError(
            "No fue posible escribir la hoja auxiliar de clientes libres sin "
            "clasificación en Balance Físico. "
            f"Ruta: {str(output_file)!r}. "
            f"Hoja: {_UNCLASSIFIED_FREE_BALANCE_FISICO_SHEET_NAME!r}."
        ) from exc


def _load_monthly_manifests(
    raw_config: dict[str, Any],
    *,
    year: int,
    default_inputs_dir: Path,
    config_path: Path,
) -> dict[int, VentasSenMonthInputManifest]:
    months_config = _get_nested(raw_config, "months", default={})

    if not isinstance(months_config, dict):
        raise VentasSenPipelineConfigError("La sección [months] debe contener tablas mensuales.")

    manifests: dict[int, VentasSenMonthInputManifest] = {}

    for raw_month_key, month_config in months_config.items():
        if not isinstance(month_config, dict):
            raise VentasSenPipelineConfigError(
                f"La configuración del mes {raw_month_key!r} debe ser una tabla."
            )

        manifest = _build_month_manifest(
            raw_month_key=raw_month_key,
            month_config=month_config,
            year=year,
            default_inputs_dir=default_inputs_dir,
            config_path=config_path,
        )
        manifests[manifest.month] = manifest

    return manifests


def _build_month_manifest(
    *,
    raw_month_key: object,
    month_config: dict[str, Any],
    year: int,
    default_inputs_dir: Path,
    config_path: Path,
) -> VentasSenMonthInputManifest:
    month = _validate_month(month_config.get("month", raw_month_key))
    yymm = _normalize_text_value(month_config.get("yymm", _build_yymm(year, month)))

    if not re.fullmatch(r"\d{4}", yymm):
        raise VentasSenPipelineConfigError(
            f"El yymm configurado para el mes {month:02d} no es válido: {yymm!r}."
        )

    enabled = _normalize_bool(month_config.get("enabled", False), field_name="enabled")
    status = _normalize_text_value(month_config.get("status", "pending_inputs"))

    input_dir_value = month_config.get(
        "input_dir",
        str(default_inputs_dir / f"{month:02d}"),
    )
    input_dir = _resolve_path_value(input_dir_value, config_path=config_path)

    return VentasSenMonthInputManifest(
        month=month,
        yymm=yymm,
        enabled=enabled,
        status=status,
        input_dir=input_dir,
        ens_mercado_libre_file=_resolve_month_input_file(
            month_config,
            input_dir=input_dir,
            key="ens_mercado_libre",
            enabled=enabled,
            context=f"ENS Mercado Libre mes {month:02d}",
        ),
        tablas_conversion_file=_resolve_month_input_file(
            month_config,
            input_dir=input_dir,
            key="tablas_conversion",
            enabled=enabled,
            context=f"Tablas Conversión mes {month:02d}",
        ),
        balance_fisico_file=_resolve_month_input_file(
            month_config,
            input_dir=input_dir,
            key="balance_fisico",
            enabled=enabled,
            context=f"Balance Físico mes {month:02d}",
        ),
        formato_clientes_contratos_dx_file=_resolve_month_input_file(
            month_config,
            input_dir=input_dir,
            key="formato_clientes_contratos_dx",
            enabled=enabled,
            context=f"Formato Clientes Contratos Dx mes {month:02d}",
        ),
    )


def _resolve_month_input_file(
    month_config: dict[str, Any],
    *,
    input_dir: Path,
    key: str,
    enabled: bool,
    context: str,
) -> Path:
    value = month_config.get(key, "")

    if not isinstance(value, str):
        raise VentasSenPipelineConfigError(f"{context}: el campo {key!r} debe ser texto.")

    filename = value.strip()

    if enabled and not filename:
        raise VentasSenPipelineConfigError(f"{context}: el campo {key!r} no puede estar vacío.")

    if not filename:
        return input_dir

    return input_dir / filename


def _get_month_manifest(
    config: VentasSenPipelineConfig,
    month: int,
    *,
    debug: bool,
) -> VentasSenMonthInputManifest:
    try:
        manifest = config.monthly_manifests[month]
    except KeyError as exc:
        raise VentasSenPipelineConfigError(
            f"No existe manifiesto de insumos para el mes {month:02d}."
        ) from exc

    if not manifest.enabled:
        raise VentasSenPipelineConfigError(
            f"El mes {month:02d} no está habilitado en el run-config. Estado: {manifest.status!r}."
        )

    if config.strict_missing_inputs:
        _validate_manifest_files_exist(manifest)

    if debug:
        _print_manifest_debug(
            manifest,
            warn_filename_month_mismatch=config.warn_filename_month_mismatch,
        )

    return manifest


def _validate_manifest_files_exist(manifest: VentasSenMonthInputManifest) -> None:
    files = {
        "ENS Mercado Libre": manifest.ens_mercado_libre_file,
        "Tablas Conversión": manifest.tablas_conversion_file,
        "Balance Físico": manifest.balance_fisico_file,
        "Formato Clientes Contratos Dx": manifest.formato_clientes_contratos_dx_file,
    }

    missing_files = tuple(f"{label}: {path}" for label, path in files.items() if not path.is_file())

    if missing_files:
        raise VentasSenPipelineConfigError(
            "Faltan archivos fuente declarados en el manifiesto mensual. "
            f"Faltantes: {missing_files}."
        )


def _print_manifest_debug(
    manifest: VentasSenMonthInputManifest,
    *,
    warn_filename_month_mismatch: bool,
) -> None:
    files = {
        "ENS Mercado Libre": manifest.ens_mercado_libre_file,
        "Tablas Conversión": manifest.tablas_conversion_file,
        "Balance Físico": manifest.balance_fisico_file,
        "Formato Clientes Contratos Dx": manifest.formato_clientes_contratos_dx_file,
    }

    for label, path in files.items():
        print(f"[Ventas SEN] {manifest.yymm} {label}: {path}")

        if warn_filename_month_mismatch and manifest.yymm not in path.name:
            print(
                "[Ventas SEN][ADVERTENCIA] "
                f"El archivo de {label} para {manifest.yymm} no contiene "
                f"el YYMM en su nombre: {path.name!r}. "
                "Se respeta el manifiesto configurado."
            )


def _load_dictionary_from_config(
    raw_config: dict[str, Any],
    *,
    config_path: Path,
) -> tuple[VentasSenDiccionarioData, pd.DataFrame]:
    dictionary_config = _get_nested(raw_config, "diccionario", default={})

    if not isinstance(dictionary_config, dict):
        raise VentasSenPipelineConfigError("La sección [diccionario] debe ser un objeto TOML.")

    mode = _normalize_text_value(dictionary_config.get("mode", "files")).lower()

    if mode != "files":
        raise VentasSenPipelineConfigError("La sección [diccionario] debe usar mode = 'files'.")

    encoding = _normalize_text_value(dictionary_config.get("encoding", "utf-8-sig"))
    delimiter = _normalize_text_value(dictionary_config.get("delimiter", ";"))

    if not delimiter:
        raise VentasSenPipelineConfigError(
            "El separador configurado en [diccionario] no puede estar vacío."
        )

    entidades_df = _read_dictionary_csv(
        dictionary_config,
        path_key="entidades_path",
        source_column_key="entidades_origen_column",
        target_column_key="entidades_homologado_column",
        default_source_column="origen",
        default_target_column="homologado",
        expected_source_column=DICCIONARIO_ENTIDAD_ORIGEN_COLUMN,
        expected_target_column=DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN,
        encoding=encoding,
        delimiter=delimiter,
        config_path=config_path,
        context="diccionario de entidades",
    )
    clientes_df = _read_dictionary_csv(
        dictionary_config,
        path_key="clientes_path",
        source_column_key="clientes_cliente2_column",
        target_column_key="clientes_cliente_column",
        default_source_column="cliente2",
        default_target_column="cliente",
        expected_source_column=DICCIONARIO_CLIENTE2_ORIGEN_COLUMN,
        expected_target_column=DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN,
        encoding=encoding,
        delimiter=delimiter,
        config_path=config_path,
        context="diccionario de clientes",
    )
    retiro_cero_df = _read_retiro_cero_dictionary(
        dictionary_config,
        encoding=encoding,
        config_path=config_path,
    )

    dictionary_data = build_ventas_sen_diccionario_data(
        entidades_df=entidades_df,
        clientes_df=clientes_df,
        retiro_cero_df=retiro_cero_df,
    )
    publication_df = _build_dictionary_publication_dataframe(
        entidades_df=dictionary_data.entidades,
        clientes_df=dictionary_data.clientes,
        retiro_cero_df=dictionary_data.retiro_cero,
    )

    return dictionary_data, publication_df


def _read_dictionary_csv(
    dictionary_config: dict[str, Any],
    *,
    path_key: str,
    source_column_key: str,
    target_column_key: str,
    default_source_column: str,
    default_target_column: str,
    expected_source_column: str,
    expected_target_column: str,
    encoding: str,
    delimiter: str,
    config_path: Path,
    context: str,
) -> pd.DataFrame:
    file_path = _resolve_required_config_file_path(
        dictionary_config,
        path_key=path_key,
        config_path=config_path,
        context=context,
    )
    source_column = _normalize_text_value(
        dictionary_config.get(source_column_key, default_source_column)
    )
    target_column = _normalize_text_value(
        dictionary_config.get(target_column_key, default_target_column)
    )

    try:
        raw_df = pd.read_csv(
            file_path,
            sep=delimiter,
            encoding=encoding,
            dtype=str,
            keep_default_na=False,
        )
    except Exception as exc:
        raise VentasSenPipelineConfigError(
            f"No fue posible leer {context}: {str(file_path)!r}."
        ) from exc

    raw_df.columns = [str(column).replace("\ufeff", "").strip() for column in raw_df.columns]

    _validate_required_columns(
        raw_df,
        required_columns=(source_column, target_column),
        context=context,
    )

    return pd.DataFrame(
        {
            expected_source_column: raw_df[source_column].map(_normalize_text_value),
            expected_target_column: raw_df[target_column].map(_normalize_text_value),
        }
    )


def _read_retiro_cero_dictionary(
    dictionary_config: dict[str, Any],
    *,
    encoding: str,
    config_path: Path,
) -> pd.DataFrame:
    file_path = _resolve_required_config_file_path(
        dictionary_config,
        path_key="retiro_cero_path",
        config_path=config_path,
        context="diccionario retiro cero",
    )

    try:
        lines = file_path.read_text(encoding=encoding).splitlines()
    except UnicodeDecodeError:
        lines = file_path.read_text(encoding="utf-8").splitlines()
    except Exception as exc:
        raise VentasSenPipelineConfigError(
            f"No fue posible leer diccionario retiro cero: {str(file_path)!r}."
        ) from exc

    values = [
        _normalize_text_value(line)
        for line in lines
        if _normalize_text_value(line) and not _normalize_text_value(line).startswith("#")
    ]

    return pd.DataFrame(
        {
            DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN: values,
        }
    )


def _resolve_required_config_file_path(
    config: dict[str, Any],
    *,
    path_key: str,
    config_path: Path,
    context: str,
) -> Path:
    value = config.get(path_key)

    if not isinstance(value, str) or not value.strip():
        raise VentasSenPipelineConfigError(f"Falta ruta obligatoria para {context}: {path_key!r}.")

    file_path = _resolve_path_value(value, config_path=config_path)

    if not file_path.is_file():
        raise VentasSenPipelineConfigError(
            f"No existe el archivo configurado para {context}: {str(file_path)!r}."
        )

    return file_path


def _build_dictionary_publication_dataframe(
    *,
    entidades_df: pd.DataFrame,
    clientes_df: pd.DataFrame,
    retiro_cero_df: pd.DataFrame,
) -> pd.DataFrame:
    records: list[dict[str, str]] = []

    for _, row in entidades_df.iterrows():
        records.append(
            {
                "bloque": _DICTIONARY_BLOCK_SUMINISTRADOR,
                "origen": row[DICCIONARIO_ENTIDAD_ORIGEN_COLUMN],
                "homologado": row[DICCIONARIO_ENTIDAD_HOMOLOGADO_COLUMN],
                "cliente2": "",
                "cliente": "",
            }
        )

    for _, row in clientes_df.iterrows():
        records.append(
            {
                "bloque": _DICTIONARY_BLOCK_CLIENTES,
                "origen": "",
                "homologado": "",
                "cliente2": row[DICCIONARIO_CLIENTE2_ORIGEN_COLUMN],
                "cliente": row[DICCIONARIO_CLIENTE_HOMOLOGADO_COLUMN],
            }
        )

    for _, row in retiro_cero_df.iterrows():
        records.append(
            {
                "bloque": _DICTIONARY_BLOCK_RETIRO_CERO,
                "origen": "",
                "homologado": "",
                "cliente2": row[DICCIONARIO_RETIRO_CERO_CLIENTE2_COLUMN],
                "cliente": "",
            }
        )

    return pd.DataFrame(
        records,
        columns=["bloque", "origen", "homologado", "cliente2", "cliente"],
    )


def _read_toml_file(config_path: Path) -> dict[str, Any]:
    try:
        with config_path.open("rb") as file:
            data = tomllib.load(file)
    except tomllib.TOMLDecodeError as exc:
        raise VentasSenPipelineConfigError(
            f"No fue posible interpretar el archivo TOML: {str(config_path)!r}."
        ) from exc

    if not isinstance(data, dict):
        raise VentasSenPipelineConfigError("La configuración del pipeline debe ser un objeto TOML.")

    return data


def _resolve_year(raw_config: dict[str, Any], *, config_path: Path) -> int:
    value = _get_nested(
        raw_config,
        "year",
        default=_get_nested(
            raw_config,
            "run.year",
            default=_get_nested(raw_config, "period.year", default=None),
        ),
    )

    if value is None:
        match = re.search(r"20\d{2}", config_path.stem)
        if match is None:
            raise VentasSenPipelineConfigError(
                "No se pudo resolver el año. Defina `year = 2026` en el run-config."
            )
        value = match.group(0)

    try:
        year = int(value)
    except (TypeError, ValueError) as exc:
        raise VentasSenPipelineConfigError(f"El año configurado no es válido: {value!r}.") from exc

    if year < 2000 or year > 2100:
        raise VentasSenPipelineConfigError(
            f"El año configurado está fuera de rango operacional: {year}."
        )

    return year


def _resolve_base_dir(raw_config: dict[str, Any], *, config_path: Path) -> Path:
    value = _get_nested(
        raw_config,
        "paths.base_dir",
        default=_get_nested(
            raw_config,
            "paths.data_dir",
            default=_get_nested(raw_config, "data_dir", default=None),
        ),
    )

    if value is None:
        return config_path.parent.parent.parent.resolve()

    return _resolve_path_value(value, config_path=config_path)


def _resolve_path(
    raw_config: dict[str, Any],
    *,
    candidates: tuple[str, ...],
    default: Path,
    config_path: Path,
) -> Path:
    for candidate in candidates:
        value = _get_nested(raw_config, candidate, default=None)

        if value not in (None, ""):
            return _resolve_path_value(value, config_path=config_path)

    return default.resolve()


def _resolve_path_value(value: object, *, config_path: Path) -> Path:
    if not isinstance(value, str):
        raise VentasSenPipelineConfigError(f"Valor de ruta inválido en configuración: {value!r}.")

    raw_value = value.strip()

    if not raw_value:
        raise VentasSenPipelineConfigError("Una ruta configurada está vacía.")

    raw_path = Path(raw_value)

    if raw_path.is_absolute():
        return raw_path

    return (config_path.parent / raw_path).resolve()


def _normalize_existing_file_path(path: str | Path) -> Path:
    if isinstance(path, Path):
        resolved_path = path
    elif isinstance(path, str):
        if not path.strip():
            raise VentasSenPipelineConfigError("La ruta del run-config no puede estar vacía.")
        resolved_path = Path(path.strip())
    else:
        raise VentasSenPipelineConfigError("La ruta del run-config debe ser str o pathlib.Path.")

    if not resolved_path.exists():
        raise VentasSenPipelineConfigError(
            f"No existe el archivo run-config: {str(resolved_path)!r}."
        )

    if not resolved_path.is_file():
        raise VentasSenPipelineConfigError(
            f"El run-config no corresponde a un archivo: {str(resolved_path)!r}."
        )

    return resolved_path.resolve()


def _get_nested(
    data: dict[str, Any],
    dotted_key: str,
    *,
    default: object,
) -> Any:
    current_value: object = data

    for part in dotted_key.split("."):
        if not isinstance(current_value, dict) or part not in current_value:
            return default

        current_value = current_value[part]

    return current_value


def _resolve_bool_option(
    raw_config: dict[str, Any],
    option_name: str,
    *,
    default: bool,
) -> bool:
    value = _get_nested(raw_config, f"options.{option_name}", default=default)
    return _normalize_bool(value, field_name=f"options.{option_name}")


def _normalize_bool(value: object, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise VentasSenPipelineConfigError(f"El campo {field_name!r} debe ser booleano.")

    return value


def _build_yymm(year: int, month: int) -> str:
    return f"{year % 100:02d}{month:02d}"


def _year_from_yymm(yymm: str) -> int:
    return 2000 + int(str(yymm)[:2])


def _validate_month(month: object) -> int:
    if isinstance(month, bool):
        raise VentasSenPipelineConfigError(f"Mes inválido: {month!r}.")

    try:
        resolved_month = int(month)
    except (TypeError, ValueError) as exc:
        raise VentasSenPipelineConfigError(f"Mes inválido: {month!r}.") from exc

    if resolved_month < 1 or resolved_month > 12:
        raise VentasSenPipelineConfigError(f"Mes fuera del rango 1..12: {resolved_month}.")

    return resolved_month


def _validate_required_columns(
    df: pd.DataFrame,
    *,
    required_columns: tuple[str, ...],
    context: str,
) -> None:
    available_columns = set(df.columns)
    missing_columns = tuple(
        column for column in required_columns if column not in available_columns
    )

    if missing_columns:
        raise VentasSenPipelineDataError(
            f"Faltan columnas requeridas en {context}. Columnas faltantes: {missing_columns}."
        )


def _validate_month_dataframe(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> None:
    _validate_required_columns(
        df,
        required_columns=schema.VENTAS_SEN_DATA_COLUMNS,
        context=f"DATA mes {month:02d}",
    )

    if df.empty:
        raise VentasSenPipelineDataError(f"La DATA del mes {month:02d}-{year} quedó vacía.")

    years = pd.to_numeric(df[schema.SEN_YEAR_COLUMN], errors="raise").astype(int)
    months = pd.to_numeric(df[schema.SEN_MONTH_COLUMN], errors="raise").astype(int)

    if not (years == year).all():
        raise VentasSenPipelineDataError(
            f"La DATA del mes {month:02d} contiene años distintos de {year}."
        )

    if not (months == month).all():
        raise VentasSenPipelineDataError(
            f"La DATA del mes {month:02d} contiene meses distintos de {month}."
        )

    _validate_tipo_values(df)
    _validate_numeric_not_null(df, column=schema.SEN_ENERGIA2_COLUMN)
    _validate_numeric_not_null(df, column=schema.SEN_RETIRO_COLUMN)


def _validate_annual_dataframe(df: pd.DataFrame, *, year: int) -> None:
    _validate_required_columns(
        df,
        required_columns=schema.VENTAS_SEN_DATA_COLUMNS,
        context="DATA anual",
    )

    if df.empty:
        raise VentasSenPipelineDataError("La DATA anual quedó vacía.")

    years = pd.to_numeric(df[schema.SEN_YEAR_COLUMN], errors="raise").astype(int)

    if not (years == year).all():
        raise VentasSenPipelineDataError(f"La DATA anual contiene años distintos de {year}.")

    _validate_tipo_values(df)
    _validate_numeric_not_null(df, column=schema.SEN_ENERGIA2_COLUMN)
    _validate_numeric_not_null(df, column=schema.SEN_RETIRO_COLUMN)


def _validate_tipo_values(df: pd.DataFrame) -> None:
    allowed_tipos = {
        _normalize_tipo_value(schema.TIPO_REGULADO),
        *(_normalize_tipo_value(tipo) for tipo in schema.VENTAS_SEN_TIPOS_LIBRES),
    }
    tipo_series = df[schema.SEN_TIPO_COLUMN].map(_normalize_tipo_value)
    invalid_mask = ~tipo_series.isin(allowed_tipos)

    if invalid_mask.any():
        invalid_values = tuple(sorted(set(tipo_series.loc[invalid_mask])))
        raise VentasSenPipelineDataError(
            f"DATA contiene valores TIPO no permitidos: {invalid_values}."
        )


def _validate_numeric_not_null(df: pd.DataFrame, *, column: str) -> None:
    numeric = pd.to_numeric(df[column], errors="coerce")

    if numeric.isna().any():
        raise VentasSenPipelineDataError(
            f"La columna {column!r} contiene valores nulos o no numéricos."
        )


def _concat_dataframes(dataframes: list[pd.DataFrame]) -> pd.DataFrame:
    non_empty_frames = [df for df in dataframes if not df.empty]

    if not non_empty_frames:
        return _empty_ventas_sen_dataframe()

    return pd.concat(non_empty_frames, ignore_index=True)


def _empty_ventas_sen_dataframe() -> pd.DataFrame:
    return pd.DataFrame(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))


def _order_ventas_sen_columns(df: pd.DataFrame) -> pd.DataFrame:
    return df.reindex(columns=list(schema.VENTAS_SEN_DATA_COLUMNS)).reset_index(drop=True)


def _get_allowed_free_tipos() -> frozenset[str]:
    return frozenset(_normalize_tipo_value(tipo) for tipo in schema.VENTAS_SEN_TIPOS_LIBRES)


def _coerce_required_numeric_series(
    series: pd.Series,
    *,
    column: str,
    context: str,
) -> pd.Series:
    normalized = series.map(_normalize_numeric_source_value)

    try:
        numeric = pd.to_numeric(normalized, errors="raise")
    except (TypeError, ValueError) as exc:
        raise VentasSenPipelineDataError(
            f"No fue posible convertir a número la columna {column!r} en {context}."
        ) from exc

    if numeric.isna().any():
        raise VentasSenPipelineDataError(
            f"La columna {column!r} contiene valores nulos o no numéricos en {context}."
        )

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
        return _EMPTY_TEXT

    return str(value).replace("\ufeff", "").strip()


def _is_null_like(value: object) -> bool:
    if value is None:
        return True

    try:
        is_missing = pd.isna(value)
    except TypeError:
        return False

    if isinstance(is_missing, bool) and is_missing:
        return True

    text = str(value).replace("\ufeff", "").strip().upper()
    return text in schema.VENTAS_SEN_NULL_STRINGS


def _normalize_alert_scalar(value: object | None) -> int | str | None:
    if value is None:
        return None

    if _is_null_like(value):
        return None

    try:
        if isinstance(value, bool):
            return str(value)

        integer_value = int(value)
    except (TypeError, ValueError):
        return str(value)

    if str(value).strip() == str(integer_value):
        return integer_value

    return str(value)


def _empty_if_none(value: object | None) -> object:
    if value is None:
        return _EMPTY_TEXT

    if _is_null_like(value):
        return _EMPTY_TEXT

    return value


__all__ = [
    "VentasSenMonthInputManifest",
    "VentasSenPipelineConfig",
    "VentasSenPipelineConfigError",
    "VentasSenPipelineDataError",
    "VentasSenPipelineDuplicateMonthError",
    "VentasSenPipelineError",
    "VentasSenPipelineMonthResult",
    "VentasSenPipelineAlert",
    "VentasSenPipelineResult",
    "load_ventas_sen_pipeline_config",
    "resolve_month_range",
    "run_from_config",
    "run_pipeline",
    "run_ventas_sen_pipeline",
]
