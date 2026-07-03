"""
Esquemas, constantes y contratos para validaciones operacionales reguladas.

Este módulo pertenece a la capa VALIDATION de v0.1.

Responsabilidad:
    - Definir columnas internas requeridas para validar resultados regulados.
    - Definir columnas oficiales de salida para la hoja `alertas`.
    - Definir nombres de reglas, severidades y umbrales operacionales.
    - Centralizar el contrato de validación para evitar literales dispersos.

Fuera de alcance:
    - No calcula alertas.
    - No agrupa datos.
    - No lee Excel.
    - No escribe Excel.
    - No ejecuta reglas de negocio VENTAR.
    - No homologa empresas, grupos ni suministradores.
"""

from __future__ import annotations

from typing import Final

# =============================================================================
# Columnas internas esperadas desde el pipeline
# =============================================================================

INTERNAL_YEAR_COLUMN: Final[str] = "year"
INTERNAL_MONTH_COLUMN: Final[str] = "month"
INTERNAL_BLOQUE_REGULADO_COLUMN: Final[str] = "bloque_regulado"
INTERNAL_EMPRESA_COLUMN: Final[str] = "empresa"
INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN: Final[str] = "kwh_punto_suministro"
INTERNAL_FISICO_KWH_COLUMN: Final[str] = "fisico_kwh"

REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS: Final[tuple[str, ...]] = (
    INTERNAL_YEAR_COLUMN,
    INTERNAL_MONTH_COLUMN,
    INTERNAL_BLOQUE_REGULADO_COLUMN,
    INTERNAL_EMPRESA_COLUMN,
    INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN,
    INTERNAL_FISICO_KWH_COLUMN,
)

REGULADOS_ALERTAS_GROUP_COLUMNS: Final[tuple[str, ...]] = (
    INTERNAL_YEAR_COLUMN,
    INTERNAL_MONTH_COLUMN,
    INTERNAL_BLOQUE_REGULADO_COLUMN,
    INTERNAL_EMPRESA_COLUMN,
)

REGULADOS_ALERTAS_NUMERIC_COLUMNS: Final[tuple[str, ...]] = (
    INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN,
    INTERNAL_FISICO_KWH_COLUMN,
)

# =============================================================================
# Columnas calculadas internas de validación
# =============================================================================

INTERNAL_KWH_TOTAL_COLUMN: Final[str] = "kwh_total"
INTERNAL_FISICO_TOTAL_COLUMN: Final[str] = "fisico_total"
INTERNAL_FISICO_INVERTIDO_COLUMN: Final[str] = "fisico_invertido"
INTERNAL_DIFERENCIA_KWH_COLUMN: Final[str] = "diferencia_kwh"
INTERNAL_DIFERENCIA_PCT_COLUMN: Final[str] = "diferencia_pct"

REGULADOS_ALERTAS_INTERNAL_CALCULATED_COLUMNS: Final[tuple[str, ...]] = (
    INTERNAL_KWH_TOTAL_COLUMN,
    INTERNAL_FISICO_TOTAL_COLUMN,
    INTERNAL_FISICO_INVERTIDO_COLUMN,
    INTERNAL_DIFERENCIA_KWH_COLUMN,
    INTERNAL_DIFERENCIA_PCT_COLUMN,
)

# =============================================================================
# Columnas oficiales de salida para hoja alertas
# =============================================================================

ALERTA_YEAR_COLUMN: Final[str] = "AÑO"
ALERTA_MONTH_COLUMN: Final[str] = "MES"
ALERTA_BLOQUE_REGULADO_COLUMN: Final[str] = "Bloque Regulado"
ALERTA_EMPRESA_COLUMN: Final[str] = "EMPRESA"
ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN: Final[str] = "kWh Punto Suministro"
ALERTA_FISICO_KWH_COLUMN: Final[str] = "Físico [KWh]"
ALERTA_FISICO_INVERTIDO_COLUMN: Final[str] = "Físico Invertido [KWh]"
ALERTA_DIFERENCIA_KWH_COLUMN: Final[str] = "Diferencia [KWh]"
ALERTA_DIFERENCIA_PCT_COLUMN: Final[str] = "Diferencia [%]"
ALERTA_SEVERIDAD_COLUMN: Final[str] = "Severidad"
ALERTA_REGLA_COLUMN: Final[str] = "Regla"
ALERTA_MENSAJE_COLUMN: Final[str] = "Mensaje"

REGULADOS_ALERTAS_OUTPUT_COLUMNS: Final[tuple[str, ...]] = (
    ALERTA_YEAR_COLUMN,
    ALERTA_MONTH_COLUMN,
    ALERTA_BLOQUE_REGULADO_COLUMN,
    ALERTA_EMPRESA_COLUMN,
    ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN,
    ALERTA_FISICO_KWH_COLUMN,
    ALERTA_FISICO_INVERTIDO_COLUMN,
    ALERTA_DIFERENCIA_KWH_COLUMN,
    ALERTA_DIFERENCIA_PCT_COLUMN,
    ALERTA_SEVERIDAD_COLUMN,
    ALERTA_REGLA_COLUMN,
    ALERTA_MENSAJE_COLUMN,
)

# =============================================================================
# Umbrales operacionales
# =============================================================================

DEFAULT_MIN_DIFERENCIA_RELATIVA: Final[float] = 0.0
DEFAULT_MAX_DIFERENCIA_RELATIVA: Final[float] = 0.03

DEFAULT_ABSOLUTE_TOLERANCE_KWH: Final[float] = 1e-9

# =============================================================================
# Severidades
# =============================================================================

