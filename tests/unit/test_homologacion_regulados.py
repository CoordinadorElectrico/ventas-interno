"""
Pruebas unitarias para homologación de regulados.

Estas pruebas validan exclusivamente la capa BUSINESS de homologación:

- Homologación de empresa desde bloque_regulado.
- Homologación de grupo_empresas desde bloque_regulado.
- Homologación de suministrador desde suministrador_origen.
- Validación de columnas requeridas.
- Validación de configuración.
- Detección de claves no homologadas en modo estricto.
- Ejecución exploratoria en modo no estricto.
- Preservación de columnas previas y trazabilidad.
- No mutación del DataFrame de entrada.
- Control de columnas de salida existentes.

No se usan balances reales.
No se lee Excel.
La entrada de estas pruebas simula datasets ya normalizados o procesados.
"""

from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.business.homologacion import (
    DEFAULT_EMPRESA_COLUMN,
    DEFAULT_GRUPO_EMPRESAS_COLUMN,
    DEFAULT_SUMINISTRADOR_COLUMN,
    HOMOLOGATION_OUTPUT_COLUMNS,
    HOMOLOGATION_REQUIRED_COLUMNS,
    HomologationConfig,
    HomologationConfigError,
    HomologationDictionaries,
    HomologationError,
    MissingHomologationColumnsError,
    OutputHomologationColumnsAlreadyExistError,
    UnmatchedHomologationKeyError,
    get_default_homologation_config,
    get_homologation_output_columns,
    get_required_homologation_columns,
    homologate_regulados,
)


def _regulados_base_df() -> pd.DataFrame:
    """
    Construye un DataFrame sintético equivalente a `stg_regulados`.

    No contiene columnas homologadas.
    No contiene datos reales.
    """
    return pd.DataFrame(
        {
            "year": [2026, 2026, 2026],
            "month": [5, 5, 5],
            "yymm": ["2605", "2605", "2605"],
            "bloque_regulado": [
                "SUM_CEC_A",
                "SUM_CGED_A_N",
                "SUM_MATAQUITO_A",
            ],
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


def _regulados_con_ventar_df() -> pd.DataFrame:
    """
    Construye un DataFrame sintético equivalente a un dataset con VENTAR ya calculado.

    Sirve para validar que homologación preserva columnas calculadas previas.
    """
    df = _regulados_base_df()
    df["tipo_calculo"] = ["C", "C", "R"]
    df["ventar_mwh"] = [30.72578784, 5.343615277, 3.877786807]
    return df


def _custom_dictionaries() -> HomologationDictionaries:
    """
    Diccionarios explícitos para pruebas de homologación.

    Incluye casos representativos del diccionario real:
    - SUM_CEC_A -> CEC / OTRO
    - SUM_CGED_A_N -> CGE / CGE
    - SUM_CGED_EX_EMELECTRIC_A -> CGE (EX-EMELECTRIC) / CGE
    - SUM_CHILECTRA_L -> vacío / vacío
    - SUM_FRONTEL_A -> Frontel / GRUPO SAESA
    - SUM_MATAQUITO_A -> MATAQUITO / OTRO

    También incluye claves sintéticas para pruebas controladas.
    """
    return HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            "SUM_CEC_B": "CEC",
            "SUM_CEC_C": "CEC",
            "SUM_CGED_A_N": "CGE",
            "SUM_CGED_EX_EMELECTRIC_A": "CGE (EX-EMELECTRIC)",
            "SUM_CHILECTRA_L": "",
            "SUM_FRONTEL_A": "Frontel",
            "SUM_MATAQUITO_A": "MATAQUITO",
            "SUM_EMPRESA_CERO": "0",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_CEC_B": "OTRO",
            "SUM_CEC_C": "OTRO",
            "SUM_CGED_A_N": "CGE",
            "SUM_CGED_EX_EMELECTRIC_A": "CGE",
            "SUM_CHILECTRA_L": "",
            "SUM_FRONTEL_A": "GRUPO SAESA",
            "SUM_MATAQUITO_A": "OTRO",
            "SUM_EMPRESA_CERO": "0",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
            "CABO_LEONES_II": "CABO LEONES II",
            "CABO_LEONES_III": "CABO LEONES III",
        },
    )


