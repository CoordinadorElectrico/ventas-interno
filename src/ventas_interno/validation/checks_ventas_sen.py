from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from numbers import Integral, Real
from typing import Final

import pandas as pd

from ventas_interno.validation import schemas_ventas_sen as schema

SEVERITY_ERROR: Final[str] = "ERROR"
SEVERITY_WARNING: Final[str] = "ADVERTENCIA"

ALERT_SEVERITY_COLUMN: Final[str] = "severity"
ALERT_CODE_COLUMN: Final[str] = "code"
ALERT_MESSAGE_COLUMN: Final[str] = "message"
ALERT_ROW_INDEX_COLUMN: Final[str] = "row_index"
ALERT_DATA_COLUMN_COLUMN: Final[str] = "column"
ALERT_VALUE_COLUMN: Final[str] = "value"
ALERT_YEAR_COLUMN: Final[str] = "year"
ALERT_MONTH_COLUMN: Final[str] = "month"
ALERT_TIPO_COLUMN: Final[str] = "tipo"
ALERT_CLAVE_COLUMN: Final[str] = "clave"

VENTAS_SEN_ALERT_COLUMNS: Final[tuple[str, ...]] = (
    ALERT_SEVERITY_COLUMN,
    ALERT_CODE_COLUMN,
    ALERT_MESSAGE_COLUMN,
    ALERT_ROW_INDEX_COLUMN,
    ALERT_DATA_COLUMN_COLUMN,
    ALERT_VALUE_COLUMN,
    ALERT_YEAR_COLUMN,
    ALERT_MONTH_COLUMN,
    ALERT_TIPO_COLUMN,
    ALERT_CLAVE_COLUMN,
)

_PENDING_FREE_TIPO: Final[str] = getattr(schema, "ENS_TIPO_LIBRE_VALUE", "LIBRE")


@dataclass(frozen=True, slots=True)
class VentasSenValidationIssue:
    """Alerta o error unitario de validación Ventas SEN."""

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
        """Convierte el issue a registro tabular para hoja `alertas`."""
        return {
            ALERT_SEVERITY_COLUMN: self.severity,
            ALERT_CODE_COLUMN: self.code,
            ALERT_MESSAGE_COLUMN: self.message,
            ALERT_ROW_INDEX_COLUMN: _empty_if_none(self.row_index),
            ALERT_DATA_COLUMN_COLUMN: _empty_if_none(self.column),
            ALERT_VALUE_COLUMN: _normalize_alert_value(self.value),
            ALERT_YEAR_COLUMN: _empty_if_none(self.year),
            ALERT_MONTH_COLUMN: _empty_if_none(self.month),
            ALERT_TIPO_COLUMN: _empty_if_none(self.tipo),
            ALERT_CLAVE_COLUMN: _empty_if_none(self.clave),
        }


@dataclass(frozen=True, slots=True)
class VentasSenValidationResult:
    """Resultado auditable de validaciones Ventas SEN."""

    issues: tuple[VentasSenValidationIssue, ...]

    @property
    def has_errors(self) -> bool:
        return any(issue.severity == SEVERITY_ERROR for issue in self.issues)

    @property
    def has_warnings(self) -> bool:
        return any(issue.severity == SEVERITY_WARNING for issue in self.issues)

    @property
    def error_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == SEVERITY_ERROR)

    @property
    def warning_count(self) -> int:
        return sum(1 for issue in self.issues if issue.severity == SEVERITY_WARNING)

    def errors(self) -> tuple[VentasSenValidationIssue, ...]:
        """Retorna solo issues de severidad ERROR."""
        return tuple(issue for issue in self.issues if issue.severity == SEVERITY_ERROR)

    def warnings(self) -> tuple[VentasSenValidationIssue, ...]:
        """Retorna solo issues de severidad ADVERTENCIA."""
        return tuple(issue for issue in self.issues if issue.severity == SEVERITY_WARNING)

    def to_alertas_dataframe(self) -> pd.DataFrame:
        """Retorna la hoja `alertas` en formato tabular estable."""
        if not self.issues:
            return pd.DataFrame(columns=list(VENTAS_SEN_ALERT_COLUMNS))

        return pd.DataFrame(
            [issue.to_record() for issue in self.issues],
            columns=list(VENTAS_SEN_ALERT_COLUMNS),
        )

    def raise_for_errors(self) -> None:
        """Levanta excepción si existen errores bloqueantes."""
        if self.has_errors:
            raise VentasSenValidationFailedError(self)


