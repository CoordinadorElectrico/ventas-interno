"""
Pruebas unitarias para reglas de cálculo VENTAR.

Estas pruebas validan exclusivamente la capa BUSINESS:

- Cálculo estándar de VENTAR.
- Asignación de tipo_calculo.
- Reglas especiales configurables.
- Regla empresa cero.
- Mataquito como cálculo C por defecto.
- Mataquito como cálculo R solo si se configura explícitamente.
- Validaciones de columnas requeridas.
- Validaciones de configuración.
- Conversión numérica estricta.
- Preservación de trazabilidad.
- No mutación del DataFrame de entrada.

No se usan balances reales.
No se lee Excel.
La entrada de estas pruebas simula la salida de `normalize_regulados()`.
"""

from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.business.ventar import (
    DEFAULT_OUTPUT_COLUMN,
    DEFAULT_TIPO_CALCULO_COLUMN,
    VENTAR_OUTPUT_COLUMNS,
    VENTAR_REQUIRED_COLUMNS,
    InvalidVentarConfigError,
    MissingVentarColumnsError,
    OutputColumnsAlreadyExistError,
    VentarCalculationError,
    VentarConfig,
    VentarNumericConversionError,
    VentarSpecialRule,
    calculate_ventar,
    get_default_ventar_config,
    get_required_ventar_columns,
    get_ventar_output_columns,
)


def _stg_regulados_df() -> pd.DataFrame:
    """
    Construye un DataFrame sintético equivalente a `stg_regulados`.

    No contiene `empresa`, porque la homologación todavía no pertenece a esta rama.
    """
    return pd.DataFrame(
        {
            "year": [2026, 2026, 2026],
            "month": [5, 5, 5],
            "yymm": ["2605", "2605", "2605"],
            "bloque_regulado": ["SUM_CEC_A", "SUM_CEC_A", "SUM_CEC_B"],
            "suministrador_origen": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
            ],
            "kwh_punto_suministro": [
                30725.78784,
                5343.615277,
                4007.718744,
            ],
            "porcentaje": [
                0.013863,
                0.002411,
                0.001808,
            ],
            "fisico_kwh": [
                -29729.644799,
                -5170.373009,
                -3877.786807,
            ],
            "monetario_clp": [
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
            "source_row": [5, 7, 9],
        }
    )


def _stg_regulados_con_empresa_df() -> pd.DataFrame:
    """
    Construye un DataFrame staging sintético con columna `empresa`.

    La columna `empresa` se incluye solo para probar reglas especiales configurables,
    sin implementar homologación en esta rama.
    """
    df = _stg_regulados_df()
    df["empresa"] = ["CGE", "MATAQUITO", "0"]
    return df


def _mataquito_r_config() -> VentarConfig:
    """Config explícita para activar Mataquito como R solo en tests puntuales."""
    return VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="mataquito_r_configurado",
                priority=20,
                match_column="empresa",
                match_values=("MATAQUITO",),
                operation="negative_divide",
                source_column="fisico_kwh",
                tipo_calculo="R",
            ),
        )
    )


def test_calculate_ventar_regla_estandar() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    assert result.loc[0, "ventar_mwh"] == pytest.approx(30.72578784)
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.343615277)
    assert result.loc[2, "ventar_mwh"] == pytest.approx(4.007718744)


def test_calculate_ventar_agrega_tipo_calculo_default() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]


def test_calculate_ventar_agrega_columnas_de_salida_al_final() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    assert list(result.columns[-2:]) == ["tipo_calculo", "ventar_mwh"]
    assert get_ventar_output_columns() == VENTAR_OUTPUT_COLUMNS
    assert get_ventar_output_columns() == ("tipo_calculo", "ventar_mwh")


def test_calculate_ventar_preserva_columnas_staging() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    for column in df.columns:
        assert column in result.columns

    pd.testing.assert_series_equal(
        result["source_row"],
        df["source_row"],
        check_names=False,
    )
    pd.testing.assert_series_equal(
        result["source_file"],
        df["source_file"],
        check_names=False,
    )
    pd.testing.assert_series_equal(
        result["source_sheet"],
        df["source_sheet"],
        check_names=False,
    )


