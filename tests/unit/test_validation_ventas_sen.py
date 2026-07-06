from __future__ import annotations

import pandas as pd
import pytest

from ventas_interno.validation import schemas_ventas_sen as schema
from ventas_interno.validation.checks_ventas_sen import (
    ALERT_CODE_COLUMN,
    ALERT_SEVERITY_COLUMN,
    SEVERITY_WARNING,
    VENTAS_SEN_ALERT_COLUMNS,
    VentasSenValidationFailedError,
    VentasSenValidationInputError,
    VentasSenValidationResult,
    assert_no_duplicate_months_for_write,
    assert_ventas_sen_dataframe_valid,
    build_alertas_dataframe,
    combine_validation_results,
    validate_no_duplicate_months_for_write,
    validate_ventas_sen_dataframe,
)


def _valid_regulated_row() -> dict[str, object]:
    row = {column: "" for column in schema.VENTAS_SEN_DATA_COLUMNS}

    row.update(
        {
            schema.SEN_YEAR_COLUMN: 2026,
            schema.SEN_MONTH_COLUMN: 5,
            schema.SEN_RETIRO_BALANCES_ORIG_COLUMN: "SUMINISTRADOR R",
            schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN: "SUMINISTRADOR R",
            schema.SEN_CLIENTE2_COLUMN: "CLIENTE REGULADO",
            schema.SEN_RUT_CLIENTE_COLUMN: "11111111-1",
            schema.SEN_TIPO_COLUMN: schema.TIPO_REGULADO,
            schema.SEN_REGION_COLUMN: "REGION R",
            schema.SEN_SECTOR_COLUMN: "SECTOR R",
            schema.SEN_SUBSECTOR_COLUMN: "SUBSECTOR R",
            schema.SEN_PUNTO_CONEXION_COLUMN: "PUNTO R",
            schema.SEN_ENERGIA2_COLUMN: 100.0,
            schema.SEN_RETIRO_BALANCES_COLUMN: "SUMINISTRADOR R",
            schema.SEN_CLIENTE_SUMINISTRADO_COLUMN: "SUMINISTRADOR R",
            schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN: "11111111-1PUNTO R",
            schema.SEN_CLIENTE_COLUMN: "CLIENTE REGULADO",
            schema.SEN_RETIRO_COLUMN: 100.0,
            schema.SEN_CLAVE_COLUMN: "",
            schema.SEN_ID_PC_COLUMN: "",
        }
    )

    return row


def _valid_free_row() -> dict[str, object]:
    row = _valid_regulated_row()

    row.update(
        {
            schema.SEN_RETIRO_BALANCES_ORIG_COLUMN: "SUMINISTRADOR L",
            schema.SEN_CLIENTE_SUMINISTRADO_ORIG_COLUMN: "SUMINISTRADOR L",
            schema.SEN_CLIENTE2_COLUMN: "CLIENTE LIBRE",
            schema.SEN_RUT_CLIENTE_COLUMN: "22222222-2",
            schema.SEN_TIPO_COLUMN: schema.TIPO_LIBRE_DISTRIBUIDORA,
            schema.SEN_REGION_COLUMN: "REGION L",
            schema.SEN_SECTOR_COLUMN: "SECTOR L",
            schema.SEN_SUBSECTOR_COLUMN: "SUBSECTOR L",
            schema.SEN_PUNTO_CONEXION_COLUMN: "PUNTO L",
            schema.SEN_ENERGIA2_COLUMN: 250.5,
            schema.SEN_RETIRO_BALANCES_COLUMN: "SUMINISTRADOR L",
            schema.SEN_CLIENTE_SUMINISTRADO_COLUMN: "SUMINISTRADOR L",
            schema.SEN_RUT_CLIENTE_PUNTO_CONEXION_COLUMN: "22222222-2PUNTO L",
            schema.SEN_CLIENTE_COLUMN: "CLIENTE LIBRE",
            schema.SEN_RETIRO_COLUMN: 250.5,
            schema.SEN_CLAVE_COLUMN: "CLAVE_LIBRE",
            schema.SEN_ID_PC_COLUMN: "ID_PC_LIBRE",
        }
    )

    return row


