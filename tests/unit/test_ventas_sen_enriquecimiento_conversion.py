from __future__ import annotations

from collections.abc import Iterable

import pandas as pd
import pytest

from ventas_interno.ingestion.tablas_conversion import (
    BARRAS_LOOKUP_KEY_COLUMN,
    BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
    BARRAS_LOOKUP_REGION_COLUMN,
    CLIENTES_LOOKUP_KEY_COLUMN,
    CLIENTES_LOOKUP_SECTOR_COLUMN,
    CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
    TablasConversionData,
)
from ventas_interno.pipelines import flujo_ventas_sen as pipeline
from ventas_interno.pipelines.flujo_ventas_sen import VentasSenPipelineDataError
from ventas_interno.validation import schemas_ventas_sen as schema

SEN_RETIRO_BALANCES_ORIG_COLUMN = getattr(
    schema,
    "SEN_RETIRO_BALANCES_ORIG_COLUMN",
    getattr(
        schema,
        "SEN_RETIRO_BALANCES_ORIGINAL_COLUMN",
        "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS_O",
    ),
)
SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN = getattr(
    schema,
    "SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN",
    getattr(
        schema,
        "SEN_CLIENTE_SUMINISTRADO_POR_ORIGINAL_COLUMN",
        "CLIENTE SUMINISTRADO POR_O",
    ),
)
SEN_CLIENTE_SUMINISTRADO_COLUMN = getattr(
    schema,
    "SEN_CLIENTE_SUMINISTRADO_COLUMN",
    getattr(
        schema,
        "SEN_CLIENTE_SUMINISTRADO_POR_COLUMN",
        "CLIENTE SUMINISTRADO POR",
    ),
)
SEN_RUT_CLIENTE_COLUMN = getattr(
    schema,
    "SEN_RUT_CLIENTE_COLUMN",
    getattr(schema, "SEN_RUTCLIENTE_COLUMN", "RUTCLIENTE"),
)
SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN = getattr(
    schema,
    "SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN",
    getattr(
        schema,
        "SEN_RUTCLIENTE_PUNTO_CONEXION_COLUMN",
        "RUTCLIENTEPUNTO DE CONEXIÓN",
    ),
)

_PENDING_FREE_TIPO = getattr(schema, "ENS_TIPO_LIBRE_VALUE", "LIBRE")


def _ventas_sen_row(
    *,
    year: object = 2026,
    month: object = 5,
    retiro_balances_orig: object = "SUMINISTRADOR A S.A.",
    cliente_suministrado_orig: object = "SUMINISTRADOR A S.A.",
    cliente2: object = "CLIENTE A S.A.",
    rut_cliente: object = "11111111-1",
    tipo: object = _PENDING_FREE_TIPO,
    region: object = "",
    sector: object = "",
    subsector: object = "",
    punto_conexion: object = "BARRA_F_A",
    energia2: object = 123.45,
    retiro_balances: object = "SUMINISTRADOR A S.A.",
    cliente_suministrado: object = "SUMINISTRADOR A S.A.",
    rut_cliente_punto_conexion: object = "11111111-1BARRA_F_A",
    cliente: object = "CLIENTE A S.A.",
    retiro: object = 123.45,
    clave: object = "CLAVE_A",
    id_pc: object = "",
) -> dict[str, object]:
    return {
        schema.SEN_YEAR_COLUMN: year,
        schema.SEN_MONTH_COLUMN: month,
        SEN_RETIRO_BALANCES_ORIG_COLUMN: retiro_balances_orig,
        SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN: cliente_suministrado_orig,
        schema.SEN_CLIENTE2_COLUMN: cliente2,
        SEN_RUT_CLIENTE_COLUMN: rut_cliente,
        schema.SEN_TIPO_COLUMN: tipo,
        schema.SEN_REGION_COLUMN: region,
        schema.SEN_SECTOR_COLUMN: sector,
        schema.SEN_SUBSECTOR_COLUMN: subsector,
        schema.SEN_PUNTO_CONEXION_COLUMN: punto_conexion,
        schema.SEN_ENERGIA2_COLUMN: energia2,
        schema.SEN_RETIRO_BALANCES_COLUMN: retiro_balances,
        SEN_CLIENTE_SUMINISTRADO_COLUMN: cliente_suministrado,
        SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN: rut_cliente_punto_conexion,
        schema.SEN_CLIENTE_COLUMN: cliente,
        schema.SEN_RETIRO_COLUMN: retiro,
        schema.SEN_CLAVE_COLUMN: clave,
        schema.SEN_ID_PC_COLUMN: id_pc,
    }


