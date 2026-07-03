"""
Pruebas unitarias para la normalización staging de regulados.

Estas pruebas validan exclusivamente la capa STAGING:

- Renombrado de columnas crudas de Asignación DX a nombres internos.
- Limpieza básica de textos.
- Conversión estricta de columnas numéricas.
- Conversión estricta de metadatos enteros.
- Preservación de metadatos de trazabilidad.
- Orden contractual de columnas.
- Rechazo de columnas de etapas posteriores.

No se usan balances reales.
No se lee Excel.
La entrada de estas pruebas simula la salida de `read_asignacion_dx()`.
"""

from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.staging.regulados import (
    FORBIDDEN_STAGING_COLUMNS,
    RAW_REQUIRED_COLUMNS,
    STAGING_COLUMNS,
    ForbiddenStagingColumnError,
    IntegerConversionError,
    MissingRawColumnsError,
    NumericConversionError,
    ReguladosStagingConfig,
    ReguladosStagingError,
    get_raw_required_columns,
    get_staging_columns,
    normalize_regulados,
)


def _raw_regulados_df() -> pd.DataFrame:
    """
    Construye un DataFrame sintético equivalente a la salida de read_asignacion_dx().
    """
    return pd.DataFrame(
        {
            "Bloque Regulado": [
                "  SUM_CEC_A  ",
                "SUM_CEC_B",
            ],
            "Suministrador": [
                "  ACCIONA_ENERGIA  ",
                "AELA_GENERACION",
            ],
            "kWh Punto Suministro 1": [
                "30725.78784",
                67188.56999,
            ],
            "%": [
                "0.013863",
                0.030315,
            ],
            "Físico [KWh]": [
                "-29729.644799",
                -65010.288125,
            ],
            "Monetario [$]": [
                "-1989099.441582",
                -4349595.451995,
            ],
            "source_file": [
                "Balance_2605D.xlsm",
                "Balance_2605D.xlsm",
            ],
            "source_path": [
                r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
                r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
            ],
            "source_sheet": [
                "Asignación DX",
                "Asignación DX",
            ],
            "source_row": [
                "5",
                6,
            ],
            "year": [
                "2026",
                2026,
            ],
            "month": [
                "5",
                5,
            ],
            "yymm": [
                " 2605 ",
                "2605",
            ],
        }
    )


def test_normalize_regulados_genera_columnas_staging_en_orden_contractual() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert list(result.columns) == list(STAGING_COLUMNS)
    assert list(result.columns) == [
        "year",
        "month",
        "yymm",
        "bloque_regulado",
        "suministrador_origen",
        "kwh_punto_suministro",
        "porcentaje",
        "fisico_kwh",
        "monetario_clp",
        "source_file",
        "source_path",
        "source_sheet",
        "source_row",
    ]


def test_normalize_regulados_renombra_columnas_crudas_a_nombres_internos() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert "Bloque Regulado" not in result.columns
    assert "Suministrador" not in result.columns
    assert "kWh Punto Suministro 1" not in result.columns
    assert "%" not in result.columns
    assert "Físico [KWh]" not in result.columns
    assert "Monetario [$]" not in result.columns

    assert "bloque_regulado" in result.columns
    assert "suministrador_origen" in result.columns
    assert "kwh_punto_suministro" in result.columns
    assert "porcentaje" in result.columns
    assert "fisico_kwh" in result.columns
    assert "monetario_clp" in result.columns


def test_normalize_regulados_limpia_textos_basicos_sin_homologar() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert result.loc[0, "bloque_regulado"] == "SUM_CEC_A"
    assert result.loc[0, "suministrador_origen"] == "ACCIONA_ENERGIA"
    assert result.loc[0, "yymm"] == "2605"

    # No homologa ni cambia semánticamente nombres.
    assert result.loc[1, "suministrador_origen"] == "AELA_GENERACION"


def test_normalize_regulados_limpia_bom_y_espacio_no_separable_en_textos() -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[0, "Bloque Regulado"] = "\ufeff SUM_CEC_A\xa0"
    raw_df.loc[0, "Suministrador"] = "\xa0ACCIONA_ENERGIA "

    result = normalize_regulados(raw_df)

    assert result.loc[0, "bloque_regulado"] == "SUM_CEC_A"
    assert result.loc[0, "suministrador_origen"] == "ACCIONA_ENERGIA"


