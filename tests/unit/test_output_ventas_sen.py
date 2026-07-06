from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook

from ventas_interno.outputs.ventas_sen import (
    MissingVentasSenOutputColumnsError,
    VentasSenOutputError,
    VentasSenOutputMonthError,
    VentasSenOutputNumericConversionError,
    VentasSenOutputPathError,
    VentasSenOutputTipoError,
    build_resumen_detallado_dataframe,
    build_resumen_tipo_mes_dataframe,
    build_td_report_dataframe,
    empty_ventas_sen_output_dataframe,
    get_ventas_sen_output_columns,
    merge_incremental_ventas_sen_data,
    prepare_ventas_sen_output_dataframe,
    write_ventas_sen_excel,
)
from ventas_interno.validation import schemas_ventas_sen as schema

_TOTAL_GENERAL_LABEL = "Total general"
_WORKSHEET_ZOOM_SCALE = 80


def _ventas_sen_row(
    *,
    year: object = 2026,
    month: object = 1,
    retiro_balances_orig: object = "GENERADOR A S.A.",
    cliente_suministrado_orig: object = "",
    cliente2: object = "SUM_TEST_A",
    rut_cliente: object = "",
    tipo: object = "R",
    region: object = "",
    sector: object = "",
    subsector: object = "",
    punto_conexion: object = "",
    energia2: object = 100.0,
    retiro_balances: object = "GENERADOR A S.A.",
    cliente_suministrado: object = "GENERADOR A S.A.",
    rut_cliente_punto_conexion: object = "",
    cliente: object = "SUM_TEST_A",
    retiro: object = 100.0,
    clave: object = "",
    id_pc: object = "",
) -> dict[str, object]:
    return {
        schema.SEN_YEAR_COLUMN: year,
        schema.SEN_MONTH_COLUMN: month,
        schema.SEN_RETIRO_BALANCES_ORIG_COLUMN: retiro_balances_orig,
        schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN: cliente_suministrado_orig,
        schema.SEN_CLIENTE2_COLUMN: cliente2,
        schema.SEN_RUT_CLIENTE_COLUMN: rut_cliente,
        schema.SEN_TIPO_COLUMN: tipo,
        schema.SEN_REGION_COLUMN: region,
        schema.SEN_SECTOR_COLUMN: sector,
        schema.SEN_SUBSECTOR_COLUMN: subsector,
        schema.SEN_PUNTO_CONEXION_COLUMN: punto_conexion,
        schema.SEN_ENERGIA2_COLUMN: energia2,
        schema.SEN_RETIRO_BALANCES_COLUMN: retiro_balances,
        schema.SEN_CLIENTE_SUMINISTRADO_COLUMN: cliente_suministrado,
        schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN: rut_cliente_punto_conexion,
        schema.SEN_CLIENTE_COLUMN: cliente,
        schema.SEN_RETIRO_COLUMN: retiro,
        schema.SEN_CLAVE_COLUMN: clave,
        schema.SEN_ID_PC_COLUMN: id_pc,
    }


def _base_ventas_sen_df() -> pd.DataFrame:
    rows = [
        _ventas_sen_row(
            month=1,
            tipo=schema.TIPO_REGULADO,
            cliente2="SUM_REG_A",
            cliente="SUM_REG_A",
            energia2=100.0,
            retiro=100.0,
        ),
        _ventas_sen_row(
            month=2,
            retiro_balances_orig="SUMINISTRADOR LIBRE A",
            cliente_suministrado_orig="SUMINISTRADOR LIBRE A",
            cliente2="CLIENTE LIBRE A",
            rut_cliente="11111111-1",
            tipo=schema.TIPO_LIBRE,
            region="METROPOLITANA",
            sector="INDUSTRIAL",
            subsector="MINERIA",
            punto_conexion="BARRA A",
            energia2=50.0,
            retiro_balances="SUMINISTRADOR LIBRE A",
            cliente_suministrado="SUMINISTRADOR LIBRE A",
            rut_cliente_punto_conexion="11111111-1BARRA A",
            cliente="CLIENTE LIBRE A",
            retiro=50.0,
            clave="CLAVE_A",
            id_pc="ID_PC_A",
        ),
        _ventas_sen_row(
            month=2,
            retiro_balances_orig="SUMINISTRADOR LIBRE B",
            cliente_suministrado_orig="SUMINISTRADOR LIBRE B",
            cliente2="CLIENTE LIBRE B",
            rut_cliente="22222222-2",
            tipo=schema.TIPO_LIBRE_DISTRIBUIDORA,
            region="BIOBIO",
            sector="COMERCIAL",
            subsector="RETAIL",
            punto_conexion="BARRA B",
            energia2=25.0,
            retiro_balances="SUMINISTRADOR LIBRE B",
            cliente_suministrado="SUMINISTRADOR LIBRE B",
            rut_cliente_punto_conexion="22222222-2BARRA B",
            cliente="CLIENTE LIBRE B",
            retiro=25.0,
            clave="CLAVE_B",
            id_pc="ID_PC_B",
        ),
    ]

    return pd.DataFrame(
        rows,
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)


