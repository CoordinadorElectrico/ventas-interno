from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.validation import (
    MissingReguladosValidationColumnsError,
    ReguladosValidationError,
    ReguladosValidationNumericConversionError,
    build_regulados_alertas_dataframe,
    empty_regulados_alertas_dataframe,
    get_regulados_alertas_output_columns,
    get_regulados_alertas_required_columns,
)
from ventas_interno.validation.schemas_regulados import (
    ALERTA_BLOQUE_REGULADO_COLUMN,
    ALERTA_DIFERENCIA_KWH_COLUMN,
    ALERTA_DIFERENCIA_PCT_COLUMN,
    ALERTA_EMPRESA_COLUMN,
    ALERTA_FISICO_INVERTIDO_COLUMN,
    ALERTA_FISICO_KWH_COLUMN,
    ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN,
    ALERTA_MENSAJE_COLUMN,
    ALERTA_MONTH_COLUMN,
    ALERTA_REGLA_COLUMN,
    ALERTA_SEVERIDAD_COLUMN,
    ALERTA_YEAR_COLUMN,
    DEFAULT_MAX_DIFERENCIA_RELATIVA,
    INTERNAL_BLOQUE_REGULADO_COLUMN,
    INTERNAL_EMPRESA_COLUMN,
    INTERNAL_FISICO_KWH_COLUMN,
    INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN,
    INTERNAL_MONTH_COLUMN,
    INTERNAL_YEAR_COLUMN,
    REGULADOS_ALERTAS_OUTPUT_COLUMNS,
    REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS,
    RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT,
    RULE_FISICO_INVERTIDO_MAYOR_KWH,
    RULE_KWH_TOTAL_NO_POSITIVO,
    SEVERIDAD_ADVERTENCIA,
    SEVERIDAD_ERROR,
)


def _base_regulados_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            INTERNAL_YEAR_COLUMN: [2026, 2026, 2026],
            INTERNAL_MONTH_COLUMN: [5, 5, 5],
            INTERNAL_BLOQUE_REGULADO_COLUMN: [
                "SUM_CEC_A",
                "SUM_CEC_A",
                "SUM_CEC_B",
            ],
            INTERNAL_EMPRESA_COLUMN: [
                "CEC",
                "CEC",
                "OTRA",
            ],
            INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN: [
                600.0,
                400.0,
                500.0,
            ],
            INTERNAL_FISICO_KWH_COLUMN: [
                -595.0,
                -395.0,
                -495.0,
            ],
        }
    )


def _single_group_df(
    *,
    kwh_punto_suministro: float | int | str | None,
    fisico_kwh: float | int | str | None,
    year: int = 2026,
    month: int = 5,
    bloque_regulado: str = "SUM_TEST_A",
    empresa: str = "EMPRESA_TEST",
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            INTERNAL_YEAR_COLUMN: [year],
            INTERNAL_MONTH_COLUMN: [month],
            INTERNAL_BLOQUE_REGULADO_COLUMN: [bloque_regulado],
            INTERNAL_EMPRESA_COLUMN: [empresa],
            INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN: [kwh_punto_suministro],
            INTERNAL_FISICO_KWH_COLUMN: [fisico_kwh],
        }
    )


def test_empty_regulados_alertas_dataframe_retorna_encabezados_oficiales() -> None:
    result = empty_regulados_alertas_dataframe()

    assert result.empty
    assert list(result.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)


def test_get_regulados_alertas_output_columns_retorna_contrato_oficial() -> None:
    assert get_regulados_alertas_output_columns() == REGULADOS_ALERTAS_OUTPUT_COLUMNS


def test_get_regulados_alertas_required_columns_retorna_columnas_internas() -> None:
    assert get_regulados_alertas_required_columns() == REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS


def test_build_regulados_alertas_dataframe_retorna_vacio_si_no_hay_alertas() -> None:
    df = _base_regulados_df()

    result = build_regulados_alertas_dataframe(df)

    assert result.empty
    assert list(result.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)


def test_build_regulados_alertas_dataframe_retorna_vacio_con_dataframe_vacio() -> None:
    df = pd.DataFrame(columns=list(REGULADOS_ALERTAS_REQUIRED_INTERNAL_COLUMNS))

    result = build_regulados_alertas_dataframe(df)

    assert result.empty
    assert list(result.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)