def test_normalize_regulados_convierte_columnas_numericas() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert pd.api.types.is_numeric_dtype(result["kwh_punto_suministro"])
    assert pd.api.types.is_numeric_dtype(result["porcentaje"])
    assert pd.api.types.is_numeric_dtype(result["fisico_kwh"])
    assert pd.api.types.is_numeric_dtype(result["monetario_clp"])

    assert result.loc[0, "kwh_punto_suministro"] == pytest.approx(30725.78784)
    assert result.loc[0, "porcentaje"] == pytest.approx(0.013863)
    assert result.loc[0, "fisico_kwh"] == pytest.approx(-29729.644799)
    assert result.loc[0, "monetario_clp"] == pytest.approx(-1989099.441582)

    assert result.loc[1, "kwh_punto_suministro"] == pytest.approx(67188.56999)
    assert result.loc[1, "porcentaje"] == pytest.approx(0.030315)
    assert result.loc[1, "fisico_kwh"] == pytest.approx(-65010.288125)
    assert result.loc[1, "monetario_clp"] == pytest.approx(-4349595.451995)


def test_normalize_regulados_convierte_metadatos_enteros_a_int64_nullable() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert str(result["year"].dtype) == "Int64"
    assert str(result["month"].dtype) == "Int64"
    assert str(result["source_row"].dtype) == "Int64"

    assert result["year"].tolist() == [2026, 2026]
    assert result["month"].tolist() == [5, 5]
    assert result["source_row"].tolist() == [5, 6]


def test_normalize_regulados_preserva_metadatos_de_trazabilidad() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert result["source_file"].tolist() == [
        "Balance_2605D.xlsm",
        "Balance_2605D.xlsm",
    ]
    assert result["source_path"].tolist() == [
        r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
        r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
    ]
    assert result["source_sheet"].tolist() == [
        "Asignación DX",
        "Asignación DX",
    ]
    assert result["source_row"].tolist() == [5, 6]
    assert result["year"].tolist() == [2026, 2026]
    assert result["month"].tolist() == [5, 5]
    assert result["yymm"].tolist() == ["2605", "2605"]


def test_normalize_regulados_no_calcula_ventar_ni_campos_de_etapas_posteriores() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    for forbidden_column in FORBIDDEN_STAGING_COLUMNS:
        assert forbidden_column not in result.columns

    assert "ventar_mwh" not in result.columns
    assert "tipo_calculo" not in result.columns
    assert "empresa" not in result.columns
    assert "grupo_empresas" not in result.columns
    assert "suministrador" not in result.columns


def test_normalize_regulados_no_modifica_cantidad_de_filas() -> None:
    raw_df = _raw_regulados_df()

    result = normalize_regulados(raw_df)

    assert len(result) == len(raw_df)


def test_normalize_regulados_no_muta_dataframe_original() -> None:
    raw_df = _raw_regulados_df()
    raw_copy = raw_df.copy(deep=True)

    normalize_regulados(raw_df)

    pd.testing.assert_frame_equal(raw_df, raw_copy)


def test_normalize_regulados_falla_si_entrada_no_es_dataframe() -> None:
    with pytest.raises(ReguladosStagingError, match="pandas.DataFrame"):
        normalize_regulados({"no": "soy dataframe"})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "missing_column",
    [
        "Bloque Regulado",
        "Suministrador",
        "kWh Punto Suministro 1",
        "%",
        "Físico [KWh]",
        "Monetario [$]",
        "source_file",
        "source_path",
        "source_sheet",
        "source_row",
        "year",
        "month",
        "yymm",
    ],
)
def test_normalize_regulados_falla_si_falta_columna_requerida(
    missing_column: str,
) -> None:
    raw_df = _raw_regulados_df().drop(columns=[missing_column])

    with pytest.raises(MissingRawColumnsError) as exc_info:
        normalize_regulados(raw_df)

    assert missing_column in str(exc_info.value)


