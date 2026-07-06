from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.business.ventas_sen_libres import (
    DuplicateVentasSenLibresColumnsError,
    MissingVentasSenLibresColumnsError,
    VentasSenLibresError,
    VentasSenLibresNumericConversionError,
    VentasSenLibresPeriodError,
    VentasSenLibresTipoError,
    build_ventas_sen_libres_dataframe,
    empty_ventas_sen_libres_dataframe,
    get_ventas_sen_libres_required_columns,
)
from ventas_interno.validation import schemas_ventas_sen as schema


def _base_ens_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.ENS_CLAVE_ANIO_MES_COLUMN: ["2605", "2605"],
            schema.ENS_BARRA_INFOTECNICA_COLUMN: ["BARRA INFO A", "BARRA INFO B"],
            schema.ENS_BARRA_F_COLUMN: ["BARRA_F_A", "BARRA_F_B"],
            schema.ENS_ID_BARRA_INFOTECNICA_COLUMN: ["1001", "1002"],
            schema.ENS_TIPO_COLUMN: [
                schema.ENS_TIPO_LIBRE_VALUE,
                schema.ENS_TIPO_LIBRE_VALUE,
            ],
            schema.ENS_CLAVE_COLUMN: ["CLAVE_A", "CLAVE_B"],
            schema.ENS_RZ_SOC_CLIENTE_COLUMN: ["CLIENTE A S.A.", "CLIENTE B S.A."],
            schema.ENS_RUT_CLIENTE_COLUMN: ["11111111-1", "22222222-2"],
            schema.ENS_DISTRIBUIDORA_CONEC_COLUMN: [
                "DISTRIBUIDORA A",
                "DISTRIBUIDORA B",
            ],
            schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN: [
                "SUMINISTRADOR A S.A.",
                "SUMINISTRADOR B S.A.",
            ],
            schema.ENS_RUT_SUMINISTRADOR_COLUMN: ["76111111-1", "76222222-2"],
            schema.ENS_MWH_COLUMN: [123.45, 678.90],
            schema.ENS_ID_CLIENTE_COLUMN: ["ID_CLIENTE_A", "ID_CLIENTE_B"],
        }
    )


def _mixed_ens_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.ENS_CLAVE_ANIO_MES_COLUMN: ["2605", "2605", "2605"],
            schema.ENS_BARRA_INFOTECNICA_COLUMN: [
                "BARRA INFO A",
                "BARRA INFO R",
                "BARRA INFO C",
            ],
            schema.ENS_BARRA_F_COLUMN: ["BARRA_F_A", "BARRA_F_R", "BARRA_F_C"],
            schema.ENS_ID_BARRA_INFOTECNICA_COLUMN: ["1001", "1099", "1003"],
            schema.ENS_TIPO_COLUMN: [
                schema.ENS_TIPO_LIBRE_VALUE,
                schema.ENS_TIPO_REGULADO_VALUE,
                schema.ENS_TIPO_LIBRE_VALUE,
            ],
            schema.ENS_CLAVE_COLUMN: ["CLAVE_A", "CLAVE_R", "CLAVE_C"],
            schema.ENS_RZ_SOC_CLIENTE_COLUMN: [
                "CLIENTE A S.A.",
                "CLIENTE REGULADO S.A.",
                "CLIENTE C S.A.",
            ],
            schema.ENS_RUT_CLIENTE_COLUMN: [
                "11111111-1",
                "99999999-9",
                "33333333-3",
            ],
            schema.ENS_DISTRIBUIDORA_CONEC_COLUMN: [
                "DISTRIBUIDORA A",
                "DISTRIBUIDORA R",
                "DISTRIBUIDORA C",
            ],
            schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN: [
                "SUMINISTRADOR A S.A.",
                "SUMINISTRADOR R S.A.",
                "SUMINISTRADOR C S.A.",
            ],
            schema.ENS_RUT_SUMINISTRADOR_COLUMN: [
                "76111111-1",
                "76999999-9",
                "76333333-3",
            ],
            schema.ENS_MWH_COLUMN: [123.45, 999.99, 333.33],
            schema.ENS_ID_CLIENTE_COLUMN: [
                "ID_CLIENTE_A",
                "ID_CLIENTE_R",
                "ID_CLIENTE_C",
            ],
        }
    )