def test_calculate_ventar_preserva_cantidad_de_filas() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    assert len(result) == len(df)


def test_calculate_ventar_no_muta_dataframe_original() -> None:
    df = _stg_regulados_df()
    original = df.copy(deep=True)

    calculate_ventar(df)

    pd.testing.assert_frame_equal(df, original)


def test_calculate_ventar_falla_si_entrada_no_es_dataframe() -> None:
    with pytest.raises(VentarCalculationError, match="pandas.DataFrame"):
        calculate_ventar({"no": "soy dataframe"})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "missing_column",
    [
        "kwh_punto_suministro",
    ],
)
def test_calculate_ventar_falla_si_falta_columna_requerida(missing_column: str) -> None:
    df = _stg_regulados_df().drop(columns=[missing_column])

    with pytest.raises(MissingVentarColumnsError) as exc_info:
        calculate_ventar(df)

    assert missing_column in str(exc_info.value)


def test_calculate_ventar_no_exige_fisico_kwh_en_calculo_c_default() -> None:
    df = _stg_regulados_df().drop(columns=["fisico_kwh"])

    result = calculate_ventar(df)

    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]
    assert result["ventar_mwh"].tolist() == pytest.approx([30.72578784, 5.343615277, 4.007718744])


def test_calculate_ventar_falla_reportando_columnas_faltantes_con_regla_r_activa() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["CGE", "MATAQUITO", "CGE"]
    df = df.drop(columns=["kwh_punto_suministro", "fisico_kwh"])

    with pytest.raises(MissingVentarColumnsError) as exc_info:
        calculate_ventar(df, config=_mataquito_r_config())

    message = str(exc_info.value)

    assert "kwh_punto_suministro" in message
    assert "fisico_kwh" in message


def test_calculate_ventar_falla_si_kwh_punto_suministro_tiene_valor_invalido() -> None:
    df = _stg_regulados_df()
    df["kwh_punto_suministro"] = df["kwh_punto_suministro"].astype("object")
    df.loc[1, "kwh_punto_suministro"] = "no-numero"

    with pytest.raises(VentarNumericConversionError) as exc_info:
        calculate_ventar(df)

    assert "no-numero" in str(exc_info.value)
    assert "kwh_punto_suministro" in str(exc_info.value)


def test_calculate_ventar_falla_si_fisico_kwh_tiene_valor_invalido_en_regla_especial() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["CGE", "MATAQUITO", "CGE"]
    df["fisico_kwh"] = df["fisico_kwh"].astype("object")
    df.loc[1, "fisico_kwh"] = "fisico-invalido"

    with pytest.raises(VentarNumericConversionError) as exc_info:
        calculate_ventar(df, config=_mataquito_r_config())

    assert "fisico-invalido" in str(exc_info.value)
    assert "fisico_kwh" in str(exc_info.value)


def test_calculate_ventar_no_interpreta_separadores_locales_de_forma_silenciosa() -> None:
    df = _stg_regulados_df()
    df["kwh_punto_suministro"] = df["kwh_punto_suministro"].astype("object")
    df.loc[0, "kwh_punto_suministro"] = "30.725,78784"

    with pytest.raises(VentarNumericConversionError):
        calculate_ventar(df)


def test_calculate_ventar_convierte_strings_numericos_validos() -> None:
    df = _stg_regulados_df()
    df["kwh_punto_suministro"] = ["1000", "2500.5", "0"]
    df["fisico_kwh"] = ["-900", "-2400.5", "0"]

    result = calculate_ventar(df)

    assert result["ventar_mwh"].tolist() == pytest.approx([1.0, 2.5005, 0.0])


def test_calculate_ventar_conserva_nulos_reportables_en_regla_estandar() -> None:
    df = _stg_regulados_df()
    df.loc[1, "kwh_punto_suministro"] = None

    result = calculate_ventar(df)

    assert pd.isna(result.loc[1, "ventar_mwh"])
    assert result.loc[1, "tipo_calculo"] == "C"


