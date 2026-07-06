from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.ingestion.balance_fisico import (
    BALANCE_FISICO_LOOKUP_KEY_COLUMN,
    BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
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


def _single_ventas_sen_df(**overrides: object) -> pd.DataFrame:
    row = _ventas_sen_row(**overrides)

    return pd.DataFrame(
        [row],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)


def _balance_fisico_lookup_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: [
                "CLAVE_A",
                "CLAVE_B",
            ],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [
                schema.TIPO_LIBRE_DISTRIBUIDORA,
                schema.TIPO_LIBRE,
            ],
        }
    )


def _apply_balance_fisico_tipo(
    ventas_sen_df: pd.DataFrame,
    *,
    balance_fisico_df: pd.DataFrame,
    year: int | None = 2026,
    month: int | None = 5,
    pipeline_alerts: list[pipeline.VentasSenPipelineAlert] | None = None,
    unclassified_free_frames: list[pd.DataFrame] | None = None,
) -> pd.DataFrame:
    return pipeline._apply_balance_fisico_tipo(  # noqa: SLF001
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
        year=year,
        month=month,
        pipeline_alerts=pipeline_alerts,
        unclassified_free_frames=unclassified_free_frames,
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


def test_apply_balance_fisico_tipo_clasifica_libres_como_l_y_l_d() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = _balance_fisico_lookup_df()

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert tuple(result.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        schema.TIPO_LIBRE,
    ]


def test_apply_balance_fisico_tipo_preserva_campos_no_clasificados() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = _balance_fisico_lookup_df()

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert result[schema.SEN_YEAR_COLUMN].tolist() == [2026, 2026]
    assert result[schema.SEN_MONTH_COLUMN].tolist() == [5, 5]
    assert result[schema.SEN_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "CLIENTE A S.A.",
        "CLIENTE B S.A.",
    ]
    assert result[schema.SEN_ENERGIA2_COLUMN].tolist() == pytest.approx([123.45, 678.90])
    assert result[schema.SEN_RETIRO_COLUMN].tolist() == pytest.approx([123.45, 678.90])


def test_apply_balance_fisico_tipo_no_muta_data_original() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    original = ventas_sen_df.copy(deep=True)
    balance_fisico_df = _balance_fisico_lookup_df()

    _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    pd.testing.assert_frame_equal(ventas_sen_df, original)


def test_apply_balance_fisico_tipo_no_muta_balance_fisico_original() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = _balance_fisico_lookup_df()
    original = balance_fisico_df.copy(deep=True)

    _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    pd.testing.assert_frame_equal(balance_fisico_df, original)


def test_apply_balance_fisico_tipo_resetea_index() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    filtered_df = ventas_sen_df[ventas_sen_df[schema.SEN_CLAVE_COLUMN] == "CLAVE_B"]
    balance_fisico_df = _balance_fisico_lookup_df()

    result = _apply_balance_fisico_tipo(
        filtered_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert result.index.tolist() == [0]
    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.TIPO_LIBRE


def test_apply_balance_fisico_tipo_acepta_tipos_ya_clasificados() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    ventas_sen_df.loc[0, schema.SEN_TIPO_COLUMN] = schema.TIPO_LIBRE_DISTRIBUIDORA
    ventas_sen_df.loc[1, schema.SEN_TIPO_COLUMN] = schema.TIPO_LIBRE
    balance_fisico_df = pd.DataFrame(
        columns=[
            BALANCE_FISICO_LOOKUP_KEY_COLUMN,
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
        ]
    )

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        schema.TIPO_LIBRE,
    ]


def test_apply_balance_fisico_tipo_normaliza_tipo_fuente_y_lookup() -> None:
    ventas_sen_df = _single_ventas_sen_df(tipo=" libre ", clave="CLAVE_A")
    balance_fisico_df = pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [" l-d "],
        }
    )

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.TIPO_LIBRE_DISTRIBUIDORA


def test_apply_balance_fisico_tipo_acepta_balance_con_duplicados_identicos() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = pd.concat(
        [
            _balance_fisico_lookup_df(),
            pd.DataFrame(
                {
                    BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
                    BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [schema.TIPO_LIBRE_DISTRIBUIDORA],
                }
            ),
        ],
        ignore_index=True,
    )

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
    )

    assert result[schema.SEN_TIPO_COLUMN].tolist() == [
        schema.TIPO_LIBRE_DISTRIBUIDORA,
        schema.TIPO_LIBRE,
    ]


