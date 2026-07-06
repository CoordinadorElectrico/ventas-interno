from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.ingestion.formato_clientes_contratos_dx import (
    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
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
    punto_conexion: object = "BARRA A",
    energia2: object = 123.45,
    retiro_balances: object = "SUMINISTRADOR A S.A.",
    cliente_suministrado: object = "SUMINISTRADOR A S.A.",
    rut_cliente_punto_conexion: object = "11111111-1BARRA A",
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


def _ventas_sen_libres_df() -> pd.DataFrame:
    rows = [
        _ventas_sen_row(
            cliente2="CLIENTE A S.A.",
            rut_cliente="11111111-1",
            energia2=123.45,
            retiro=123.45,
            clave="CLAVE_A",
        ),
        _ventas_sen_row(
            retiro_balances_orig="SUMINISTRADOR B S.A.",
            cliente_suministrado_orig="SUMINISTRADOR B S.A.",
            cliente2="CLIENTE B S.A.",
            rut_cliente="22222222-2",
            punto_conexion="BARRA B",
            energia2=678.90,
            retiro_balances="SUMINISTRADOR B S.A.",
            cliente_suministrado="SUMINISTRADOR B S.A.",
            rut_cliente_punto_conexion="22222222-2BARRA B",
            cliente="CLIENTE B S.A.",
            retiro=678.90,
            clave="CLAVE_B",
        ),
    ]

    return pd.DataFrame(
        rows,
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)


def _ventas_sen_con_regulado_df() -> pd.DataFrame:
    libres_df = _ventas_sen_libres_df()
    regulado_row = libres_df.iloc[[0]].copy()

    regulado_row[schema.SEN_TIPO_COLUMN] = schema.TIPO_REGULADO
    regulado_row[schema.SEN_CLAVE_COLUMN] = ""
    regulado_row[schema.SEN_CLIENTE2_COLUMN] = "CLIENTE REGULADO"
    regulado_row[schema.SEN_CLIENTE_COLUMN] = "CLIENTE REGULADO"
    regulado_row[schema.SEN_ID_PC_COLUMN] = ""

    return pd.concat([libres_df, regulado_row], ignore_index=True)


def _formato_lookup_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN: [
                "CLAVE_A",
                "CLAVE_B",
            ],
            FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN: [
                "ID_PC_A",
                "ID_PC_B",
            ],
        }
    )


def _apply_id_pc(
    ventas_sen_df: pd.DataFrame,
    *,
    formato_clientes_contratos_dx_df: pd.DataFrame,
) -> pd.DataFrame:
    return pipeline._apply_formato_clientes_contratos_dx_id_pc(  # noqa: SLF001
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_clientes_contratos_dx_df,
    )


def _assert_missing_columns_error(
    exc_info: pytest.ExceptionInfo[VentasSenPipelineDataError],
    *,
    expected_missing_column: str,
    expected_context: str,
) -> None:
    message = str(exc_info.value)

    assert expected_context in message
    assert repr(expected_missing_column) in message or expected_missing_column in message


def test_apply_formato_clientes_contratos_dx_id_pc_completa_id_pc() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = _formato_lookup_df()

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert result[schema.SEN_ID_PC_COLUMN].tolist() == ["ID_PC_A", "ID_PC_B"]


def test_apply_formato_clientes_contratos_dx_id_pc_preserva_campos() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = _formato_lookup_df()

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result[schema.SEN_YEAR_COLUMN].tolist() == [2026, 2026]
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [5, 5]
    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        _PENDING_FREE_TIPO,
        _PENDING_FREE_TIPO,
    ]
    assert result[schema.SEN_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "CLIENTE A S.A.",
        "CLIENTE B S.A.",
    ]
    assert result[schema.SEN_ENERGIA2_COLUMN].tolist() == pytest.approx([123.45, 678.90])
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([123.45, 678.90])


def test_apply_formato_clientes_contratos_dx_id_pc_no_muta_data_original() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    original = ventas_sen_df.copy(deep=True)
    formato_lookup_df = _formato_lookup_df()

    _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    pd.testing.assert_frame_equal(ventas_sen_df, original)


def test_apply_formato_clientes_contratos_dx_id_pc_no_muta_lookup_original() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = _formato_lookup_df()
    original = formato_lookup_df.copy(deep=True)

    _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    pd.testing.assert_frame_equal(formato_lookup_df, original)


