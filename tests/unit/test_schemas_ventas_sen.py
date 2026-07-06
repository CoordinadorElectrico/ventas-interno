from __future__ import annotations

import pytest

from ventas_interno.validation import schemas_ventas_sen as schema


def test_ventas_sen_data_columns_define_contrato_oficial_sin_columnas_legacy() -> None:
    expected_columns = (
        "AÑO",
        "MES",
        "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS_O",
        "CLIENTE SUMINISTRADO POR_O",
        "CLIENTE2",
        "RUTCLIENTE",
        "TIPO",
        "REGION",
        "SECTOR",
        "SUBSECTOR",
        "PUNTO DE CONEXIÓN",
        "ENERGIA2",
        "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS",
        "CLIENTE SUMINISTRADO POR",
        "RUTCLIENTEPUNTO DE CONEXIÓN",
        "CLIENTE",
        "RETIRO",
        "clave",
        "ID_PC",
    )

    actual_columns = schema.VENTAS_SEN_DATA_COLUMNS
    actual_helper_columns = schema.get_ventas_sen_data_columns()

    assert actual_columns == expected_columns
    assert actual_helper_columns == expected_columns
    assert "col1" not in actual_columns
    assert "col2" not in actual_columns


def test_ventas_sen_data_columns_no_tiene_columnas_duplicadas() -> None:
    columns = schema.VENTAS_SEN_DATA_COLUMNS

    assert len(columns) == len(set(columns))


def test_ventas_sen_required_data_columns_coinciden_con_data_columns() -> None:
    expected_columns = schema.VENTAS_SEN_DATA_COLUMNS
    actual_required_columns = schema.VENTAS_SEN_REQUIRED_DATA_COLUMNS
    actual_helper_columns = schema.get_ventas_sen_required_data_columns()

    assert actual_required_columns == expected_columns
    assert actual_helper_columns == expected_columns


def test_ventas_sen_sheet_names_son_los_esperados() -> None:
    actual_sheet_names = {
        "data": schema.VENTAS_SEN_DATA_SHEET_NAME,
        "report": schema.VENTAS_SEN_REPORT_SHEET_NAME,
        "dictionary": schema.VENTAS_SEN_DICTIONARY_SHEET_NAME,
        "alertas": schema.VENTAS_SEN_ALERTAS_SHEET_NAME,
        "resumen_tipo_mes": schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME,
        "resumen_detallado": schema.VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME,
    }

    expected_sheet_names = {
        "data": "DATA",
        "report": "TD",
        "dictionary": "diccionario",
        "alertas": "alertas",
        "resumen_tipo_mes": "resumen_tipo_mes",
        "resumen_detallado": "resumen_detallado",
    }

    assert actual_sheet_names == expected_sheet_names


def test_ventas_sen_period_columns_estan_en_contrato_data() -> None:
    expected_columns = (
        schema.SEN_YEAR_COLUMN,
        schema.SEN_MONTH_COLUMN,
    )
    actual_columns = schema.VENTAS_SEN_PERIOD_COLUMNS

    assert actual_columns == expected_columns
    assert _is_subset(actual_columns, schema.VENTAS_SEN_DATA_COLUMNS)


def test_ventas_sen_source_text_columns_estan_en_contrato_data() -> None:
    expected_columns = (
        schema.SEN_RETIRO_BALANCES_ORIG_COLUMN,
        schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN,
        schema.SEN_CLIENTE2_COLUMN,
        schema.SEN_RUT_CLIENTE_COLUMN,
        schema.SEN_REGION_COLUMN,
        schema.SEN_SECTOR_COLUMN,
        schema.SEN_SUBSECTOR_COLUMN,
        schema.SEN_PUNTO_CONEXION_COLUMN,
        schema.SEN_CLAVE_COLUMN,
        schema.SEN_ID_PC_COLUMN,
    )
    actual_columns = schema.VENTAS_SEN_SOURCE_TEXT_COLUMNS

    assert actual_columns == expected_columns
    assert _is_subset(actual_columns, schema.VENTAS_SEN_DATA_COLUMNS)


def test_ventas_sen_derived_text_columns_estan_en_contrato_data() -> None:
    expected_columns = (
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_CLIENTE_SUMINISTRADO_COLUMN,
        schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
    )
    actual_columns = schema.VENTAS_SEN_DERIVED_TEXT_COLUMNS

    assert actual_columns == expected_columns
    assert _is_subset(actual_columns, schema.VENTAS_SEN_DATA_COLUMNS)


def test_ventas_sen_numeric_columns_estan_en_contrato_data() -> None:
    expected_columns = (
        schema.SEN_ENERGIA2_COLUMN,
        schema.SEN_RETIRO_COLUMN,
    )
    actual_columns = schema.VENTAS_SEN_NUMERIC_COLUMNS

    assert actual_columns == expected_columns
    assert _is_subset(actual_columns, schema.VENTAS_SEN_DATA_COLUMNS)