def test_calculate_ventar_permite_cero_en_regla_estandar() -> None:
    df = _stg_regulados_df()
    df.loc[0, "kwh_punto_suministro"] = 0

    result = calculate_ventar(df)

    assert result.loc[0, "ventar_mwh"] == pytest.approx(0)
    assert result.loc[0, "tipo_calculo"] == "C"


def test_calculate_ventar_mataquito_queda_c_por_defecto_si_no_hay_regla_configurada() -> None:
    df = _stg_regulados_con_empresa_df()

    result = calculate_ventar(df)

    assert result.loc[0, "empresa"] == "CGE"
    assert result.loc[0, "tipo_calculo"] == "C"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(30.72578784)

    assert result.loc[1, "empresa"] == "MATAQUITO"
    assert result.loc[1, "tipo_calculo"] == "C"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.343615277)

    assert result.loc[2, "empresa"] == "0"
    assert result.loc[2, "tipo_calculo"] == "C"
    assert result.loc[2, "ventar_mwh"] == pytest.approx(0)


def test_calculate_ventar_mataquito_puede_quedar_r_si_se_configura_explicito() -> None:
    df = _stg_regulados_con_empresa_df()

    result = calculate_ventar(df, config=_mataquito_r_config())

    assert result.loc[0, "empresa"] == "CGE"
    assert result.loc[0, "tipo_calculo"] == "C"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(30.72578784)

    assert result.loc[1, "empresa"] == "MATAQUITO"
    assert result.loc[1, "tipo_calculo"] == "R"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.170373009)

    assert result.loc[2, "empresa"] == "0"
    assert result.loc[2, "tipo_calculo"] == "C"
    assert result.loc[2, "ventar_mwh"] == pytest.approx(4.007718744)


def test_calculate_ventar_aplica_empresa_cero_en_config_default() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["0", "MATAQUITO", "CGE"]

    result = calculate_ventar(df)

    assert result.loc[0, "tipo_calculo"] == "C"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(0)

    assert result.loc[1, "tipo_calculo"] == "C"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.343615277)

    assert result.loc[2, "tipo_calculo"] == "C"
    assert result.loc[2, "ventar_mwh"] == pytest.approx(4.007718744)


def test_calculate_ventar_no_aplica_reglas_especiales_si_no_existe_columna_empresa() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df)

    assert "empresa" not in result.columns
    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]
    assert result["ventar_mwh"].tolist() == pytest.approx([30.72578784, 5.343615277, 4.007718744])


def test_calculate_ventar_match_de_regla_especial_es_case_insensitive_por_defecto() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["cge", " mataquito ", "otra"]

    result = calculate_ventar(df, config=_mataquito_r_config())

    assert result.loc[1, "tipo_calculo"] == "R"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.170373009)


def test_calculate_ventar_regla_especial_puede_ser_case_sensitive() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["CGE", "mataquito", "OTRA"]

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="mataquito_case_sensitive",
                priority=1,
                match_column="empresa",
                match_values=("MATAQUITO",),
                operation="negative_divide",
                source_column="fisico_kwh",
                tipo_calculo="R",
                case_sensitive=True,
            ),
        )
    )

    result = calculate_ventar(df, config=config)

    assert result.loc[1, "tipo_calculo"] == "C"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(5.343615277)


def test_calculate_ventar_puede_aplicar_regla_especial_divide() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["ESPECIAL", "NORMAL", "NORMAL"]

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="especial_divide_fisico",
                priority=1,
                match_column="empresa",
                match_values=("ESPECIAL",),
                operation="divide",
                source_column="fisico_kwh",
                divisor=1000,
                tipo_calculo="X",
            ),
        )
    )

    result = calculate_ventar(df, config=config)

    assert result.loc[0, "tipo_calculo"] == "X"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(-29.729644799)