class VentasSenValidationError(ValueError):
    """Error base de validaciones Ventas SEN."""


class VentasSenValidationInputError(VentasSenValidationError):
    """Error cuando el insumo de validación no tiene tipo válido."""


class VentasSenValidationFailedError(VentasSenValidationError):
    """Error bloqueante cuando las validaciones contienen severidad ERROR."""

    def __init__(self, result: VentasSenValidationResult) -> None:
        self.result = result
        super().__init__(
            "La validación Ventas SEN contiene errores bloqueantes. "
            f"Errores: {result.error_count}. "
            f"Advertencias: {result.warning_count}."
        )


def validate_ventas_sen_dataframe(
    ventas_sen_df: pd.DataFrame,
    *,
    expected_year: int | None = None,
    expected_months: int | Iterable[int] | None = None,
    free_tipo_from_balance_fisico_applied: bool = True,
) -> VentasSenValidationResult:
    """Ejecuta validaciones mínimas v0.2 sobre DATA Ventas SEN.

    Dominio final esperado:
    - regulados: `R`;
    - libres: `L` o `L_D`.

    Estado intermedio permitido solo para diagnóstico:
    - `LIBRE`: marca fuente proveniente del ENS Mercado Libre antes de aplicar
      Balance Físico.

    Si `free_tipo_from_balance_fisico_applied=True`, cualquier fila que aún venga
    con `TIPO = LIBRE` se considera error bloqueante específico, porque la DATA
    final no debe publicarse sin reemplazar `LIBRE` por `L` o `L_D`.
    """
    _ensure_dataframe(ventas_sen_df, context="DATA Ventas SEN")

    issues: list[VentasSenValidationIssue] = []

    required_columns_result = _validate_required_final_columns(ventas_sen_df)
    issues.extend(required_columns_result.issues)

    if required_columns_result.has_errors:
        return VentasSenValidationResult(tuple(issues))

    if ventas_sen_df.empty:
        issues.append(
            _issue(
                severity=SEVERITY_ERROR,
                code="DATA_EMPTY",
                message="La DATA Ventas SEN no puede estar vacía.",
            )
        )
        return VentasSenValidationResult(tuple(issues))

    expected_month_values = _normalize_expected_months(expected_months)

    issues.extend(
        _validate_year_column(
            ventas_sen_df,
            expected_year=expected_year,
        )
    )
    issues.extend(
        _validate_month_column(
            ventas_sen_df,
            expected_months=expected_month_values,
        )
    )
    issues.extend(
        _validate_tipo_column(
            ventas_sen_df,
            free_tipo_from_balance_fisico_applied=(free_tipo_from_balance_fisico_applied),
        )
    )
    issues.extend(
        _validate_numeric_column(
            ventas_sen_df,
            column=schema.SEN_ENERGIA2_COLUMN,
            code="ENERGIA2_NOT_NUMERIC",
            message="ENERGIA2 debe ser numérica.",
        )
    )
    issues.extend(_validate_retiro_column(ventas_sen_df))
    issues.extend(_validate_free_required_text_columns(ventas_sen_df))
    issues.extend(_validate_free_warning_text_columns(ventas_sen_df))
    issues.extend(
        _validate_free_tipo_balance_fisico_source(
            ventas_sen_df,
            free_tipo_from_balance_fisico_applied=(free_tipo_from_balance_fisico_applied),
        )
    )

    return VentasSenValidationResult(tuple(issues))