def _pending_free_row_from_ens() -> dict[str, object]:
    row = _valid_free_row()
    row[schema.SEN_TIPO_COLUMN] = schema.ENS_TIPO_LIBRE_VALUE
    return row


def _valid_ventas_sen_df() -> pd.DataFrame:
    df = pd.DataFrame(
        [_valid_regulated_row(), _valid_free_row()],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    )

    return df.astype(object)


def _codes(result: VentasSenValidationResult) -> tuple[str, ...]:
    return tuple(issue.code for issue in result.issues)


def _severities(result: VentasSenValidationResult) -> tuple[str, ...]:
    return tuple(issue.severity for issue in result.issues)


def test_validate_ventas_sen_dataframe_aprueba_data_valida() -> None:
    df = _valid_ventas_sen_df()

    result = validate_ventas_sen_dataframe(
        df,
        expected_year=2026,
        expected_months=(5,),
    )

    assert not result.has_errors
    assert not result.has_warnings
    assert result.error_count == 0
    assert result.warning_count == 0
    assert result.issues == ()


def test_assert_ventas_sen_dataframe_valid_retorna_resultado_valido() -> None:
    df = _valid_ventas_sen_df()

    result = assert_ventas_sen_dataframe_valid(
        df,
        expected_year=2026,
        expected_months=5,
    )

    assert isinstance(result, VentasSenValidationResult)
    assert not result.has_errors


def test_validate_ventas_sen_dataframe_falla_si_no_es_dataframe() -> None:
    with pytest.raises(VentasSenValidationInputError):
        validate_ventas_sen_dataframe([])  # type: ignore[arg-type]


def test_validate_ventas_sen_dataframe_reporta_columnas_faltantes() -> None:
    df = _valid_ventas_sen_df().drop(columns=[schema.SEN_TIPO_COLUMN])

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert result.error_count == 1
    assert _codes(result) == ("MISSING_REQUIRED_COLUMN",)
    assert result.issues[0].column == schema.SEN_TIPO_COLUMN


def test_validate_ventas_sen_dataframe_falla_con_data_vacia() -> None:
    df = pd.DataFrame(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert _codes(result) == ("DATA_EMPTY",)


def test_validate_ventas_sen_dataframe_falla_con_anio_invalido() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_YEAR_COLUMN] = 1999

    result = validate_ventas_sen_dataframe(df, expected_year=2026)

    assert result.has_errors
    assert "INVALID_YEAR" in _codes(result)


def test_validate_ventas_sen_dataframe_falla_con_mes_invalido() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_MONTH_COLUMN] = 13

    result = validate_ventas_sen_dataframe(df, expected_months=(5,))

    assert result.has_errors
    assert "INVALID_MONTH" in _codes(result)


def test_validate_ventas_sen_dataframe_falla_con_mes_fuera_de_objetivo() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_MONTH_COLUMN] = 6

    result = validate_ventas_sen_dataframe(df, expected_months=(5,))

    assert result.has_errors
    assert "INVALID_MONTH" in _codes(result)


def test_validate_ventas_sen_dataframe_falla_con_tipo_invalido() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_TIPO_COLUMN] = "X"

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "INVALID_TIPO" in _codes(result)


def test_validate_ventas_sen_dataframe_normaliza_tipo_libre_con_guion() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_TIPO_COLUMN] = "L-D"

    result = validate_ventas_sen_dataframe(df)

    assert not result.has_errors
    assert not result.has_warnings