def _single_ventas_sen_df(**overrides: object) -> pd.DataFrame:
    row = _ventas_sen_row(**overrides)

    return pd.DataFrame(
        [row],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)


def _alertas_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "severity": "ADVERTENCIA",
                "code": "FREE_ID_PC_EMPTY",
                "message": "ID_PC está vacío.",
            }
        ]
    )


def _dictionary_df() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "bloque": "ENTIDADES",
                "origen": "GENERADOR A S.A.",
                "homologado": "GENERADOR A S.A.",
                "cliente2": "",
                "cliente": "",
            },
            {
                "bloque": "CLIENTES",
                "origen": "",
                "homologado": "",
                "cliente2": "CLIENTE LIBRE A",
                "cliente": "CLIENTE LIBRE A",
            },
        ]
    )


def test_empty_ventas_sen_output_dataframe_retorna_contrato_oficial() -> None:
    result = empty_ventas_sen_output_dataframe()

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_get_ventas_sen_output_columns_retorna_contrato_oficial() -> None:
    actual_columns = get_ventas_sen_output_columns()

    assert actual_columns == schema.VENTAS_SEN_DATA_COLUMNS


def test_prepare_ventas_sen_output_dataframe_valida_y_ordena_columnas() -> None:
    df = _base_ventas_sen_df()
    df["columna_extra"] = "no debe salir"

    result = prepare_ventas_sen_output_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert "columna_extra" not in result.columns
    assert len(result) == 3


def test_prepare_ventas_sen_output_dataframe_normaliza_tipos_y_textos() -> None:
    df = _single_ventas_sen_df(
        year="2026",
        month="5",
        retiro_balances_orig="  GENERADOR TEST S.A.  ",
        cliente2="  SUM_TEST_A  ",
        tipo=" R ",
        energia2="123.45",
        retiro="123.45",
    )

    result = prepare_ventas_sen_output_dataframe(df)
    row = result.iloc[0]

    assert row[schema.SEN_YEAR_COLUMN] == 2026
    assert row[schema.SEN_MONTH_COLUMN] == 5
    assert row[schema.SEN_TIPO_COLUMN] == schema.TIPO_REGULADO
    assert row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "GENERADOR TEST S.A."
    assert row[schema.SEN_CLIENTE2_COLUMN] == "SUM_TEST_A"
    assert row[schema.SEN_ENERGIA2_COLUMN] == pytest.approx(123.45)
    assert row[schema.SEN_RETIRO_COLUMN] == pytest.approx(123.45)


def test_prepare_ventas_sen_output_dataframe_normaliza_tipo_libre_con_guion() -> None:
    df = _single_ventas_sen_df(
        tipo="L-D",
        rut_cliente="11111111-1",
        clave="CLAVE_A",
    )

    result = prepare_ventas_sen_output_dataframe(df)

    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.TIPO_LIBRE_DISTRIBUIDORA


def test_prepare_ventas_sen_output_dataframe_acepta_numeros_con_coma_decimal() -> None:
    df = _single_ventas_sen_df(
        energia2="1.234,50",
        retiro="1.234,50",
    )

    result = prepare_ventas_sen_output_dataframe(df)

    assert result.loc[0, schema.SEN_ENERGIA2_COLUMN] == pytest.approx(1234.5)
    assert result.loc[0, schema.SEN_RETIRO_COLUMN] == pytest.approx(1234.5)


def test_prepare_ventas_sen_output_dataframe_falla_con_retiro_nulo() -> None:
    df = _single_ventas_sen_df(retiro=None)

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_RETIRO_COLUMN


def test_prepare_ventas_sen_output_dataframe_no_muta_dataframe_original() -> None:
    df = _base_ventas_sen_df()
    original = df.copy(deep=True)

    prepare_ventas_sen_output_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_prepare_ventas_sen_output_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(VentasSenOutputError):
        prepare_ventas_sen_output_dataframe([])  # type: ignore[arg-type]


