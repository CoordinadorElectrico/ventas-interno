from __future__ import annotations

from typing import Final

# =============================================================================
# Hojas oficiales Ventas SEN
# =============================================================================

VENTAS_SEN_DATA_SHEET_NAME: Final[str] = "DATA"
VENTAS_SEN_REPORT_SHEET_NAME: Final[str] = "TD"
VENTAS_SEN_DICTIONARY_SHEET_NAME: Final[str] = "diccionario"
VENTAS_SEN_ALERTAS_SHEET_NAME: Final[str] = "alertas"

VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME: Final[str] = "resumen_tipo_mes"
VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME: Final[str] = "resumen_detallado"


# =============================================================================
# Columnas oficiales hoja DATA
# =============================================================================

SEN_YEAR_COLUMN: Final[str] = "AÑO"
SEN_MONTH_COLUMN: Final[str] = "MES"

SEN_RETIRO_BALANCES_ORIG_COLUMN: Final[str] = "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS_O"
SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN: Final[str] = "CLIENTE SUMINISTRADO POR_O"
SEN_CLIENTE2_COLUMN: Final[str] = "CLIENTE2"
SEN_RUT_CLIENTE_COLUMN: Final[str] = "RUTCLIENTE"
SEN_TIPO_COLUMN: Final[str] = "TIPO"
SEN_REGION_COLUMN: Final[str] = "REGION"
SEN_SECTOR_COLUMN: Final[str] = "SECTOR"
SEN_SUBSECTOR_COLUMN: Final[str] = "SUBSECTOR"
SEN_PUNTO_CONEXION_COLUMN: Final[str] = "PUNTO DE CONEXIÓN"
SEN_ENERGIA2_COLUMN: Final[str] = "ENERGIA2"

SEN_RETIRO_BALANCES_COLUMN: Final[str] = "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS"
SEN_CLIENTE_SUMINISTRADO_COLUMN: Final[str] = "CLIENTE SUMINISTRADO POR"
SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN: Final[str] = "RUTCLIENTEPUNTO DE CONEXIÓN"
SEN_CLIENTE_COLUMN: Final[str] = "CLIENTE"
SEN_RETIRO_COLUMN: Final[str] = "RETIRO"
SEN_CLAVE_COLUMN: Final[str] = "clave"
SEN_ID_PC_COLUMN: Final[str] = "ID_PC"


VENTAS_SEN_DATA_COLUMNS: Final[tuple[str, ...]] = (
    SEN_YEAR_COLUMN,
    SEN_MONTH_COLUMN,
    SEN_RETIRO_BALANCES_ORIG_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN,
    SEN_CLIENTE2_COLUMN,
    SEN_RUT_CLIENTE_COLUMN,
    SEN_TIPO_COLUMN,
    SEN_REGION_COLUMN,
    SEN_SECTOR_COLUMN,
    SEN_SUBSECTOR_COLUMN,
    SEN_PUNTO_CONEXION_COLUMN,
    SEN_ENERGIA2_COLUMN,
    SEN_RETIRO_BALANCES_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_COLUMN,
    SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
    SEN_CLIENTE_COLUMN,
    SEN_RETIRO_COLUMN,
    SEN_CLAVE_COLUMN,
    SEN_ID_PC_COLUMN,
)

VENTAS_SEN_REQUIRED_DATA_COLUMNS: Final[tuple[str, ...]] = VENTAS_SEN_DATA_COLUMNS


# =============================================================================
# Grupos de columnas DATA
# =============================================================================

VENTAS_SEN_PERIOD_COLUMNS: Final[tuple[str, ...]] = (
    SEN_YEAR_COLUMN,
    SEN_MONTH_COLUMN,
)

VENTAS_SEN_SOURCE_TEXT_COLUMNS: Final[tuple[str, ...]] = (
    SEN_RETIRO_BALANCES_ORIG_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN,
    SEN_CLIENTE2_COLUMN,
    SEN_RUT_CLIENTE_COLUMN,
    SEN_REGION_COLUMN,
    SEN_SECTOR_COLUMN,
    SEN_SUBSECTOR_COLUMN,
    SEN_PUNTO_CONEXION_COLUMN,
    SEN_CLAVE_COLUMN,
    SEN_ID_PC_COLUMN,
)