def test_apply_balance_fisico_tipo_falla_si_data_no_es_dataframe() -> None:
    balance_fisico_df = _balance_fisico_lookup_df()

    with pytest.raises(AttributeError):
        _apply_balance_fisico_tipo(
            [],  # type: ignore[arg-type]
            balance_fisico_df=balance_fisico_df,
        )


def test_apply_balance_fisico_tipo_falla_si_balance_no_es_dataframe() -> None:
    ventas_sen_df = _ventas_sen_libres_df()

    with pytest.raises(AttributeError):
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=object(),  # type: ignore[arg-type]
        )


def test_apply_balance_fisico_tipo_falla_si_faltan_columnas_data() -> None:
    ventas_sen_df = _ventas_sen_libres_df().drop(columns=[schema.SEN_CLAVE_COLUMN])
    balance_fisico_df = _balance_fisico_lookup_df()

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_column=schema.SEN_CLAVE_COLUMN,
        expected_context="DATA libre antes de Balance Físico",
    )


def test_apply_balance_fisico_tipo_falla_si_faltan_columnas_balance_fisico() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = _balance_fisico_lookup_df().drop(
        columns=[BALANCE_FISICO_LOOKUP_TIPO_COLUMN],
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
        )

    _assert_missing_columns_error(
        exc_info,
        expected_missing_column=BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
        expected_context="Balance Físico",
    )


@pytest.mark.parametrize(
    "invalid_tipo",
    [
        schema.TIPO_REGULADO,
        "X",
        "",
        "NA",
    ],
)
def test_apply_balance_fisico_tipo_falla_con_tipo_incompatible_en_data(
    invalid_tipo: str,
) -> None:
    ventas_sen_df = _single_ventas_sen_df(tipo=invalid_tipo)
    balance_fisico_df = _balance_fisico_lookup_df()

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
        )

    assert "TIPO incompatible antes de Balance Físico" in str(exc_info.value)


@pytest.mark.parametrize(
    "invalid_lookup_tipo",
    [
        schema.TIPO_REGULADO,
        "LIBRE",
        "X",
        "",
        "NA",
    ],
)
def test_apply_balance_fisico_tipo_falla_con_tipo_invalido_en_balance_fisico(
    invalid_lookup_tipo: str,
) -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="CLAVE_A")
    balance_fisico_df = pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [invalid_lookup_tipo],
        }
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
        )

    assert "Balance Físico contiene clasificaciones no permitidas" in str(exc_info.value)


def test_apply_balance_fisico_tipo_registra_clave_libre_vacia_sin_tipo_balance() -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="")
    balance_fisico_df = _balance_fisico_lookup_df()
    alerts: list[pipeline.VentasSenPipelineAlert] = []
    unclassified_free_frames: list[pd.DataFrame] = []

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
        year=2026,
        month=2,
        pipeline_alerts=alerts,
        unclassified_free_frames=unclassified_free_frames,
    )

    assert result.empty

    assert len(alerts) == 1
    alert = alerts[0]
    assert alert.code == "BALANCE_FISICO_TIPO_NOT_FOUND_RECORD_HELD"
    assert alert.year == 2026
    assert alert.month == 2
    assert alert.tipo == _PENDING_FREE_TIPO
    assert alert.clave == ""
    assert "no tiene clasificación L/L_D en Balance Físico" in alert.message
    assert "libres_sin_tipo_balance" in alert.message

    assert len(unclassified_free_frames) == 1
    unclassified_df = unclassified_free_frames[0]

    assert tuple(unclassified_df.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert len(unclassified_df) == 1
    assert unclassified_df.loc[0, schema.SEN_CLAVE_COLUMN] == ""
    assert unclassified_df.loc[0, schema.SEN_TIPO_COLUMN] == ""


def test_apply_balance_fisico_tipo_registra_clave_sin_match_sin_tipo_balance() -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="CLAVE_SIN_MATCH")
    balance_fisico_df = _balance_fisico_lookup_df()
    alerts: list[pipeline.VentasSenPipelineAlert] = []
    unclassified_free_frames: list[pd.DataFrame] = []

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
        year=2026,
        month=2,
        pipeline_alerts=alerts,
        unclassified_free_frames=unclassified_free_frames,
    )

    assert result.empty

    assert len(alerts) == 1
    alert = alerts[0]
    assert alert.code == "BALANCE_FISICO_TIPO_NOT_FOUND_RECORD_HELD"
    assert alert.year == 2026
    assert alert.month == 2
    assert alert.tipo == _PENDING_FREE_TIPO
    assert alert.clave == "CLAVE_SIN_MATCH"
    assert "no tiene clasificación L/L_D en Balance Físico" in alert.message
    assert "libres_sin_tipo_balance" in alert.message
    assert "CLAVE_SIN_MATCH" in str(alert.value)

    assert len(unclassified_free_frames) == 1
    unclassified_df = unclassified_free_frames[0]

    assert tuple(unclassified_df.columns) == schema.VENTAS_SEN_DATA_COLUMNS
    assert len(unclassified_df) == 1
    assert unclassified_df.loc[0, schema.SEN_CLAVE_COLUMN] == "CLAVE_SIN_MATCH"
    assert unclassified_df.loc[0, schema.SEN_TIPO_COLUMN] == ""