def _custom_config(**overrides: object) -> HomologationConfig:
    """
    Crea una configuración explícita para pruebas.
    """
    params = {
        "dictionaries": _custom_dictionaries(),
    }
    params.update(overrides)
    return HomologationConfig(**params)


def test_homologate_regulados_agrega_empresa() -> None:
    df = _regulados_base_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result["empresa"].tolist() == ["CEC", "CGE", "MATAQUITO"]


def test_homologate_regulados_agrega_grupo_empresas_desde_bloque_regulado() -> None:
    df = _regulados_base_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result["grupo_empresas"].tolist() == ["OTRO", "CGE", "OTRO"]


def test_homologate_regulados_agrega_suministrador() -> None:
    df = _regulados_base_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result["suministrador"].tolist() == [
        "ACCIONA ENERGIA",
        "AELA GENERACION",
        "CABO LEONES",
    ]


def test_homologate_regulados_prueba_casos_reales_representativos() -> None:
    df = pd.DataFrame(
        {
            "bloque_regulado": [
                "SUM_CEC_A",
                "SUM_CGED_A_N",
                "SUM_CGED_EX_EMELECTRIC_A",
                "SUM_CHILECTRA_L",
                "SUM_FRONTEL_A",
                "SUM_MATAQUITO_A",
            ],
            "suministrador_origen": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
                "CABO_LEONES_II",
                "CABO_LEONES_III",
                "ACCIONA_ENERGIA",
            ],
        }
    )
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result["empresa"].tolist() == [
        "CEC",
        "CGE",
        "CGE (EX-EMELECTRIC)",
        "",
        "Frontel",
        "MATAQUITO",
    ]
    assert result["grupo_empresas"].tolist() == [
        "OTRO",
        "CGE",
        "CGE",
        "",
        "GRUPO SAESA",
        "OTRO",
    ]


def test_homologate_regulados_agrega_columnas_de_salida_al_final() -> None:
    df = _regulados_base_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert list(result.columns[-3:]) == [
        "empresa",
        "grupo_empresas",
        "suministrador",
    ]
    assert get_homologation_output_columns() == HOMOLOGATION_OUTPUT_COLUMNS
    assert get_homologation_output_columns() == (
        "empresa",
        "grupo_empresas",
        "suministrador",
    )


def test_homologate_regulados_preserva_columnas_previas() -> None:
    df = _regulados_con_ventar_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    for column in df.columns:
        assert column in result.columns

    pd.testing.assert_series_equal(
        result["tipo_calculo"],
        df["tipo_calculo"],
        check_names=False,
    )
    pd.testing.assert_series_equal(
        result["ventar_mwh"],
        df["ventar_mwh"],
        check_names=False,
    )
    pd.testing.assert_series_equal(
        result["source_row"],
        df["source_row"],
        check_names=False,
    )


def test_homologate_regulados_preserva_cantidad_de_filas() -> None:
    df = _regulados_base_df()
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert len(result) == len(df)


def test_homologate_regulados_no_muta_dataframe_original() -> None:
    df = _regulados_base_df()
    original = df.copy(deep=True)
    config = _custom_config()

    homologate_regulados(df, config=config)

    pd.testing.assert_frame_equal(df, original)


def test_homologate_regulados_falla_si_entrada_no_es_dataframe() -> None:
    with pytest.raises(HomologationError, match="pandas.DataFrame"):
        homologate_regulados({"no": "soy dataframe"})  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "missing_column",
    [
        "bloque_regulado",
        "suministrador_origen",
    ],
)
def test_homologate_regulados_falla_si_falta_columna_requerida(
    missing_column: str,
) -> None:
    df = _regulados_base_df().drop(columns=[missing_column])
    config = _custom_config()

    with pytest.raises(MissingHomologationColumnsError) as exc_info:
        homologate_regulados(df, config=config)

    assert missing_column in str(exc_info.value)


