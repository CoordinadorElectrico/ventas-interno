from __future__ import annotations

import argparse
import sys
import traceback
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from numbers import Integral
from pathlib import Path

from ventas_interno.ingestion.ventas_reguladas_output import (
    VentasReguladasOutputError,
)
from ventas_interno.outputs.ventas_sen import VentasSenOutputError
from ventas_interno.pipelines.flujo_ventas_sen import (
    VentasSenPipelineError,
    VentasSenPipelineResult,
    load_ventas_sen_pipeline_config,
    run_ventas_sen_pipeline,
)

PROGRAM_NAME = "ventas-sen"


class VentasSenCliError(ValueError):
    """Error base de parámetros CLI para Ventas SEN."""


class VentasSenCliConfigError(VentasSenCliError):
    """Error en archivo de configuración o mezcla de parámetros CLI."""


class VentasSenCliMonthError(VentasSenCliError):
    """Error en selección de meses desde CLI."""


@dataclass(frozen=True, slots=True)
class VentasSenCliPlan:
    """Plan normalizado de ejecución CLI Ventas SEN."""

    run_config_path: Path
    selection_mode: str
    months: tuple[int, ...] | None
    from_month: int | None
    to_month: int | None
    rebuild: bool
    debug: bool
    dry_run: bool


def main(argv: Sequence[str] | None = None) -> int:
    """Punto de entrada CLI para generar o actualizar Ventas_SEN_YYYY.xlsx."""
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        plan = _build_cli_plan(args)

        if plan.dry_run:
            _write_stdout(_format_plan(plan))
            return 0

        results = _execute_plan(plan)
    except (
        FileNotFoundError,
        OSError,
        VentasReguladasOutputError,
        VentasSenCliError,
        VentasSenOutputError,
        VentasSenPipelineError,
    ) as exc:
        _write_error(exc, debug=bool(getattr(args, "debug", False)))
        return 1
    except Exception as exc:
        _write_unhandled_error(exc, debug=bool(getattr(args, "debug", False)))
        return 99

    _write_stdout(_format_results(results))
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROGRAM_NAME,
        description=(
            "Genera o actualiza incrementalmente el archivo anual "
            "Ventas_SEN_YYYY.xlsx usando un run-config TOML con manifiesto "
            "mensual explícito y diccionarios externos."
        ),
    )

    parser.add_argument(
        "--run-config",
        "--config",
        dest="run_config",
        type=Path,
        required=True,
        help=(
            "Ruta al TOML de corrida. Ejemplo: "
            "config\\runs\\ventas_sen_2026.local.toml. "
            "--config se mantiene como alias compatible."
        ),
    )
    parser.add_argument(
        "--month",
        action="append",
        type=int,
        default=None,
        help=(
            "Mes a procesar. Puede repetirse. Ejemplo: "
            "--month 1 --month 2. Cada mes debe estar habilitado en el manifiesto."
        ),
    )
    parser.add_argument(
        "--from-month",
        type=int,
        default=None,
        help="Mes inicial para procesamiento por rango.",
    )
    parser.add_argument(
        "--to-month",
        type=int,
        default=None,
        help="Mes final para procesamiento por rango.",
    )
    parser.add_argument(
        "--all-months",
        "--all-enabled-months",
        dest="all_months",
        action="store_true",
        help=(
            "Procesa todos los meses habilitados en el manifiesto del run-config. "
            "No procesa meses pending_inputs."
        ),
    )
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help=(
            "Reemplaza en el Excel anual los meses procesados si ya existen. "
            "Sin este flag, falla si intenta duplicar un mes existente."
        ),
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Muestra trazas operacionales y traceback en caso de error.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Valida parámetros y muestra el plan sin ejecutar el pipeline.",
    )

    parser.add_argument("--year", type=int, default=None, help=argparse.SUPPRESS)
    parser.add_argument(
        "--ventas-reguladas-path",
        type=Path,
        default=None,
        help=argparse.SUPPRESS,
    )
    parser.add_argument("--output-path", type=Path, default=None, help=argparse.SUPPRESS)
    parser.add_argument("--no-summaries", action="store_true", help=argparse.SUPPRESS)

    return parser