def _single_ens_df(
    *,
    clave_anio_mes: object = "2605",
    barra_infotecnica: object = "BARRA INFO A",
    barra_f: object = "BARRA_F_A",
    id_barra_infotecnica: object = "1001",
    tipo: object = schema.ENS_TIPO_LIBRE_VALUE,
    clave: object = "CLAVE_A",
    rz_soc_cliente: object = "CLIENTE A S.A.",
    rut_cliente: object = "11111111-1",
    distribuidora_conec: object = "DISTRIBUIDORA A",
    rz_soc_suministrador: object = "SUMINISTRADOR A S.A.",
    rut_suministrador: object = "76111111-1",
    mwh: object = 123.45,
    id_cliente: object = "ID_CLIENTE_A",
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.ENS_CLAVE_ANIO_MES_COLUMN: [clave_anio_mes],
            schema.ENS_BARRA_INFOTECNICA_COLUMN: [barra_infotecnica],
            schema.ENS_BARRA_F_COLUMN: [barra_f],
            schema.ENS_ID_BARRA_INFOTECNICA_COLUMN: [id_barra_infotecnica],
            schema.ENS_TIPO_COLUMN: [tipo],
            schema.ENS_CLAVE_COLUMN: [clave],
            schema.ENS_RZ_SOC_CLIENTE_COLUMN: [rz_soc_cliente],
            schema.ENS_RUT_CLIENTE_COLUMN: [rut_cliente],
            schema.ENS_DISTRIBUIDORA_CONEC_COLUMN: [distribuidora_conec],
            schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN: [rz_soc_suministrador],
            schema.ENS_RUT_SUMINISTRADOR_COLUMN: [rut_suministrador],
            schema.ENS_MWH_COLUMN: [mwh],
            schema.ENS_ID_CLIENTE_COLUMN: [id_cliente],
        }
    )


def test_empty_ventas_sen_libres_dataframe_retorna_contrato_oficial() -> None:
    result = empty_ventas_sen_libres_dataframe()

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_get_ventas_sen_libres_required_columns_retorna_contrato_ens() -> None:
    actual_columns = get_ventas_sen_libres_required_columns()
    expected_columns = schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS

    assert actual_columns == expected_columns


def test_build_libres_dataframe_construye_columnas_oficiales() -> None:
    df = _base_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert len(result) == 2
    assert "col1" not in result.columns
    assert "col2" not in result.columns


def test_build_libres_dataframe_mapea_campos_base() -> None:
    df = _base_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    first_row = result.iloc[0]

    assert first_row[schema.SEN_YEAR_COLUMN] == 2026
    assert first_row[schema.SEN_MONTH_COLUMN] == 5
    assert first_row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "SUMINISTRADOR A S.A."
    assert first_row[schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN] == ("SUMINISTRADOR A S.A.")
    assert first_row[schema.SEN_CLIENTE2_COLUMN] == "CLIENTE A S.A."
    assert first_row[schema.SEN_RUT_CLIENTE_COLUMN] == "11111111-1"
    assert first_row[schema.SEN_TIPO_COLUMN] == schema.ENS_TIPO_LIBRE_VALUE
    assert first_row[schema.SEN_ENERGIA2_COLUMN] == pytest.approx(123.45)
    assert first_row[schema.SEN_RETIRO_COLUMN] == pytest.approx(123.45)
    assert first_row[schema.SEN_CLAVE_COLUMN] == "CLAVE_A"


def test_build_libres_dataframe_marca_filas_como_libre_intermedio() -> None:
    df = _base_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        schema.ENS_TIPO_LIBRE_VALUE,
        schema.ENS_TIPO_LIBRE_VALUE,
    ]
    assert result[schema.SEN_ENERGIA2_COLUMN].tolist() == pytest.approx([123.45, 678.90])
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([123.45, 678.90])