def _ventas_sen_base_df() -> pd.DataFrame:
    rows = [
        _ventas_sen_row(
            cliente2="CLIENTE A S.A.",
            rut_cliente="11111111-1",
            punto_conexion="BARRA_F_A",
            energia2=123.45,
            retiro=123.45,
            clave="CLAVE_A",
        ),
        _ventas_sen_row(
            retiro_balances_orig="SUMINISTRADOR B S.A.",
            cliente_suministrado_orig="SUMINISTRADOR B S.A.",
            cliente2="CLIENTE B S.A.",
            rut_cliente="22222222-2",
            punto_conexion="BARRA_F_B",
            energia2=678.90,
            retiro=678.90,
            retiro_balances="SUMINISTRADOR B S.A.",
            cliente_suministrado="SUMINISTRADOR B S.A.",
            rut_cliente_punto_conexion="22222222-2BARRA_F_B",
            cliente="CLIENTE B S.A.",
            clave="CLAVE_B",
        ),
    ]

    return pd.DataFrame(
        rows,
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)


def _conversion_data() -> TablasConversionData:
    barras_df = pd.DataFrame(
        {
            BARRAS_LOOKUP_KEY_COLUMN: ["BARRA_F_A", "BARRA_F_B"],
            BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN: [
                "PUNTO CONEXION A",
                "PUNTO CONEXION B",
            ],
            BARRAS_LOOKUP_REGION_COLUMN: ["REGION A", "REGION B"],
        }
    )
    clientes_df = pd.DataFrame(
        {
            CLIENTES_LOOKUP_KEY_COLUMN: ["CLAVE_A", "CLAVE_B"],
            CLIENTES_LOOKUP_SECTOR_COLUMN: ["SECTOR A", "SECTOR B"],
            CLIENTES_LOOKUP_SUBSECTOR_COLUMN: ["SUBSECTOR A", "SUBSECTOR B"],
        }
    )

    return TablasConversionData(
        barras=barras_df,
        clientes_pto_ret=clientes_df,
    )


def _enrich_with_conversion_tables(
    ventas_sen_df: pd.DataFrame,
    *,
    conversion_data: TablasConversionData,
) -> pd.DataFrame:
    return pipeline._apply_tablas_conversion(  # noqa: SLF001
        ventas_sen_df,
        conversion_data=conversion_data,
    )


def _assert_missing_columns_error(
    exc_info: pytest.ExceptionInfo[VentasSenPipelineDataError],
    *,
    expected_missing_columns: Iterable[str],
    expected_context: str,
) -> None:
    message = str(exc_info.value)

    assert expected_context in message

    for column in expected_missing_columns:
        assert repr(column) in message or column in message


def test_enrich_conversion_tables_completa_region_punto_sector_y_subsector() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert result[schema.SEN_PUNTO_CONEXION_COLUMN].tolist() == [
        "PUNTO CONEXION A",
        "PUNTO CONEXION B",
    ]
    assert result[schema.SEN_REGION_COLUMN].tolist() == ["REGION A", "REGION B"]
    assert result[schema.SEN_SECTOR_COLUMN].tolist() == ["SECTOR A", "SECTOR B"]
    assert result[schema.SEN_SUBSECTOR_COLUMN].tolist() == [
        "SUBSECTOR A",
        "SUBSECTOR B",
    ]