def test_calculate_ventar_puede_aplicar_regla_especial_constant() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["ESPECIAL", "NORMAL", "NORMAL"]

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="especial_constante",
                priority=1,
                match_column="empresa",
                match_values=("ESPECIAL",),
                operation="constant",
                constant_value=123.45,
                tipo_calculo="Z",
            ),
        )
    )

    result = calculate_ventar(df, config=config)

    assert result.loc[0, "tipo_calculo"] == "Z"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(123.45)


def test_calculate_ventar_respeta_prioridad_y_sobrescritura_de_reglas_especiales() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["ESPECIAL", "NORMAL", "NORMAL"]

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="segunda_regla",
                priority=20,
                match_column="empresa",
                match_values=("ESPECIAL",),
                operation="constant",
                constant_value=20,
                tipo_calculo="B",
            ),
            VentarSpecialRule(
                name="primera_regla",
                priority=10,
                match_column="empresa",
                match_values=("ESPECIAL",),
                operation="constant",
                constant_value=10,
                tipo_calculo="A",
            ),
        )
    )

    result = calculate_ventar(df, config=config)

    assert result.loc[0, "tipo_calculo"] == "B"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(20)


def test_calculate_ventar_ignora_regla_especial_deshabilitada() -> None:
    df = _stg_regulados_df()
    df["empresa"] = ["ESPECIAL", "NORMAL", "NORMAL"]

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="regla_deshabilitada",
                enabled=False,
                priority=1,
                match_column="empresa",
                match_values=("ESPECIAL",),
                operation="constant",
                constant_value=999,
                tipo_calculo="X",
            ),
        )
    )

    result = calculate_ventar(df, config=config)

    assert result.loc[0, "tipo_calculo"] == "C"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(30.72578784)


def test_calculate_ventar_falla_si_columnas_de_salida_ya_existen_por_defecto() -> None:
    df = _stg_regulados_df()
    df["tipo_calculo"] = "PREVIO"

    with pytest.raises(OutputColumnsAlreadyExistError, match="tipo_calculo"):
        calculate_ventar(df)


def test_calculate_ventar_permite_recalcular_si_config_lo_declara() -> None:
    df = _stg_regulados_df()
    df["tipo_calculo"] = "PREVIO"
    df["ventar_mwh"] = -999

    config = VentarConfig(allow_overwrite_output_columns=True)

    result = calculate_ventar(df, config=config)

    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]
    assert result["ventar_mwh"].tolist() == pytest.approx([30.72578784, 5.343615277, 4.007718744])


def test_calculate_ventar_falla_si_config_esta_deshabilitada() -> None:
    df = _stg_regulados_df()
    config = VentarConfig(enabled=False)

    with pytest.raises(InvalidVentarConfigError, match="deshabilitado"):
        calculate_ventar(df, config=config)


@pytest.mark.parametrize(
    "config",
    [
        VentarConfig(standard_divisor=0),
        VentarConfig(output_column="tipo_calculo"),
        VentarConfig(standard_source_column=" "),
        VentarConfig(output_column=" "),
        VentarConfig(tipo_calculo_column=" "),
        VentarConfig(default_tipo_calculo=" "),
    ],
)
def test_calculate_ventar_falla_con_configuracion_invalida(config: VentarConfig) -> None:
    df = _stg_regulados_df()

    with pytest.raises(InvalidVentarConfigError):
        calculate_ventar(df, config=config)


def test_calculate_ventar_falla_si_regla_especial_no_tiene_match_values() -> None:
    df = _stg_regulados_df()

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="sin_match_values",
                match_column="empresa",
                match_values=(),
                operation="constant",
                constant_value=0,
            ),
        )
    )

    with pytest.raises(InvalidVentarConfigError):
        calculate_ventar(df, config=config)


def test_calculate_ventar_falla_si_regla_especial_tiene_operacion_invalida() -> None:
    df = _stg_regulados_df()

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="operacion_invalida",
                match_column="empresa",
                match_values=("X",),
                operation="otra",  # type: ignore[arg-type]
                source_column="fisico_kwh",
            ),
        )
    )

    with pytest.raises(InvalidVentarConfigError, match="operación inválida"):
        calculate_ventar(df, config=config)