def test_build_libres_dataframe_filtra_solo_tipo_libre() -> None:
    df = _mixed_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    assert result[schema.SEN_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_C"]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "CLIENTE A S.A.",
        "CLIENTE C S.A.",
    ]
    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        schema.ENS_TIPO_LIBRE_VALUE,
        schema.ENS_TIPO_LIBRE_VALUE,
    ]
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([123.45, 333.33])


def test_build_libres_dataframe_retorna_vacio_si_solo_hay_regulados() -> None:
    df = _single_ens_df(
        tipo=schema.ENS_TIPO_REGULADO_VALUE,
        clave="CLAVE_REGULADA",
        mwh="mwh-no-debe-leerse",
    )

    result = build_ventas_sen_libres_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_build_libres_dataframe_deja_campos_enriquecibles_vacios() -> None:
    df = _base_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    empty_columns = (
        schema.SEN_REGION_COLUMN,
        schema.SEN_SECTOR_COLUMN,
        schema.SEN_SUBSECTOR_COLUMN,
        schema.SEN_PUNTO_CONEXION_COLUMN,
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_CLIENTE_SUMINISTRADO_COLUMN,
        schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
        schema.SEN_ID_PC_COLUMN,
    )

    for column in empty_columns:
        assert result[column].tolist() == ["", ""]


def test_build_libres_dataframe_normaliza_textos_operacionales() -> None:
    df = _single_ens_df(
        tipo=f"  {schema.ENS_TIPO_LIBRE_VALUE.lower()}  ",
        clave="  CLAVE_TEST  ",
        rz_soc_cliente="  CLIENTE TEST S.A.  ",
        rut_cliente="  11111111-1  ",
        rz_soc_suministrador="  SUMINISTRADOR TEST S.A.  ",
    )

    result = build_ventas_sen_libres_dataframe(df)

    row = result.iloc[0]

    assert row[schema.SEN_TIPO_COLUMN] == schema.ENS_TIPO_LIBRE_VALUE
    assert row[schema.SEN_CLAVE_COLUMN] == "CLAVE_TEST"
    assert row[schema.SEN_CLIENTE2_COLUMN] == "CLIENTE TEST S.A."
    assert row[schema.SEN_RUT_CLIENTE_COLUMN] == "11111111-1"
    assert row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "SUMINISTRADOR TEST S.A."


def test_build_libres_dataframe_normaliza_enteros_en_textos_operacionales() -> None:
    df = _single_ens_df(
        clave=123456,
        rut_cliente=11111111,
        rz_soc_cliente=98765,
        rz_soc_suministrador=77777,
    )

    result = build_ventas_sen_libres_dataframe(df)

    row = result.iloc[0]

    assert row[schema.SEN_CLAVE_COLUMN] == "123456"
    assert row[schema.SEN_RUT_CLIENTE_COLUMN] == "11111111"
    assert row[schema.SEN_CLIENTE2_COLUMN] == "98765"
    assert row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "77777"


