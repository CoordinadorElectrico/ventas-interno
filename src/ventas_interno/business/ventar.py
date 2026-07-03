"""
Reglas de cálculo VENTAR para ventas reguladas.

Este módulo pertenece a la capa BUSINESS de v0.1.

Responsabilidad:
    - Recibir un DataFrame normalizado, típicamente `stg_regulados`.
    - Calcular `ventar_mwh`.
    - Asignar `tipo_calculo`.
    - Aplicar reglas especiales configurables, como empresa cero y Mataquito.
    - Preservar columnas de entrada y trazabilidad.

Fuera de alcance:
    - No lee Excel.
    - No normaliza columnas crudas.
    - No homologa empresa.
    - No homologa grupo de empresas.
    - No homologa suministrador.
    - No genera salida Excel.
    - No compara contra "Ventas Reguladas.xlsx".
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import Final, Literal

import pandas as pd

DEFAULT_STANDARD_SOURCE_COLUMN: Final[str] = "kwh_punto_suministro"
DEFAULT_SPECIAL_SOURCE_COLUMN: Final[str] = "fisico_kwh"
DEFAULT_OUTPUT_COLUMN: Final[str] = "ventar_mwh"
DEFAULT_TIPO_CALCULO_COLUMN: Final[str] = "tipo_calculo"
DEFAULT_TIPO_CALCULO: Final[str] = "C"
DEFAULT_EXCEPTION_TIPO_CALCULO: Final[str] = "R"
DEFAULT_DIVISOR: Final[float] = 1000.0

VENTAR_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (
    DEFAULT_STANDARD_SOURCE_COLUMN,
    DEFAULT_SPECIAL_SOURCE_COLUMN,
)

VENTAR_OUTPUT_COLUMNS: Final[tuple[str, ...]] = (
    DEFAULT_TIPO_CALCULO_COLUMN,
    DEFAULT_OUTPUT_COLUMN,
)

SPECIAL_RULE_OPERATIONS: Final[tuple[str, ...]] = (
    "divide",
    "negative_divide",
    "constant",
)

SpecialRuleOperation = Literal["divide", "negative_divide", "constant"]


class VentarCalculationError(Exception):
    """Error base para problemas de cálculo VENTAR."""


class MissingVentarColumnsError(VentarCalculationError):
    """Error cuando faltan columnas requeridas para calcular VENTAR."""


class VentarNumericConversionError(VentarCalculationError):
    """Error cuando una columna requerida no puede convertirse a numérico."""


class InvalidVentarConfigError(VentarCalculationError):
    """Error cuando la configuración de cálculo VENTAR no es válida."""


class OutputColumnsAlreadyExistError(VentarCalculationError):
    """Error cuando el DataFrame ya contiene columnas de salida VENTAR."""


@dataclass(frozen=True)
class VentarSpecialRule:
    """
    Regla especial configurable para sobrescribir el cálculo VENTAR estándar.

    Attributes:
        name:
            Nombre técnico de la regla.
        enabled:
            Indica si la regla está activa.
        priority:
            Orden de aplicación. Menor número se evalúa primero.
        match_column:
            Columna usada para identificar los registros a los que aplica la regla.
        match_values:
            Valores que activan la regla.
        operation:
            Operación de cálculo. Valores permitidos: `divide`, `negative_divide`,
            `constant`.
        source_column:
            Columna fuente para operaciones `divide` y `negative_divide`.
        divisor:
            Divisor usado en operaciones de conversión kWh a MWh.
        constant_value:
            Valor constante usado en operación `constant`.
        tipo_calculo:
            Valor que se asigna en la columna `tipo_calculo` cuando aplica la regla.
        case_sensitive:
            Si es True, el matching textual distingue mayúsculas y minúsculas.
        strip_match_values:
            Si es True, limpia espacios exteriores antes del matching.
    """

    name: str
    enabled: bool = True
    priority: int = 100
    match_column: str = "empresa"
    match_values: tuple[object, ...] = field(default_factory=tuple)
    operation: SpecialRuleOperation = "divide"
    source_column: str | None = None
    divisor: float = DEFAULT_DIVISOR
    constant_value: float | int | None = None
    tipo_calculo: str = DEFAULT_EXCEPTION_TIPO_CALCULO
    case_sensitive: bool = False
    strip_match_values: bool = True


def _default_special_rules() -> tuple[VentarSpecialRule, ...]:
    """
    Retorna las reglas especiales estándar de v0.1.

    Estas reglas quedan disponibles por configuración, pero solo se aplican si existe
    la columna de match correspondiente en el DataFrame de entrada.
    """
    return (
        VentarSpecialRule(
            name="empresa_cero",
            enabled=True,
            priority=10,
            match_column="empresa",
            match_values=("0", 0),
            operation="constant",
            constant_value=0,
            tipo_calculo=DEFAULT_TIPO_CALCULO,
        ),
        VentarSpecialRule(
            name="mataquito",
            enabled=True,
            priority=20,
            match_column="empresa",
            match_values=("MATAQUITO",),
            operation="negative_divide",
            source_column=DEFAULT_SPECIAL_SOURCE_COLUMN,
            divisor=DEFAULT_DIVISOR,
            tipo_calculo=DEFAULT_EXCEPTION_TIPO_CALCULO,
        ),
    )


@dataclass(frozen=True)
class VentarConfig:
    """
    Configuración para el cálculo VENTAR.

    Attributes:
        enabled:
            Si es False, no se permite calcular VENTAR.
        standard_source_column:
            Columna usada para la regla estándar.
        output_column:
            Columna de salida para VENTAR.
        tipo_calculo_column:
            Columna de salida para el tipo de cálculo.
        default_tipo_calculo:
            Tipo de cálculo por defecto para regla estándar.
        standard_divisor:
            Divisor usado para convertir kWh a MWh.
        special_rules:
            Reglas especiales que sobrescriben la regla estándar cuando aplican.
        allow_overwrite_output_columns:
            Si es False, falla cuando las columnas de salida ya existen.
    """

    enabled: bool = True
    standard_source_column: str = DEFAULT_STANDARD_SOURCE_COLUMN
    output_column: str = DEFAULT_OUTPUT_COLUMN
    tipo_calculo_column: str = DEFAULT_TIPO_CALCULO_COLUMN
    default_tipo_calculo: str = DEFAULT_TIPO_CALCULO
    standard_divisor: float = DEFAULT_DIVISOR
    special_rules: tuple[VentarSpecialRule, ...] = field(default_factory=_default_special_rules)
    allow_overwrite_output_columns: bool = False


def calculate_ventar(
    df: pd.DataFrame,
    config: VentarConfig | None = None,
) -> pd.DataFrame:
    """
    Calcula `ventar_mwh` y `tipo_calculo` para ventas reguladas.

    Args:
        df:
            DataFrame de entrada, normalmente `stg_regulados`.
        config:
            Configuración opcional de reglas VENTAR.

    Returns:
        DataFrame con las columnas originales más:
            - `tipo_calculo`
            - `ventar_mwh`

    Raises:
        VentarCalculationError:
            Si la entrada no es un DataFrame o el cálculo está deshabilitado.
        MissingVentarColumnsError:
            Si faltan columnas requeridas.
        VentarNumericConversionError:
            Si columnas críticas no pueden convertirse a numérico.
        InvalidVentarConfigError:
            Si la configuración no es válida.
        OutputColumnsAlreadyExistError:
            Si las columnas de salida ya existen y no se permite sobrescribir.
    """
    config = config or VentarConfig()

    _validate_dataframe(df)
    _validate_config(config)
    _validate_output_columns(df.columns, config)
    _validate_required_columns(df.columns, config)

    result = df.copy()

    result[config.standard_source_column] = _to_numeric_strict(
        result[config.standard_source_column],
        column_name=config.standard_source_column,
    )

    result[config.tipo_calculo_column] = config.default_tipo_calculo
    result[config.output_column] = result[config.standard_source_column] / config.standard_divisor

    result = _apply_special_rules(result, config)

    return _order_output_columns(result, config)


def get_required_ventar_columns() -> tuple[str, ...]:
    """
    Retorna columnas mínimas requeridas para reglas VENTAR de v0.1.

    Returns:
        Tupla de columnas requeridas.
    """
    return VENTAR_REQUIRED_COLUMNS


def get_ventar_output_columns() -> tuple[str, ...]:
    """
    Retorna columnas agregadas por el cálculo VENTAR.

    Returns:
        Tupla de columnas de salida.
    """
    return VENTAR_OUTPUT_COLUMNS


def get_default_ventar_config() -> VentarConfig:
    """
    Retorna la configuración VENTAR por defecto.

    Returns:
        Configuración por defecto con regla estándar, empresa cero y Mataquito.
    """
    return VentarConfig()


def _validate_dataframe(df: pd.DataFrame) -> None:
    """
    Valida que la entrada sea un DataFrame.

    Args:
        df:
            Objeto recibido.

    Raises:
        VentarCalculationError:
            Si la entrada no es un DataFrame.
    """
    if not isinstance(df, pd.DataFrame):
        raise VentarCalculationError(
            f"calculate_ventar espera un pandas.DataFrame. Tipo recibido: {type(df).__name__}"
        )


def _validate_config(config: VentarConfig) -> None:
    """
    Valida consistencia básica de la configuración.

    Args:
        config:
            Configuración VENTAR.

    Raises:
        InvalidVentarConfigError:
            Si la configuración no es válida.
    """
    if not config.enabled:
        raise InvalidVentarConfigError("El cálculo VENTAR está deshabilitado.")

    if config.standard_divisor == 0:
        raise InvalidVentarConfigError("standard_divisor no puede ser 0.")

    _validate_non_empty_string(config.standard_source_column, "standard_source_column")
    _validate_non_empty_string(config.output_column, "output_column")
    _validate_non_empty_string(config.tipo_calculo_column, "tipo_calculo_column")
    _validate_non_empty_string(config.default_tipo_calculo, "default_tipo_calculo")

    if config.output_column == config.tipo_calculo_column:
        raise InvalidVentarConfigError(
            "output_column y tipo_calculo_column no pueden tener el mismo nombre."
        )

    for rule in config.special_rules:
        _validate_special_rule(rule)


def _validate_special_rule(rule: VentarSpecialRule) -> None:
    """
    Valida una regla especial.

    Args:
        rule:
            Regla especial.

    Raises:
        InvalidVentarConfigError:
            Si la regla especial no es válida.
    """
    if not rule.enabled:
        return

    _validate_non_empty_string(rule.name, "special_rule.name")
    _validate_non_empty_string(rule.match_column, f"{rule.name}.match_column")
    _validate_non_empty_string(rule.tipo_calculo, f"{rule.name}.tipo_calculo")

    if not rule.match_values:
        raise InvalidVentarConfigError(f"La regla especial '{rule.name}' no tiene match_values.")

    if rule.operation not in SPECIAL_RULE_OPERATIONS:
        raise InvalidVentarConfigError(
            f"La regla especial '{rule.name}' tiene operación inválida: "
            f"{rule.operation!r}. Operaciones permitidas: {SPECIAL_RULE_OPERATIONS}"
        )

    if rule.operation in {"divide", "negative_divide"}:
        if not rule.source_column:
            raise InvalidVentarConfigError(
                f"La regla especial '{rule.name}' requiere source_column."
            )

        _validate_non_empty_string(rule.source_column, f"{rule.name}.source_column")

        if rule.divisor == 0:
            raise InvalidVentarConfigError(f"La regla especial '{rule.name}' tiene divisor 0.")

    if rule.operation == "constant" and rule.constant_value is None:
        raise InvalidVentarConfigError(f"La regla especial '{rule.name}' requiere constant_value.")


def _validate_non_empty_string(value: object, field_name: str) -> None:
    """
    Valida que un valor sea string no vacío.

    Args:
        value:
            Valor recibido.
        field_name:
            Nombre del campo para el mensaje de error.

    Raises:
        InvalidVentarConfigError:
            Si el valor no es string no vacío.
    """
    if not isinstance(value, str) or not value.strip():
        raise InvalidVentarConfigError(
            f"El campo de configuración '{field_name}' debe ser texto no vacío."
        )


def _validate_output_columns(columns: Iterable[object], config: VentarConfig) -> None:
    """
    Valida que no existan columnas de salida si no se permite sobrescribir.

    Args:
        columns:
            Columnas presentes.
        config:
            Configuración VENTAR.

    Raises:
        OutputColumnsAlreadyExistError:
            Si las columnas de salida ya existen.
    """
    if config.allow_overwrite_output_columns:
        return

    existing = set(str(column) for column in columns)
    output_columns = {
        config.output_column,
        config.tipo_calculo_column,
    }
    duplicated = sorted(output_columns & existing)

    if duplicated:
        duplicated_text = ", ".join(duplicated)
        raise OutputColumnsAlreadyExistError(
            "El DataFrame ya contiene columnas de salida VENTAR. "
            f"Columnas existentes: {duplicated_text}. "
            "Use allow_overwrite_output_columns=True si desea recalcular."
        )


def _validate_required_columns(columns: Iterable[object], config: VentarConfig) -> None:
    """
    Valida columnas requeridas para cálculo estándar y reglas especiales activas.

    Args:
        columns:
            Columnas presentes.
        config:
            Configuración VENTAR.

    Raises:
        MissingVentarColumnsError:
            Si faltan columnas requeridas.
    """
    existing = set(str(column) for column in columns)
    required = {config.standard_source_column, DEFAULT_SPECIAL_SOURCE_COLUMN}

    for rule in config.special_rules:
        if rule.enabled and rule.source_column:
            required.add(rule.source_column)

    missing = sorted(column for column in required if column not in existing)

    if missing:
        missing_text = ", ".join(missing)
        existing_text = ", ".join(str(column) for column in columns)
        raise MissingVentarColumnsError(
            "Faltan columnas requeridas para calcular VENTAR. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {existing_text}"
        )


def _apply_special_rules(df: pd.DataFrame, config: VentarConfig) -> pd.DataFrame:
    """
    Aplica reglas especiales activas sobre el cálculo estándar.

    Args:
        df:
            DataFrame con cálculo estándar ya aplicado.
        config:
            Configuración VENTAR.

    Returns:
        DataFrame con reglas especiales aplicadas.
    """
    result = df.copy()

    enabled_rules = sorted(
        (rule for rule in config.special_rules if rule.enabled),
        key=lambda rule: rule.priority,
    )

    for rule in enabled_rules:
        if rule.match_column not in result.columns:
            continue

        match_mask = _build_match_mask(result[rule.match_column], rule)

        if not match_mask.any():
            continue

        result = _apply_single_special_rule(result, rule, match_mask, config)

    return result


def _apply_single_special_rule(
    df: pd.DataFrame,
    rule: VentarSpecialRule,
    match_mask: pd.Series,
    config: VentarConfig,
) -> pd.DataFrame:
    """
    Aplica una regla especial sobre las filas que cumplen condición.

    Args:
        df:
            DataFrame de trabajo.
        rule:
            Regla especial.
        match_mask:
            Máscara booleana de filas que cumplen la regla.
        config:
            Configuración VENTAR.

    Returns:
        DataFrame con la regla especial aplicada.
    """
    result = df.copy()

    if rule.operation == "constant":
        result.loc[match_mask, config.output_column] = rule.constant_value
        result.loc[match_mask, config.tipo_calculo_column] = rule.tipo_calculo
        return result

    if not rule.source_column:
        raise InvalidVentarConfigError(f"La regla especial '{rule.name}' requiere source_column.")

    if rule.source_column not in result.columns:
        raise MissingVentarColumnsError(
            f"La regla especial '{rule.name}' requiere la columna "
            f"'{rule.source_column}', pero no está disponible."
        )

    result[rule.source_column] = _to_numeric_strict(
        result[rule.source_column],
        column_name=rule.source_column,
    )

    if rule.operation == "divide":
        result.loc[match_mask, config.output_column] = (
            result.loc[match_mask, rule.source_column] / rule.divisor
        )
    elif rule.operation == "negative_divide":
        result.loc[match_mask, config.output_column] = (
            -result.loc[match_mask, rule.source_column] / rule.divisor
        )
    else:
        raise InvalidVentarConfigError(
            f"La regla especial '{rule.name}' tiene operación no soportada: {rule.operation!r}"
        )

    result.loc[match_mask, config.tipo_calculo_column] = rule.tipo_calculo

    return result


def _build_match_mask(series: pd.Series, rule: VentarSpecialRule) -> pd.Series:
    """
    Construye máscara de aplicación para una regla especial.

    Args:
        series:
            Columna usada para matching.
        rule:
            Regla especial.

    Returns:
        Serie booleana donde True indica que la regla aplica.
    """
    normalized_values = {
        _normalize_match_value(
            value,
            case_sensitive=rule.case_sensitive,
            strip_value=rule.strip_match_values,
        )
        for value in rule.match_values
    }

    normalized_series = series.map(
        lambda value: _normalize_match_value(
            value,
            case_sensitive=rule.case_sensitive,
            strip_value=rule.strip_match_values,
        )
    )

    return normalized_series.isin(normalized_values).fillna(False)


def _normalize_match_value(
    value: object,
    *,
    case_sensitive: bool,
    strip_value: bool,
) -> str | None:
    """
    Normaliza un valor para matching de reglas especiales.

    Args:
        value:
            Valor original.
        case_sensitive:
            Si distingue mayúsculas y minúsculas.
        strip_value:
            Si limpia espacios exteriores.

    Returns:
        Valor normalizado como texto o None si es nulo.
    """
    if pd.isna(value):
        return None

    normalized = str(value)

    if strip_value:
        normalized = normalized.strip()

    if not case_sensitive:
        normalized = normalized.upper()

    return normalized


def _to_numeric_strict(series: pd.Series, column_name: str) -> pd.Series:
    """
    Convierte una serie a numérico, fallando ante valores no convertibles.

    Args:
        series:
            Serie original.
        column_name:
            Nombre de columna para mensajes de error.

    Returns:
        Serie numérica.

    Raises:
        VentarNumericConversionError:
            Si existen valores no nulos no convertibles.
    """
    cleaned = series.map(_prepare_numeric_value)
    converted = pd.to_numeric(cleaned, errors="coerce")

    invalid_mask = cleaned.notna() & converted.isna()

    if invalid_mask.any():
        invalid_rows = _format_invalid_rows(series, invalid_mask)
        raise VentarNumericConversionError(
            f"No fue posible convertir la columna '{column_name}' a numérico. "
            f"Valores inválidos: {invalid_rows}"
        )

    return converted


def _prepare_numeric_value(value: object) -> object:
    """
    Prepara un valor antes de convertirlo a numérico.

    Args:
        value:
            Valor original.

    Returns:
        Valor listo para `pd.to_numeric`.
    """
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
    max_items: int = 10,
) -> str:
    """
    Formatea ejemplos de valores inválidos.

    Args:
        series:
            Serie original.
        invalid_mask:
            Máscara de valores inválidos.
        max_items:
            Máximo de ejemplos a mostrar.

    Returns:
        Texto con índices y valores inválidos.
    """
    invalid_examples = series.loc[invalid_mask].head(max_items)

    formatted = [f"index={index}, value={value!r}" for index, value in invalid_examples.items()]

    total_invalid = int(invalid_mask.sum())

    if total_invalid > max_items:
        formatted.append(f"... {total_invalid - max_items} valores adicionales")

    return "; ".join(formatted)


def _order_output_columns(df: pd.DataFrame, config: VentarConfig) -> pd.DataFrame:
    """
    Ubica columnas de salida VENTAR al final del DataFrame.

    Args:
        df:
            DataFrame calculado.
        config:
            Configuración VENTAR.

    Returns:
        DataFrame con columnas ordenadas.
    """
    output_columns = [
        config.tipo_calculo_column,
        config.output_column,
    ]

    base_columns = [column for column in df.columns if column not in output_columns]

    return df.loc[:, [*base_columns, *output_columns]]
