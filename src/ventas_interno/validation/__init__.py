"""
API pública de validaciones operacionales de ventas internas.

La capa `validation` contiene controles de calidad sobre resultados ya
calculados. No debe leer archivos fuente, no debe calcular VENTAR y no debe
escribir salidas Excel.
"""

from __future__ import annotations

from ventas_interno.validation.checks_regulados import (
    MissingReguladosValidationColumnsError,
    ReguladosValidationError,
    ReguladosValidationNumericConversionError,
    build_regulados_alertas_dataframe,
    empty_regulados_alertas_dataframe,
    get_regulados_alertas_output_columns,
    get_regulados_alertas_required_columns,
)
from ventas_interno.validation.schemas_regulados import (
    REGULADOS_ALERTAS_OUTPUT_COLUMNS,
    REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS,
    REGULADOS_ALERTAS_SHEET_NAME,
)

__all__ = [
    "MissingReguladosValidationColumnsError",
    "REGULADOS_ALERTAS_OUTPUT_COLUMNS",
    "REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS",
    "REGULADOS_ALERTAS_SHEET_NAME",
    "ReguladosValidationError",
    "ReguladosValidationNumericConversionError",
    "build_regulados_alertas_dataframe",
    "empty_regulados_alertas_dataframe",
    "get_regulados_alertas_output_columns",
    "get_regulados_alertas_required_columns",
]
