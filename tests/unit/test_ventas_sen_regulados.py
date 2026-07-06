from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.business.ventas_sen_regulados import (
    MissingVentasSenReguladosColumnsError,
    VentasSenReguladosError,
    VentasSenReguladosMonthError,
    VentasSenReguladosNumericConversionError,
    build_ventas_sen_regulados_dataframe,
    empty_ventas_sen_regulados_dataframe,
    get_ventas_sen_regulados_required_columns,
)
from ventas_interno.validation import schemas_ventas_sen as schema


def _base_ventas_reguladas_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.REGULADAS_YEAR_COLUMN: [2026, 2026, 2026],
            schema.REGULADAS_MONTH_COLUMN: [1, 2, 2],
            schema.REGULADAS_BLOQUE_REGULADO_COLUMN: [
                "SUM_CGE_A",
                "SUM_FRONTEL_A",
                "SUM_MATAQUITO_A",
            ],
            schema.REGULADAS_SUMINISTRADOR_COLUMN: [
                "GENERADOR A S.A.",
                "GENERADOR B S.A.",
                "GENERADOR C S.A.",
            ],
            schema.REGULADAS_VENTAR_COLUMN: [
                1000.25,
                2000.50,
                3000.75,
            ],
        }
    )


def _ventas_reguladas_df(
    *,
    year: object = 2026,
    month: object = 1,
    bloque_regulado: object = "SUM_TEST_A",
    suministrador: object = "GENERADOR TEST S.A.",
    ventar: object = 123.45,
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.REGULADAS_YEAR_COLUMN: [year],
            schema.REGULADAS_MONTH_COLUMN: [month],
            schema.REGULADAS_BLOQUE_REGULADO_COLUMN: [bloque_regulado],
            schema.REGULADAS_SUMINISTRADOR_COLUMN: [suministrador],
            schema.REGULADAS_VENTAR_COLUMN: [ventar],
        }
    )


def test_empty_ventas_sen_regulados_dataframe_retorna_contrato_oficial() -> None:
    result = empty_ventas_sen_regulados_dataframe()

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_get_ventas_sen_regulados_required_columns_retorna_contrato_entrada() -> None:
    actual_columns = get_ventas_sen_regulados_required_columns()
    expected_columns = schema.VENTAS_REGULADAS_REQUIRED_COLUMNS

    assert actual_columns == expected_columns


def test_build_dataframe_construye_columnas_oficiales() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert len(result) == 3
    assert "col1" not in result.columns
    assert "col2" not in result.columns


def test_build_dataframe_mapea_campos_regulados_base() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    first_row = result.iloc[0]

    assert first_row[schema.SEN_YEAR_COLUMN] == 2026
    assert first_row[schema.SEN_MONTH_COLUMN] == 1
    assert first_row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "GENERADOR A S.A."
    assert first_row[schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN] == ""
    assert first_row[schema.SEN_CLIENTE2_COLUMN] == "SUM_CGE_A"
    assert first_row[schema.SEN_TIPO_COLUMN] == schema.TIPO_REGULADO
    assert first_row[schema.SEN_ENERGIA2_COLUMN] == pytest.approx(1000.25)
    assert first_row[schema.SEN_RETIRO_COLUMN] == pytest.approx(1000.25)


def test_build_dataframe_deja_campos_texto_derivados_vacios() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    text_columns = (
        schema.SEN_RUT_CLIENTE_COLUMN,
        schema.SEN_REGION_COLUMN,
        schema.SEN_SECTOR_COLUMN,
        schema.SEN_SUBSECTOR_COLUMN,
        schema.SEN_PUNTO_CONEXION_COLUMN,
        schema.SEN_RETIRO_BALANCES_COLUMN,
        schema.SEN_CLIENTE_SUMINISTRADO_COLUMN,
        schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN,
        schema.SEN_CLIENTE_COLUMN,
        schema.SEN_CLAVE_COLUMN,
        schema.SEN_ID_PC_COLUMN,
    )

    for column in text_columns:
        assert result[column].tolist() == ["", "", ""]


def test_build_dataframe_asigna_retiro_igual_a_energia2_para_regulados() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    assert result[schema.SEN_ENERGIA2_COLUMN].tolist() == pytest.approx([1000.25, 2000.50, 3000.75])
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([1000.25, 2000.50, 3000.75])


def test_build_dataframe_asigna_tipo_r_a_todos_los_registros() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    assert result[schema.SEN_TIPO_COLUMN].tolist() == ["R", "R", "R"]


def test_build_dataframe_no_muta_dataframe_original() -> None:
    df = _base_ventas_reguladas_df()
    original = df.copy(deep=True)

    build_ventas_sen_regulados_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_build_dataframe_ignora_columnas_extra() -> None:
    df = _base_ventas_reguladas_df()
    df["columna_extra"] = "valor no usado"

    result = build_ventas_sen_regulados_dataframe(df)

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert "columna_extra" not in result.columns


def test_build_dataframe_normaliza_textos() -> None:
    df = _ventas_reguladas_df(
        bloque_regulado="  SUM_TEST_A  ",
        suministrador="  GENERADOR TEST S.A.  ",
    )

    result = build_ventas_sen_regulados_dataframe(df)

    row = result.iloc[0]

    assert row[schema.SEN_CLIENTE2_COLUMN] == "SUM_TEST_A"
    assert row[schema.SEN_RETIRO_BALANCES_ORIG_COLUMN] == "GENERADOR TEST S.A."