def test_homologate_regulados_falla_reportando_varias_columnas_faltantes() -> None:
    df = _regulados_base_df().drop(columns=["bloque_regulado", "suministrador_origen"])
    config = _custom_config()

    with pytest.raises(MissingHomologationColumnsError) as exc_info:
        homologate_regulados(df, config=config)

    message = str(exc_info.value)

    assert "bloque_regulado" in message
    assert "suministrador_origen" in message


def test_homologate_regulados_falla_si_bloque_no_homologado_en_modo_estricto() -> None:
    df = _regulados_base_df()
    df.loc[1, "bloque_regulado"] = "SUM_DESCONOCIDO"
    config = _custom_config(strict=True)

    with pytest.raises(UnmatchedHomologationKeyError) as exc_info:
        homologate_regulados(df, config=config)

    message = str(exc_info.value)

    assert "bloque_regulado" in message
    assert "empresa" in message
    assert "SUM_DESCONOCIDO" in message


def test_homologate_regulados_falla_si_bloque_no_tiene_grupo_en_modo_estricto() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "MATAQUITO",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries, strict=True)

    with pytest.raises(UnmatchedHomologationKeyError) as exc_info:
        homologate_regulados(df, config=config)

    message = str(exc_info.value)

    assert "bloque_regulado" in message
    assert "grupo_empresas" in message
    assert "SUM_CGED_A_N" in message


def test_homologate_regulados_falla_si_suministrador_no_homologado_en_modo_estricto() -> None:
    df = _regulados_base_df()
    df.loc[2, "suministrador_origen"] = "SUMINISTRADOR_DESCONOCIDO"
    config = _custom_config(strict=True)

    with pytest.raises(UnmatchedHomologationKeyError) as exc_info:
        homologate_regulados(df, config=config)

    message = str(exc_info.value)

    assert "suministrador_origen" in message
    assert "suministrador" in message
    assert "SUMINISTRADOR_DESCONOCIDO" in message


def test_homologate_regulados_permite_no_estricto_con_bloque_no_homologado() -> None:
    df = _regulados_base_df()
    df.loc[1, "bloque_regulado"] = "SUM_DESCONOCIDO"
    config = _custom_config(strict=False)

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "empresa"] == "CEC"
    assert pd.isna(result.loc[1, "empresa"])
    assert result.loc[2, "empresa"] == "MATAQUITO"


def test_homologate_regulados_permite_no_estricto_con_grupo_no_homologado() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "MATAQUITO",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries, strict=False)

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "grupo_empresas"] == "OTRO"
    assert pd.isna(result.loc[1, "grupo_empresas"])
    assert result.loc[2, "grupo_empresas"] == "OTRO"


def test_homologate_regulados_permite_no_estricto_con_suministrador_no_homologado() -> None:
    df = _regulados_base_df()
    df.loc[1, "suministrador_origen"] = "SUMINISTRADOR_DESCONOCIDO"
    config = _custom_config(strict=False)

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "suministrador"] == "ACCIONA ENERGIA"
    assert pd.isna(result.loc[1, "suministrador"])
    assert result.loc[2, "suministrador"] == "CABO LEONES"


def test_homologate_regulados_normaliza_claves_con_espacios_y_mayusculas_por_defecto() -> None:
    df = _regulados_base_df()
    df.loc[0, "bloque_regulado"] = "  sum_cec_a  "
    df.loc[1, "suministrador_origen"] = " aela_generacion "

    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "empresa"] == "CEC"
    assert result.loc[0, "grupo_empresas"] == "OTRO"
    assert result.loc[1, "suministrador"] == "AELA GENERACION"