VENTAS_SEN_DERIVED_TEXT_COLUMNS: Final[tuple[str, ...]] = (
    SEN_RETIRO_BALANCES_COLUMN,
    SEN_CLIENTE_SUMINISTRADO_COLUMN,
    SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
    SEN_CLIENTE_COLUMN,
)

VENTAS_SEN_NUMERIC_COLUMNS: Final[tuple[str, ...]] = (
    SEN_ENERGIA2_COLUMN,
    SEN_RETIRO_COLUMN,
)

VENTAS_SEN_REPORTABLE_VALUE_COLUMNS: Final[tuple[str, ...]] = (
    SEN_ENERGIA2_COLUMN,
    SEN_RETIRO_COLUMN,
)

VENTAS_SEN_NULLABLE_TEXT_COLUMNS: Final[tuple[str, ...]] = (
    SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN,
    SEN_RUT_CLIENTE_COLUMN,
    SEN_REGION_COLUMN,
    SEN_SECTOR_COLUMN,
    SEN_SUBSECTOR_COLUMN,
    SEN_PUNTO_CONEXION_COLUMN,
    SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
    SEN_CLAVE_COLUMN,
    SEN_ID_PC_COLUMN,
)


# =============================================================================
# Dominio final TIPO en Ventas SEN
# =============================================================================

TIPO_REGULADO: Final[str] = "R"
TIPO_LIBRE: Final[str] = "L"
TIPO_LIBRE_DISTRIBUIDORA: Final[str] = "L_D"

VENTAS_SEN_TIPOS_LIBRES: Final[frozenset[str]] = frozenset(
    {
        TIPO_LIBRE,
        TIPO_LIBRE_DISTRIBUIDORA,
    }
)

VENTAS_SEN_ALLOWED_TIPOS: Final[frozenset[str]] = frozenset(
    {
        TIPO_REGULADO,
        *VENTAS_SEN_TIPOS_LIBRES,
    }
)


# =============================================================================
# Dominio fuente Tipo en ENS Mercado Libre
# =============================================================================

ENS_TIPO_LIBRE_VALUE: Final[str] = "LIBRE"
ENS_TIPO_REGULADO_VALUE: Final[str] = "REGULADO"

ENS_MERCADO_LIBRE_ALLOWED_TIPOS: Final[frozenset[str]] = frozenset(
    {
        ENS_TIPO_LIBRE_VALUE,
        ENS_TIPO_REGULADO_VALUE,
    }
)

ENS_MERCADO_LIBRE_INCLUDED_TIPOS: Final[frozenset[str]] = frozenset(
    {
        ENS_TIPO_LIBRE_VALUE,
    }
)

ENS_MERCADO_LIBRE_EXCLUDED_TIPOS: Final[frozenset[str]] = frozenset(
    {
        ENS_TIPO_REGULADO_VALUE,
    }
)


# =============================================================================
# Valores nulos o no informativos
# =============================================================================

VENTAS_SEN_NULL_STRINGS: Final[frozenset[str]] = frozenset(
    {
        "",
        " ",
        "NA",
        "N/A",
        "NAN",
        "NONE",
        "NULL",
        "#N/A",
        "#N/D",
        "#¡N/A!",
    }
)

VENTAS_SEN_EMPTY_ID_PC_VALUES: Final[frozenset[str]] = frozenset(
    {
        "",
        "0",
        "0.0",
        "NA",
        "N/A",
        "NAN",
        "NONE",
        "NULL",
        "#N/A",
        "#N/D",
        "#¡N/A!",
    }
)


# =============================================================================
# Insumo v0.1: ventas reguladas
# =============================================================================

VENTAS_REGULADAS_INPUT_SHEET_NAME: Final[str] = "ventas_reguladas"

REGULADAS_YEAR_COLUMN: Final[str] = "AÑO"
REGULADAS_MONTH_COLUMN: Final[str] = "MES"
REGULADAS_BLOQUE_REGULADO_COLUMN: Final[str] = "Bloque Regulado"
REGULADAS_SUMINISTRADOR_COLUMN: Final[str] = "SUMINISTRADOR"
REGULADAS_VENTAR_COLUMN: Final[str] = "VENTAR"