def _build_cli_plan(args: argparse.Namespace) -> VentasSenCliPlan:
    _reject_legacy_overrides(args)

    run_config_path = _normalize_existing_toml_path(args.run_config)

    has_months = args.month is not None
    has_range = args.from_month is not None or args.to_month is not None
    has_all_months = bool(args.all_months)

    selected_modes = sum((has_months, has_range, has_all_months))

    if selected_modes != 1:
        raise VentasSenCliMonthError(
            "Debes indicar exactamente una forma de selección de meses: "
            "--month, --from-month/--to-month, o --all-months."
        )

    if has_months:
        months = _normalize_months(args.month)
        return VentasSenCliPlan(
            run_config_path=run_config_path,
            selection_mode="months",
            months=months,
            from_month=None,
            to_month=None,
            rebuild=bool(args.rebuild),
            debug=bool(args.debug),
            dry_run=bool(args.dry_run),
        )

    if has_range:
        if args.from_month is None or args.to_month is None:
            raise VentasSenCliMonthError(
                "Para usar rango mensual debes indicar ambos parámetros: --from-month y --to-month."
            )

        from_month = _normalize_single_month(args.from_month)
        to_month = _normalize_single_month(args.to_month)

        if from_month > to_month:
            raise VentasSenCliMonthError(
                "El parámetro --from-month no puede ser mayor que --to-month."
            )

        return VentasSenCliPlan(
            run_config_path=run_config_path,
            selection_mode="range",
            months=None,
            from_month=from_month,
            to_month=to_month,
            rebuild=bool(args.rebuild),
            debug=bool(args.debug),
            dry_run=bool(args.dry_run),
        )

    months = _resolve_enabled_months_from_config(run_config_path)

    return VentasSenCliPlan(
        run_config_path=run_config_path,
        selection_mode="all-months",
        months=months,
        from_month=None,
        to_month=None,
        rebuild=bool(args.rebuild),
        debug=bool(args.debug),
        dry_run=bool(args.dry_run),
    )


def _reject_legacy_overrides(args: argparse.Namespace) -> None:
    legacy_values = {
        "--year": args.year,
        "--ventas-reguladas-path": args.ventas_reguladas_path,
        "--output-path": args.output_path,
        "--no-summaries": args.no_summaries,
    }
    used_legacy_options = tuple(
        option for option, value in legacy_values.items() if value not in (None, False)
    )

    if used_legacy_options:
        raise VentasSenCliConfigError(
            "Ventas SEN v0.2 ya no acepta overrides operacionales directos por CLI. "
            "El año, rutas, manifiesto mensual, diccionarios y resúmenes deben "
            "controlarse desde el run-config TOML. "
            f"Opciones obsoletas recibidas: {used_legacy_options}."
        )


def _execute_plan(plan: VentasSenCliPlan) -> tuple[VentasSenPipelineResult, ...]:
    if plan.selection_mode == "range":
        result = run_ventas_sen_pipeline(
            run_config_path=plan.run_config_path,
            from_month=plan.from_month,
            to_month=plan.to_month,
            rebuild=plan.rebuild,
            debug=plan.debug,
        )
        return (result,)

    if plan.months is None:
        raise VentasSenCliMonthError("Plan CLI inválido: selección mensual explícita no resuelta.")

    results: list[VentasSenPipelineResult] = []

    for month in plan.months:
        results.append(
            run_ventas_sen_pipeline(
                run_config_path=plan.run_config_path,
                month=month,
                rebuild=plan.rebuild,
                debug=plan.debug,
            )
        )

    return tuple(results)


def _resolve_enabled_months_from_config(run_config_path: Path) -> tuple[int, ...]:
    config = load_ventas_sen_pipeline_config(run_config_path)

    enabled_months = tuple(
        month for month, manifest in sorted(config.monthly_manifests.items()) if manifest.enabled
    )

    if not enabled_months:
        raise VentasSenCliMonthError(
            "El run-config no tiene meses habilitados en el manifiesto mensual."
        )

    return enabled_months