def assert_ventas_sen_dataframe_valid(
    ventas_sen_df: pd.DataFrame,
    *,
    expected_year: int | None = None,
    expected_months: int | Iterable[int] | None = None,
    free_tipo_from_balance_fisico_applied: bool = True,
) -> VentasSenValidationResult:
    """Valida DATA Ventas SEN y levanta excepción si hay errores."""
    result = validate_ventas_sen_dataframe(
        ventas_sen_df,
        expected_year=expected_year,
        expected_months=expected_months,
        free_tipo_from_balance_fisico_applied=free_tipo_from_balance_fisico_applied,
    )
    result.raise_for_errors()

    return result


def validate_no_duplicate_months_for_write(
    existing_df: pd.DataFrame | None,
    *,
    target_months: int | Iterable[int],
    rebuild: bool,
) -> VentasSenValidationResult:
    """Valida que no se dupliquen meses al escribir DATA anual.

    Si `rebuild=True`, el pipeline debe reemplazar/remover los meses objetivo
    antes de escribir. Si `rebuild=False`, cualquier mes ya existente es error.
    """
    if existing_df is None or rebuild:
        return VentasSenValidationResult(())

    _ensure_dataframe(existing_df, context="DATA anual existente")

    required_columns_result = _validate_required_columns(
        existing_df,
        required_columns=(schema.SEN_MONTH_COLUMN,),
        context="DATA anual existente",
    )

    if required_columns_result.has_errors:
        return required_columns_result

    normalized_target_months = set(_normalize_expected_months(target_months))
    month_series = pd.to_numeric(
        existing_df[schema.SEN_MONTH_COLUMN],
        errors="coerce",
    )

    existing_months = {
        int(value) for value in month_series.dropna().tolist() if float(value).is_integer()
    }
    duplicate_months = tuple(sorted(existing_months & normalized_target_months))

    if not duplicate_months:
        return VentasSenValidationResult(())

    issue = _issue(
        severity=SEVERITY_ERROR,
        code="DUPLICATE_MONTH_WITHOUT_REBUILD",
        message=(
            "El archivo anual ya contiene meses objetivo y `rebuild` es False. "
            f"Meses duplicados: {duplicate_months}."
        ),
        column=schema.SEN_MONTH_COLUMN,
        value=", ".join(str(month) for month in duplicate_months),
    )

    return VentasSenValidationResult((issue,))


def assert_no_duplicate_months_for_write(
    existing_df: pd.DataFrame | None,
    *,
    target_months: int | Iterable[int],
    rebuild: bool,
) -> VentasSenValidationResult:
    """Valida duplicidad de meses y levanta excepción si hay errores."""
    result = validate_no_duplicate_months_for_write(
        existing_df,
        target_months=target_months,
        rebuild=rebuild,
    )
    result.raise_for_errors()

    return result


def combine_validation_results(
    *results: VentasSenValidationResult,
) -> VentasSenValidationResult:
    """Combina múltiples resultados de validación en uno solo."""
    issues: list[VentasSenValidationIssue] = []

    for result in results:
        if not isinstance(result, VentasSenValidationResult):
            raise VentasSenValidationInputError(
                "Solo se pueden combinar instancias de VentasSenValidationResult."
            )

        issues.extend(result.issues)

    return VentasSenValidationResult(tuple(issues))


def build_alertas_dataframe(
    validation_result: VentasSenValidationResult,
) -> pd.DataFrame:
    """Construye DataFrame de alertas para publicar en Excel."""
    if not isinstance(validation_result, VentasSenValidationResult):
        raise VentasSenValidationInputError(
            "build_alertas_dataframe requiere VentasSenValidationResult."
        )

    return validation_result.to_alertas_dataframe()


def _validate_required_final_columns(
    df: pd.DataFrame,
) -> VentasSenValidationResult:
    return _validate_required_columns(
        df,
        required_columns=schema.VENTAS_SEN_DATA_COLUMNS,
        context="DATA Ventas SEN",
    )


def _validate_required_columns(
    df: pd.DataFrame,
    *,
    required_columns: Sequence[str],
    context: str,
) -> VentasSenValidationResult:
    available_columns = set(df.columns)
    missing_columns = tuple(
        column for column in required_columns if column not in available_columns
    )

    if not missing_columns:
        return VentasSenValidationResult(())

    issues = tuple(
        _issue(
            severity=SEVERITY_ERROR,
            code="MISSING_REQUIRED_COLUMN",
            message=f"Falta columna obligatoria en {context}: {missing_column!r}.",
            column=missing_column,
        )
        for missing_column in missing_columns
    )

    return VentasSenValidationResult(issues)