VENTAS_REGULADAS_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (
    REGULADAS_YEAR_COLUMN,
    REGULADAS_MONTH_COLUMN,
    REGULADAS_BLOQUE_REGULADO_COLUMN,
    REGULADAS_SUMINISTRADOR_COLUMN,
    REGULADAS_VENTAR_COLUMN,
)


# =============================================================================
# Insumo: ENS Mercado Libre
# =============================================================================

ENS_MERCADO_LIBRE_SHEET_NAME: Final[str] = "DATA"

ENS_CLAVE_ANIO_MES_COLUMN: Final[str] = "Clave Año_Mes"
ENS_CLAVE_ANIO_MES_RAW_ALIASES: Final[tuple[str, ...]] = (
    "Clave Año_Mes",
    "\ufeffClave Año_Mes",
)

ENS_BARRA_INFOTECNICA_COLUMN: Final[str] = "BarraInfotecnica"
ENS_BARRA_F_COLUMN: Final[str] = "BarraF"
ENS_ID_BARRA_INFOTECNICA_COLUMN: Final[str] = "IdBarraInfotecnica"
ENS_TIPO_COLUMN: Final[str] = "Tipo"
ENS_CLAVE_COLUMN: Final[str] = "Clave"
ENS_RZ_SOC_CLIENTE_COLUMN: Final[str] = "RzSocCliente"
ENS_RUT_CLIENTE_COLUMN: Final[str] = "RUTCliente"
ENS_DISTRIBUIDORA_CONEC_COLUMN: Final[str] = "Distribuidora_Conec"
ENS_RZ_SOC_SUMINISTRADOR_COLUMN: Final[str] = "RzSocSuministrador"
ENS_RUT_SUMINISTRADOR_COLUMN: Final[str] = "RUTSuministrador"
ENS_MWH_COLUMN: Final[str] = "MWh"
ENS_ID_CLIENTE_COLUMN: Final[str] = "IdCliente"

ENS_MERCADO_LIBRE_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (
    ENS_CLAVE_ANIO_MES_COLUMN,
    ENS_BARRA_INFOTECNICA_COLUMN,
    ENS_BARRA_F_COLUMN,
    ENS_ID_BARRA_INFOTECNICA_COLUMN,
    ENS_TIPO_COLUMN,
    ENS_CLAVE_COLUMN,
    ENS_RZ_SOC_CLIENTE_COLUMN,
    ENS_RUT_CLIENTE_COLUMN,
    ENS_DISTRIBUIDORA_CONEC_COLUMN,
    ENS_RZ_SOC_SUMINISTRADOR_COLUMN,
    ENS_RUT_SUMINISTRADOR_COLUMN,
    ENS_MWH_COLUMN,
    ENS_ID_CLIENTE_COLUMN,
)


# =============================================================================
# Insumo: Tablas de conversión
# =============================================================================

TABLAS_CONVERSION_BARRAS_SHEET_NAME: Final[str] = "Barras"
TABLAS_CONVERSION_CLIENTES_SHEET_NAME: Final[str] = "CLIENTES_pto_ret"

# Índices 1-based, equivalentes a las columnas Excel usadas en el proceso manual.
BARRAS_KEY_COLUMN_INDEX: Final[int] = 1
BARRAS_PUNTO_CONEXION_COLUMN_INDEX: Final[int] = 2
BARRAS_REGION_COLUMN_INDEX: Final[int] = 4

CLIENTES_PTO_RET_KEY_COLUMN_INDEX: Final[int] = 1
CLIENTES_PTO_RET_SECTOR_COLUMN_INDEX: Final[int] = 5
CLIENTES_PTO_RET_SUBSECTOR_COLUMN_INDEX: Final[int] = 6


# =============================================================================
# Insumo: Balance Físico
# =============================================================================

BALANCE_FISICO_SHEET_NAME: Final[str] = "Balance Físico"

# Índices 1-based, equivalentes a columnas Excel D y W.
BALANCE_FISICO_CLAVE_COLUMN_INDEX: Final[int] = 4
BALANCE_FISICO_KEY_COLUMN_INDEX: Final[int] = BALANCE_FISICO_CLAVE_COLUMN_INDEX
BALANCE_FISICO_TIPO_COLUMN_INDEX: Final[int] = 23