SEVERIDAD_ERROR: Final[str] = "ERROR"
SEVERIDAD_ADVERTENCIA: Final[str] = "ADVERTENCIA"

REGULADOS_ALERTAS_SEVERIDADES: Final[tuple[str, ...]] = (
    SEVERIDAD_ERROR,
    SEVERIDAD_ADVERTENCIA,
)

# =============================================================================
# Reglas de validación operacional
# =============================================================================

RULE_KWH_TOTAL_NO_POSITIVO: Final[str] = "KWH_TOTAL_NO_POSITIVO"
RULE_FISICO_INVERTIDO_MAYOR_KWH: Final[str] = "FISICO_INVERTIDO_MAYOR_KWH"
RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT: Final[str] = "DIFERENCIA_RELATIVA_MAYOR_3_PCT"

REGULADOS_ALERTAS_RULES: Final[tuple[str, ...]] = (
    RULE_KWH_TOTAL_NO_POSITIVO,
    RULE_FISICO_INVERTIDO_MAYOR_KWH,
    RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
)

REGULADOS_ALERTAS_RULE_SEVERITY: Final[dict[str, str]] = {
    RULE_KWH_TOTAL_NO_POSITIVO: SEVERIDAD_ERROR,
    RULE_FISICO_INVERTIDO_MAYOR_KWH: SEVERIDAD_ERROR,
    RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT: SEVERIDAD_ADVERTENCIA,
}

# =============================================================================
# Mensajes base
# =============================================================================

MESSAGE_KWH_TOTAL_NO_POSITIVO: Final[str] = (
    "El total agregado de kWh Punto Suministro es menor o igual a cero; "
    "no es posible evaluar correctamente la diferencia relativa."
)

MESSAGE_FISICO_INVERTIDO_MAYOR_KWH: Final[str] = (
    "El Físico Invertido [KWh] supera el kWh Punto Suministro agregado "
    "para el bloque, empresa y periodo."
)

MESSAGE_DIFERENCIA_RELATIVA_MAYOR_3_PCT: Final[str] = (
    "La diferencia relativa entre kWh Punto Suministro y Físico Invertido "
    "supera el umbral operacional de 3%."
)

REGULADOS_ALERTAS_RULE_MESSAGE: Final[dict[str, str]] = {
    RULE_KWH_TOTAL_NO_POSITIVO: MESSAGE_KWH_TOTAL_NO_POSITIVO,
    RULE_FISICO_INVERTIDO_MAYOR_KWH: MESSAGE_FISICO_INVERTIDO_MAYOR_KWH,
    RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT: MESSAGE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
}

# =============================================================================
# Nombre de hoja Excel
# =============================================================================

REGULADOS_ALERTAS_SHEET_NAME: Final[str] = "alertas"

# =============================================================================
# API pública
# =============================================================================

__all__ = [
    "ALERTA_BLOQUE_REGULADO_COLUMN",
    "ALERTA_DIFERENCIA_KWH_COLUMN",
    "ALERTA_DIFERENCIA_PCT_COLUMN",
    "ALERTA_EMPRESA_COLUMN",
    "ALERTA_FISICO_INVERTIDO_COLUMN",
    "ALERTA_FISICO_KWH_COLUMN",
    "ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN",
    "ALERTA_MENSAJE_COLUMN",
    "ALERTA_MONTH_COLUMN",
    "ALERTA_REGLA_COLUMN",
    "ALERTA_SEVERIDAD_COLUMN",
    "ALERTA_YEAR_COLUMN",
    "DEFAULT_ABSOLUTE_TOLERANCE_KWH",
    "DEFAULT_MAX_DIFERENCIA_RELATIVA",
    "DEFAULT_MIN_DIFERENCIA_RELATIVA",
    "INTERNAL_BLOQUE_REGULADO_COLUMN",
    "INTERNAL_DIFERENCIA_KWH_COLUMN",
    "INTERNAL_DIFERENCIA_PCT_COLUMN",
    "INTERNAL_EMPRESA_COLUMN",
    "INTERNAL_FISICO_INVERTIDO_COLUMN",
    "INTERNAL_FISICO_KWH_COLUMN",
    "INTERNAL_FISICO_TOTAL_COLUMN",
    "INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN",
    "INTERNAL_KWH_TOTAL_COLUMN",
    "INTERNAL_MONTH_COLUMN",
    "INTERNAL_YEAR_COLUMN",
    "MESSAGE_DIFERENCIA_RELATIVA_MAYOR_3_PCT",
    "MESSAGE_FISICO_INVERTIDO_MAYOR_KWH",
    "MESSAGE_KWH_TOTAL_NO_POSITIVO",
    "REGULADOS_ALERTAS_GROUP_COLUMNS",
    "REGULADOS_ALERTAS_INTERNAL_CALCULATED_COLUMNS",
    "REGULADOS_ALERTAS_NUMERIC_COLUMNS",
    "REGULADOS_ALERTAS_OUTPUT_COLUMNS",
    "REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS",
    "REGULADOS_ALERTAS_RULE_MESSAGE",
    "REGULADOS_ALERTAS_RULE_SEVERITY",
    "REGULADOS_ALERTAS_RULES",
    "REGULADOS_ALERTAS_SEVERIDADES",
    "REGULADOS_ALERTAS_SHEET_NAME",
    "RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT",
    "RULE_FISICO_INVERTIDO_MAYOR_KWH",
    "RULE_KWH_TOTAL_NO_POSITIVO",
    "SEVERIDAD_ADVERTENCIA",
    "SEVERIDAD_ERROR",
]