def test_build_regulados_alertas_dataframe_no_muta_dataframe_original() -> None:
    df = _base_regulados_df()
    original = df.copy(deep=True)

    build_regulados_alertas_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_build_regulados_alertas_dataframe_alerta_si_fisico_invertido_mayor_kwh() -> None:
    df = _single_group_df(
        kwh_punto_suministro=1000.0,
        fisico_kwh=-1010.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1

    row = result.iloc[0]

    assert row[ALERTA_YEAR_COLUMN] == 2026
    assert row[ALERTA_MONTH_COLUMN] == 5
    assert row[ALERTA_BLOQUE_REGULADO_COLUMN] == "SUM_TEST_A"
    assert row[ALERTA_EMPRESA_COLUMN] == "EMPRESA_TEST"
    assert row[ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN] == pytest.approx(1000.0)
    assert row[ALERTA_FISICO_KWH_COLUMN] == pytest.approx(-1010.0)
    assert row[ALERTA_FISICO_INVERTIDO_COLUMN] == pytest.approx(1010.0)
    assert row[ALERTA_DIFERENCIA_KWH_COLUMN] == pytest.approx(-10.0)
    assert row[ALERTA_DIFERENCIA_PCT_COLUMN] == pytest.approx(-0.01)
    assert row[ALERTA_SEVERIDAD_COLUMN] == SEVERIDAD_ERROR
    assert row[ALERTA_REGLA_COLUMN] == RULE_FISICO_INVERTIDO_MAYOR_KWH
    assert "Físico Invertido" in row[ALERTA_MENSAJE_COLUMN]


def test_build_regulados_alertas_dataframe_alerta_si_diferencia_supera_3_pct() -> None:
    df = _single_group_df(
        kwh_punto_suministro=1000.0,
        fisico_kwh=-950.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1

    row = result.iloc[0]

    assert row[ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN] == pytest.approx(1000.0)
    assert row[ALERTA_FISICO_KWH_COLUMN] == pytest.approx(-950.0)
    assert row[ALERTA_FISICO_INVERTIDO_COLUMN] == pytest.approx(950.0)
    assert row[ALERTA_DIFERENCIA_KWH_COLUMN] == pytest.approx(50.0)
    assert row[ALERTA_DIFERENCIA_PCT_COLUMN] == pytest.approx(0.05)
    assert row[ALERTA_SEVERIDAD_COLUMN] == SEVERIDAD_ADVERTENCIA
    assert row[ALERTA_REGLA_COLUMN] == RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT
    assert "3%" in row[ALERTA_MENSAJE_COLUMN]


def test_alertas_no_alerta_si_diferencia_relativa_es_3_pct() -> None:
    df = _single_group_df(
        kwh_punto_suministro=1000.0,
        fisico_kwh=-970.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert result.empty


def test_build_regulados_alertas_dataframe_respeta_umbral_parametrizado() -> None:
    df = _single_group_df(
        kwh_punto_suministro=1000.0,
        fisico_kwh=-950.0,
    )

    result = build_regulados_alertas_dataframe(
        df,
        max_diferencia_relativa=0.06,
    )

    assert result.empty


def test_alertas_error_si_kwh_total_no_positivo_con_fisico_relevante() -> None:
    df = _single_group_df(
        kwh_punto_suministro=0.0,
        fisico_kwh=-100.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1

    row = result.iloc[0]

    assert row[ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN] == pytest.approx(0.0)
    assert row[ALERTA_FISICO_KWH_COLUMN] == pytest.approx(-100.0)
    assert row[ALERTA_FISICO_INVERTIDO_COLUMN] == pytest.approx(100.0)
    assert pd.isna(row[ALERTA_DIFERENCIA_PCT_COLUMN])
    assert row[ALERTA_SEVERIDAD_COLUMN] == SEVERIDAD_ERROR
    assert row[ALERTA_REGLA_COLUMN] == RULE_KWH_TOTAL_NO_POSITIVO


def test_alertas_no_alerta_kwh_cero_sin_fisico_relevante() -> None:
    df = _single_group_df(
        kwh_punto_suministro=0.0,
        fisico_kwh=0.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert result.empty


def test_build_regulados_alertas_dataframe_agrupa_por_periodo_bloque_y_empresa() -> None:
    df = pd.DataFrame(
        {
            INTERNAL_YEAR_COLUMN: [2026, 2026, 2026],
            INTERNAL_MONTH_COLUMN: [5, 5, 5],
            INTERNAL_BLOQUE_REGULADO_COLUMN: [
                "SUM_AGRUPADO",
                "SUM_AGRUPADO",
                "SUM_OTRO",
            ],
            INTERNAL_EMPRESA_COLUMN: [
                "EMPRESA_AGRUPADA",
                "EMPRESA_AGRUPADA",
                "EMPRESA_OTRA",
            ],
            INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN: [
                600.0,
                400.0,
                1000.0,
            ],
            INTERNAL_FISICO_KWH_COLUMN: [
                -550.0,
                -400.0,
                -995.0,
            ],
        }
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1

    row = result.iloc[0]

    assert row[ALERTA_BLOQUE_REGULADO_COLUMN] == "SUM_AGRUPADO"
    assert row[ALERTA_EMPRESA_COLUMN] == "EMPRESA_AGRUPADA"
    assert row[ALERTA_KWH_PUNTO_SUMINISTRO_COLUMN] == pytest.approx(1000.0)
    assert row[ALERTA_FISICO_KWH_COLUMN] == pytest.approx(-950.0)
    assert row[ALERTA_FISICO_INVERTIDO_COLUMN] == pytest.approx(950.0)
    assert row[ALERTA_DIFERENCIA_KWH_COLUMN] == pytest.approx(50.0)
    assert row[ALERTA_DIFERENCIA_PCT_COLUMN] == pytest.approx(0.05)
    assert row[ALERTA_REGLA_COLUMN] == RULE_DIFERENCIA_RELATIVA_MAYOR_3_PCT


def test_build_regulados_alertas_dataframe_puede_generar_mas_de_una_alerta() -> None:
    df = _single_group_df(
        kwh_punto_suministro=-100.0,
        fisico_kwh=-50.0,
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1
    assert result.iloc[0][ALERTA_REGLA_COLUMN] == RULE_KWH_TOTAL_NO_POSITIVO


def test_build_regulados_alertas_dataframe_acepta_strings_numericos_validos() -> None:
    df = _single_group_df(
        kwh_punto_suministro="1000.0",
        fisico_kwh="-950.0",
    )

    result = build_regulados_alertas_dataframe(df)

    assert len(result) == 1
    assert result.iloc[0][ALERTA_DIFERENCIA_PCT_COLUMN] == pytest.approx(0.05)


def test_alertas_falla_con_string_numerico_local_no_soportado() -> None:
    df = _single_group_df(
        kwh_punto_suministro="1.000,0",
        fisico_kwh="-950.0",
    )

    with pytest.raises(ReguladosValidationNumericConversionError) as exc_info:
        build_regulados_alertas_dataframe(df)

    assert INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN in str(exc_info.value)


def test_build_regulados_alertas_dataframe_falla_con_fisico_no_numerico() -> None:
    df = _single_group_df(
        kwh_punto_suministro=1000.0,
        fisico_kwh="fisico-invalido",
    )

    with pytest.raises(ReguladosValidationNumericConversionError) as exc_info:
        build_regulados_alertas_dataframe(df)

    assert INTERNAL_FISICO_KWH_COLUMN in str(exc_info.value)


def test_build_regulados_alertas_dataframe_falla_si_faltan_columnas_requeridas() -> None:
    df = _base_regulados_df().drop(columns=[INTERNAL_EMPRESA_COLUMN])

    with pytest.raises(MissingReguladosValidationColumnsError) as exc_info:
        build_regulados_alertas_dataframe(df)

    assert INTERNAL_EMPRESA_COLUMN in str(exc_info.value)


def test_build_regulados_alertas_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(ReguladosValidationError):
        build_regulados_alertas_dataframe([])  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "max_diferencia_relativa",
    [-0.01, -1],
)
def test_build_regulados_alertas_dataframe_falla_con_umbral_relativo_negativo(
    max_diferencia_relativa: float,
) -> None:
    df = _base_regulados_df()

    with pytest.raises(ValueError):
        build_regulados_alertas_dataframe(
            df,
            max_diferencia_relativa=max_diferencia_relativa,
        )


@pytest.mark.parametrize(
    "absolute_tolerance_kwh",
    [-0.01, -1],
)
def test_build_regulados_alertas_dataframe_falla_con_tolerancia_absoluta_negativa(
    absolute_tolerance_kwh: float,
) -> None:
    df = _base_regulados_df()

    with pytest.raises(ValueError):
        build_regulados_alertas_dataframe(
            df,
            absolute_tolerance_kwh=absolute_tolerance_kwh,
        )


def test_build_regulados_alertas_dataframe_ordena_alertas_de_forma_deterministica() -> None:
    df = pd.DataFrame(
        {
            INTERNAL_YEAR_COLUMN: [2026, 2026, 2026],
            INTERNAL_MONTH_COLUMN: [5, 4, 5],
            INTERNAL_BLOQUE_REGULADO_COLUMN: [
                "SUM_B",
                "SUM_A",
                "SUM_A",
            ],
            INTERNAL_EMPRESA_COLUMN: [
                "EMPRESA_B",
                "EMPRESA_A",
                "EMPRESA_A",
            ],
            INTERNAL_KWH_PUNTO_SUMINISTRO_COLUMN: [
                1000.0,
                1000.0,
                1000.0,
            ],
            INTERNAL_FISICO_KWH_COLUMN: [
                -950.0,
                -950.0,
                -1010.0,
            ],
        }
    )

    result = build_regulados_alertas_dataframe(df)

    assert list(result[ALERTA_MONTH_COLUMN]) == [4, 5, 5]
    assert list(result[ALERTA_BLOQUE_REGULADO_COLUMN]) == [
        "SUM_A",
        "SUM_A",
        "SUM_B",
    ]
    assert list(result[ALERTA_SEVERIDAD_COLUMN]) == [
        SEVERIDAD_ADVERTENCIA,
        SEVERIDAD_ERROR,
        SEVERIDAD_ADVERTENCIA,
    ]


def test_build_regulados_alertas_dataframe_diferencia_relativa_default_es_3_pct() -> None:
    assert pytest.approx(0.03) == DEFAULT_MAX_DIFERENCIA_RELATIVA