BALANCE_FISICO_ALLOWED_TIPOS: Final[frozenset[str]] = VENTAS_SEN_TIPOS_LIBRES


# =============================================================================
# Insumo: Formato Clientes Contratos Dx
# =============================================================================

FORMATO_CLIENTES_CONTRATOS_SHEET_NAME: Final[str] = "CLAVES_CONTRATOS"

# Índices 1-based, equivalentes a columnas Excel B y G.
FORMATO_CLIENTES_CLAVE_COLUMN_INDEX: Final[int] = 2
FORMATO_CLIENTES_ID_PC_COLUMN_INDEX: Final[int] = 7


# =============================================================================
# Diccionario Ventas SEN
# =============================================================================

VENTAS_SEN_DICTIONARY_LOOKUP_SOURCE_COLUMN: Final[str] = SEN_RETIRO_BALANCES_ORIG_COLUMN
VENTAS_SEN_DICTIONARY_LOOKUP_TARGET_COLUMN: Final[str] = SEN_RETIRO_BALANCES_COLUMN

VENTAS_SEN_CLIENT_LOOKUP_SOURCE_COLUMN: Final[str] = SEN_CLIENTE2_COLUMN
VENTAS_SEN_CLIENT_LOOKUP_TARGET_COLUMN: Final[str] = SEN_CLIENTE_COLUMN


# =============================================================================
# Patrones de archivos
# =============================================================================

VENTAS_SEN_OUTPUT_FILENAME_TEMPLATE: Final[str] = "Ventas_SEN_{year}.xlsx"
VENTAS_REGULADAS_FILENAME_TEMPLATE: Final[str] = "ventas_reguladas_{year}.xlsx"

BALANCE_DEFINITIVO_FILENAME_TEMPLATE: Final[str] = "Balance_{yymm}D.xlsm"
BALANCE_FISICO_GLOB_PATTERN_TEMPLATE: Final[str] = "*Balance*{yymm}*.xlsm"

ENS_MERCADO_LIBRE_GLOB_PATTERN_TEMPLATE: Final[str] = "*ENS_Mercado_Libre_{yymm}.xlsx"
TABLAS_CONVERSION_GLOB_PATTERN_TEMPLATE: Final[str] = "*Tablas_conversión_{yymm}.xlsm"
FORMATO_CLIENTES_CONTRATOS_FILENAME_TEMPLATE: Final[str] = (
    "Formato_Clientes_Contratos_Dx_{yymm}.xlsx"
)


# =============================================================================
# Resúmenes equivalentes a TD
# =============================================================================

RESUMEN_TIPO_MES_INDEX_COLUMN: Final[str] = SEN_MONTH_COLUMN
RESUMEN_TIPO_MES_COLUMNS_COLUMN: Final[str] = SEN_TIPO_COLUMN
RESUMEN_TIPO_MES_VALUES_COLUMN: Final[str] = SEN_RETIRO_COLUMN

RESUMEN_DETALLADO_INDEX_COLUMNS: Final[tuple[str, ...]] = (
    SEN_RETIRO_BALANCES_COLUMN,
    SEN_TIPO_COLUMN,
    SEN_CLIENTE_COLUMN,
)
RESUMEN_DETALLADO_COLUMNS_COLUMN: Final[str] = SEN_MONTH_COLUMN
RESUMEN_DETALLADO_VALUES_COLUMN: Final[str] = SEN_RETIRO_COLUMN


# =============================================================================
# Helpers públicos de contrato
# =============================================================================


def get_ventas_sen_data_columns() -> tuple[str, ...]:
    """Retorna las columnas oficiales de la hoja DATA de Ventas SEN."""
    return VENTAS_SEN_DATA_COLUMNS


def get_ventas_sen_required_data_columns() -> tuple[str, ...]:
    """Retorna columnas obligatorias para generar la hoja DATA."""
    return VENTAS_SEN_REQUIRED_DATA_COLUMNS


def get_ventas_sen_allowed_tipos() -> frozenset[str]:
    """Retorna los tipos finales permitidos en Ventas SEN."""
    return VENTAS_SEN_ALLOWED_TIPOS


