"""
Reglas de cálculo VENTAR para ventas reguladas.

Este módulo pertenece a la capa BUSINESS de v0.1.

Responsabilidad:
    - Recibir un DataFrame normalizado, típicamente `stg_regulados`.
    - Calcular `ventar_mwh`.
    - Asignar `tipo_calculo`.
    - Aplicar reglas especiales configurables antes de generar salidas.
    - Preservar columnas de entrada y trazabilidad.

Regla estándar:
    - Tipo C.
    - VENTAR = kWh Punto Suministro / 1000.

Reglas especiales:
    - Se aplican por configuración mediante criterios de matching.
    - Pueden aplicar por bloque_regulado, empresa, grupo_empresas,
      suministrador u otra columna disponible en el DataFrame.
    - Pueden sobrescribir el tipo de cálculo y la fórmula usada.

Fuera de alcance:
    - No lee Excel.
    - No lee archivos TOML directamente.
    - No normaliza columnas crudas.
    - No homologa empresa.
    - No homologa grupo de empresas.
    - No homologa suministrador.
    - No genera salida Excel.
    - No compara contra "Ventas Reguladas.xlsx".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Final, Literal

import pandas as pd

DEFAULT_STANDARD_SOURCE_COLUMN: Final[str] = "kwh_punto_suministro"
DEFAULT_SPECIAL_SOURCE_COLUMN: Final[str] = "fisico_kwh"
DEFAULT_OUTPUT_COLUMN: Final[str] = "ventar_mwh"
DEFAULT_TIPO_CALCULO_COLUMN: Final[str] = "tipo_calculo"
DEFAULT_TIPO_CALCULO: Final[str] = "C"
DEFAULT_EXCEPTION_TIPO_CALCULO: Final[str] = "R"
DEFAULT_DIVISOR: Final[float] = 1000.0

VENTAR_TOML_SECTION: Final[str] = "ventar"
VENTAR_OVERRIDES_KEY: Final[str] = "overrides"
VENTAR_USE_DEFAULT_SPECIAL_RULES_KEY: Final[str] = "use_default_special_rules"

VENTAR_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (DEFAULT_STANDARD_SOURCE_COLUMN,)

VENTAR_OUTPUT_COLUMNS: Final[tuple[str, ...]] = (
    DEFAULT_TIPO_CALCULO_COLUMN,
    DEFAULT_OUTPUT_COLUMN,
)

SPECIAL_RULE_OPERATIONS: Final[tuple[str, ...]] = (
    "divide",
    "negative_divide",
    "constant",
)

VENTAR_ALLOWED_TIPO_CALCULO: Final[frozenset[str]] = frozenset(
    {
        DEFAULT_TIPO_CALCULO,
        DEFAULT_EXCEPTION_TIPO_CALCULO,
    }
)

CONVENIENCE_MATCH_KEYS: Final[tuple[str, ...]] = (
    "bloque_regulado",
    "empresa",
    "grupo_empresas",
    "suministrador",
    "suministrador_origen",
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
class VentarMatchCriterion:
    """Criterio de aplicación de una regla especial VENTAR.

    Una regla puede tener uno o varios criterios. Si tiene varios, todos deben
    cumplirse simultáneamente. Esto permite reglas más seguras, por ejemplo:
    empresa = MATAQUITO y bloque_regulado = SUM_MATAQUITO_A.

    Attributes:
        column:
            Columna del DataFrame usada para el matching.
        values:
            Valores que activan el criterio.
        case_sensitive:
            Si es True, distingue mayúsculas y minúsculas.
        strip_match_values:
            Si es True, limpia espacios exteriores antes de comparar.
    """

    column: str
    values: tuple[object, ...]
    case_sensitive: bool = False
    strip_match_values: bool = True


@dataclass(frozen=True)
class VentarSpecialRule:
    """Regla especial configurable para sobrescribir el cálculo VENTAR estándar.

    Attributes:
        name:
            Nombre técnico de la regla.
        enabled:
            Indica si la regla está activa.
        priority:
            Orden de aplicación. Menor número se evalúa primero. Si varias
            reglas aplican sobre una misma fila, la regla evaluada después
            puede sobrescribir el resultado anterior.
        criteria:
            Criterios de matching. Si hay más de uno, aplican con lógica AND.
        operation:
            Operación de cálculo. Valores permitidos: `divide`,
            `negative_divide`, `constant`.
        source_column:
            Columna fuente para operaciones `divide` y `negative_divide`.
        divisor:
            Divisor usado en operaciones de conversión kWh a MWh.
        constant_value:
            Valor constante usado en operación `constant`.
        tipo_calculo:
            Valor que se asigna en la columna `tipo_calculo` cuando aplica
            la regla.
        motivo:
            Descripción operacional/documental de la regla.

    Campos legacy:
        match_column, match_values, case_sensitive, strip_match_values:
            Se mantienen para compatibilidad interna y tests existentes. Para
            reglas nuevas se prefiere `criteria`.
    """

    name: str
    enabled: bool = True
    priority: int = 100
    criteria: tuple[VentarMatchCriterion, ...] = field(default_factory=tuple)
    operation: SpecialRuleOperation = "divide"
    source_column: str | None = None
    divisor: float = DEFAULT_DIVISOR
    constant_value: float | int | None = None
    tipo_calculo: str = DEFAULT_EXCEPTION_TIPO_CALCULO
    motivo: str | None = None

    match_column: str | None = None
    match_values: tuple[object, ...] = field(default_factory=tuple)
    case_sensitive: bool = False
    strip_match_values: bool = True


def _default_special_rules() -> tuple[VentarSpecialRule, ...]:
    """Retorna las reglas estructurales estándar de v0.1.

    Regla base del proceso:
        - todo retiro regulado se calcula como tipo C por defecto;
        - VENTAR = kWh Punto Suministro / 1000.

    Regla estructural mantenida:
        - empresa = 0 => VENTAR = 0.

    No se incluye una regla interna fija para Mataquito. Si algún bloque,
    empresa o periodo requiere cálculo R, debe declararse explícitamente en
    `config/ventar.regulados.toml`.

    Las columnas usadas solo para matching no son obligatorias a nivel global.
    Si la columna `empresa` no está disponible, esta regla se ignora y se
    mantiene el cálculo estándar.
    """
    return (
        VentarSpecialRule(
            name="empresa_cero",
            enabled=True,
            priority=10,
            criteria=(
                VentarMatchCriterion(
                    column="empresa",
                    values=("0", 0),
                ),
            ),
            operation="constant",
            constant_value=0,
            tipo_calculo=DEFAULT_TIPO_CALCULO,
            motivo="Empresa homologada como 0: VENTAR debe quedar en 0.",
            match_column="empresa",
            match_values=("0", 0),
        ),
    )


@dataclass(frozen=True)
class VentarConfig:
    """Configuración para el cálculo VENTAR.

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
    """Calcula `ventar_mwh` y `tipo_calculo` para ventas reguladas.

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
    resolved_config = config or VentarConfig()

    _validate_dataframe(df)
    _validate_config(resolved_config)
    _validate_output_columns(df.columns, resolved_config)
    _validate_required_columns(df.columns, resolved_config)

    result = df.copy(deep=True)

    result[resolved_config.standard_source_column] = _to_numeric_strict(
        result[resolved_config.standard_source_column],
        column_name=resolved_config.standard_source_column,
    )

    result[resolved_config.tipo_calculo_column] = _normalize_tipo_calculo(
        resolved_config.default_tipo_calculo,
        field_name="default_tipo_calculo",
    )
    result[resolved_config.output_column] = (
        result[resolved_config.standard_source_column] / resolved_config.standard_divisor
    )

    result = _apply_special_rules(result, resolved_config)

    return _order_output_columns(result, resolved_config)


def build_ventar_config_from_mapping(
    raw: Mapping[str, Any] | None,
    *,
    base_config: VentarConfig | None = None,
) -> VentarConfig:
    """Construye `VentarConfig` desde un mapping ya cargado.

    Este helper no lee archivos. Está pensado para que el CLI cargue el TOML
    y le entregue el diccionario resultante a la capa business.

    Acepta dos formas:

    1. Mapping completo con sección `ventar`:

        {
            "ventar": {
                "default_tipo_calculo": "C",
                "overrides": [...]
            }
        }

    2. Mapping directo de la sección:

        {
            "default_tipo_calculo": "C",
            "overrides": [...]
        }

    Ejemplo TOML recomendado dentro de la configuración versionada del proceso:

        [ventar]
        default_tipo_calculo = "C"
        use_default_special_rules = true

        [[ventar.overrides]]
        name = "bloque_r_excepcional"
        bloque_regulado = "SUM_MATAQUITO_A"
        tipo_calculo = "R"
        operation = "negative_divide"
        source_column = "fisico_kwh"
        motivo = "Excepción operacional: usar Físico [KWh] con signo inverso"
    """
    config = base_config or VentarConfig()

    if raw is None:
        return config

    section = _extract_ventar_section(raw)

    if section is None:
        return config

    _validate_mapping(section, name=VENTAR_TOML_SECTION)

    simple_overrides = _parse_ventar_simple_overrides(section)

    use_default_special_rules = _optional_bool_from_mapping(
        section,
        VENTAR_USE_DEFAULT_SPECIAL_RULES_KEY,
        default=True,
    )

    rule_base = config.special_rules if use_default_special_rules else ()
    configured_rules = _parse_ventar_override_rules(section, config=config)

    return replace(
        config,
        **simple_overrides,
        special_rules=(
            *rule_base,
            *configured_rules,
        ),
    )


def get_required_ventar_columns(
    config: VentarConfig | None = None,
) -> tuple[str, ...]:
    """Retorna columnas numéricas mínimas requeridas para calcular VENTAR.

    Las columnas de matching de reglas especiales no son obligatorias a nivel
    global. Si no están disponibles, la regla se ignora. Las columnas fuente de
    cálculo sí se incluyen cuando una regla activa las puede usar.
    """
    if config is None:
        return VENTAR_REQUIRED_COLUMNS

    required = _required_columns_for_config(config)
    return tuple(sorted(required))


def get_ventar_output_columns() -> tuple[str, ...]:
    """Retorna columnas agregadas por el cálculo VENTAR."""
    return VENTAR_OUTPUT_COLUMNS


def get_default_ventar_config() -> VentarConfig:
    """Retorna la configuración VENTAR por defecto.

    Incluye:
        - regla estándar C;
        - regla estructural empresa = 0;
        - no incluye excepciones hardcodeadas por empresa o bloque.

    Cualquier excepción, por ejemplo un cálculo R para un bloque específico,
    debe declararse explícitamente en `config/ventar.regulados.toml`.
    """
    return VentarConfig()


def _extract_ventar_section(
    raw: Mapping[str, Any],
) -> Mapping[str, Any] | None:
    if VENTAR_TOML_SECTION in raw:
        section = raw[VENTAR_TOML_SECTION]

        if section is None:
            return None

        _validate_mapping(section, name=VENTAR_TOML_SECTION)
        return section

    if _looks_like_direct_ventar_section(raw):
        return raw

    return None


def _looks_like_direct_ventar_section(raw: Mapping[str, Any]) -> bool:
    known_keys = {
        "enabled",
        "standard_source_column",
        "output_column",
        "tipo_calculo_column",
        "default_tipo_calculo",
        "standard_divisor",
        "allow_overwrite_output_columns",
        VENTAR_USE_DEFAULT_SPECIAL_RULES_KEY,
        VENTAR_OVERRIDES_KEY,
    }

    return bool(known_keys.intersection(raw))


def _parse_ventar_simple_overrides(
    section: Mapping[str, Any],
) -> dict[str, Any]:
    overrides: dict[str, Any] = {}

    bool_fields = (
        "enabled",
        "allow_overwrite_output_columns",
    )
    string_fields = (
        "standard_source_column",
        "output_column",
        "tipo_calculo_column",
        "default_tipo_calculo",
    )
    float_fields = ("standard_divisor",)

    for field_name in bool_fields:
        if field_name in section:
            overrides[field_name] = _require_bool(
                section[field_name],
                field_name=field_name,
            )

    for field_name in string_fields:
        if field_name in section:
            value = _require_non_empty_string(
                section[field_name],
                field_name=field_name,
            )

            if field_name == "default_tipo_calculo":
                value = _normalize_tipo_calculo(
                    value,
                    field_name=field_name,
                )

            overrides[field_name] = value

    for field_name in float_fields:
        if field_name in section:
            overrides[field_name] = _require_positive_number(
                section[field_name],
                field_name=field_name,
            )

    return overrides


def _parse_ventar_override_rules(
    section: Mapping[str, Any],
    *,
    config: VentarConfig,
) -> tuple[VentarSpecialRule, ...]:
    if VENTAR_OVERRIDES_KEY not in section:
        return ()

    raw_rules = section[VENTAR_OVERRIDES_KEY]

    if not isinstance(raw_rules, Sequence) or isinstance(raw_rules, str):
        raise InvalidVentarConfigError(
            f"`{VENTAR_TOML_SECTION}.{VENTAR_OVERRIDES_KEY}` debe ser una lista de reglas."
        )

    rules: list[VentarSpecialRule] = []

    for index, raw_rule in enumerate(raw_rules, start=1):
        _validate_mapping(raw_rule, name=f"ventar.overrides[{index}]")
        rules.append(
            _build_special_rule_from_mapping(
                raw_rule,
                index=index,
                config=config,
            )
        )

    return tuple(rules)


def _build_special_rule_from_mapping(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
    config: VentarConfig,
) -> VentarSpecialRule:
    tipo_calculo = _normalize_tipo_calculo(
        _optional_non_empty_string(
            raw_rule,
            "tipo_calculo",
            default=DEFAULT_EXCEPTION_TIPO_CALCULO,
        ),
        field_name=f"ventar.overrides[{index}].tipo_calculo",
    )

    operation = _optional_operation(
        raw_rule,
        default=_default_operation_for_tipo_calculo(tipo_calculo),
        field_name=f"ventar.overrides[{index}].operation",
    )

    source_column = _optional_source_column_for_rule(
        raw_rule,
        operation=operation,
        config=config,
    )

    name = _optional_non_empty_string(
        raw_rule,
        "name",
        default=_infer_rule_name(raw_rule, index=index),
    )

    enabled = _optional_bool_from_mapping(
        raw_rule,
        "enabled",
        default=True,
    )

    priority = _optional_int_from_mapping(
        raw_rule,
        "priority",
        default=1000 + index,
    )

    divisor = _optional_positive_number_from_mapping(
        raw_rule,
        "divisor",
        default=config.standard_divisor,
    )

    constant_value = _optional_number_from_mapping(
        raw_rule,
        "constant_value",
        default=None,
    )

    motivo = _optional_nullable_string(
        raw_rule,
        "motivo",
    )

    criteria = _parse_rule_criteria(
        raw_rule,
        index=index,
    )

    return VentarSpecialRule(
        name=name,
        enabled=enabled,
        priority=priority,
        criteria=criteria,
        operation=operation,
        source_column=source_column,
        divisor=divisor,
        constant_value=constant_value,
        tipo_calculo=tipo_calculo,
        motivo=motivo,
    )


def _parse_rule_criteria(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
) -> tuple[VentarMatchCriterion, ...]:
    criteria: list[VentarMatchCriterion] = []

    criteria.extend(
        _parse_explicit_criteria(
            raw_rule,
            index=index,
        )
    )

    criteria.extend(
        _parse_generic_match_criterion(
            raw_rule,
            index=index,
        )
    )

    criteria.extend(
        _parse_convenience_criteria(
            raw_rule,
            index=index,
        )
    )

    if not criteria:
        raise InvalidVentarConfigError(
            f"La regla ventar.overrides[{index}] no define criterios de matching. "
            "Usa `bloque_regulado`, `empresa`, `match_column`/`match_values` "
            "o `criteria`."
        )

    return tuple(criteria)


def _parse_explicit_criteria(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
) -> tuple[VentarMatchCriterion, ...]:
    if "criteria" not in raw_rule:
        return ()

    raw_criteria = raw_rule["criteria"]

    if not isinstance(raw_criteria, Sequence) or isinstance(raw_criteria, str):
        raise InvalidVentarConfigError(f"`ventar.overrides[{index}].criteria` debe ser una lista.")

    criteria: list[VentarMatchCriterion] = []

    for criterion_index, raw_criterion in enumerate(raw_criteria, start=1):
        _validate_mapping(
            raw_criterion,
            name=f"ventar.overrides[{index}].criteria[{criterion_index}]",
        )

        column = _optional_non_empty_string(
            raw_criterion,
            "column",
            default="",
        )
        if not column:
            raise InvalidVentarConfigError(
                "Cada criterio explícito debe definir `column`. "
                f"Regla: ventar.overrides[{index}], criterio: {criterion_index}."
            )

        if "values" not in raw_criterion:
            raise InvalidVentarConfigError(
                "Cada criterio explícito debe definir `values`. "
                f"Regla: ventar.overrides[{index}], criterio: {criterion_index}."
            )

        values = _coerce_match_values(
            raw_criterion["values"],
            field_name=(f"ventar.overrides[{index}].criteria[{criterion_index}].values"),
        )

        criteria.append(
            VentarMatchCriterion(
                column=column,
                values=values,
                case_sensitive=_optional_bool_from_mapping(
                    raw_criterion,
                    "case_sensitive",
                    default=False,
                ),
                strip_match_values=_optional_bool_from_mapping(
                    raw_criterion,
                    "strip_match_values",
                    default=True,
                ),
            )
        )

    return tuple(criteria)


def _parse_generic_match_criterion(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
) -> tuple[VentarMatchCriterion, ...]:
    if "match_column" not in raw_rule and "match_values" not in raw_rule:
        return ()

    if "match_column" not in raw_rule or "match_values" not in raw_rule:
        raise InvalidVentarConfigError(
            "Para usar matching genérico debes definir ambos campos: "
            f"`match_column` y `match_values`. Regla: ventar.overrides[{index}]."
        )

    column = _require_non_empty_string(
        raw_rule["match_column"],
        field_name=f"ventar.overrides[{index}].match_column",
    )
    values = _coerce_match_values(
        raw_rule["match_values"],
        field_name=f"ventar.overrides[{index}].match_values",
    )

    return (
        VentarMatchCriterion(
            column=column,
            values=values,
            case_sensitive=_optional_bool_from_mapping(
                raw_rule,
                "case_sensitive",
                default=False,
            ),
            strip_match_values=_optional_bool_from_mapping(
                raw_rule,
                "strip_match_values",
                default=True,
            ),
        ),
    )


def _parse_convenience_criteria(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
) -> tuple[VentarMatchCriterion, ...]:
    criteria: list[VentarMatchCriterion] = []

    for key in CONVENIENCE_MATCH_KEYS:
        if key not in raw_rule:
            continue

        values = _coerce_match_values(
            raw_rule[key],
            field_name=f"ventar.overrides[{index}].{key}",
        )

        criteria.append(
            VentarMatchCriterion(
                column=key,
                values=values,
                case_sensitive=_optional_bool_from_mapping(
                    raw_rule,
                    "case_sensitive",
                    default=False,
                ),
                strip_match_values=_optional_bool_from_mapping(
                    raw_rule,
                    "strip_match_values",
                    default=True,
                ),
            )
        )

    return tuple(criteria)


def _default_operation_for_tipo_calculo(
    tipo_calculo: str,
) -> SpecialRuleOperation:
    if tipo_calculo == DEFAULT_EXCEPTION_TIPO_CALCULO:
        return "negative_divide"

    if tipo_calculo == DEFAULT_TIPO_CALCULO:
        return "divide"

    raise InvalidVentarConfigError(
        f"No existe operación default para tipo_calculo={tipo_calculo!r}."
    )


def _optional_source_column_for_rule(
    raw_rule: Mapping[str, Any],
    *,
    operation: SpecialRuleOperation,
    config: VentarConfig,
) -> str | None:
    if "source_column" in raw_rule:
        return _require_non_empty_string(
            raw_rule["source_column"],
            field_name="source_column",
        )

    if operation == "negative_divide":
        return DEFAULT_SPECIAL_SOURCE_COLUMN

    if operation == "divide":
        return config.standard_source_column

    return None


def _infer_rule_name(
    raw_rule: Mapping[str, Any],
    *,
    index: int,
) -> str:
    for key in CONVENIENCE_MATCH_KEYS:
        if key in raw_rule:
            raw_values = raw_rule[key]

            if isinstance(raw_values, Sequence) and not isinstance(raw_values, str):
                first_value = raw_values[0] if raw_values else "sin_valor"
            else:
                first_value = raw_values

            return f"{key}_{_slugify(first_value)}"

    if "match_column" in raw_rule:
        return f"{raw_rule['match_column']}_{index}"

    return f"override_{index}"


def _slugify(value: object) -> str:
    text = str(value).strip().lower()
    result = []

    for character in text:
        if character.isalnum():
            result.append(character)
        elif character in {" ", "-", "_", ".", "/"}:
            result.append("_")

    normalized = "".join(result).strip("_")

    return normalized or "sin_valor"


def _validate_dataframe(df: pd.DataFrame) -> None:
    if not isinstance(df, pd.DataFrame):
        raise VentarCalculationError(
            f"calculate_ventar espera un pandas.DataFrame. Tipo recibido: {type(df).__name__}"
        )


def _validate_config(config: VentarConfig) -> None:
    if not config.enabled:
        raise InvalidVentarConfigError("El cálculo VENTAR está deshabilitado.")

    if config.standard_divisor <= 0:
        raise InvalidVentarConfigError("standard_divisor debe ser mayor que 0.")

    _validate_non_empty_string(
        config.standard_source_column,
        "standard_source_column",
    )
    _validate_non_empty_string(config.output_column, "output_column")
    _validate_non_empty_string(
        config.tipo_calculo_column,
        "tipo_calculo_column",
    )
    _normalize_tipo_calculo(
        config.default_tipo_calculo,
        field_name="default_tipo_calculo",
    )

    if config.output_column == config.tipo_calculo_column:
        raise InvalidVentarConfigError(
            "output_column y tipo_calculo_column no pueden tener el mismo nombre."
        )

    seen_rule_names: set[str] = set()

    for rule in config.special_rules:
        _validate_special_rule(rule)

        if not rule.enabled:
            continue

        normalized_name = rule.name.strip().upper()
        if normalized_name in seen_rule_names:
            raise InvalidVentarConfigError(
                f"Hay reglas VENTAR activas con nombre duplicado: {rule.name!r}."
            )

        seen_rule_names.add(normalized_name)


def _validate_special_rule(rule: VentarSpecialRule) -> None:
    if not rule.enabled:
        return

    _validate_non_empty_string(rule.name, "special_rule.name")
    _normalize_tipo_calculo(
        rule.tipo_calculo,
        field_name=f"{rule.name}.tipo_calculo",
    )

    criteria = _resolve_rule_criteria(rule)

    if not criteria:
        raise InvalidVentarConfigError(
            f"La regla especial '{rule.name}' no tiene criterios de matching."
        )

    for criterion in criteria:
        _validate_match_criterion(
            criterion,
            rule_name=rule.name,
        )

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

        _validate_non_empty_string(
            rule.source_column,
            f"{rule.name}.source_column",
        )

        if rule.divisor <= 0:
            raise InvalidVentarConfigError(
                f"La regla especial '{rule.name}' tiene divisor 0 o inválido."
            )

    if rule.operation == "constant" and rule.constant_value is None:
        raise InvalidVentarConfigError(f"La regla especial '{rule.name}' requiere constant_value.")


def _validate_match_criterion(
    criterion: VentarMatchCriterion,
    *,
    rule_name: str,
) -> None:
    _validate_non_empty_string(
        criterion.column,
        f"{rule_name}.criterion.column",
    )

    if not criterion.values:
        raise InvalidVentarConfigError(
            f"La regla especial '{rule_name}' tiene un criterio sin valores."
        )


def _validate_non_empty_string(value: object, field_name: str) -> None:
    if not isinstance(value, str) or not value.strip():
        raise InvalidVentarConfigError(
            f"El campo de configuración '{field_name}' debe ser texto no vacío."
        )


def _validate_output_columns(columns: Iterable[object], config: VentarConfig) -> None:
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
    existing = set(str(column) for column in columns)
    required = _required_columns_for_config(config)

    missing = sorted(column for column in required if column not in existing)

    if missing:
        missing_text = ", ".join(missing)
        existing_text = ", ".join(str(column) for column in columns)
        raise MissingVentarColumnsError(
            "Faltan columnas requeridas para calcular VENTAR. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {existing_text}"
        )


def _required_columns_for_config(config: VentarConfig) -> set[str]:
    """Retorna columnas mínimas obligatorias para calcular VENTAR.

    Las columnas usadas solo para matching de reglas especiales no son
    obligatorias a nivel global. Si una regla necesita `empresa`,
    `bloque_regulado` u otra columna de matching y esa columna no está
    disponible, la regla se ignora.

    Las columnas fuente de cálculo sí son obligatorias cuando una regla activa
    puede llegar a usarlas. Por eso `fisico_kwh` solo pasa a ser obligatorio si
    existe una regla activa tipo R o cualquier regla que lo use como
    `source_column`.
    """
    required = {
        config.standard_source_column,
    }

    for rule in config.special_rules:
        if not rule.enabled:
            continue

        if rule.source_column:
            required.add(rule.source_column)

    return required


def _apply_special_rules(df: pd.DataFrame, config: VentarConfig) -> pd.DataFrame:
    result = df.copy(deep=True)

    enabled_rules = sorted(
        (rule for rule in config.special_rules if rule.enabled),
        key=lambda rule: rule.priority,
    )

    for rule in enabled_rules:
        match_mask = _build_rule_match_mask(result, rule)

        if not match_mask.any():
            continue

        result = _apply_single_special_rule(
            result,
            rule,
            match_mask,
            config,
        )

    return result


def _apply_single_special_rule(
    df: pd.DataFrame,
    rule: VentarSpecialRule,
    match_mask: pd.Series,
    config: VentarConfig,
) -> pd.DataFrame:
    result = df.copy(deep=True)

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


def _build_rule_match_mask(
    df: pd.DataFrame,
    rule: VentarSpecialRule,
) -> pd.Series:
    criteria = _resolve_rule_criteria(rule)

    if not criteria:
        raise InvalidVentarConfigError(
            f"La regla especial '{rule.name}' no tiene criterios de matching."
        )

    mask = pd.Series(True, index=df.index)

    for criterion in criteria:
        if criterion.column not in df.columns:
            return pd.Series(False, index=df.index)

        criterion_mask = _build_criterion_match_mask(
            df[criterion.column],
            criterion,
        )
        mask = mask & criterion_mask

    return mask.fillna(False)


def _build_criterion_match_mask(
    series: pd.Series,
    criterion: VentarMatchCriterion,
) -> pd.Series:
    normalized_values = {
        _normalize_match_value(
            value,
            case_sensitive=criterion.case_sensitive,
            strip_value=criterion.strip_match_values,
        )
        for value in criterion.values
    }

    normalized_series = series.map(
        lambda value: _normalize_match_value(
            value,
            case_sensitive=criterion.case_sensitive,
            strip_value=criterion.strip_match_values,
        )
    )

    return normalized_series.isin(normalized_values).fillna(False)


def _resolve_rule_criteria(
    rule: VentarSpecialRule,
) -> tuple[VentarMatchCriterion, ...]:
    if rule.criteria:
        return rule.criteria

    if rule.match_column and rule.match_values:
        return (
            VentarMatchCriterion(
                column=rule.match_column,
                values=rule.match_values,
                case_sensitive=rule.case_sensitive,
                strip_match_values=rule.strip_match_values,
            ),
        )

    return ()


def _normalize_match_value(
    value: object,
    *,
    case_sensitive: bool,
    strip_value: bool,
) -> str | None:
    if pd.isna(value):
        return None

    normalized = str(value)

    if strip_value:
        normalized = normalized.strip()

    if not case_sensitive:
        normalized = normalized.upper()

    return normalized


def _to_numeric_strict(series: pd.Series, column_name: str) -> pd.Series:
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
    invalid_examples = series.loc[invalid_mask].head(max_items)

    formatted = [f"index={index}, value={value!r}" for index, value in invalid_examples.items()]

    total_invalid = int(invalid_mask.sum())

    if total_invalid > max_items:
        formatted.append(f"... {total_invalid - max_items} valores adicionales")

    return "; ".join(formatted)


def _order_output_columns(df: pd.DataFrame, config: VentarConfig) -> pd.DataFrame:
    output_columns = [
        config.tipo_calculo_column,
        config.output_column,
    ]

    base_columns = [column for column in df.columns if column not in output_columns]

    return df.loc[:, [*base_columns, *output_columns]]


def _validate_mapping(value: object, *, name: str) -> None:
    if not isinstance(value, Mapping):
        raise InvalidVentarConfigError(
            f"`{name}` debe ser un mapping. Tipo recibido: {type(value).__name__}."
        )


def _optional_bool_from_mapping(
    mapping: Mapping[str, Any],
    key: str,
    *,
    default: bool,
) -> bool:
    if key not in mapping:
        return default

    return _require_bool(
        mapping[key],
        field_name=key,
    )


def _optional_int_from_mapping(
    mapping: Mapping[str, Any],
    key: str,
    *,
    default: int,
) -> int:
    if key not in mapping:
        return default

    value = mapping[key]

    if not isinstance(value, int):
        raise InvalidVentarConfigError(
            f"`{key}` debe ser entero. Tipo recibido: {type(value).__name__}."
        )

    return value


def _optional_positive_number_from_mapping(
    mapping: Mapping[str, Any],
    key: str,
    *,
    default: float,
) -> float:
    if key not in mapping:
        return default

    return _require_positive_number(
        mapping[key],
        field_name=key,
    )


def _optional_number_from_mapping(
    mapping: Mapping[str, Any],
    key: str,
    *,
    default: float | int | None,
) -> float | int | None:
    if key not in mapping:
        return default

    value = mapping[key]

    if not isinstance(value, int | float):
        raise InvalidVentarConfigError(
            f"`{key}` debe ser numérico. Tipo recibido: {type(value).__name__}."
        )

    return value


def _optional_non_empty_string(
    mapping: Mapping[str, Any],
    key: str,
    *,
    default: str,
) -> str:
    if key not in mapping:
        return default

    return _require_non_empty_string(
        mapping[key],
        field_name=key,
    )


def _optional_nullable_string(
    mapping: Mapping[str, Any],
    key: str,
) -> str | None:
    if key not in mapping:
        return None

    value = mapping[key]

    if value is None:
        return None

    return _require_non_empty_string(
        value,
        field_name=key,
    )


def _optional_operation(
    mapping: Mapping[str, Any],
    *,
    default: SpecialRuleOperation,
    field_name: str,
) -> SpecialRuleOperation:
    if "operation" not in mapping:
        return default

    value = _require_non_empty_string(
        mapping["operation"],
        field_name=field_name,
    )

    if value not in SPECIAL_RULE_OPERATIONS:
        raise InvalidVentarConfigError(
            f"`{field_name}` tiene valor inválido: {value!r}. "
            f"Valores permitidos: {SPECIAL_RULE_OPERATIONS}."
        )

    return value  # type: ignore[return-value]


def _require_bool(value: object, *, field_name: str) -> bool:
    if not isinstance(value, bool):
        raise InvalidVentarConfigError(
            f"`{field_name}` debe ser bool. Tipo recibido: {type(value).__name__}."
        )

    return value


def _require_non_empty_string(value: object, *, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidVentarConfigError(f"`{field_name}` debe ser texto no vacío.")

    return value.strip()


def _require_positive_number(value: object, *, field_name: str) -> float:
    if not isinstance(value, int | float):
        raise InvalidVentarConfigError(
            f"`{field_name}` debe ser numérico. Tipo recibido: {type(value).__name__}."
        )

    result = float(value)

    if result <= 0:
        raise InvalidVentarConfigError(
            f"`{field_name}` debe ser mayor que 0. Valor recibido: {value!r}."
        )

    return result


def _coerce_match_values(
    value: object,
    *,
    field_name: str,
) -> tuple[object, ...]:
    if isinstance(value, str):
        values = (value,)
    elif isinstance(value, Sequence):
        values = tuple(value)
    else:
        values = (value,)

    if not values:
        raise InvalidVentarConfigError(f"`{field_name}` debe contener al menos un valor.")

    return values


def _normalize_tipo_calculo(
    value: object,
    *,
    field_name: str,
) -> str:
    """Normaliza `tipo_calculo` sin limitar artificialmente el motor a C/R.

    El proceso oficial usa C y R, pero la capa de reglas permite otros códigos
    técnicos en tests, auditorías o extensiones controladas. La validación
    operacional estricta debe hacerse en la configuración del proceso, no
    bloqueando el motor genérico.
    """
    if not isinstance(value, str) or not value.strip():
        raise InvalidVentarConfigError(f"`{field_name}` debe ser texto no vacío.")

    return value.strip().upper()


__all__ = [
    "DEFAULT_DIVISOR",
    "DEFAULT_EXCEPTION_TIPO_CALCULO",
    "DEFAULT_OUTPUT_COLUMN",
    "DEFAULT_SPECIAL_SOURCE_COLUMN",
    "DEFAULT_STANDARD_SOURCE_COLUMN",
    "DEFAULT_TIPO_CALCULO",
    "DEFAULT_TIPO_CALCULO_COLUMN",
    "InvalidVentarConfigError",
    "MissingVentarColumnsError",
    "OutputColumnsAlreadyExistError",
    "SPECIAL_RULE_OPERATIONS",
    "SpecialRuleOperation",
    "VENTAR_ALLOWED_TIPO_CALCULO",
    "VENTAR_OUTPUT_COLUMNS",
    "VENTAR_REQUIRED_COLUMNS",
    "VENTAR_TOML_SECTION",
    "VentarCalculationError",
    "VentarConfig",
    "VentarMatchCriterion",
    "VentarNumericConversionError",
    "VentarSpecialRule",
    "build_ventar_config_from_mapping",
    "calculate_ventar",
    "get_default_ventar_config",
    "get_required_ventar_columns",
    "get_ventar_output_columns",
]