def test_validate_ventas_sen_dataframe_falla_si_libre_intermedio_no_viene_balance() -> None:
    df = pd.DataFrame(
        [_valid_regulated_row(), _pending_free_row_from_ens()],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)

    result = validate_ventas_sen_dataframe(
        df,
        free_tipo_from_balance_fisico_applied=True,
    )

    assert result.has_errors
    assert _codes(result) == ("FREE_TIPO_BALANCE_FISICO_NOT_APPLIED",)


def test_validate_ventas_sen_dataframe_no_confunde_libre_intermedio_con_tipo_invalido() -> None:
    df = pd.DataFrame(
        [_pending_free_row_from_ens()],
        columns=list(schema.VENTAS_SEN_DATA_COLUMNS),
    ).astype(object)

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "FREE_TIPO_BALANCE_FISICO_NOT_APPLIED" in _codes(result)
    assert "INVALID_TIPO" not in _codes(result)


def test_validate_ventas_sen_dataframe_falla_con_energia2_no_numerica() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_ENERGIA2_COLUMN] = "abc"

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "ENERGIA2_NOT_NUMERIC" in _codes(result)


def test_validate_ventas_sen_dataframe_acepta_numeros_con_coma_decimal() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_ENERGIA2_COLUMN] = "100,5"
    df.loc[0, schema.SEN_RETIRO_COLUMN] = "100,5"

    result = validate_ventas_sen_dataframe(df)

    assert not result.has_errors


def test_validate_ventas_sen_dataframe_falla_con_retiro_nulo() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_RETIRO_COLUMN] = None

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "RETIRO_NULL" in _codes(result)


def test_validate_ventas_sen_dataframe_falla_con_retiro_no_numerico() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_RETIRO_COLUMN] = "abc"

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "RETIRO_NOT_NUMERIC" in _codes(result)


def test_validate_ventas_sen_dataframe_permite_clave_vacia_para_regulado() -> None:
    df = _valid_ventas_sen_df()
    df = df[df[schema.SEN_TIPO_COLUMN] == schema.TIPO_REGULADO].copy()

    result = validate_ventas_sen_dataframe(df)

    assert not result.has_errors
    assert not result.has_warnings


def test_validate_ventas_sen_dataframe_falla_si_libre_no_tiene_clave() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_CLAVE_COLUMN] = ""

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "FREE_CLAVE_EMPTY" in _codes(result)


def test_validate_ventas_sen_dataframe_falla_si_libre_no_tiene_rutcliente() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_RUT_CLIENTE_COLUMN] = ""

    result = validate_ventas_sen_dataframe(df)

    assert result.has_errors
    assert "FREE_RUTCLIENTE_EMPTY" in _codes(result)


def test_validate_ventas_sen_dataframe_alerta_si_libre_no_tiene_punto() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_PUNTO_CONEXION_COLUMN] = ""

    result = validate_ventas_sen_dataframe(df)

    assert not result.has_errors
    assert result.has_warnings
    assert _codes(result) == ("FREE_PUNTO_CONEXION_EMPTY",)
    assert _severities(result) == (SEVERITY_WARNING,)


def test_validate_ventas_sen_dataframe_alerta_si_libre_no_tiene_id_pc() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_ID_PC_COLUMN] = ""

    result = validate_ventas_sen_dataframe(df)

    assert not result.has_errors
    assert result.has_warnings
    assert _codes(result) == ("FREE_ID_PC_EMPTY",)
    assert _severities(result) == (SEVERITY_WARNING,)


def test_validate_ventas_sen_dataframe_falla_si_tipo_libre_no_viene_balance() -> None:
    df = _valid_ventas_sen_df()

    result = validate_ventas_sen_dataframe(
        df,
        free_tipo_from_balance_fisico_applied=False,
    )

    assert result.has_errors
    assert "FREE_TIPO_BALANCE_FISICO_NOT_APPLIED" in _codes(result)


def test_assert_ventas_sen_dataframe_valid_levanta_si_hay_error() -> None:
    df = _valid_ventas_sen_df()
    df.loc[0, schema.SEN_TIPO_COLUMN] = "X"

    with pytest.raises(VentasSenValidationFailedError) as exc_info:
        assert_ventas_sen_dataframe_valid(df)

    assert exc_info.value.result.has_errors