def _validate_year_column(
    df: pd.DataFrame,
    *,
    expected_year: int | None,
) -> tuple[VentasSenValidationIssue, ...]:
    column = schema.SEN_YEAR_COLUMN
    numeric_series = pd.to_numeric(df[column], errors="coerce")
    invalid_mask = (
        numeric_series.isna()
        | ((numeric_series % 1) != 0)
        | (numeric_series < 2000)
        | (numeric_series > 2100)
    )

    if expected_year is not None:
        normalized_expected_year = _normalize_year(expected_year)
        invalid_mask = invalid_mask | (numeric_series != normalized_expected_year)

    message = "AÑO debe ser entero válido entre 2000 y 2100"
    if expected_year is not None:
        message = f"{message} y coincidir con {expected_year}."
    else:
        message = f"{message}."

    return _issues_from_mask(
        df,
        mask=invalid_mask,
        severity=SEVERITY_ERROR,
        code="INVALID_YEAR",
        message=message,
        column=column,
    )


def _validate_month_column(
    df: pd.DataFrame,
    *,
    expected_months: tuple[int, ...] | None,
) -> tuple[VentasSenValidationIssue, ...]:
    column = schema.SEN_MONTH_COLUMN
    numeric_series = pd.to_numeric(df[column], errors="coerce")
    invalid_mask = (
        numeric_series.isna()
        | ((numeric_series % 1) != 0)
        | (numeric_series < 1)
        | (numeric_series > 12)
    )

    if expected_months is not None:
        invalid_mask = invalid_mask | ~numeric_series.isin(expected_months)

    message = "MES debe ser entero válido entre 1 y 12"
    if expected_months is not None:
        message = f"{message} y pertenecer a {expected_months}."
    else:
        message = f"{message}."

    return _issues_from_mask(
        df,
        mask=invalid_mask,
        severity=SEVERITY_ERROR,
        code="INVALID_MONTH",
        message=message,
        column=column,
    )


def _validate_tipo_column(
    df: pd.DataFrame,
    *,
    free_tipo_from_balance_fisico_applied: bool,
) -> tuple[VentasSenValidationIssue, ...]:
    column = schema.SEN_TIPO_COLUMN
    tipo_series = df[column].map(_normalize_tipo_value)

    allowed_tipos = _get_allowed_tipos_for_validation(
        free_tipo_from_balance_fisico_applied=(free_tipo_from_balance_fisico_applied)
    )
    invalid_mask = ~tipo_series.isin(allowed_tipos)

    return _issues_from_mask(
        df,
        mask=invalid_mask,
        severity=SEVERITY_ERROR,
        code="INVALID_TIPO",
        message=(
            "TIPO contiene valores no permitidos. "
            "En DATA final solo se acepta R, L o L_D; "
            "LIBRE solo puede aparecer como estado intermedio antes de Balance Físico."
        ),
        column=column,
    )


def _validate_numeric_column(
    df: pd.DataFrame,
    *,
    column: str,
    code: str,
    message: str,
) -> tuple[VentasSenValidationIssue, ...]:
    source_series = df[column]
    normalized_series = source_series.map(_normalize_numeric_source_value)
    numeric_series = pd.to_numeric(normalized_series, errors="coerce")
    invalid_mask = source_series.map(_is_null_like) | numeric_series.isna()

    return _issues_from_mask(
        df,
        mask=invalid_mask,
        severity=SEVERITY_ERROR,
        code=code,
        message=message,
        column=column,
    )