def test_prepare_ventas_sen_output_dataframe_falla_si_faltan_columnas() -> None:
    df = _base_ventas_sen_df().drop(columns=[schema.SEN_CLIENTE2_COLUMN])

    with pytest.raises(MissingVentasSenOutputColumnsError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    error = exc_info.value

    assert error.missing_columns == (schema.SEN_CLIENTE2_COLUMN,)
    assert error.required_columns == schema.VENTAS_SEN_DATA_COLUMNS


def test_prepare_ventas_sen_output_dataframe_falla_con_year_no_numerico() -> None:
    df = _single_ventas_sen_df(year="year-invalido")

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_YEAR_COLUMN


def test_prepare_ventas_sen_output_dataframe_falla_con_month_no_numerico() -> None:
    df = _single_ventas_sen_df(month="month-invalido")

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_MONTH_COLUMN


def test_prepare_ventas_sen_output_dataframe_falla_con_energia2_no_numerica() -> None:
    df = _single_ventas_sen_df(energia2="energia-invalida")

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_ENERGIA2_COLUMN


def test_prepare_ventas_sen_output_dataframe_falla_con_retiro_no_numerico() -> None:
    df = _single_ventas_sen_df(retiro="retiro-invalido")

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_RETIRO_COLUMN


def test_prepare_ventas_sen_output_dataframe_falla_con_year_no_entero() -> None:
    df = _single_ventas_sen_df(year=2026.5)

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_YEAR_COLUMN


def test_prepare_ventas_sen_output_dataframe_falla_con_month_no_entero() -> None:
    df = _single_ventas_sen_df(month=1.5)

    with pytest.raises(VentasSenOutputNumericConversionError) as exc_info:
        prepare_ventas_sen_output_dataframe(df)

    assert exc_info.value.column == schema.SEN_MONTH_COLUMN


@pytest.mark.parametrize("invalid_month", [0, 13])
def test_prepare_ventas_sen_output_dataframe_falla_con_month_fuera_de_rango(
    invalid_month: int,
) -> None:
    df = _single_ventas_sen_df(month=invalid_month)

    with pytest.raises(VentasSenOutputMonthError):
        prepare_ventas_sen_output_dataframe(df)


def test_prepare_ventas_sen_output_dataframe_falla_con_tipo_invalido() -> None:
    df = _single_ventas_sen_df(tipo="X")

    with pytest.raises(VentasSenOutputTipoError):
        prepare_ventas_sen_output_dataframe(df)


def test_merge_incremental_ventas_sen_data_agrega_mes_nuevo() -> None:
    existing_df = _single_ventas_sen_df(month=1, cliente2="SUM_ENERO", retiro=100.0)
    new_df = _single_ventas_sen_df(month=2, cliente2="SUM_FEBRERO", retiro=200.0)

    result = merge_incremental_ventas_sen_data(existing_df, new_df, months=2)

    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_ENERO",
        "SUM_FEBRERO",
    ]


def test_merge_incremental_ventas_sen_data_reemplaza_mes_existente() -> None:
    existing_df = pd.DataFrame(
        [
            _ventas_sen_row(month=1, cliente2="SUM_ENERO", retiro=100.0),
            _ventas_sen_row(month=2, cliente2="SUM_FEBRERO_ANTIGUO", retiro=200.0),
        ],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)
    new_df = _single_ventas_sen_df(
        month=2,
        cliente2="SUM_FEBRERO_NUEVO",
        retiro=300.0,
    )

    result = merge_incremental_ventas_sen_data(existing_df, new_df, months=2)

    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_ENERO",
        "SUM_FEBRERO_NUEVO",
    ]
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([100.0, 300.0])


def test_merge_incremental_ventas_sen_data_infiere_mes_desde_data_nueva() -> None:
    existing_df = _single_ventas_sen_df(month=1, cliente2="SUM_ENERO")
    new_df = _single_ventas_sen_df(month=2, cliente2="SUM_FEBRERO")

    result = merge_incremental_ventas_sen_data(existing_df, new_df)

    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2]


def test_merge_incremental_ventas_sen_data_falla_si_mes_no_coincide_con_filtro() -> None:
    existing_df = _single_ventas_sen_df(month=1)
    new_df = _single_ventas_sen_df(month=2)

    with pytest.raises(VentasSenOutputMonthError):
        merge_incremental_ventas_sen_data(existing_df, new_df, months=3)


def test_merge_incremental_ventas_sen_data_falla_si_no_puede_inferir_mes() -> None:
    existing_df = _single_ventas_sen_df(month=1)
    new_df = empty_ventas_sen_output_dataframe()

    with pytest.raises(VentasSenOutputMonthError):
        merge_incremental_ventas_sen_data(existing_df, new_df)