def test_build_alertas_dataframe_retorna_columnas_estables() -> None:
    df = _valid_ventas_sen_df()
    df.loc[1, schema.SEN_ID_PC_COLUMN] = ""

    result = validate_ventas_sen_dataframe(df)
    alertas_df = build_alertas_dataframe(result)

    assert tuple(alertas_df.columns) == VENTAS_SEN_ALERT_COLUMNS
    assert alertas_df.loc[0, ALERT_SEVERITY_COLUMN] == SEVERITY_WARNING
    assert alertas_df.loc[0, ALERT_CODE_COLUMN] == "FREE_ID_PC_EMPTY"


def test_build_alertas_dataframe_vacio_conserva_columnas() -> None:
    result = VentasSenValidationResult(())

    alertas_df = build_alertas_dataframe(result)

    assert alertas_df.empty
    assert tuple(alertas_df.columns) == VENTAS_SEN_ALERT_COLUMNS


def test_build_alertas_dataframe_falla_con_tipo_invalido() -> None:
    with pytest.raises(VentasSenValidationInputError):
        build_alertas_dataframe(object())  # type: ignore[arg-type]


def test_validate_no_duplicate_months_for_write_aprueba_si_rebuild_true() -> None:
    existing_df = _valid_ventas_sen_df()

    result = validate_no_duplicate_months_for_write(
        existing_df,
        target_months=(5,),
        rebuild=True,
    )

    assert not result.has_errors


def test_validate_no_duplicate_months_for_write_aprueba_si_mes_no_existe() -> None:
    existing_df = _valid_ventas_sen_df()

    result = validate_no_duplicate_months_for_write(
        existing_df,
        target_months=(6,),
        rebuild=False,
    )

    assert not result.has_errors


def test_validate_no_duplicate_months_for_write_falla_si_mes_ya_existe() -> None:
    existing_df = _valid_ventas_sen_df()

    result = validate_no_duplicate_months_for_write(
        existing_df,
        target_months=(5,),
        rebuild=False,
    )

    assert result.has_errors
    assert _codes(result) == ("DUPLICATE_MONTH_WITHOUT_REBUILD",)


def test_assert_no_duplicate_months_for_write_levanta_si_mes_ya_existe() -> None:
    existing_df = _valid_ventas_sen_df()

    with pytest.raises(VentasSenValidationFailedError):
        assert_no_duplicate_months_for_write(
            existing_df,
            target_months=(5,),
            rebuild=False,
        )


def test_validate_no_duplicate_months_for_write_aprueba_con_existing_none() -> None:
    result = validate_no_duplicate_months_for_write(
        None,
        target_months=(5,),
        rebuild=False,
    )

    assert not result.has_errors


def test_combine_validation_results_combina_issues() -> None:
    df_with_id_pc_warning = _valid_ventas_sen_df()
    df_with_id_pc_warning.loc[1, schema.SEN_ID_PC_COLUMN] = ""

    df_with_punto_warning = _valid_ventas_sen_df()
    df_with_punto_warning.loc[1, schema.SEN_PUNTO_CONEXION_COLUMN] = ""

    first_result = validate_ventas_sen_dataframe(df_with_id_pc_warning)
    second_result = validate_ventas_sen_dataframe(df_with_punto_warning)

    combined = combine_validation_results(first_result, second_result)

    assert not combined.has_errors
    assert combined.warning_count == 2
    assert set(_codes(combined)) == {
        "FREE_ID_PC_EMPTY",
        "FREE_PUNTO_CONEXION_EMPTY",
    }


def test_combine_validation_results_falla_con_tipo_invalido() -> None:
    with pytest.raises(VentasSenValidationInputError):
        combine_validation_results(object())  # type: ignore[arg-type]