def test_calculate_ventar_falla_si_regla_divide_no_tiene_source_column() -> None:
    df = _stg_regulados_df()

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="divide_sin_source",
                match_column="empresa",
                match_values=("X",),
                operation="divide",
                source_column=None,
            ),
        )
    )

    with pytest.raises(InvalidVentarConfigError, match="source_column"):
        calculate_ventar(df, config=config)


def test_calculate_ventar_falla_si_regla_negative_divide_tiene_divisor_cero() -> None:
    df = _stg_regulados_df()

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="divisor_cero",
                match_column="empresa",
                match_values=("X",),
                operation="negative_divide",
                source_column="fisico_kwh",
                divisor=0,
            ),
        )
    )

    with pytest.raises(InvalidVentarConfigError, match="divisor 0"):
        calculate_ventar(df, config=config)


def test_calculate_ventar_falla_si_regla_constant_no_tiene_constant_value() -> None:
    df = _stg_regulados_df()

    config = VentarConfig(
        special_rules=(
            VentarSpecialRule(
                name="constant_sin_valor",
                match_column="empresa",
                match_values=("X",),
                operation="constant",
                constant_value=None,
            ),
        )
    )

    with pytest.raises(InvalidVentarConfigError, match="constant_value"):
        calculate_ventar(df, config=config)


def test_calculate_ventar_ignora_regla_si_no_existe_match_column() -> None:
    df = _stg_regulados_df()

    result = calculate_ventar(df, config=_mataquito_r_config())

    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]


def test_get_required_ventar_columns_retorna_contrato_oficial() -> None:
    assert get_required_ventar_columns() == VENTAR_REQUIRED_COLUMNS
    assert get_required_ventar_columns() == ("kwh_punto_suministro",)


def test_get_required_ventar_columns_incluye_fisico_si_config_activa_regla_r() -> None:
    required = get_required_ventar_columns(_mataquito_r_config())

    assert "kwh_punto_suministro" in required
    assert "fisico_kwh" in required


def test_get_default_ventar_config_retorna_configuracion_default() -> None:
    config = get_default_ventar_config()

    assert isinstance(config, VentarConfig)
    assert config.enabled is True
    assert config.standard_source_column == "kwh_punto_suministro"
    assert config.output_column == DEFAULT_OUTPUT_COLUMN
    assert config.tipo_calculo_column == DEFAULT_TIPO_CALCULO_COLUMN
    assert len(config.special_rules) == 1
    assert config.special_rules[0].name == "empresa_cero"


def test_calculate_ventar_integracion_con_forma_real_de_staging_mayo_2026() -> None:
    """
    Prueba sintética inspirada en las primeras filas observadas del Balance_2605D.xlsm.

    No usa el archivo real. Solo reproduce la forma de datos posterior a staging.
    """
    df = pd.DataFrame(
        {
            "year": [2026, 2026, 2026],
            "month": [5, 5, 5],
            "yymm": ["2605", "2605", "2605"],
            "bloque_regulado": ["SUM_CEC_A", "SUM_CEC_A", "SUM_CEC_A"],
            "suministrador_origen": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
            ],
            "kwh_punto_suministro": [
                30725.78784,
                5343.615277,
                4007.718744,
            ],
            "porcentaje": [
                0.013863,
                0.002411,
                0.001808,
            ],
            "fisico_kwh": [
                -29729.644799,
                -5170.373009,
                -3877.786807,
            ],
            "monetario_clp": [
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
            "source_sheet": ["Asignación DX", "Asignación DX", "Asignación DX"],
            "source_row": [5, 7, 9],
        }
    )

    result = calculate_ventar(df)

    assert len(result) == 3
    assert result["tipo_calculo"].tolist() == ["C", "C", "C"]
    assert result["ventar_mwh"].tolist() == pytest.approx([30.72578784, 5.343615277, 4.007718744])
    assert result["source_row"].tolist() == [5, 7, 9]
