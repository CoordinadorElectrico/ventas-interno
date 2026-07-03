from __future__ import annotations

import argparse
import sys
import tomllib
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any, Final

import pandas as pd

from ventas_interno.business.homologacion import (
    HomologationDictionaries,
    get_default_homologation_config,
)
from ventas_interno.business.ventar import (
    build_ventar_config_from_mapping,
    get_default_ventar_config,
)
from ventas_interno.outputs.regulados import (
    build_regulados_output_path,
    write_regulados_v01_excel,
)
from ventas_interno.pipelines.flujo_regulados import run_flujo_regulados_mes_v01

DEFAULT_BALANCE_SHEET_NAME: Final[str] = "Asignación DX"
PROGRAM_NAME: Final[str] = "ventas-regulados-v0.1"


@dataclass(frozen=True)
class RunFileConfig:
    """Configuración local cargada desde un archivo TOML de corrida."""

    path: Path
    year: int | None
    output_dir: Path | None
    homologation_config_path: Path | None
    ventar_config_path: Path | None
    sheet_name: str | None
    balances: Mapping[int, Path]
    cumulative: bool | None
    replace_existing_periods: bool | None
    overwrite: bool | None


@dataclass(frozen=True)
class CliConfig:
    """Configuración resuelta para una ejecución CLI de regulados v0.1."""

    year: int
    months: tuple[int, ...]
    balance_paths: Mapping[int, Path]
    output_dir: Path
    homologation_config_path: Path
    ventar_config_path: Path | None
    sheet_name: str
    cumulative: bool
    replace_existing_periods: bool
    overwrite: bool
    rebuild: bool
    debug: bool
    run_config_path: Path | None