def _validate_retiro_column(df: pd.DataFrame) -> tuple[VentasSenValidationIssue, ...]:
    column = schema.SEN_RETIRO_COLUMN
    source_series = df[column]

    null_mask = source_series.map(_is_null_like)
    not_numeric_mask = (
        pd.to_numeric(
            source_series.map(_normalize_numeric_source_value),
            errors="coerce",
        ).isna()
        & ~null_mask
    )

    issues: list[VentasSenValidationIssue] = []
    issues.extend(
        _issues_from_mask(
            df,
            mask=null_mask,
            severity=SEVERITY_ERROR,
            code="RETIRO_NULL",
            message="RETIRO no puede ser nulo.",
            column=column,
        )
    )
    issues.extend(
        _issues_from_mask(
            df,
            mask=not_numeric_mask,
            severity=SEVERITY_ERROR,
            code="RETIRO_NOT_NUMERIC",
            message="RETIRO debe ser numérico.",
            column=column,
        )
    )

    return tuple(issues)


def _validate_free_required_text_columns(
    df: pd.DataFrame,
) -> tuple[VentasSenValidationIssue, ...]:
    free_mask = _build_free_mask(df, include_pending_libre=True)
    issues: list[VentasSenValidationIssue] = []

    required_rules = (
        (
            schema.SEN_CLAVE_COLUMN,
            "FREE_CLAVE_EMPTY",
            "Para clientes libres, clave debe existir.",
        ),
        (
            schema.SEN_RUT_CLIENTE_COLUMN,
            "FREE_RUTCLIENTE_EMPTY",
            "Para clientes libres, RUTCLIENTE debe existir.",
        ),
    )

    for column, code, message in required_rules:
        empty_mask = df[column].map(_is_empty_text_value)
        issues.extend(
            _issues_from_mask(
                df,
                mask=free_mask & empty_mask,
                severity=SEVERITY_ERROR,
                code=code,
                message=message,
                column=column,
            )
        )

    return tuple(issues)


def _validate_free_warning_text_columns(
    df: pd.DataFrame,
) -> tuple[VentasSenValidationIssue, ...]:
    free_mask = _build_free_mask(df, include_pending_libre=True)
    issues: list[VentasSenValidationIssue] = []

    warning_rules = (
        (
            schema.SEN_PUNTO_CONEXION_COLUMN,
            "FREE_PUNTO_CONEXION_EMPTY",
            "Para clientes libres, PUNTO DE CONEXIÓN está vacío.",
        ),
        (
            schema.SEN_ID_PC_COLUMN,
            "FREE_ID_PC_EMPTY",
            "Para clientes libres, ID_PC está vacío. No bloquea generación, pero debe revisarse.",
        ),
    )

    for column, code, message in warning_rules:
        empty_mask = df[column].map(_is_empty_text_value)
        issues.extend(
            _issues_from_mask(
                df,
                mask=free_mask & empty_mask,
                severity=SEVERITY_WARNING,
                code=code,
                message=message,
                column=column,
            )
        )

    return tuple(issues)


def _validate_free_tipo_balance_fisico_source(
    df: pd.DataFrame,
    *,
    free_tipo_from_balance_fisico_applied: bool,
) -> tuple[VentasSenValidationIssue, ...]:
    tipo_series = df[schema.SEN_TIPO_COLUMN].map(_normalize_tipo_value)
    pending_libre_mask = tipo_series.eq(_normalize_tipo_value(_PENDING_FREE_TIPO))
    final_free_mask = tipo_series.isin(_get_allowed_free_tipos())

    if free_tipo_from_balance_fisico_applied:
        if not pending_libre_mask.any():
            return ()

        return _issues_from_mask(
            df,
            mask=pending_libre_mask,
            severity=SEVERITY_ERROR,
            code="FREE_TIPO_BALANCE_FISICO_NOT_APPLIED",
            message=(
                "La DATA final contiene TIPO = LIBRE. Debe reemplazarse por "
                "L o L_D usando Balance Físico antes de publicar Ventas SEN."
            ),
            column=schema.SEN_TIPO_COLUMN,
        )

    if not (pending_libre_mask | final_free_mask).any():
        return ()

    return (
        _issue(
            severity=SEVERITY_ERROR,
            code="FREE_TIPO_BALANCE_FISICO_NOT_APPLIED",
            message=(
                "La validación fue ejecutada indicando que la clasificación "
                "desde Balance Físico no fue aplicada. La DATA final requiere "
                "clientes libres clasificados como L o L_D."
            ),
            column=schema.SEN_TIPO_COLUMN,
        ),
    )