def test_build_resumen_tipo_mes_dataframe_genera_totales_por_tipo() -> None:
    df = _base_ventas_sen_df()

    result = build_resumen_tipo_mes_dataframe(df)

    enero = result[result[schema.SEN_MONTH_COLUMN] == 1].iloc[0]
    febrero = result[result[schema.SEN_MONTH_COLUMN] == 2].iloc[0]

    assert enero[schema.TIPO_REGULADO] == pytest.approx(100.0)
    assert enero[schema.TIPO_LIBRE] == pytest.approx(0.0)
    assert enero[schema.TIPO_LIBRE_DISTRIBUIDORA] == pytest.approx(0.0)
    assert enero[_TOTAL_GENERAL_LABEL] == pytest.approx(100.0)

    assert febrero[schema.TIPO_REGULADO] == pytest.approx(0.0)
    assert febrero[schema.TIPO_LIBRE] == pytest.approx(50.0)
    assert febrero[schema.TIPO_LIBRE_DISTRIBUIDORA] == pytest.approx(25.0)
    assert febrero[_TOTAL_GENERAL_LABEL] == pytest.approx(75.0)


def test_build_resumen_tipo_mes_dataframe_retorna_columnas_con_df_vacio() -> None:
    result = build_resumen_tipo_mes_dataframe(empty_ventas_sen_output_dataframe())

    assert list(result.columns) == [
        schema.SEN_MONTH_COLUMN,
        schema.TIPO_REGULADO,
        schema.TIPO_LIBRE,
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        _TOTAL_GENERAL_LABEL,
    ]


def test_build_resumen_detallado_dataframe_genera_resumen_por_cliente() -> None:
    df = _base_ventas_sen_df()

    result = build_resumen_detallado_dataframe(df)

    expected_columns = {
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_TIPO_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
        "MES_01",
        "MES_02",
        _TOTAL_GENERAL_LABEL,
    }

    assert expected_columns.issubset(set(result.columns))


def test_build_td_report_dataframe_genera_reporte_estatico_legacy() -> None:
    df = _base_ventas_sen_df()

    result = build_td_report_dataframe(df)

    assert not result.empty
    assert schema.SEN_RETIRO_BALANCES_COLUMN in result.columns
    assert schema.SEN_TIPO_COLUMN in result.columns
    assert schema.SEN_CLIENTE_COLUMN in result.columns
    assert "MES_01" in result.columns
    assert "MES_02" in result.columns
    assert _TOTAL_GENERAL_LABEL in result.columns


def test_build_td_report_dataframe_retorna_columnas_con_df_vacio_legacy() -> None:
    result = build_td_report_dataframe(empty_ventas_sen_output_dataframe())

    assert list(result.columns) == [
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_TIPO_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
        _TOTAL_GENERAL_LABEL,
    ]