class CliReguladosError(RuntimeError):
    """Error operacional controlado del CLI de regulados v0.1."""


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parsea argumentos de línea de comandos."""
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME,
        description=(
            "Ejecuta el flujo regulado v0.1 desde Balance mensual hasta "
            "Excel anual oficial acumulativo."
        ),
    )

    parser.add_argument(
        "--run-config",
        type=Path,
        help=(
            "Archivo TOML local de corrida. Permite declarar año, balances, "
            "salida y configuraciones de negocio una sola vez."
        ),
    )
    parser.add_argument(
        "--year",
        type=int,
        help=(
            "Año operacional a procesar. Ejemplo: 2026. Opcional si viene definido en --run-config."
        ),
    )
    parser.add_argument(
        "--month",
        type=int,
        help=("Mes operacional único a procesar, entre 1 y 12. Ejemplo: 5."),
    )
    parser.add_argument(
        "--from-month",
        type=int,
        help=(
            "Mes inicial para ejecución por rango. Requiere --to-month y normalmente --run-config."
        ),
    )
    parser.add_argument(
        "--to-month",
        type=int,
        help=(
            "Mes final para ejecución por rango. Requiere --from-month y normalmente --run-config."
        ),
    )
    parser.add_argument(
        "--balance-path",
        type=Path,
        help=(
            "Ruta al Balance mensual definitivo. "
            "Se usa solo para ejecución legacy de un mes sin --run-config."
        ),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help=(
            "Directorio donde se generará/actualizará el Excel anual oficial. "
            "Opcional si viene definido en --run-config."
        ),
    )
    parser.add_argument(
        "--homologation-config",
        type=Path,
        help=(
            "Ruta al TOML de homologación. "
            r"Default: config\homologation.regulados.toml, salvo override en --run-config."
        ),
    )
    parser.add_argument(
        "--ventar-config",
        type=Path,
        help=(
            "Ruta al TOML de reglas VENTAR / Tipo Cálculo. "
            r"Default: config\ventar.regulados.toml si existe, salvo override en --run-config."
        ),
    )
    parser.add_argument(
        "--sheet-name",
        help=(
            'Nombre de hoja del Balance. Default: "Asignación DX", salvo override en --run-config.'
        ),
    )
    parser.add_argument(
        "--no-cumulative",
        action="store_false",
        dest="cumulative",
        default=None,
        help="Desactiva escritura anual acumulativa. En operación normal no se usa.",
    )
    parser.add_argument(
        "--no-replace-existing-periods",
        action="store_false",
        dest="replace_existing_periods",
        default=None,
        help=(
            "Impide reemplazar un periodo ya existente en el archivo anual. "
            "Útil para detectar recálculos accidentales."
        ),
    )
    parser.add_argument(
        "--overwrite",
        action="store_true",
        default=None,
        help=(
            "Permite sobrescribir en modo no acumulativo. En modo acumulativo "
            "la actualización del archivo anual se controla por periodo."
        ),
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help=(
            "Elimina el Excel anual oficial antes de ejecutar. "
            "Útil para reconstruir enero a mes vigente desde cero."
        ),
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Imprime traceback completo ante errores operacionales.",
    )

    return parser.parse_args(argv)


def load_run_config(path: Path) -> RunFileConfig:
    """Carga un archivo TOML local de corrida.

    Ejemplo esperado:

        year = 2026
        output_dir = "C:/Trabajo/ventas-interno-data/outputs/2026"
        homologation_config = "C:/Trabajo/ventas-interno/config/homologation.regulados.toml"
        ventar_config = "C:/Trabajo/ventas-interno/config/ventar.regulados.toml"

        [balances]
        1 = "C:/Trabajo/ventas-interno-data/inputs/2026/01/Balance_2601D.xlsm"
        2 = "C:/Trabajo/ventas-interno-data/inputs/2026/02/Balance_2602D.xlsm"
    """
    config_path = _normalize_path(path)

    if not config_path.exists():
        raise FileNotFoundError(f"No existe el archivo de corrida: {config_path}")

    if not config_path.is_file():
        raise CliReguladosError(
            f"La ruta de configuración de corrida no es un archivo: {config_path}"
        )

    with config_path.open("rb") as file:
        raw = tomllib.load(file)

    base_dir = config_path.parent

    year = _optional_int(raw, "year", source=config_path)
    output_dir = _optional_path_from_config(
        raw,
        "output_dir",
        base_dir=base_dir,
        source=config_path,
    )
    homologation_config_path = _optional_path_from_config(
        raw,
        "homologation_config",
        base_dir=base_dir,
        source=config_path,
    )
    ventar_config_path = _optional_path_from_config(
        raw,
        "ventar_config",
        base_dir=base_dir,
        source=config_path,
    )
    sheet_name = _optional_str(raw, "sheet_name", source=config_path)
    balances = _parse_balances_table(
        raw.get("balances", {}),
        base_dir=base_dir,
        source=config_path,
    )

    cumulative = _optional_bool(raw, "cumulative", source=config_path)
    replace_existing_periods = _optional_bool(
        raw,
        "replace_existing_periods",
        source=config_path,
    )
    overwrite = _optional_bool(raw, "overwrite", source=config_path)

    return RunFileConfig(
        path=config_path,
        year=year,
        output_dir=output_dir,
        homologation_config_path=homologation_config_path,
        ventar_config_path=ventar_config_path,
        sheet_name=sheet_name,
        balances=balances,
        cumulative=cumulative,
        replace_existing_periods=replace_existing_periods,
        overwrite=overwrite,
    )


def load_homologation_config(path: Path) -> Any:
    """Carga configuración real de homologación desde TOML.

    Parte desde get_default_homologation_config() para preservar todos los
    defaults del módulo de negocio. Solo reemplaza los diccionarios y los
    overrides explícitos definidos en el TOML.
    """
    with path.open("rb") as file:
        raw = tomllib.load(file)

    try:
        homologation = raw["homologation"]
    except KeyError as exc:
        raise CliReguladosError(
            f"El archivo de homologación no contiene la sección [homologation]. Ruta: {path}"
        ) from exc

    required_dictionary_names = (
        "empresa_by_bloque_regulado",
        "grupo_by_bloque_regulado",
        "suministrador_by_origen",
    )
    missing = [name for name in required_dictionary_names if name not in homologation]
    if missing:
        raise CliReguladosError(
            "El archivo de homologación no contiene todos los diccionarios "
            f"requeridos: {missing}. Ruta: {path}"
        )

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado=homologation["empresa_by_bloque_regulado"],
        grupo_by_bloque_regulado=homologation["grupo_by_bloque_regulado"],
        suministrador_by_origen=homologation["suministrador_by_origen"],
    )

    base_config = get_default_homologation_config()

    optional_overrides: dict[str, Any] = {}
    for field_name in (
        "enabled",
        "strict",
        "case_sensitive",
        "strip_accents",
        "strip_whitespace",
        "normalize_internal_whitespace",
    ):
        if field_name in homologation:
            optional_overrides[field_name] = homologation[field_name]

    return replace(
        base_config,
        dictionaries=dictionaries,
        **optional_overrides,
    )


def load_ventar_config(path: Path) -> Any:
    """Carga configuración VENTAR desde TOML.

    El archivo esperado es `config/ventar.regulados.toml`. La carga parte desde
    `get_default_ventar_config()` y aplica la sección `[ventar]` del TOML.

    Si el TOML define `[[ventar.overrides]]`, esas reglas se agregan a las
    reglas estructurales por defecto cuando `use_default_special_rules = true`.
    """
    with path.open("rb") as file:
        raw = tomllib.load(file)

    return build_ventar_config_from_mapping(
        raw,
        base_config=get_default_ventar_config(),
    )


def run_cli(
    argv: Sequence[str] | None = None,
    *,
    run_pipeline_fn: Callable[..., pd.DataFrame] = run_flujo_regulados_mes_v01,
    write_excel_fn: Callable[..., Path] = write_regulados_v01_excel,
    load_run_config_fn: Callable[[Path], RunFileConfig] = load_run_config,
    load_homologation_config_fn: Callable[[Path], Any] = load_homologation_config,
    load_ventar_config_fn: Callable[[Path], Any] = load_ventar_config,
    get_ventar_config_fn: Callable[[], Any] = get_default_ventar_config,
) -> int:
    """Ejecuta el CLI y retorna código de salida.

    Código 0: ejecución correcta.
    Código 1: error operacional controlado.
    """
    args: argparse.Namespace | None = None

    try:
        args = parse_args(argv)
        config = _build_cli_config(
            args,
            load_run_config_fn=load_run_config_fn,
        )
        _execute(
            config,
            run_pipeline_fn=run_pipeline_fn,
            write_excel_fn=write_excel_fn,
            load_homologation_config_fn=load_homologation_config_fn,
            load_ventar_config_fn=load_ventar_config_fn,
            get_ventar_config_fn=get_ventar_config_fn,
        )
    except Exception as exc:  # noqa: BLE001
        _print_error(exc)

        if args is not None and bool(args.debug):
            print()
            traceback.print_exc()

        return 1

    return 0


def main(argv: Sequence[str] | None = None) -> None:
    """Entry point ejecutable por `python -m ventas_interno.cli.regulados`."""
    raise SystemExit(run_cli(argv))


def _execute(
    config: CliConfig,
    *,
    run_pipeline_fn: Callable[..., pd.DataFrame],
    write_excel_fn: Callable[..., Path],
    load_homologation_config_fn: Callable[[Path], Any],
    load_ventar_config_fn: Callable[[Path], Any],
    get_ventar_config_fn: Callable[[], Any],
) -> None:
    _validate_cli_config(config)

    output_path = build_regulados_output_path(
        config.output_dir,
        year=config.year,
        suffix=".xlsx",
        annual=True,
    )

    _prepare_rebuild_if_requested(
        output_path,
        rebuild=config.rebuild,
    )

    _print_execution_header(config, output_path)

    homologation_config = load_homologation_config_fn(config.homologation_config_path)
    ventar_config = _load_effective_ventar_config(
        config,
        load_ventar_config_fn=load_ventar_config_fn,
        get_ventar_config_fn=get_ventar_config_fn,
    )

    _print_homologation_summary(homologation_config)
    _print_ventar_summary(ventar_config)

    monthly_results: list[pd.DataFrame] = []

    for month in config.months:
        balance_path = config.balance_paths[month]

        _print_month_header(
            year=config.year,
            month=month,
            balance_path=balance_path,
        )

        result = run_pipeline_fn(
            balance_path,
            year=config.year,
            month=month,
            homologation_config=homologation_config,
            ventar_config=ventar_config,
            sheet_name=config.sheet_name,
        )

        _validate_result_dataframe(
            result,
            year=config.year,
            month=month,
        )

        excel_path = write_excel_fn(
            result,
            output_path,
            overwrite=config.overwrite,
            cumulative=config.cumulative,
            replace_existing_periods=config.replace_existing_periods,
            dictionaries=homologation_config,
            include_summary=False,
        )

        if not excel_path.exists():
            raise CliReguladosError(
                f"La ejecución terminó sin generar el Excel esperado: {excel_path}"
            )

        _print_month_result_summary(
            result,
            excel_path,
        )
        monthly_results.append(result)

    _print_final_summary(
        monthly_results,
        output_path,
    )


def _build_cli_config(
    args: argparse.Namespace,
    *,
    load_run_config_fn: Callable[[Path], RunFileConfig],
) -> CliConfig:
    run_file = load_run_config_fn(args.run_config) if args.run_config is not None else None

    year = _resolve_year(args, run_file)
    months = _resolve_months(args, run_file)
    balance_paths = _resolve_balance_paths(args, run_file, months)

    output_dir = _resolve_output_dir(args, run_file)
    homologation_config_path = _resolve_homologation_config_path(args, run_file)
    ventar_config_path = _resolve_ventar_config_path(args, run_file)
    sheet_name = _resolve_sheet_name(args, run_file)

    cumulative = _resolve_bool_option(
        cli_value=args.cumulative,
        run_value=run_file.cumulative if run_file is not None else None,
        default=True,
    )
    replace_existing_periods = _resolve_bool_option(
        cli_value=args.replace_existing_periods,
        run_value=run_file.replace_existing_periods if run_file is not None else None,
        default=True,
    )
    overwrite = _resolve_bool_option(
        cli_value=args.overwrite,
        run_value=run_file.overwrite if run_file is not None else None,
        default=False,
    )

    return CliConfig(
        year=year,
        months=months,
        balance_paths=balance_paths,
        output_dir=output_dir,
        homologation_config_path=homologation_config_path,
        ventar_config_path=ventar_config_path,
        sheet_name=sheet_name,
        cumulative=cumulative,
        replace_existing_periods=replace_existing_periods,
        overwrite=overwrite,
        rebuild=bool(args.rebuild),
        debug=bool(args.debug),
        run_config_path=run_file.path if run_file is not None else None,
    )


def _resolve_year(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> int:
    if args.year is not None:
        return int(args.year)

    if run_file is not None and run_file.year is not None:
        return run_file.year

    raise CliReguladosError("Debes indicar --year o definir year en el archivo --run-config.")


def _resolve_months(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> tuple[int, ...]:
    has_range = args.from_month is not None or args.to_month is not None

    if args.month is not None and has_range:
        raise CliReguladosError(
            "Usa --month para un solo mes o --from-month/--to-month para rango, "
            "pero no ambos modos a la vez."
        )

    if has_range:
        if args.from_month is None or args.to_month is None:
            raise CliReguladosError(
                "Para ejecutar un rango debes indicar ambos argumentos: --from-month y --to-month."
            )

        from_month = int(args.from_month)
        to_month = int(args.to_month)

        _validate_month(from_month)
        _validate_month(to_month)

        if from_month > to_month:
            raise CliReguladosError(
                f"--from-month no puede ser mayor que --to-month: {from_month} > {to_month}."
            )

        return tuple(range(from_month, to_month + 1))

    if args.month is not None:
        month = int(args.month)
        _validate_month(month)
        return (month,)

    if run_file is not None and run_file.balances:
        return tuple(sorted(run_file.balances))

    raise CliReguladosError(
        "Debes indicar --month, --from-month/--to-month, o declarar balances en --run-config."
    )


def _resolve_balance_paths(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
    months: tuple[int, ...],
) -> dict[int, Path]:
    if args.balance_path is not None:
        if len(months) != 1:
            raise CliReguladosError(
                "--balance-path solo se puede usar para una ejecución de un mes. "
                "Para rangos usa --run-config con la tabla [balances]."
            )

        return {months[0]: _normalize_path(args.balance_path)}

    if run_file is None:
        raise CliReguladosError(
            "Sin --run-config debes indicar --balance-path para el mes a procesar."
        )

    missing = [month for month in months if month not in run_file.balances]
    if missing:
        missing_text = ", ".join(f"{month:02d}" for month in missing)
        raise CliReguladosError(
            f"El archivo --run-config no contiene Balance para los meses: {missing_text}."
        )

    return {month: _normalize_path(run_file.balances[month]) for month in months}


def _resolve_output_dir(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> Path:
    if args.output_dir is not None:
        return _normalize_path(args.output_dir)

    if run_file is not None and run_file.output_dir is not None:
        return _normalize_path(run_file.output_dir)

    raise CliReguladosError("Debes indicar --output-dir o definir output_dir en --run-config.")


def _resolve_homologation_config_path(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> Path:
    if args.homologation_config is not None:
        return _normalize_path(args.homologation_config)

    if run_file is not None and run_file.homologation_config_path is not None:
        return _normalize_path(run_file.homologation_config_path)

    return _default_homologation_config_path()


def _resolve_ventar_config_path(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> Path | None:
    if args.ventar_config is not None:
        return _normalize_path(args.ventar_config)

    if run_file is not None and run_file.ventar_config_path is not None:
        return _normalize_path(run_file.ventar_config_path)

    default_path = _default_ventar_config_path()

    if default_path.exists():
        return default_path

    return None


def _resolve_sheet_name(
    args: argparse.Namespace,
    run_file: RunFileConfig | None,
) -> str:
    if args.sheet_name is not None:
        return str(args.sheet_name)

    if run_file is not None and run_file.sheet_name is not None:
        return run_file.sheet_name

    return DEFAULT_BALANCE_SHEET_NAME


def _resolve_bool_option(
    *,
    cli_value: bool | None,
    run_value: bool | None,
    default: bool,
) -> bool:
    if cli_value is not None:
        return bool(cli_value)

    if run_value is not None:
        return bool(run_value)

    return default


def _load_effective_ventar_config(
    config: CliConfig,
    *,
    load_ventar_config_fn: Callable[[Path], Any],
    get_ventar_config_fn: Callable[[], Any],
) -> Any:
    if config.ventar_config_path is None:
        return get_ventar_config_fn()

    return load_ventar_config_fn(config.ventar_config_path)


def _validate_cli_config(config: CliConfig) -> None:
    _validate_year(config.year)

    if not config.months:
        raise CliReguladosError("No hay meses resueltos para ejecutar.")

    for month in config.months:
        _validate_month(month)

    if len(config.months) > 1 and not config.cumulative:
        raise CliReguladosError(
            "La ejecución por rango requiere cumulative=True. "
            "No uses --no-cumulative para correr varios meses."
        )

    if not config.sheet_name.strip():
        raise CliReguladosError("El nombre de hoja del Balance no puede ser vacío.")

    for month in config.months:
        balance_path = config.balance_paths[month]

        if not balance_path.exists():
            raise FileNotFoundError(
                f"No existe el Balance para {config.year}-{month:02d}: {balance_path}"
            )

        if not balance_path.is_file():
            raise CliReguladosError(
                "La ruta del Balance no corresponde a un archivo. "
                f"Periodo {config.year}-{month:02d}: {balance_path}"
            )

    if not config.homologation_config_path.exists():
        raise FileNotFoundError(
            f"No existe el archivo de homologación: {config.homologation_config_path}"
        )

    if not config.homologation_config_path.is_file():
        raise CliReguladosError(
            "La ruta de homologación no corresponde a un archivo: "
            f"{config.homologation_config_path}"
        )

    if config.ventar_config_path is not None:
        if not config.ventar_config_path.exists():
            raise FileNotFoundError(
                f"No existe el archivo de reglas VENTAR: {config.ventar_config_path}"
            )

        if not config.ventar_config_path.is_file():
            raise CliReguladosError(
                f"La ruta de reglas VENTAR no corresponde a un archivo: {config.ventar_config_path}"
            )

    if config.output_dir.exists() and not config.output_dir.is_dir():
        raise CliReguladosError(
            f"La ruta de salida existe, pero no es un directorio: {config.output_dir}"
        )

    config.output_dir.mkdir(parents=True, exist_ok=True)


def _validate_result_dataframe(
    df: pd.DataFrame,
    *,
    year: int,
    month: int,
) -> None:
    if not isinstance(df, pd.DataFrame):
        raise TypeError(
            f"El pipeline debe retornar un pandas.DataFrame. Tipo recibido: {type(df).__name__}."
        )

    if df.empty:
        raise CliReguladosError(f"El pipeline retornó un DataFrame vacío para {year}-{month:02d}.")

    required_columns = (
        "year",
        "month",
        "empresa",
        "grupo_empresas",
        "bloque_regulado",
        "suministrador_origen",
        "suministrador",
        "tipo_calculo",
        "ventar_mwh",
    )
    missing = [column for column in required_columns if column not in df.columns]

    if missing:
        raise CliReguladosError(
            f"El resultado del pipeline no contiene columnas mínimas requeridas: {missing}"
        )

    result_years = {int(value) for value in df["year"].dropna().unique()}
    result_months = {int(value) for value in df["month"].dropna().unique()}

    if result_years != {year}:
        raise CliReguladosError(
            f"El pipeline retornó años inesperados para {year}-{month:02d}: {sorted(result_years)}."
        )

    if result_months != {month}:
        raise CliReguladosError(
            f"El pipeline retornó meses inesperados para {year}-{month:02d}: "
            f"{sorted(result_months)}."
        )


def _prepare_rebuild_if_requested(
    output_path: Path,
    *,
    rebuild: bool,
) -> None:
    if not rebuild:
        return

    if not output_path.exists():
        return

    if output_path.is_dir():
        raise IsADirectoryError(
            f"No se puede reconstruir porque la ruta es un directorio: {output_path}"
        )

    output_path.unlink()


def _print_execution_header(config: CliConfig, output_path: Path) -> None:
    _print_section("VENTAS REGULADAS V0.1")

    months_text = ", ".join(f"{month:02d}" for month in config.months)

    print(f"Año: {config.year}")
    print(f"Meses: {months_text}")
    print(f"Config corrida: {config.run_config_path or 'no usada'}")
    print(f"Hoja Balance: {config.sheet_name}")
    print(f"Config homologación: {config.homologation_config_path}")
    print(f"Config VENTAR: {config.ventar_config_path or 'default interno'}")
    print(f"Directorio salida: {config.output_dir}")
    print(f"Excel anual oficial: {output_path}")
    print(f"Acumulativo: {config.cumulative}")
    print(f"Reemplaza periodo existente: {config.replace_existing_periods}")
    print(f"Reconstruye archivo anual: {config.rebuild}")


def _print_month_header(
    *,
    year: int,
    month: int,
    balance_path: Path,
) -> None:
    _print_section(f"PERIODO {year}-{month:02d}")
    print(f"Balance: {balance_path}")


def _print_homologation_summary(homologation_config: Any) -> None:
    dictionaries = getattr(homologation_config, "dictionaries", None)

    _print_section("DICCIONARIOS")

    if dictionaries is None:
        print("No se pudo obtener resumen de diccionarios desde la configuración.")
        return

    for attribute_name in (
        "empresa_by_bloque_regulado",
        "grupo_by_bloque_regulado",
        "suministrador_by_origen",
    ):
        mapping = getattr(dictionaries, attribute_name, None)

        if mapping is None:
            print(f"{attribute_name}: no disponible")
        else:
            print(f"{attribute_name}: {len(mapping):,}")


def _print_ventar_summary(ventar_config: Any) -> None:
    _print_section("REGLAS VENTAR")

    default_tipo_calculo = getattr(ventar_config, "default_tipo_calculo", None)
    standard_source_column = getattr(ventar_config, "standard_source_column", None)
    standard_divisor = getattr(ventar_config, "standard_divisor", None)
    special_rules = getattr(ventar_config, "special_rules", ())

    print(f"Tipo cálculo default: {default_tipo_calculo or 'no disponible'}")
    print(f"Columna estándar: {standard_source_column or 'no disponible'}")
    print(f"Divisor estándar: {standard_divisor or 'no disponible'}")

    enabled_rules = [rule for rule in special_rules if bool(getattr(rule, "enabled", False))]

    print(f"Reglas especiales activas: {len(enabled_rules):,}")

    for rule in enabled_rules:
        name = getattr(rule, "name", "sin_nombre")
        tipo_calculo = getattr(rule, "tipo_calculo", "no disponible")
        operation = getattr(rule, "operation", "no disponible")
        priority = getattr(rule, "priority", "no disponible")
        print(f"- {name}: tipo={tipo_calculo}, operación={operation}, prioridad={priority}")


def _print_month_result_summary(
    result: pd.DataFrame,
    excel_path: Path,
) -> None:
    print()
    print(f"Filas procesadas: {len(result):,}")
    print(f"Empresas distintas: {result['empresa'].nunique(dropna=True):,}")
    print(
        f"Suministradores homologados distintos: {result['suministrador'].nunique(dropna=True):,}"
    )
    print(f"VENTAR total [MWh]: {result['ventar_mwh'].sum():,.6f}")

    if "tipo_calculo" in result.columns:
        tipos = result["tipo_calculo"].fillna("NA").astype(str).value_counts().sort_index()
        tipos_text = ", ".join(f"{tipo}={cantidad:,}" for tipo, cantidad in tipos.items())
        print(f"Filas por Tipo Cálculo: {tipos_text}")

    print(f"Excel actualizado: {excel_path}")


def _print_final_summary(
    monthly_results: Sequence[pd.DataFrame],
    output_path: Path,
) -> None:
    _print_section("RESULTADO FINAL")

    if not monthly_results:
        raise CliReguladosError("No hubo resultados mensuales para consolidar.")

    combined = pd.concat(monthly_results, ignore_index=True)

    print(f"Meses ejecutados: {combined['month'].nunique(dropna=True):,}")
    print(f"Filas procesadas total: {len(combined):,}")
    print(f"VENTAR total ejecución [MWh]: {combined['ventar_mwh'].sum():,.6f}")

    if "tipo_calculo" in combined.columns:
        tipos = combined["tipo_calculo"].fillna("NA").astype(str).value_counts().sort_index()
        tipos_text = ", ".join(f"{tipo}={cantidad:,}" for tipo, cantidad in tipos.items())
        print(f"Filas por Tipo Cálculo: {tipos_text}")

    print(f"Excel oficial: {output_path}")

    print()
    print("OK")


def _print_error(exc: Exception) -> None:
    _print_section("ERROR")
    print(f"{type(exc).__name__}: {exc}")


def _print_section(title: str) -> None:
    print()
    print("=" * 80)
    print(title)
    print("=" * 80)


def _optional_int(
    raw: Mapping[str, Any],
    key: str,
    *,
    source: Path,
) -> int | None:
    if key not in raw:
        return None

    value = raw[key]
    if not isinstance(value, int):
        raise CliReguladosError(
            f"`{key}` debe ser int en {source}. Tipo recibido: {type(value).__name__}."
        )

    return value


def _optional_bool(
    raw: Mapping[str, Any],
    key: str,
    *,
    source: Path,
) -> bool | None:
    if key not in raw:
        return None

    value = raw[key]
    if not isinstance(value, bool):
        raise CliReguladosError(
            f"`{key}` debe ser bool en {source}. Tipo recibido: {type(value).__name__}."
        )

    return value


def _optional_str(
    raw: Mapping[str, Any],
    key: str,
    *,
    source: Path,
) -> str | None:
    if key not in raw:
        return None

    value = raw[key]
    if not isinstance(value, str):
        raise CliReguladosError(
            f"`{key}` debe ser str en {source}. Tipo recibido: {type(value).__name__}."
        )

    if not value.strip():
        raise CliReguladosError(f"`{key}` no puede ser vacío en {source}.")

    return value


def _optional_path_from_config(
    raw: Mapping[str, Any],
    key: str,
    *,
    base_dir: Path,
    source: Path,
) -> Path | None:
    if key not in raw:
        return None

    value = raw[key]
    if not isinstance(value, str):
        raise CliReguladosError(
            f"`{key}` debe ser str en {source}. Tipo recibido: {type(value).__name__}."
        )

    if not value.strip():
        raise CliReguladosError(f"`{key}` no puede ser vacío en {source}.")

    return _resolve_path_from_config(
        value,
        base_dir=base_dir,
    )


def _parse_balances_table(
    raw_balances: object,
    *,
    base_dir: Path,
    source: Path,
) -> dict[int, Path]:
    if raw_balances is None:
        return {}

    if not isinstance(raw_balances, Mapping):
        raise CliReguladosError(
            f"`[balances]` debe ser una tabla TOML en {source}. "
            f"Tipo recibido: {type(raw_balances).__name__}."
        )

    balances: dict[int, Path] = {}

    for raw_month, raw_path in raw_balances.items():
        try:
            month = int(raw_month)
        except ValueError as exc:
            raise CliReguladosError(
                f"La llave de [balances] debe ser mes entero 1..12. "
                f"Llave recibida: {raw_month!r}. Archivo: {source}"
            ) from exc

        _validate_month(month)

        if not isinstance(raw_path, str):
            raise CliReguladosError(
                f"El valor de balances.{raw_month} debe ser str en {source}. "
                f"Tipo recibido: {type(raw_path).__name__}."
            )

        if not raw_path.strip():
            raise CliReguladosError(
                f"El valor de balances.{raw_month} no puede ser vacío en {source}."
            )

        balances[month] = _resolve_path_from_config(
            raw_path,
            base_dir=base_dir,
        )

    return balances


def _resolve_path_from_config(
    value: str,
    *,
    base_dir: Path,
) -> Path:
    path = Path(value).expanduser()

    if path.is_absolute():
        return path.resolve(strict=False)

    return (base_dir / path).resolve(strict=False)


def _normalize_path(path: Path) -> Path:
    return Path(path).expanduser().resolve(strict=False)


def _default_homologation_config_path() -> Path:
    return _repo_root() / "config" / "homologation.regulados.toml"


def _default_ventar_config_path() -> Path:
    return _repo_root() / "config" / "ventar.regulados.toml"


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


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


if __name__ == "__main__":
    main(sys.argv[1:])