@pytest.mark.parametrize(
    ("source_mwh", "expected_mwh"),
    [
        ("123,45", 123.45),
        ("1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        (" 1234.56 ", 1234.56),
        (1234.56, 1234.56),
    ],
)
def test_build_libres_dataframe_convierte_mwh_operacional(
    source_mwh: object,
    expected_mwh: float,
) -> None:
    df = _single_ens_df(mwh=source_mwh)

    result = build_ventas_sen_libres_dataframe(df)

    assert result.loc[0, schema.SEN_ENERGIA2_COLUMN] == pytest.approx(expected_mwh)
    assert result.loc[0, schema.SEN_RETIRO_COLUMN] == pytest.approx(expected_mwh)


def test_build_libres_dataframe_acepta_yymm_explicito() -> None:
    df = _single_ens_df(clave_anio_mes="")

    result = build_ventas_sen_libres_dataframe(df, yymm="2605")

    assert result.loc[0, schema.SEN_YEAR_COLUMN] == 2026
    assert result.loc[0, schema.SEN_MONTH_COLUMN] == 5


def test_build_libres_dataframe_acepta_year_month_explicitos() -> None:
    df = _single_ens_df(clave_anio_mes="")

    result = build_ventas_sen_libres_dataframe(df, year=2026, month=5)

    assert result.loc[0, schema.SEN_YEAR_COLUMN] == 2026
    assert result.loc[0, schema.SEN_MONTH_COLUMN] == 5


def test_build_libres_dataframe_valida_periodo_explicito_con_data() -> None:
    df = _single_ens_df(clave_anio_mes="2605")

    result = build_ventas_sen_libres_dataframe(df, year=2026, month=5, yymm=2605)

    assert result.loc[0, schema.SEN_YEAR_COLUMN] == 2026
    assert result.loc[0, schema.SEN_MONTH_COLUMN] == 5


def test_build_libres_dataframe_no_muta_dataframe_original() -> None:
    df = _base_ens_df()
    original = df.copy(deep=True)

    build_ventas_sen_libres_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_build_libres_dataframe_ignora_columnas_extra() -> None:
    df = _base_ens_df()
    df["columna_extra"] = "valor auxiliar"

    result = build_ventas_sen_libres_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert "columna_extra" not in result.columns


def test_build_libres_dataframe_normaliza_encabezados_con_bom_y_espacios() -> None:
    df = pd.DataFrame(
        {
            "\ufeffClave Año_Mes ": ["2605"],
            " BarraInfotecnica ": ["BARRA INFO A"],
            " BarraF ": ["BARRA_F_A"],
            " IdBarraInfotecnica ": ["1001"],
            " Tipo ": [schema.ENS_TIPO_LIBRE_VALUE],
            " Clave ": ["CLAVE_A"],
            " RzSocCliente ": ["CLIENTE A S.A."],
            " RUTCliente ": ["11111111-1"],
            " Distribuidora_Conec ": ["DISTRIBUIDORA A"],
            " RzSocSuministrador ": ["SUMINISTRADOR A S.A."],
            " RUTSuministrador ": ["76111111-1"],
            " MWh ": [123.45],
            " IdCliente ": ["ID_CLIENTE_A"],
        }
    )

    result = build_ventas_sen_libres_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert result.loc[0, schema.SEN_YEAR_COLUMN] == 2026
    assert result.loc[0, schema.SEN_MONTH_COLUMN] == 5
    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.ENS_TIPO_LIBRE_VALUE
    assert result.loc[0, schema.SEN_ENERGIA2_COLUMN] == pytest.approx(123.45)


def test_build_libres_dataframe_retorna_vacio_con_dataframe_vacio() -> None:
    df = pd.DataFrame(columns=list(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS))

    result = build_ventas_sen_libres_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_build_libres_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(VentasSenLibresError):
        build_ventas_sen_libres_dataframe([])  # type: ignore[arg-type]


def test_build_libres_dataframe_falla_si_faltan_columnas() -> None:
    df = _base_ens_df().drop(columns=[schema.ENS_CLAVE_COLUMN])

    with pytest.raises(MissingVentasSenLibresColumnsError) as exc_info:
        build_ventas_sen_libres_dataframe(df)

    error = exc_info.value

    assert error.missing_columns == (schema.ENS_CLAVE_COLUMN,)
    assert error.required_columns == schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS


def test_build_libres_dataframe_falla_con_columnas_duplicadas() -> None:
    df = _base_ens_df()
    df["\ufeffClave Año_Mes "] = "2605"

    with pytest.raises(DuplicateVentasSenLibresColumnsError) as exc_info:
        build_ventas_sen_libres_dataframe(df)

    assert exc_info.value.duplicate_columns == (schema.ENS_CLAVE_ANIO_MES_COLUMN,)


def test_build_libres_dataframe_falla_con_mwh_no_numerico() -> None:
    df = _single_ens_df(mwh="mwh-invalido")

    with pytest.raises(VentasSenLibresNumericConversionError) as exc_info:
        build_ventas_sen_libres_dataframe(df)

    assert exc_info.value.column == schema.ENS_MWH_COLUMN


def test_build_libres_dataframe_falla_con_mwh_nulo() -> None:
    df = _single_ens_df(mwh=None)

    with pytest.raises(VentasSenLibresNumericConversionError) as exc_info:
        build_ventas_sen_libres_dataframe(df)

    assert exc_info.value.column == schema.ENS_MWH_COLUMN


@pytest.mark.parametrize(
    "invalid_tipo",
    [
        "L",
        "L_D",
        "R",
        "C",
        "",
        "NA",
    ],
)
def test_build_libres_dataframe_falla_con_tipo_invalido(invalid_tipo: str) -> None:
    df = _single_ens_df(tipo=invalid_tipo)

    with pytest.raises(VentasSenLibresTipoError):
        build_ventas_sen_libres_dataframe(df)


@pytest.mark.parametrize(
    "valid_tipo",
    [
        schema.ENS_TIPO_LIBRE_VALUE,
        schema.ENS_TIPO_REGULADO_VALUE,
        " libre ",
        " regulado ",
    ],
)
def test_build_libres_dataframe_acepta_tipos_fuente_validos(valid_tipo: str) -> None:
    df = _single_ens_df(tipo=valid_tipo)

    result = build_ventas_sen_libres_dataframe(df)

    if valid_tipo.strip().upper() == schema.ENS_TIPO_LIBRE_VALUE:
        assert len(result) == 1
        assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.ENS_TIPO_LIBRE_VALUE
    else:
        assert result.empty


@pytest.mark.parametrize(
    "invalid_yymm",
    [
        True,
        "2600",
        "2613",
        "26A5",
        "260",
        "26051",
        object(),
    ],
)
def test_build_libres_dataframe_falla_con_yymm_invalido(
    invalid_yymm: object,
) -> None:
    df = _single_ens_df(clave_anio_mes="")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df, yymm=invalid_yymm)  # type: ignore[arg-type]