def test_ventas_sen_reportable_value_columns_son_energia_y_retiro() -> None:
    expected_columns = (
        schema.SEN_ENERGIA2_COLUMN,
        schema.SEN_RETIRO_COLUMN,
    )
    actual_columns = schema.VENTAS_SEN_REPORTABLE_VALUE_COLUMNS

    assert actual_columns == expected_columns


def test_ventas_sen_nullable_text_columns_estan_en_contrato_data() -> None:
    nullable_columns = schema.VENTAS_SEN_NULLABLE_TEXT_COLUMNS

    assert _is_subset(nullable_columns, schema.VENTAS_SEN_DATA_COLUMNS)


def test_ventas_sen_tipos_permitidos() -> None:
    expected_allowed_tipos = frozenset({"R", "L", "L_D"})
    expected_tipos_libres = frozenset({"L", "L_D"})

    actual_tipo_regulado = schema.TIPO_REGULADO
    actual_tipo_libre = schema.TIPO_LIBRE
    actual_tipo_libre_distribuidora = schema.TIPO_LIBRE_DISTRIBUIDORA
    actual_allowed_tipos = schema.VENTAS_SEN_ALLOWED_TIPOS
    actual_helper_allowed_tipos = schema.get_ventas_sen_allowed_tipos()
    actual_tipos_libres = schema.VENTAS_SEN_TIPOS_LIBRES

    assert actual_tipo_regulado == "R"
    assert actual_tipo_libre == "L"
    assert actual_tipo_libre_distribuidora == "L_D"
    assert actual_allowed_tipos == expected_allowed_tipos
    assert actual_helper_allowed_tipos == expected_allowed_tipos
    assert actual_tipos_libres == expected_tipos_libres
    assert actual_tipo_regulado not in actual_tipos_libres