def test_apply_balance_fisico_tipo_falla_con_duplicado_inconsistente() -> None:
    ventas_sen_df = _ventas_sen_libres_df()
    balance_fisico_df = pd.concat(
        [
            _balance_fisico_lookup_df(),
            pd.DataFrame(
                {
                    BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["CLAVE_A"],
                    BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [schema.TIPO_LIBRE],
                }
            ),
        ],
        ignore_index=True,
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
        )

    message = str(exc_info.value)

    assert "Balance Físico" in message
    assert "claves duplicadas inconsistentes" in message
    assert repr(BALANCE_FISICO_LOOKUP_KEY_COLUMN) in message
    assert "CLAVE_A" in message


def test_apply_balance_fisico_tipo_resuelve_caso_especial_case_insensitive() -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="MolinoBIOBIO")
    balance_fisico_df = pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["MOLINOBIOBIO"],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [schema.TIPO_LIBRE],
        }
    )
    alerts: list[pipeline.VentasSenPipelineAlert] = []

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
        year=2026,
        month=1,
        pipeline_alerts=alerts,
    )

    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.TIPO_LIBRE

    assert len(alerts) == 1
    alert = alerts[0]

    assert alert.code == "BALANCE_FISICO_CLAVE_MATCH_CASE_INSENSITIVE"
    assert alert.year == 2026
    assert alert.month == 1
    assert alert.tipo == schema.TIPO_LIBRE
    assert alert.clave == "MolinoBIOBIO"
    assert "ENS=MolinoBIOBIO" in str(alert.value)
    assert "Balance Físico=MOLINOBIOBIO" in str(alert.value)


def test_apply_balance_fisico_tipo_no_registra_alerta_si_cruce_exacto() -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="MOLINOBIOBIO")
    balance_fisico_df = pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: ["MOLINOBIOBIO"],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [schema.TIPO_LIBRE],
        }
    )
    alerts: list[pipeline.VentasSenPipelineAlert] = []

    result = _apply_balance_fisico_tipo(
        ventas_sen_df,
        balance_fisico_df=balance_fisico_df,
        year=2026,
        month=1,
        pipeline_alerts=alerts,
    )

    assert result.loc[0, schema.SEN_TIPO_COLUMN] == schema.TIPO_LIBRE
    assert alerts == []


def test_apply_balance_fisico_tipo_falla_si_busqueda_especial_es_ambigua() -> None:
    ventas_sen_df = _single_ventas_sen_df(clave="MolinoBIOBIO")
    balance_fisico_df = pd.DataFrame(
        {
            BALANCE_FISICO_LOOKUP_KEY_COLUMN: [
                "MOLINOBIOBIO",
                "molinobiobio",
            ],
            BALANCE_FISICO_LOOKUP_TIPO_COLUMN: [
                schema.TIPO_LIBRE,
                schema.TIPO_LIBRE_DISTRIBUIDORA,
            ],
        }
    )

    with pytest.raises(VentasSenPipelineDataError) as exc_info:
        _apply_balance_fisico_tipo(
            ventas_sen_df,
            balance_fisico_df=balance_fisico_df,
            year=2026,
            month=1,
            pipeline_alerts=[],
        )

    message = str(exc_info.value)

    assert "claves ambiguas" in message
    assert "case-insensitive" in message
    assert "molinobiobio" in message