@pytest.mark.parametrize("invalid_year", [1999, 2101, True, "2026"])
def test_build_libres_dataframe_falla_con_year_invalido(invalid_year: object) -> None:
    df = _single_ens_df(clave_anio_mes="")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(
            df,
            year=invalid_year,  # type: ignore[arg-type]
            month=5,
        )


@pytest.mark.parametrize("invalid_month", [0, 13, True, "5"])
def test_build_libres_dataframe_falla_con_month_invalido(
    invalid_month: object,
) -> None:
    df = _single_ens_df(clave_anio_mes="")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(
            df,
            year=2026,
            month=invalid_month,  # type: ignore[arg-type]
        )


def test_build_libres_dataframe_falla_si_periodo_data_es_invalido() -> None:
    df = _single_ens_df(clave_anio_mes="2613")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df)


def test_build_libres_dataframe_falla_si_data_tiene_multiples_periodos() -> None:
    df = _base_ens_df()
    df.loc[1, schema.ENS_CLAVE_ANIO_MES_COLUMN] = "2606"

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df)


def test_build_libres_dataframe_falla_si_no_puede_resolver_periodo() -> None:
    df = _single_ens_df(clave_anio_mes="")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df)


def test_build_libres_dataframe_falla_si_yymm_no_coincide_con_year() -> None:
    df = _single_ens_df(clave_anio_mes="2605")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df, year=2027, yymm="2605")


def test_build_libres_dataframe_falla_si_yymm_no_coincide_con_month() -> None:
    df = _single_ens_df(clave_anio_mes="2605")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df, month=6, yymm="2605")


def test_build_libres_dataframe_falla_si_data_no_coincide_con_year() -> None:
    df = _single_ens_df(clave_anio_mes="2605")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df, year=2027)


def test_build_libres_dataframe_falla_si_data_no_coincide_con_month() -> None:
    df = _single_ens_df(clave_anio_mes="2605")

    with pytest.raises(VentasSenLibresPeriodError):
        build_ventas_sen_libres_dataframe(df, month=6)


def test_build_libres_dataframe_conserva_orden_de_registros_libres() -> None:
    df = _mixed_ens_df()

    result = build_ventas_sen_libres_dataframe(df)

    assert result[schema.SEN_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_C"]


def test_build_libres_dataframe_reset_index_en_salida() -> None:
    df = _base_ens_df()
    filtered_df = df.iloc[[1]].copy()

    result = build_ventas_sen_libres_dataframe(filtered_df)

    assert result.index.tolist() == [0]
    assert result.loc[0, schema.SEN_CLAVE_COLUMN] == "CLAVE_B"