def test_ventas_sen_null_strings_incluyen_valores_no_informativos_usuales() -> None:
    expected_values = {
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

    assert expected_values.issubset(schema.VENTAS_SEN_NULL_STRINGS)


def test_ventas_sen_empty_id_pc_values_incluyen_cero_y_nulos_operacionales() -> None:
    expected_values = {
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

    assert expected_values.issubset(schema.VENTAS_SEN_EMPTY_ID_PC_VALUES)


def test_ventas_reguladas_input_contract() -> None:
    expected_columns = (
        "AÑO",
        "MES",
        "Bloque Regulado",
        "SUMINISTRADOR",
        "VENTAR",
    )

    actual_sheet_name = schema.VENTAS_REGULADAS_INPUT_SHEET_NAME
    actual_required_columns = schema.VENTAS_REGULADAS_REQUIRED_COLUMNS
    actual_helper_columns = schema.get_ventas_reguladas_required_columns()

    assert actual_sheet_name == "ventas_reguladas"
    assert actual_required_columns == expected_columns
    assert actual_helper_columns == expected_columns


def test_ventas_reguladas_column_constants() -> None:
    actual_columns = {
        "year": schema.REGULADAS_YEAR_COLUMN,
        "month": schema.REGULADAS_MONTH_COLUMN,
        "bloque": schema.REGULADAS_BLOQUE_REGULADO_COLUMN,
        "suministrador": schema.REGULADAS_SUMINISTRADOR_COLUMN,
        "ventar": schema.REGULADAS_VENTAR_COLUMN,
    }

    expected_columns = {
        "year": "AÑO",
        "month": "MES",
        "bloque": "Bloque Regulado",
        "suministrador": "SUMINISTRADOR",
        "ventar": "VENTAR",
    }

    assert actual_columns == expected_columns


def test_ens_mercado_libre_contract() -> None:
    expected_columns = (
        "Clave Año_Mes",
        "BarraInfotecnica",
        "BarraF",
        "IdBarraInfotecnica",
        "Tipo",
        "Clave",
        "RzSocCliente",
        "RUTCliente",
        "Distribuidora_Conec",
        "RzSocSuministrador",
        "RUTSuministrador",
        "MWh",
        "IdCliente",
    )

    actual_sheet_name = schema.ENS_MERCADO_LIBRE_SHEET_NAME
    actual_required_columns = schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
    actual_helper_columns = schema.get_ens_mercado_libre_required_columns()

    assert actual_sheet_name == "DATA"
    assert actual_required_columns == expected_columns
    assert actual_helper_columns == expected_columns


def test_ens_clave_anio_mes_declara_alias_con_bom() -> None:
    expected_aliases = (
        "Clave Año_Mes",
        "\ufeffClave Año_Mes",
    )

    actual_column = schema.ENS_CLAVE_ANIO_MES_COLUMN
    actual_aliases = schema.ENS_CLAVE_ANIO_MES_RAW_ALIASES

    assert actual_column == "Clave Año_Mes"
    assert actual_aliases == expected_aliases


def test_ens_column_constants() -> None:
    actual_columns = {
        "barra_infotecnica": schema.ENS_BARRA_INFOTECNICA_COLUMN,
        "barra_f": schema.ENS_BARRA_F_COLUMN,
        "id_barra_infotecnica": schema.ENS_ID_BARRA_INFOTECNICA_COLUMN,
        "tipo": schema.ENS_TIPO_COLUMN,
        "clave": schema.ENS_CLAVE_COLUMN,
        "rz_soc_cliente": schema.ENS_RZ_SOC_CLIENTE_COLUMN,
        "rut_cliente": schema.ENS_RUT_CLIENTE_COLUMN,
        "distribuidora_conec": schema.ENS_DISTRIBUIDORA_CONEC_COLUMN,
        "rz_soc_suministrador": schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN,
        "rut_suministrador": schema.ENS_RUT_SUMINISTRADOR_COLUMN,
        "mwh": schema.ENS_MWH_COLUMN,
        "id_cliente": schema.ENS_ID_CLIENTE_COLUMN,
    }

    expected_columns = {
        "barra_infotecnica": "BarraInfotecnica",
        "barra_f": "BarraF",
        "id_barra_infotecnica": "IdBarraInfotecnica",
        "tipo": "Tipo",
        "clave": "Clave",
        "rz_soc_cliente": "RzSocCliente",
        "rut_cliente": "RUTCliente",
        "distribuidora_conec": "Distribuidora_Conec",
        "rz_soc_suministrador": "RzSocSuministrador",
        "rut_suministrador": "RUTSuministrador",
        "mwh": "MWh",
        "id_cliente": "IdCliente",
    }

    assert actual_columns == expected_columns


def test_tablas_conversion_contract() -> None:
    actual_contract = {
        "barras_sheet": schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME,
        "clientes_sheet": schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME,
        "barras_key_index": schema.BARRAS_KEY_COLUMN_INDEX,
        "barras_punto_conexion_index": schema.BARRAS_PUNTO_CONEXION_COLUMN_INDEX,
        "barras_region_index": schema.BARRAS_REGION_COLUMN_INDEX,
        "clientes_key_index": schema.CLIENTES_PTO_RET_KEY_COLUMN_INDEX,
        "clientes_sector_index": schema.CLIENTES_PTO_RET_SECTOR_COLUMN_INDEX,
        "clientes_subsector_index": schema.CLIENTES_PTO_RET_SUBSECTOR_COLUMN_INDEX,
    }

    expected_contract = {
        "barras_sheet": "Barras",
        "clientes_sheet": "CLIENTES_pto_ret",
        "barras_key_index": 1,
        "barras_punto_conexion_index": 2,
        "barras_region_index": 4,
        "clientes_key_index": 1,
        "clientes_sector_index": 5,
        "clientes_subsector_index": 6,
    }

    assert actual_contract == expected_contract


def test_balance_fisico_contract() -> None:
    actual_contract = {
        "sheet": schema.BALANCE_FISICO_SHEET_NAME,
        "clave_index": schema.BALANCE_FISICO_CLAVE_COLUMN_INDEX,
        "tipo_index": schema.BALANCE_FISICO_TIPO_COLUMN_INDEX,
        "allowed_tipos": schema.BALANCE_FISICO_ALLOWED_TIPOS,
    }

    expected_contract = {
        "sheet": "Balance Físico",
        "clave_index": 4,
        "tipo_index": 23,
        "allowed_tipos": frozenset({"L", "L_D"}),
    }

    assert actual_contract == expected_contract
    assert schema.TIPO_REGULADO not in schema.BALANCE_FISICO_ALLOWED_TIPOS


def test_formato_clientes_contratos_contract() -> None:
    actual_contract = {
        "sheet": schema.FORMATO_CLIENTES_CONTRATOS_SHEET_NAME,
        "clave_index": schema.FORMATO_CLIENTES_CLAVE_COLUMN_INDEX,
        "id_pc_index": schema.FORMATO_CLIENTES_ID_PC_COLUMN_INDEX,
    }

    expected_contract = {
        "sheet": "CLAVES_CONTRATOS",
        "clave_index": 2,
        "id_pc_index": 7,
    }

    assert actual_contract == expected_contract


def test_ventas_sen_dictionary_lookup_contract() -> None:
    actual_contract = {
        "lookup_source": schema.VENTAS_SEN_DICTIONARY_LOOKUP_SOURCE_COLUMN,
        "lookup_target": schema.VENTAS_SEN_DICTIONARY_LOOKUP_TARGET_COLUMN,
        "client_source": schema.VENTAS_SEN_CLIENT_LOOKUP_SOURCE_COLUMN,
        "client_target": schema.VENTAS_SEN_CLIENT_LOOKUP_TARGET_COLUMN,
    }

    expected_contract = {
        "lookup_source": schema.SEN_RETIRO_BALANCES_ORIG_COLUMN,
        "lookup_target": schema.SEN_RETIRO_BALANCES_COLUMN,
        "client_source": schema.SEN_CLIENTE2_COLUMN,
        "client_target": schema.SEN_CLIENTE_COLUMN,
    }

    assert actual_contract == expected_contract


@pytest.mark.parametrize(
    ("template", "expected"),
    [
        (
            schema.VENTAS_SEN_OUTPUT_FILENAME_TEMPLATE,
            "Ventas_SEN_2026.xlsx",
        ),
        (
            schema.VENTAS_REGULADAS_FILENAME_TEMPLATE,
            "ventas_reguladas_2026.xlsx",
        ),
    ],
)
def test_filename_templates_con_year(template: str, expected: str) -> None:
    actual_filename = template.format(year=2026)

    assert actual_filename == expected


def test_balance_definitivo_filename_template() -> None:
    actual_filename = schema.BALANCE_DEFINITIVO_FILENAME_TEMPLATE.format(yymm="2605")

    assert actual_filename == "Balance_2605D.xlsm"


def test_monthly_glob_patterns() -> None:
    actual_patterns = {
        "ens": schema.ENS_MERCADO_LIBRE_GLOB_PATTERN_TEMPLATE.format(yymm="2605"),
        "tablas": schema.TABLAS_CONVERSION_GLOB_PATTERN_TEMPLATE.format(yymm="2605"),
        "formato": schema.FORMATO_CLIENTES_CONTRATOS_FILENAME_TEMPLATE.format(yymm="2605"),
    }

    expected_patterns = {
        "ens": "*ENS_Mercado_Libre_2605.xlsx",
        "tablas": "*Tablas_conversión_2605.xlsm",
        "formato": "Formato_Clientes_Contratos_Dx_2605.xlsx",
    }

    assert actual_patterns == expected_patterns


def test_resumen_tipo_mes_contract() -> None:
    actual_contract = {
        "index": schema.RESUMEN_TIPO_MES_INDEX_COLUMN,
        "columns": schema.RESUMEN_TIPO_MES_COLUMNS_COLUMN,
        "values": schema.RESUMEN_TIPO_MES_VALUES_COLUMN,
    }

    expected_contract = {
        "index": schema.SEN_MONTH_COLUMN,
        "columns": schema.SEN_TIPO_COLUMN,
        "values": schema.SEN_RETIRO_COLUMN,
    }

    assert actual_contract == expected_contract


def test_resumen_detallado_contract() -> None:
    actual_contract = {
        "index": schema.RESUMEN_DETALLADO_INDEX_COLUMNS,
        "columns": schema.RESUMEN_DETALLADO_COLUMNS_COLUMN,
        "values": schema.RESUMEN_DETALLADO_VALUES_COLUMN,
    }

    expected_contract = {
        "index": (
            schema.SEN_RETIRO_BALANCES_COLUMN,
            schema.SEN_TIPO_COLUMN,
            schema.SEN_CLIENTE_COLUMN,
        ),
        "columns": schema.SEN_MONTH_COLUMN,
        "values": schema.SEN_RETIRO_COLUMN,
    }

    assert actual_contract == expected_contract


def test_public_helpers_retornan_tipos_inmutables() -> None:
    assert isinstance(schema.get_ventas_sen_data_columns(), tuple)
    assert isinstance(schema.get_ventas_sen_required_data_columns(), tuple)
    assert isinstance(schema.get_ventas_sen_allowed_tipos(), frozenset)
    assert isinstance(schema.get_ventas_reguladas_required_columns(), tuple)
    assert isinstance(schema.get_ens_mercado_libre_required_columns(), tuple)


def test_all_exports_are_defined_in_module() -> None:
    missing_exports = [name for name in schema.__all__ if not hasattr(schema, name)]

    assert missing_exports == []


def test_no_legacy_col1_col2_exports() -> None:
    exported_names = set(schema.__all__)

    assert "SEN_COL1_COLUMN" not in exported_names
    assert "SEN_COL2_COLUMN" not in exported_names
    assert "col1" not in schema.VENTAS_SEN_DATA_COLUMNS
    assert "col2" not in schema.VENTAS_SEN_DATA_COLUMNS


def _is_subset(values: tuple[str, ...], reference: tuple[str, ...]) -> bool:
    return set(values).issubset(reference)