def test_homologate_regulados_limpia_bom_y_espacio_no_separable_en_claves() -> None:
    df = _regulados_base_df()
    df.loc[0, "bloque_regulado"] = "\ufeffSUM_CEC_A\xa0"
    df.loc[0, "suministrador_origen"] = "\xa0ACCIONA_ENERGIA "

    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "empresa"] == "CEC"
    assert result.loc[0, "grupo_empresas"] == "OTRO"
    assert result.loc[0, "suministrador"] == "ACCIONA ENERGIA"


def test_homologate_regulados_puede_ser_case_sensitive() -> None:
    df = _regulados_base_df()
    df.loc[0, "bloque_regulado"] = "sum_cec_a"

    config = _custom_config(case_sensitive=True)

    with pytest.raises(UnmatchedHomologationKeyError) as exc_info:
        homologate_regulados(df, config=config)

    assert "sum_cec_a" in str(exc_info.value)


def test_homologate_regulados_puede_no_limpiar_espacios_en_claves() -> None:
    df = _regulados_base_df()
    df.loc[0, "bloque_regulado"] = " SUM_CEC_A "

    config = _custom_config(strip_keys=False)

    with pytest.raises(UnmatchedHomologationKeyError) as exc_info:
        homologate_regulados(df, config=config)

    assert " SUM_CEC_A " in str(exc_info.value)


def test_homologate_regulados_permite_empresa_cero() -> None:
    df = _regulados_base_df()
    df.loc[0, "bloque_regulado"] = "SUM_EMPRESA_CERO"
    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert result.loc[0, "empresa"] == "0"
    assert result.loc[0, "grupo_empresas"] == "0"


def test_homologate_regulados_falla_si_columnas_de_salida_ya_existen_por_defecto() -> None:
    df = _regulados_base_df()
    df["empresa"] = "PREVIA"
    config = _custom_config()

    with pytest.raises(OutputHomologationColumnsAlreadyExistError, match="empresa"):
        homologate_regulados(df, config=config)


def test_homologate_regulados_permite_recalcular_si_config_lo_declara() -> None:
    df = _regulados_base_df()
    df["empresa"] = "PREVIA"
    df["grupo_empresas"] = "PREVIA"
    df["suministrador"] = "PREVIA"

    config = _custom_config(allow_overwrite_output_columns=True)

    result = homologate_regulados(df, config=config)

    assert result["empresa"].tolist() == ["CEC", "CGE", "MATAQUITO"]
    assert result["grupo_empresas"].tolist() == ["OTRO", "CGE", "OTRO"]
    assert result["suministrador"].tolist() == [
        "ACCIONA ENERGIA",
        "AELA GENERACION",
        "CABO LEONES",
    ]


def test_homologate_regulados_falla_si_config_esta_deshabilitada() -> None:
    df = _regulados_base_df()
    config = _custom_config(enabled=False)

    with pytest.raises(HomologationConfigError, match="deshabilitada"):
        homologate_regulados(df, config=config)


@pytest.mark.parametrize(
    "config",
    [
        HomologationConfig(bloque_regulado_column=" "),
        HomologationConfig(suministrador_origen_column=" "),
        HomologationConfig(empresa_column=" "),
        HomologationConfig(grupo_empresas_column=" "),
        HomologationConfig(suministrador_column=" "),
        HomologationConfig(empresa_column="empresa", grupo_empresas_column="empresa"),
        HomologationConfig(empresa_column="empresa", suministrador_column="empresa"),
        HomologationConfig(
            grupo_empresas_column="grupo_empresas",
            suministrador_column="grupo_empresas",
        ),
    ],
)
def test_homologate_regulados_falla_con_configuracion_invalida(
    config: HomologationConfig,
) -> None:
    df = _regulados_base_df()

    with pytest.raises(HomologationConfigError):
        homologate_regulados(df, config=config)