def _build_free_mask(
    df: pd.DataFrame,
    *,
    include_pending_libre: bool,
) -> pd.Series:
    tipo_series = df[schema.SEN_TIPO_COLUMN].map(_normalize_tipo_value)
    free_tipos = set(_get_allowed_free_tipos())

    if include_pending_libre:
        free_tipos.add(_normalize_tipo_value(_PENDING_FREE_TIPO))

    return tipo_series.isin(free_tipos)


def _issues_from_mask(
    df: pd.DataFrame,
    *,
    mask: pd.Series,
    severity: str,
    code: str,
    message: str,
    column: str,
) -> tuple[VentasSenValidationIssue, ...]:
    issue_indexes = tuple(index for index, is_invalid in mask.items() if bool(is_invalid))

    return tuple(
        _row_issue(
            df,
            row_index=row_index,
            severity=severity,
            code=code,
            message=message,
            column=column,
        )
        for row_index in issue_indexes
    )


def _row_issue(
    df: pd.DataFrame,
    *,
    row_index: object,
    severity: str,
    code: str,
    message: str,
    column: str,
) -> VentasSenValidationIssue:
    row = df.loc[row_index]
    value = row[column] if column in row.index else None

    return _issue(
        severity=severity,
        code=code,
        message=message,
        row_index=row_index,
        column=column,
        value=value,
        year=_safe_row_value(row, schema.SEN_YEAR_COLUMN),
        month=_safe_row_value(row, schema.SEN_MONTH_COLUMN),
        tipo=_normalize_tipo_value(_safe_row_value(row, schema.SEN_TIPO_COLUMN)),
        clave=_normalize_text_value(_safe_row_value(row, schema.SEN_CLAVE_COLUMN)),
    )


def _issue(
    *,
    severity: str,
    code: str,
    message: str,
    row_index: object | None = None,
    column: str | None = None,
    value: object | None = None,
    year: object | None = None,
    month: object | None = None,
    tipo: str | None = None,
    clave: str | None = None,
) -> VentasSenValidationIssue:
    return VentasSenValidationIssue(
        severity=severity,
        code=code,
        message=message,
        row_index=_normalize_issue_scalar(row_index),
        column=column,
        value=value,
        year=_normalize_issue_scalar(year),
        month=_normalize_issue_scalar(month),
        tipo=tipo,
        clave=clave,
    )


def _ensure_dataframe(value: object, *, context: str) -> None:
    if not isinstance(value, pd.DataFrame):
        raise VentasSenValidationInputError(f"{context} debe ser un pandas.DataFrame.")


def _normalize_year(year: object) -> int:
    if isinstance(year, bool) or not isinstance(year, Integral):
        raise VentasSenValidationInputError("expected_year debe ser un entero.")

    normalized_year = int(year)

    if normalized_year < 2000 or normalized_year > 2100:
        raise VentasSenValidationInputError("expected_year debe estar en el rango 2000..2100.")

    return normalized_year


def _normalize_expected_months(
    expected_months: int | Iterable[int] | None,
) -> tuple[int, ...] | None:
    if expected_months is None:
        return None

    if isinstance(expected_months, bool):
        raise VentasSenValidationInputError("expected_months debe contener enteros entre 1 y 12.")

    if isinstance(expected_months, Integral):
        raw_months = (expected_months,)
    else:
        try:
            raw_months = tuple(expected_months)
        except TypeError as exc:
            raise VentasSenValidationInputError(
                "expected_months debe ser un entero o iterable de enteros."
            ) from exc

    normalized_months: list[int] = []

    for month in raw_months:
        if isinstance(month, bool) or not isinstance(month, Integral):
            raise VentasSenValidationInputError(
                "expected_months debe contener solo enteros entre 1 y 12."
            )

        month_number = int(month)

        if month_number < 1 or month_number > 12:
            raise VentasSenValidationInputError(
                "expected_months debe contener valores entre 1 y 12."
            )

        normalized_months.append(month_number)

    return tuple(dict.fromkeys(normalized_months))