def test_apply_formato_clientes_contratos_dx_id_pc_no_match_deja_vacio() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    ventas_sen_df.loc[0, schema.SEN_CLAVE_COLUMN] = "CLAVE_SIN_MATCH"
    ventas_sen_df.loc[0, schema.SEN_ID_PC_COLUMN] = "ID_PC_ANTIGUO"
    formato_lookup_df = _formato_lookup_df()

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result.loc[0, schema.SEN_ID_PC_COLUMN] == ""
    assert result.loc[1, schema.SEN_ID_PC_COLUMN] == "ID_PC_B"


def test_apply_formato_clientes_contratos_dx_id_pc_respeta_id_pc_vacio_lookup() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = _formato_lookup_df()
    formato_lookup_df.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] = ""

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result[schema.SEN_ID_PC_COLUMN].tolist() == ["", "ID_PC_B"]


def test_apply_formato_clientes_contratos_dx_id_pc_no_exige_clave_para_r() -> None:
    ventas_sen_df = _ventas_sen_con_regulado_df()
    formato_lookup_df = _formato_lookup_df()

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result[schema.SEN_ID_PC_COLUMN].tolist() == [
        "ID_PC_A",
        "ID_PC_B",
        "",
    ]


def test_apply_formato_clientes_contratos_dx_id_pc_resetea_index() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    filtered_df = ventas_sen_df[ventas_sen_df[schema.SEN_CLAVE_COLUMN] == "CLAVE_B"]
    formato_lookup_df = _formato_lookup_df()

    result = _apply_id_pc(
        filtered_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result.index.tolist() == [0]
    assert result.loc[0, schema.SEN_ID_PC_COLUMN] == "ID_PC_B"


def test_apply_formato_clientes_contratos_dx_id_pc_acepta_duplicados_identicos() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = pd.concat(
        [
            _formato_lookup_df(),
            pd.DataFrame(
                {
                    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
                    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN: ["ID_PC_A"],
                }
            ),
        ],
        ignore_index=True,
    )

    result = _apply_id_pc(
        ventas_sen_df,
        formato_clientes_contratos_dx_df=formato_lookup_df,
    )

    assert result[schema.SEN_ID_PC_COLUMN].tolist() == ["ID_PC_A", "ID_PC_B"]


def test_apply_formato_clientes_contratos_dx_id_pc_falla_si_data_no_dataframe() -> None:
    formato_lookup_df = _formato_lookup_df()

    with pytest.raises(AttributeError):
        _apply_id_pc(
            [],  # type: ignore[arg-type]
            formato_clientes_contratos_dx_df=formato_lookup_df,
        )


def test_apply_formato_clientes_contratos_dx_id_pc_falla_si_lookup_no_dataframe() -> None:
    ventas_sen_df = _ventas_sen_libres_df()

    with pytest.raises(AttributeError):
        _apply_id_pc(
            ventas_sen_df,
            formato_clientes_contratos_dx_df=object(),  # type: ignore[arg-type]
        )


def test_apply_formato_clientes_contratos_dx_id_pc_falla_si_faltan_columnas_data() -> None:
    ventas_sen_df = _ventas_sen_libres_df().drop(columns=[schema.SEN_CLAVE_COLUMN])
    formato_lookup_df = _formato_lookup_df()

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_id_pc(
            ventas_sen_df,
            formato_clientes_contratos_dx_df=formato_lookup_df,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_column=schema.SEN_CLAVE_COLUMN,
        expected_context="DATA libre antes de Formato Clientes Contratos Dx",
    )


def test_apply_formato_clientes_contratos_dx_id_pc_falla_si_faltan_columnas_lookup() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = _formato_lookup_df().drop(
        columns=[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN],
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_id_pc(
            ventas_sen_df,
            formato_clientes_contratos_dx_df=formato_lookup_df,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_column=FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
        expected_context="Formato Clientes Contratos Dx",
    )


def test_apply_formato_clientes_contratos_dx_id_pc_falla_duplicado_inconsistente() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    formato_lookup_df = pd.concat(
        [
            _formato_lookup_df(),
            pd.DataFrame(
                {
                    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
                    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN: ["ID_PC_DISTINTO"],
                }
            ),
        ],
        ignore_index=True,
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_id_pc(
            ventas_sen_df,
            formato_clientes_contratos_dx_df=formato_lookup_df,
        )

    message = str(exc_info.value)

    assert "Formato Clientes Contratos Dx" in message
    assert "claves duplicadas inconsistentes" in message
    assert repr(FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN) in message
    assert "CLAVE_A" in message