def get_ventas_sen_tipos_libres() -> frozenset[str]:
    """Retorna los tipos finales permitidos para clientes libres."""
    return VENTAS_SEN_TIPOS_LIBRES


def get_ens_mercado_libre_allowed_tipos() -> frozenset[str]:
    """Retorna valores permitidos en la columna fuente Tipo del ENS."""
    return ENS_MERCADO_LIBRE_ALLOWED_TIPOS


def get_ens_mercado_libre_included_tipos() -> frozenset[str]:
    """Retorna valores ENS que entran al flujo libre."""
    return ENS_MERCADO_LIBRE_INCLUDED_TIPOS


def get_ventas_reguladas_required_columns() -> tuple[str, ...]:
    """Retorna columnas mínimas requeridas desde ventas reguladas v0.1."""
    return VENTAS_REGULADAS_REQUIRED_COLUMNS


def get_ens_mercado_libre_required_columns() -> tuple[str, ...]:
    """Retorna columnas mínimas requeridas desde ENS Mercado Libre."""
    return ENS_MERCADO_LIBRE_REQUIRED_COLUMNS


__all__ = [
    "BALANCE_DEFINITIVO_FILENAME_TEMPLATE",
    "BALANCE_FISICO_ALLOWED_TIPOS",
    "BALANCE_FISICO_CLAVE_COLUMN_INDEX",
    "BALANCE_FISICO_GLOB_PATTERN_TEMPLATE",
    "BALANCE_FISICO_KEY_COLUMN_INDEX",
    "BALANCE_FISICO_SHEET_NAME",
    "BALANCE_FISICO_TIPO_COLUMN_INDEX",
    "BARRAS_KEY_COLUMN_INDEX",
    "BARRAS_PUNTO_CONEXION_COLUMN_INDEX",
    "BARRAS_REGION_COLUMN_INDEX",
    "CLIENTES_PTO_RET_KEY_COLUMN_INDEX",
    "CLIENTES_PTO_RET_SECTOR_COLUMN_INDEX",
    "CLIENTES_PTO_RET_SUBSECTOR_COLUMN_INDEX",
    "ENS_BARRA_F_COLUMN",
    "ENS_BARRA_INFOTECNICA_COLUMN",
    "ENS_CLAVE_ANIO_MES_COLUMN",
    "ENS_CLAVE_ANIO_MES_RAW_ALIASES",
    "ENS_CLAVE_COLUMN",
    "ENS_DISTRIBUIDORA_CONEC_COLUMN",
    "ENS_ID_BARRA_INFOTECNICA_COLUMN",
    "ENS_ID_CLIENTE_COLUMN",
    "ENS_MERCADO_LIBRE_ALLOWED_TIPOS",
    "ENS_MERCADO_LIBRE_EXCLUDED_TIPOS",
    "ENS_MERCADO_LIBRE_GLOB_PATTERN_TEMPLATE",
    "ENS_MERCADO_LIBRE_INCLUDED_TIPOS",
    "ENS_MERCADO_LIBRE_REQUIRED_COLUMNS",
    "ENS_MERCADO_LIBRE_SHEET_NAME",
    "ENS_MWH_COLUMN",
    "ENS_RUT_CLIENTE_COLUMN",
    "ENS_RUT_SUMINISTRADOR_COLUMN",
    "ENS_RZ_SOC_CLIENTE_COLUMN",
    "ENS_RZ_SOC_SUMINISTRADOR_COLUMN",
    "ENS_TIPO_COLUMN",
    "ENS_TIPO_LIBRE_VALUE",
    "ENS_TIPO_REGULADO_VALUE",
    "FORMATO_CLIENTES_CLAVE_COLUMN_INDEX",
    "FORMATO_CLIENTES_CONTRATOS_FILENAME_TEMPLATE",
    "FORMATO_CLIENTES_CONTRATOS_SHEET_NAME",
    "FORMATO_CLIENTES_ID_PC_COLUMN_INDEX",
    "REGULADAS_BLOQUE_REGULADO_COLUMN",
    "REGULADAS_MONTH_COLUMN",
    "REGULADAS_SUMINISTRADOR_COLUMN",
    "REGULADAS_VENTAR_COLUMN",
    "REGULADAS_YEAR_COLUMN",
    "RESUMEN_DETALLADO_COLUMNS_COLUMN",
    "RESUMEN_DETALLADO_INDEX_COLUMNS",
    "RESUMEN_DETALLADO_VALUES_COLUMN",
    "RESUMEN_TIPO_MES_COLUMNS_COLUMN",
    "RESUMEN_TIPO_MES_INDEX_COLUMN",
    "RESUMEN_TIPO_MES_VALUES_COLUMN",
    "SEN_CLAVE_COLUMN",
    "SEN_CLIENTE2_COLUMN",
    "SEN_CLIENTE_COLUMN",
    "SEN_CLIENTE_SUMINISTRADO_COLUMN",
    "SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN",
    "SEN_ENERGIA2_COLUMN",
    "SEN_ID_PC_COLUMN",
    "SEN_MONTH_COLUMN",
    "SEN_PUNTO_CONEXION_COLUMN",
    "SEN_REGION_COLUMN",
    "SEN_RETIRO_BALANCES_COLUMN",
    "SEN_RETIRO_BALANCES_ORIG_COLUMN",
    "SEN_RETIRO_COLUMN",
    "SEN_RUT_CLIENTE_COLUMN",
    "SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN",
    "SEN_SECTOR_COLUMN",
    "SEN_SUBSECTOR_COLUMN",
    "SEN_TIPO_COLUMN",
    "SEN_YEAR_COLUMN",
    "TABLAS_CONVERSION_BARRAS_SHEET_NAME",
    "TABLAS_CONVERSION_CLIENTES_SHEET_NAME",
    "TABLAS_CONVERSION_GLOB_PATTERN_TEMPLATE",
    "TIPO_LIBRE",
    "TIPO_LIBRE_DISTRIBUIDORA",
    "TIPO_REGULADO",
    "VENTAS_REGULADAS_FILENAME_TEMPLATE",
    "VENTAS_REGULADAS_INPUT_SHEET_NAME",
    "VENTAS_REGULADAS_REQUIRED_COLUMNS",
    "VENTAS_SEN_ALERTAS_SHEET_NAME",
    "VENTAS_SEN_ALLOWED_TIPOS",
    "VENTAS_SEN_CLIENT_LOOKUP_SOURCE_COLUMN",
    "VENTAS_SEN_CLIENT_LOOKUP_TARGET_COLUMN",
    "VENTAS_SEN_DATA_COLUMNS",
    "VENTAS_SEN_DATA_SHEET_NAME",
    "VENTAS_SEN_DERIVED_TEXT_COLUMNS",
    "VENTAS_SEN_DICTIONARY_LOOKUP_SOURCE_COLUMN",
    "VENTAS_SEN_DICTIONARY_LOOKUP_TARGET_COLUMN",
    "VENTAS_SEN_DICTIONARY_SHEET_NAME",
    "VENTAS_SEN_EMPTY_ID_PC_VALUES",
    "VENTAS_SEN_NULLABLE_TEXT_COLUMNS",
    "VENTAS_SEN_NULL_STRINGS",
    "VENTAS_SEN_NUMERIC_COLUMNS",
    "VENTAS_SEN_OUTPUT_FILENAME_TEMPLATE",
    "VENTAS_SEN_PERIOD_COLUMNS",
    "VENTAS_SEN_REPORT_SHEET_NAME",
    "VENTAS_SEN_REPORTABLE_VALUE_COLUMNS",
    "VENTAS_SEN_REQUIRED_DATA_COLUMNS",
    "VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME",
    "VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME",
    "VENTAS_SEN_SOURCE_TEXT_COLUMNS",
    "VENTAS_SEN_TIPOS_LIBRES",
    "get_ens_mercado_libre_allowed_tipos",
    "get_ens_mercado_libre_included_tipos",
    "get_ens_mercado_libre_required_columns",
    "get_ventas_reguladas_required_columns",
    "get_ventas_sen_allowed_tipos",
    "get_ventas_sen_data_columns",
    "get_ventas_sen_required_data_columns",
    "get_ventas_sen_tipos_libres",
]