def _safe_row_value(row: pd.Series, column: str) -> object | None:
    if column not in row.index:
        return None

    return row[column]


def _get_allowed_final_tipos() -> frozenset[str]:
    return frozenset(_normalize_tipo_value(tipo) for tipo in schema.VENTAS_SEN_ALLOWED_TIPOS)


def _get_allowed_free_tipos() -> frozenset[str]:
    return frozenset(_normalize_tipo_value(tipo) for tipo in schema.VENTAS_SEN_TIPOS_LIBRES)


def _get_allowed_tipos_for_validation(
    *,
    free_tipo_from_balance_fisico_applied: bool,
) -> frozenset[str]:
    allowed_tipos = set(_get_allowed_final_tipos())

    if not free_tipo_from_balance_fisico_applied:
        allowed_tipos.add(_normalize_tipo_value(_PENDING_FREE_TIPO))
        return frozenset(allowed_tipos)

    # Con Balance Físico aplicado, `LIBRE` no es válido como salida final, pero
    # se permite en esta validación estructural para emitir un error específico
    # FREE_TIPO_BALANCE_FISICO_NOT_APPLIED en vez de un INVALID_TIPO genérico.
    allowed_tipos.add(_normalize_tipo_value(_PENDING_FREE_TIPO))
    return frozenset(allowed_tipos)


def _normalize_tipo_value(value: object) -> str:
    text = _normalize_text_value(value).upper().replace("-", "_").replace(" ", "_")

    while "__" in text:
        text = text.replace("__", "_")

    return text


def _normalize_numeric_source_value(value: object) -> object:
    if _is_null_like(value):
        return pd.NA

    if isinstance(value, str):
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

    return value


def _is_empty_text_value(value: object) -> bool:
    return _normalize_text_value(value) == ""


def _normalize_text_value(value: object) -> str:
    if _is_null_like(value):
        return ""

    if isinstance(value, bool):
        return str(value).strip()

    if isinstance(value, Integral):
        return str(int(value))

    if isinstance(value, Real):
        numeric_value = float(value)

        if numeric_value.is_integer():
            return str(int(numeric_value))

    return str(value).replace("\ufeff", "").strip()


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


def _normalize_alert_value(value: object) -> object:
    if value is None:
        return ""

    if _is_null_like(value):
        return ""

    return value


def _normalize_issue_scalar(value: object | None) -> int | str | None:
    if value is None:
        return None

    if _is_null_like(value):
        return None

    if isinstance(value, bool):
        return str(value)

    if isinstance(value, Integral):
        return int(value)

    if isinstance(value, Real):
        numeric_value = float(value)

        if numeric_value.is_integer():
            return int(numeric_value)

        return str(value)

    return str(value)


def _empty_if_none(value: object | None) -> object:
    if value is None:
        return ""

    return value


__all__ = [
    "ALERT_CLAVE_COLUMN",
    "ALERT_CODE_COLUMN",
    "ALERT_DATA_COLUMN_COLUMN",
    "ALERT_MESSAGE_COLUMN",
    "ALERT_MONTH_COLUMN",
    "ALERT_ROW_INDEX_COLUMN",
    "ALERT_SEVERITY_COLUMN",
    "ALERT_TIPO_COLUMN",
    "ALERT_VALUE_COLUMN",
    "ALERT_YEAR_COLUMN",
    "SEVERITY_ERROR",
    "SEVERITY_WARNING",
    "VENTAS_SEN_ALERT_COLUMNS",
    "VentasSenValidationError",
    "VentasSenValidationFailedError",
    "VentasSenValidationInputError",
    "VentasSenValidationIssue",
    "VentasSenValidationResult",
    "assert_no_duplicate_months_for_write",
    "assert_ventas_sen_dataframe_valid",
    "build_alertas_dataframe",
    "combine_validation_results",
    "validate_no_duplicate_months_for_write",
    "validate_ventas_sen_dataframe",
]