def test_enrich_conversion_tables_preserva_campos_no_enriquecidos() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    assert result[schema.SEN_YEAR_COLUMN].tolist() == [2026, 2026]
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [5, 5]
    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        _PENDING_FREE_TIPO,
        _PENDING_FREE_TIPO,
    ]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "CLIENTE A S.A.",
        "CLIENTE B S.A.",
    ]
    assert result[schema.SEN_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[schema.SEN_ENERGIA2_COLUMN].tolist() == pytest.approx([123.45, 678.90])
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([123.45, 678.90])


def test_enrich_conversion_tables_no_muta_dataframe_original() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    original = ventas_sen_df.copy(deep=True)
    conversion_data = _conversion_data()

    _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    pd.testing.assert_frame_equal(ventas_sen_df, original)


def test_enrich_conversion_tables_no_muta_tablas_conversion() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()
    original_barras_df = conversion_data.barras.copy(deep=True)
    original_clientes_df = conversion_data.clientes_pto_ret.copy(deep=True)

    _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    pd.testing.assert_frame_equal(conversion_data.barras, original_barras_df)
    pd.testing.assert_frame_equal(
        conversion_data.clientes_pto_ret,
        original_clientes_df,
    )


def test_enrich_conversion_tables_deja_sin_cambios_valores_sin_match() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    ventas_sen_df.loc[0, schema.SEN_PUNTO_CONEXION_COLUMN] = "BARRA_SIN_MATCH"
    ventas_sen_df.loc[0, schema.SEN_CLAVE_COLUMN] = "CLAVE_SIN_MATCH"
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    assert result.loc[0, schema.SEN_PUNTO_CONEXION_COLUMN] == "BARRA_SIN_MATCH"
    assert result.loc[0, schema.SEN_REGION_COLUMN] == ""
    assert result.loc[0, schema.SEN_SECTOR_COLUMN] == ""
    assert result.loc[0, schema.SEN_SUBSECTOR_COLUMN] == ""

    assert result.loc[1, schema.SEN_PUNTO_CONEXION_COLUMN] == "PUNTO CONEXION B"
    assert result.loc[1, schema.SEN_REGION_COLUMN] == "REGION B"
    assert result.loc[1, schema.SEN_SECTOR_COLUMN] == "SECTOR B"
    assert result.loc[1, schema.SEN_SUBSECTOR_COLUMN] == "SUBSECTOR B"


def test_enrich_conversion_tables_preserva_valores_existentes_si_no_hay_match() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    ventas_sen_df.loc[0, schema.SEN_PUNTO_CONEXION_COLUMN] = "BARRA_SIN_MATCH"
    ventas_sen_df.loc[0, schema.SEN_REGION_COLUMN] = "REGION EXISTENTE"
    ventas_sen_df.loc[0, schema.SEN_SECTOR_COLUMN] = "SECTOR EXISTENTE"
    ventas_sen_df.loc[0, schema.SEN_SUBSECTOR_COLUMN] = "SUBSECTOR EXISTENTE"
    ventas_sen_df.loc[0, schema.SEN_CLAVE_COLUMN] = "CLAVE_SIN_MATCH"
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    assert result.loc[0, schema.SEN_PUNTO_CONEXION_COLUMN] == "BARRA_SIN_MATCH"
    assert result.loc[0, schema.SEN_REGION_COLUMN] == "REGION EXISTENTE"
    assert result.loc[0, schema.SEN_SECTOR_COLUMN] == "SECTOR EXISTENTE"
    assert result.loc[0, schema.SEN_SUBSECTOR_COLUMN] == "SUBSECTOR EXISTENTE"


def test_enrich_conversion_tables_sobrescribe_valores_existentes_si_hay_match() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    ventas_sen_df.loc[0, schema.SEN_REGION_COLUMN] = "REGION ANTIGUA"
    ventas_sen_df.loc[0, schema.SEN_SECTOR_COLUMN] = "SECTOR ANTIGUO"
    ventas_sen_df.loc[0, schema.SEN_SUBSECTOR_COLUMN] = "SUBSECTOR ANTIGUO"
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        ventas_sen_df,
        conversion_data=conversion_data,
    )

    assert result.loc[0, schema.SEN_PUNTO_CONEXION_COLUMN] == "PUNTO CONEXION A"
    assert result.loc[0, schema.SEN_REGION_COLUMN] == "REGION A"
    assert result.loc[0, schema.SEN_SECTOR_COLUMN] == "SECTOR A"
    assert result.loc[0, schema.SEN_SUBSECTOR_COLUMN] == "SUBSECTOR A"


def test_enrich_conversion_tables_resetea_index() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    filtered_df = ventas_sen_df[ventas_sen_df[schema.SEN_CLAVE_COLUMN] == "CLAVE_B"]
    conversion_data = _conversion_data()

    result = _enrich_with_conversion_tables(
        filtered_df,
        conversion_data=conversion_data,
    )

    assert result.index.tolist() == [0]