def test_build_dataframe_acepta_strings_numericos() -> None:
    df = _ventas_reguladas_df(
        year="2026",
        month="5",
        ventar="123.45",
    )

    result = build_ventas_sen_regulados_dataframe(df)

    row = result.iloc[0]

    assert row[schema.SEN_YEAR_COLUMN] == 2026
    assert row[schema.SEN_MONTH_COLUMN] == 5
    assert row[schema.SEN_ENERGIA2_COLUMN] == pytest.approx(123.45)
    assert row[schema.SEN_RETIRO_COLUMN] == pytest.approx(123.45)


def test_build_dataframe_filtra_un_mes() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df, months=1)

    assert len(result) == 1
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == ["SUM_CGE_A"]


def test_build_dataframe_filtra_varios_meses() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df, months=[2])

    assert len(result) == 2
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [2, 2]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_FRONTEL_A",
        "SUM_MATAQUITO_A",
    ]


def test_build_dataframe_filtra_meses_sin_duplicar_filtro() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df, months=[2, 2, 1])

    assert len(result) == 3
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [1, 2, 2]


def test_build_dataframe_retorna_vacio_si_mes_no_existe() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df, months=12)

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_build_dataframe_retorna_vacio_con_dataframe_vacio() -> None:
    df = pd.DataFrame(columns=list(schema.VENTAS_REGULADAS_REQUIRED_COLUMNS))

    result = build_ventas_sen_regulados_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS


def test_build_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(VentasSenReguladosError):
        build_ventas_sen_regulados_dataframe([])  # type: ignore[arg-type]


def test_build_dataframe_falla_si_faltan_columnas() -> None:
    df = _base_ventas_reguladas_df().drop(columns=[schema.REGULADAS_SUMINISTRADOR_COLUMN])

    with pytest.raises(MissingVentasSenReguladosColumnsError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    error = exc_info.value

    assert error.missing_columns == (schema.REGULADAS_SUMINISTRADOR_COLUMN,)
    assert error.required_columns == schema.VENTAS_REGULADAS_REQUIRED_COLUMNS


def test_build_dataframe_falla_con_ventar_no_numerico() -> None:
    df = _ventas_reguladas_df(ventar="no-numerico")

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_VENTAR_COLUMN


def test_build_dataframe_falla_con_year_no_numerico() -> None:
    df = _ventas_reguladas_df(year="year-invalido")

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_YEAR_COLUMN


def test_build_dataframe_falla_con_month_no_numerico() -> None:
    df = _ventas_reguladas_df(month="month-invalido")

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_MONTH_COLUMN


def test_build_dataframe_falla_con_year_no_entero() -> None:
    df = _ventas_reguladas_df(year=2026.5)

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_YEAR_COLUMN


@pytest.mark.parametrize("invalid_month", [0, 13])
def test_build_dataframe_falla_con_month_fuera_de_rango(
    invalid_month: int,
) -> None:
    df = _ventas_reguladas_df(month=invalid_month)

    with pytest.raises(VentasSenReguladosMonthError):
        build_ventas_sen_regulados_dataframe(df)


def test_build_dataframe_falla_con_month_no_entero() -> None:
    df = _ventas_reguladas_df(month=1.5)

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_MONTH_COLUMN


def test_build_dataframe_falla_con_ventar_nulo() -> None:
    df = _ventas_reguladas_df(ventar=None)

    with pytest.raises(VentasSenReguladosNumericConversionError) as exc_info:
        build_ventas_sen_regulados_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_VENTAR_COLUMN


@pytest.mark.parametrize("invalid_filter", [0, 13, True, False])
def test_build_dataframe_falla_con_filtro_mes_invalido(
    invalid_filter: int | bool,
) -> None:
    df = _base_ventas_reguladas_df()

    with pytest.raises(VentasSenReguladosMonthError):
        build_ventas_sen_regulados_dataframe(df, months=invalid_filter)


@pytest.mark.parametrize(
    "invalid_filter",
    [
        [1, 0],
        [1, 13],
        [1, True],
        [1, "2"],
    ],
)
def test_build_dataframe_falla_con_lista_meses_invalida(
    invalid_filter: list[object],
) -> None:
    df = _base_ventas_reguladas_df()

    with pytest.raises(VentasSenReguladosMonthError):
        build_ventas_sen_regulados_dataframe(df, months=invalid_filter)


def test_build_dataframe_conserva_orden_de_registros() -> None:
    df = _base_ventas_reguladas_df()

    result = build_ventas_sen_regulados_dataframe(df)

    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_CGE_A",
        "SUM_FRONTEL_A",
        "SUM_MATAQUITO_A",
    ]


def test_build_dataframe_reset_index_en_salida() -> None:
    df = _base_ventas_reguladas_df()
    filtered_df = df[df[schema.REGULADAS_MONTH_COLUMN] == 2]

    result = build_ventas_sen_regulados_dataframe(filtered_df)

    assert result.index.tolist() == [0, 1]