def test_normalize_regulados_falla_reportando_varias_columnas_faltantes() -> None:
    raw_df = _raw_regulados_df().drop(
        columns=[
            "Bloque Regulado",
            "Físico [KWh]",
            "source_row",
        ]
    )

    with pytest.raises(MissingRawColumnsError) as exc_info:
        normalize_regulados(raw_df)

    message = str(exc_info.value)

    assert "Bloque Regulado" in message
    assert "Físico [KWh]" in message
    assert "source_row" in message


@pytest.mark.parametrize(
    ("column", "bad_value"),
    [
        ("kWh Punto Suministro 1", "no-numero"),
        ("%", "porcentaje-invalido"),
        ("Físico [KWh]", "fisico-invalido"),
        ("Monetario [$]", "monetario-invalido"),
    ],
)
def test_normalize_regulados_falla_si_columna_numerica_tiene_valor_invalido(
    column: str,
    bad_value: str,
) -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[1, column] = bad_value

    with pytest.raises(NumericConversionError) as exc_info:
        normalize_regulados(raw_df)

    assert bad_value in str(exc_info.value)


@pytest.mark.parametrize(
    ("column", "bad_value"),
    [
        ("year", "anio-invalido"),
        ("month", "mes-invalido"),
        ("source_row", "fila-invalida"),
    ],
)
def test_normalize_regulados_falla_si_metadato_entero_tiene_valor_invalido(
    column: str,
    bad_value: str,
) -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[1, column] = bad_value

    with pytest.raises(IntegerConversionError) as exc_info:
        normalize_regulados(raw_df)

    assert bad_value in str(exc_info.value)


@pytest.mark.parametrize(
    ("column", "bad_value"),
    [
        ("year", 2026.5),
        ("month", 5.5),
        ("source_row", 10.25),
    ],
)
def test_normalize_regulados_falla_si_metadato_entero_tiene_decimal(
    column: str,
    bad_value: float,
) -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[1, column] = bad_value

    with pytest.raises(IntegerConversionError) as exc_info:
        normalize_regulados(raw_df)

    assert column in str(exc_info.value)


def test_normalize_regulados_rechaza_columnas_de_etapas_posteriores_en_input() -> None:
    raw_df = _raw_regulados_df()
    raw_df["ventar_mwh"] = 1.0

    with pytest.raises(ForbiddenStagingColumnError, match="ventar_mwh"):
        normalize_regulados(raw_df)


def test_normalize_regulados_conserva_nulos_en_columnas_numericas() -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[1, "kWh Punto Suministro 1"] = None
    raw_df.loc[1, "%"] = ""
    raw_df.loc[1, "Físico [KWh]"] = pd.NA
    raw_df.loc[1, "Monetario [$]"] = "   "

    result = normalize_regulados(raw_df)

    assert pd.isna(result.loc[1, "kwh_punto_suministro"])
    assert pd.isna(result.loc[1, "porcentaje"])
    assert pd.isna(result.loc[1, "fisico_kwh"])
    assert pd.isna(result.loc[1, "monetario_clp"])


def test_normalize_regulados_conserva_nulos_en_columnas_texto() -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[1, "Bloque Regulado"] = None
    raw_df.loc[1, "Suministrador"] = pd.NA

    result = normalize_regulados(raw_df)

    assert pd.isna(result.loc[1, "bloque_regulado"])
    assert pd.isna(result.loc[1, "suministrador_origen"])


def test_normalize_regulados_no_interpreta_separadores_de_miles_de_forma_silenciosa() -> None:
    raw_df = _raw_regulados_df()
    raw_df.loc[0, "kWh Punto Suministro 1"] = "30.725,78784"

    with pytest.raises(NumericConversionError):
        normalize_regulados(raw_df)


def test_normalize_regulados_permite_desactivar_limpieza_de_texto() -> None:
    raw_df = _raw_regulados_df()
    config = ReguladosStagingConfig(strip_text=False)

    result = normalize_regulados(raw_df, config=config)

    assert result.loc[0, "bloque_regulado"] == "  SUM_CEC_A  "
    assert result.loc[0, "suministrador_origen"] == "  ACCIONA_ENERGIA  "
    assert result.loc[0, "yymm"] == " 2605 "