def test_enrich_conversion_tables_falla_si_ventas_sen_no_es_dataframe() -> None:
    conversion_data = _conversion_data()

    with pytest.raises(AttributeError):
        _enrich_with_conversion_tables(
            [],  # type: ignore[arg-type]
            conversion_data=conversion_data,
        )


def test_enrich_conversion_tables_falla_si_conversion_data_no_es_valida() -> None:
    ventas_sen_df = _ventas_sen_base_df()

    with pytest.raises(AttributeError):
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=object(),  # type: ignore[arg-type]
        )


def test_enrich_conversion_tables_falla_si_faltan_columnas_data() -> None:
    ventas_sen_df = _ventas_sen_base_df().drop(columns=[schema.SEN_CLAVE_COLUMN])
    conversion_data = _conversion_data()

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=conversion_data,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_columns=(schema.SEN_CLAVE_COLUMN,),
        expected_context="DATA libre antes de Tablas Conversión",
    )


def test_enrich_conversion_tables_falla_si_faltan_columnas_barras() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()
    invalid_conversion_data = TablasConversionData(
        barras=conversion_data.barras.drop(columns=[BARRAS_LOOKUP_REGION_COLUMN]),
        clientes_pto_ret=conversion_data.clientes_pto_ret,
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=invalid_conversion_data,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_columns=(BARRAS_LOOKUP_REGION_COLUMN,),
        expected_context="Tablas Conversión / Barras",
    )


def test_enrich_conversion_tables_falla_si_faltan_columnas_clientes() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()
    invalid_conversion_data = TablasConversionData(
        barras=conversion_data.barras,
        clientes_pto_ret=conversion_data.clientes_pto_ret.drop(
            columns=[CLIENTES_LOOKUP_SUBSECTOR_COLUMN],
        ),
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=invalid_conversion_data,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_columns=(CLIENTES_LOOKUP_SUBSECTOR_COLUMN,),
        expected_context="Tablas Conversión / CLIENTES_pto_ret",
    )


def test_enrich_conversion_tables_falla_con_barras_duplicadas_inconsistentes() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()
    invalid_barras_df = pd.concat(
        [
            conversion_data.barras,
            pd.DataFrame(
                {
                    BARRAS_LOOKUP_KEY_COLUMN: ["BARRA_F_A"],
                    BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN: ["PUNTO DISTINTO"],
                    BARRAS_LOOKUP_REGION_COLUMN: ["REGION A"],
                }
            ),
        ],
        ignore_index=True,
    )
    invalid_conversion_data = TablasConversionData(
        barras=invalid_barras_df,
        clientes_pto_ret=conversion_data.clientes_pto_ret,
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=invalid_conversion_data,
        )

    message = str(exc_info.value)

    assert "Tablas Conversión / Barras" in message
    assert "claves duplicadas inconsistentes" in message
    assert repr(BARRAS_LOOKUP_KEY_COLUMN) in message
    assert "BARRA_F_A" in message


def test_enrich_conversion_tables_falla_con_clientes_duplicados_inconsistentes() -> None:
    ventas_sen_df = _ventas_sen_base_df()
    conversion_data = _conversion_data()
    invalid_clientes_df = pd.concat(
        [
            conversion_data.clientes_pto_ret,
            pd.DataFrame(
                {
                    CLIENTES_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
                    CLIENTES_LOOKUP_SECTOR_COLUMN: ["SECTOR DISTINTO"],
                    CLIENTES_LOOKUP_SUBSECTOR_COLUMN: ["SUBSECTOR A"],
                }
            ),
        ],
        ignore_index=True,
    )
    invalid_conversion_data = TablasConversionData(
        barras=conversion_data.barras,
        clientes_pto_ret=invalid_clientes_df,
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _enrich_with_conversion_tables(
            ventas_sen_df,
            conversion_data=invalid_conversion_data,
        )

    message = str(exc_info.value)

    assert "Tablas Conversión / CLIENTES_pto_ret" in message
    assert "claves duplicadas inconsistentes" in message
    assert repr(CLIENTES_LOOKUP_KEY_COLUMN) in message
    assert "CLAVE_A" in message