def test_write_ventas_sen_excel_crea_archivo_con_hojas_esperadas(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    result_path = write_ventas_sen_excel(df, output_path, rebuild=True)

    assert result_path == output_path
    assert output_path.exists()

    workbook = load_workbook(output_path, read_only=True)
    actual_sheet_names = set(workbook.sheetnames)

    expected_sheet_names = {
        schema.VENTAS_SEN_DATA_SHEET_NAME,
        schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME,
        schema.VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME,
        schema.VENTAS_SEN_ALERTAS_SHEET_NAME,
        schema.VENTAS_SEN_DICTIONARY_SHEET_NAME,
    }

    assert expected_sheet_names.issubset(actual_sheet_names)
    assert schema.VENTAS_SEN_REPORT_SHEET_NAME not in actual_sheet_names

    workbook.close()


def test_write_ventas_sen_excel_deja_todas_las_hojas_con_zoom_80(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(df, output_path, rebuild=True)

    workbook = load_workbook(output_path, read_only=False, data_only=True)

    for worksheet in workbook.worksheets:
        assert worksheet.sheet_view.zoomScale == _WORKSHEET_ZOOM_SCALE
        assert worksheet.sheet_view.zoomScaleNormal == _WORKSHEET_ZOOM_SCALE

    workbook.close()


def test_write_ventas_sen_excel_escribe_data_con_columnas_oficiales(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(df, output_path, rebuild=True)

    result = pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME,
    )

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert len(result) == 3
    assert sorted(result[schema.SEN_MONTH_COLUMN].unique().tolist()) == [1, 2]


def test_write_ventas_sen_excel_escribe_resumenes_sin_td_duplicada(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(df, output_path, rebuild=True)

    tipo_mes_df = pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME,
    )
    detallado_df = pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_RESUMEN_DETALLADO_SHEET_NAME,
    )
    workbook = load_workbook(output_path, read_only=False, data_only=True)

    assert schema.VENTAS_SEN_REPORT_SHEET_NAME not in workbook.sheetnames

    assert schema.TIPO_REGULADO in tipo_mes_df.columns
    assert schema.TIPO_LIBRE in tipo_mes_df.columns
    assert schema.TIPO_LIBRE_DISTRIBUIDORA in tipo_mes_df.columns
    assert _TOTAL_GENERAL_LABEL in tipo_mes_df.columns

    assert "MES_01" in detallado_df.columns
    assert "MES_02" in detallado_df.columns
    assert _TOTAL_GENERAL_LABEL in detallado_df.columns

    workbook.close()


def test_write_ventas_sen_excel_agrega_grafico_en_resumen_tipo_mes(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(df, output_path, rebuild=True)

    workbook = load_workbook(output_path, read_only=False, data_only=True)
    worksheet = workbook[schema.VENTAS_SEN_RESUMEN_TIPO_MES_SHEET_NAME]
    charts = worksheet._charts

    assert len(charts) == 1

    workbook.close()


def test_write_ventas_sen_excel_publica_alertas_y_diccionario(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(
        df,
        output_path,
        rebuild=True,
        alertas_df=_alertas_df(),
        dictionary_df=_dictionary_df(),
    )

    alertas_result = pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_ALERTAS_SHEET_NAME,
    )
    dictionary_result = pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_DICTIONARY_SHEET_NAME,
    )

    assert len(alertas_result) == 1
    assert alertas_result.loc[0, "code"] == "FREE_ID_PC_EMPTY"

    assert len(dictionary_result) == 2
    assert dictionary_result.loc[0, "bloque"] == "ENTIDADES"
    assert dictionary_result.loc[1, "bloque"] == "CLIENTES"


def test_write_ventas_sen_excel_incremental_agrega_mes_nuevo(
    tmp_path: Path,
) -> None:
    january_df = _single_ventas_sen_df(month=1, cliente2="SUM_ENERO", retiro=100.0)
    february_df = _single_ventas_sen_df(month=2, cliente2="SUM_FEBRERO", retiro=200.0)
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(january_df, output_path, months=1, rebuild=True)
    write_ventas_sen_excel(february_df, output_path, months=2, rebuild=False)

    result = pd.read_excel(output_path, sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME)

    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_ENERO",
        "SUM_FEBRERO",
    ]


def test_write_ventas_sen_excel_incremental_reemplaza_mes_existente(
    tmp_path: Path,
) -> None:
    january_df = _single_ventas_sen_df(month=1, cliente2="SUM_ENERO", retiro=100.0)
    old_february_df = _single_ventas_sen_df(
        month=2,
        cliente2="SUM_FEBRERO_ANTIGUO",
        retiro=200.0,
    )
    new_february_df = _single_ventas_sen_df(
        month=2,
        cliente2="SUM_FEBRERO_NUEVO",
        retiro=300.0,
    )
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    write_ventas_sen_excel(january_df, output_path, months=1, rebuild=True)
    write_ventas_sen_excel(old_february_df, output_path, months=2, rebuild=False)
    write_ventas_sen_excel(new_february_df, output_path, months=2, rebuild=False)

    result = pd.read_excel(output_path, sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME)

    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_ENERO",
        "SUM_FEBRERO_NUEVO",
    ]
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([100.0, 300.0])


def test_write_ventas_sen_excel_falla_con_extension_invalida(
    tmp_path: Path,
) -> None:
    df = _base_ventas_sen_df()
    output_path = tmp_path / "Ventas_SEN_2026.csv"

    with pytest.raises(VentasSenOutputPathError):
        write_ventas_sen_excel(df, output_path)


def test_write_ventas_sen_excel_falla_con_tipo_ruta_invalido() -> None:
    df = _base_ventas_sen_df()

    with pytest.raises(VentasSenOutputPathError):
        write_ventas_sen_excel(df, 123)  # type: ignore[arg-type]


def test_write_ventas_sen_excel_falla_si_mes_no_coincide_con_data(
    tmp_path: Path,
) -> None:
    df = _single_ventas_sen_df(month=2)
    output_path = tmp_path / "Ventas_SEN_2026.xlsx"

    with pytest.raises(VentasSenOutputMonthError):
        write_ventas_sen_excel(df, output_path, months=3)