def test_normalize_regulados_permite_desactivar_conversion_numerica() -> None:
    raw_df = _raw_regulados_df()
    config = ReguladosStagingConfig(convert_numeric=False)

    result = normalize_regulados(raw_df, config=config)

    assert result.loc[0, "kwh_punto_suministro"] == "30725.78784"
    assert result.loc[0, "porcentaje"] == "0.013863"
    assert result.loc[0, "fisico_kwh"] == "-29729.644799"
    assert result.loc[0, "monetario_clp"] == "-1989099.441582"


def test_normalize_regulados_permite_desactivar_conversion_entera_de_metadatos() -> None:
    raw_df = _raw_regulados_df()
    config = ReguladosStagingConfig(convert_integer_metadata=False)

    result = normalize_regulados(raw_df, config=config)

    assert result.loc[0, "year"] == "2026"
    assert result.loc[0, "month"] == "5"
    assert result.loc[0, "source_row"] == "5"


def test_normalize_regulados_descarta_columnas_extra_por_defecto() -> None:
    raw_df = _raw_regulados_df()
    raw_df["columna_extra"] = "extra"

    result = normalize_regulados(raw_df)

    assert "columna_extra" not in result.columns
    assert list(result.columns) == list(STAGING_COLUMNS)


def test_normalize_regulados_puede_preservar_columnas_extra_al_final() -> None:
    raw_df = _raw_regulados_df()
    raw_df["columna_extra"] = "extra"

    config = ReguladosStagingConfig(preserve_extra_columns=True)

    result = normalize_regulados(raw_df, config=config)

    assert "columna_extra" in result.columns
    assert list(result.columns[: len(STAGING_COLUMNS)]) == list(STAGING_COLUMNS)
    assert result.columns[-1] == "columna_extra"


def test_get_staging_columns_retorna_contrato_oficial() -> None:
    assert get_staging_columns() == STAGING_COLUMNS


def test_get_raw_required_columns_retorna_columnas_crudas_requeridas() -> None:
    assert get_raw_required_columns() == RAW_REQUIRED_COLUMNS


def test_normalize_regulados_integracion_con_forma_real_de_ingesta_mayo_2026() -> None:
    """
    Prueba sintética inspirada en las primeras filas observadas del Balance_2605D.xlsm.

    No usa el archivo real. Solo reproduce la forma de los datos reales observados.
    """
    raw_df = pd.DataFrame(
        {
            "Bloque Regulado": [
                "SUM_CEC_A",
                "SUM_CEC_A",
                "SUM_CEC_A",
            ],
            "Suministrador": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
            ],
            "kWh Punto Suministro 1": [
                30725.78784,
                5343.615277,
                4007.718744,
            ],
            "%": [
                0.013863,
                0.002411,
                0.001808,
            ],
            "Físico [KWh]": [
                -29729.644799,
                -5170.373009,
                -3877.786807,
            ],
            "Monetario [$]": [
                -1989099.441582,
                -345930.337697,
                -259448.224964,
            ],
            "source_file": [
                "Balance_2605D.xlsm",
                "Balance_2605D.xlsm",
                "Balance_2605D.xlsm",
            ],
            "source_path": [
                r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
                r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
                r"C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm",
            ],
            "source_sheet": [
                "Asignación DX",
                "Asignación DX",
                "Asignación DX",
            ],
            "source_row": [
                5,
                7,
                9,
            ],
            "year": [
                2026,
                2026,
                2026,
            ],
            "month": [
                5,
                5,
                5,
            ],
            "yymm": [
                "2605",
                "2605",
                "2605",
            ],
        }
    )

    result = normalize_regulados(raw_df)

    assert len(result) == 3
    assert list(result.columns) == list(STAGING_COLUMNS)
    assert result["bloque_regulado"].tolist() == ["SUM_CEC_A", "SUM_CEC_A", "SUM_CEC_A"]
    assert result["suministrador_origen"].tolist() == [
        "ACCIONA_ENERGIA",
        "AELA_GENERACION",
        "CABO_LEONES",
    ]
    assert result["kwh_punto_suministro"].sum() == pytest.approx(
        30725.78784 + 5343.615277 + 4007.718744
    )
    assert result["source_row"].tolist() == [5, 7, 9]