def _normalize_existing_toml_path(value: object) -> Path:
    if isinstance(value, Path):
        path = value
    elif isinstance(value, str):
        if not value.strip():
            raise VentasSenCliConfigError("La ruta del run-config no puede estar vacía.")
        path = Path(value.strip())
    else:
        raise VentasSenCliConfigError("La ruta del run-config debe ser str o pathlib.Path.")

    if not path.exists():
        raise VentasSenCliConfigError(f"No existe el run-config: {str(path)!r}.")

    if not path.is_file():
        raise VentasSenCliConfigError(f"El run-config no corresponde a un archivo: {str(path)!r}.")

    if path.suffix.lower() != ".toml":
        raise VentasSenCliConfigError(
            f"El run-config debe tener extensión .toml. Ruta recibida: {str(path)!r}."
        )

    return path.resolve()


def _normalize_months(months: Iterable[object]) -> tuple[int, ...]:
    normalized_months: list[int] = []

    for month in months:
        normalized_months.append(_normalize_single_month(month))

    return tuple(dict.fromkeys(normalized_months))


def _normalize_single_month(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral):
        raise VentasSenCliMonthError("Los meses deben ser enteros válidos entre 1 y 12.")

    month = int(value)

    if month < 1 or month > 12:
        raise VentasSenCliMonthError("Los meses deben estar en el rango 1..12.")

    return month


def _format_plan(plan: VentasSenCliPlan) -> str:
    lines = [
        "Ventas SEN dry-run.",
        f"Run-config: {plan.run_config_path}",
        f"Modo selección: {plan.selection_mode}",
        f"Rebuild: {_format_bool(plan.rebuild)}",
        f"Debug: {_format_bool(plan.debug)}",
    ]

    if plan.months is not None:
        lines.append(f"Meses: {_format_months(plan.months)}")
    else:
        lines.append(f"Rango: {plan.from_month}..{plan.to_month}")

    lines.append("")
    return "\n".join(lines)


def _format_results(results: tuple[VentasSenPipelineResult, ...]) -> str:
    if not results:
        return "Ventas SEN finalizado sin ejecuciones.\n"

    lines = [
        "",
        "=" * 80,
        "VENTAS SEN FINALIZADO CORRECTAMENTE",
        "=" * 80,
        "",
    ]

    for index, result in enumerate(results, start=1):
        if len(results) > 1:
            lines.append(f"Ejecución {index}/{len(results)}")

        lines.extend(
            [
                f"Año: {result.year}",
                f"Meses procesados: {_format_months(result.months)}",
                f"Filas totales en archivo anual: {result.total_rows}",
                f"Salida Ventas SEN: {result.output_file}",
            ]
        )

        for month_result in result.month_results:
            lines.append(
                "  "
                f"Mes {month_result.month:02d} ({month_result.yymm}) | "
                f"R={month_result.regulated_rows} | "
                f"L/L_D={month_result.free_rows} | "
                f"Total mes={month_result.total_rows}"
            )

        lines.append("")

    return "\n".join(lines)


def _format_months(months: tuple[int, ...]) -> str:
    if not months:
        return "sin meses"

    return ", ".join(str(month) for month in months)


def _format_bool(value: bool) -> str:
    if value:
        return "sí"

    return "no"


def _write_error(exc: BaseException, *, debug: bool) -> None:
    _write_stderr("")
    _write_stderr("=" * 80)
    _write_stderr("ERROR")
    _write_stderr("=" * 80)
    _write_stderr(f"{type(exc).__name__}: {exc}")

    if debug:
        _write_stderr("")
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)

    _write_stderr("")


def _write_unhandled_error(exc: BaseException, *, debug: bool) -> None:
    _write_stderr("")
    _write_stderr("=" * 80)
    _write_stderr("ERROR NO CONTROLADO")
    _write_stderr("=" * 80)
    _write_stderr(f"{type(exc).__name__}: {exc}")

    if debug:
        _write_stderr("")
        traceback.print_exception(type(exc), exc, exc.__traceback__, file=sys.stderr)

    _write_stderr("")


def _write_stdout(message: str) -> None:
    sys.stdout.write(message)


def _write_stderr(message: str) -> None:
    sys.stderr.write(f"{message}\n")


if __name__ == "__main__":
    raise SystemExit(main())