def test_homologate_regulados_falla_si_diccionario_no_es_mapping() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado=["SUM_CEC_A"],  # type: ignore[arg-type]
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries)

    with pytest.raises(HomologationConfigError, match="Mapping"):
        homologate_regulados(df, config=config)


def test_homologate_regulados_falla_si_diccionario_tiene_clave_nula() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            None: "NULO",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries)

    with pytest.raises(HomologationConfigError, match="clave nula"):
        homologate_regulados(df, config=config)


def test_homologate_regulados_falla_si_diccionario_tiene_claves_duplicadas_normalizadas() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            " sum_cec_a ": "OTRA_EMPRESA",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "MATAQUITO",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries)

    with pytest.raises(HomologationConfigError, match="duplicadas"):
        homologate_regulados(df, config=config)


def test_homologate_regulados_permite_claves_duplicadas_normalizadas_si_valor_es_el_mismo() -> None:
    df = _regulados_base_df()

    dictionaries = HomologationDictionaries(
        empresa_by_bloque_regulado={
            "SUM_CEC_A": "CEC",
            " sum_cec_a ": "CEC",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "MATAQUITO",
        },
        grupo_by_bloque_regulado={
            "SUM_CEC_A": "OTRO",
            " sum_cec_a ": "OTRO",
            "SUM_CGED_A_N": "CGE",
            "SUM_MATAQUITO_A": "OTRO",
        },
        suministrador_by_origen={
            "ACCIONA_ENERGIA": "ACCIONA ENERGIA",
            "AELA_GENERACION": "AELA GENERACION",
            "CABO_LEONES": "CABO LEONES",
        },
    )
    config = HomologationConfig(dictionaries=dictionaries)

    result = homologate_regulados(df, config=config)

    assert result["empresa"].tolist() == ["CEC", "CGE", "MATAQUITO"]
    assert result["grupo_empresas"].tolist() == ["OTRO", "CGE", "OTRO"]


def test_get_required_homologation_columns_retorna_contrato_oficial() -> None:
    assert get_required_homologation_columns() == HOMOLOGATION_REQUIRED_COLUMNS
    assert get_required_homologation_columns() == (
        "bloque_regulado",
        "suministrador_origen",
    )


def test_get_default_homologation_config_retorna_configuracion_default() -> None:
    config = get_default_homologation_config()

    assert isinstance(config, HomologationConfig)
    assert config.enabled is True
    assert config.strict is True
    assert config.empresa_column == DEFAULT_EMPRESA_COLUMN
    assert config.grupo_empresas_column == DEFAULT_GRUPO_EMPRESAS_COLUMN
    assert config.suministrador_column == DEFAULT_SUMINISTRADOR_COLUMN
    assert config.dictionaries.empresa_by_bloque_regulado == {}
    assert config.dictionaries.grupo_by_bloque_regulado == {}
    assert config.dictionaries.suministrador_by_origen == {}


def test_homologate_regulados_integracion_con_forma_real_de_staging_mayo_2026() -> None:
    """
    Prueba sintética inspirada en las primeras filas observadas del Balance_2605D.xlsm.

    No usa el archivo real. Solo reproduce la forma de datos posterior a staging.
    """
    df = pd.DataFrame(
        {
            "year": [2026, 2026, 2026],
            "month": [5, 5, 5],
            "yymm": ["2605", "2605", "2605"],
            "bloque_regulado": ["SUM_CEC_A", "SUM_CEC_A", "SUM_CGED_A_N"],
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

    config = _custom_config()

    result = homologate_regulados(df, config=config)

    assert len(result) == 3
    assert result["empresa"].tolist() == ["CEC", "CEC", "CGE"]
    assert result["grupo_empresas"].tolist() == ["OTRO", "OTRO", "CGE"]
    assert result["suministrador"].tolist() == [
        "ACCIONA ENERGIA",
        "AELA GENERACION",
        "CABO LEONES",
    ]
    assert result["source_row"].tolist() == [5, 7, 9]
