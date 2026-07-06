from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ventas_interno.ingestion.ventas_reguladas_output import (
    MissingVentasReguladasOutputColumnsError,
    VentasReguladasOutputError,
    VentasReguladasOutputFileNotFoundError,
    VentasReguladasOutputInvalidFileError,
    VentasReguladasOutputMonthError,
    VentasReguladasOutputNumericConversionError,
    VentasReguladasOutputReadError,
    get_ventas_reguladas_output_required_columns,
    prepare_ventas_reguladas_output_dataframe,
    read_ventas_reguladas_output,
)
from ventas_interno.validation import schemas_ventas_sen as schema


def _base_ventas_reguladas_output_df() -> pd.DataFrame:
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


def _ventas_reguladas_output_df(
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


def test_get_ventas_reguladas_output_required_columns_retorna_contrato() -> None:
    actual_columns = get_ventas_reguladas_output_required_columns()
    expected_columns = schema.VENTAS_REGULADAS_REQUIRED_COLUMNS

    assert actual_columns == expected_columns


def test_prepare_ventas_reguladas_output_dataframe_valida_y_convierte_columnas() -> None:
    df = _ventas_reguladas_output_df(
        year="2026",
        month="5",
        ventar="123.45",
    )

    result = prepare_ventas_reguladas_output_dataframe(df)

    row = result.iloc[0]

    assert row[schema.REGULADAS_YEAR_COLUMN] == 2026
    assert row[schema.REGULADAS_MONTH_COLUMN] == 5
    assert row[schema.REGULADAS_VENTAR_COLUMN] == pytest.approx(123.45)


def test_prepare_ventas_reguladas_output_dataframe_normaliza_encabezados() -> None:
    df = pd.DataFrame(
        {
            " AÑO ": [2026],
            " MES ": [5],
            " Bloque Regulado ": ["SUM_TEST_A"],
            " SUMINISTRADOR ": ["GENERADOR TEST S.A."],
            "\ufeffVENTAR ": [123.45],
        }
    )

    result = prepare_ventas_reguladas_output_dataframe(df)

    actual_columns = tuple(result.columns)
    expected_required_columns = schema.VENTAS_REGULADAS_REQUIRED_COLUMNS

    for column in expected_required_columns:
        assert column in actual_columns

    assert result.loc[0, schema.REGULADAS_VENTAR_COLUMN] == pytest.approx(123.45)


def test_prepare_ventas_reguladas_output_dataframe_conserva_columnas_extra() -> None:
    df = _base_ventas_reguladas_output_df()
    df["columna_extra"] = "valor auxiliar"

    result = prepare_ventas_reguladas_output_dataframe(df)

    assert "columna_extra" in result.columns
    assert result["columna_extra"].tolist() == [
        "valor auxiliar",
        "valor auxiliar",
        "valor auxiliar",
    ]


def test_prepare_ventas_reguladas_output_dataframe_no_muta_dataframe_original() -> None:
    df = _base_ventas_reguladas_output_df()
    original = df.copy(deep=True)

    prepare_ventas_reguladas_output_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_prepare_ventas_reguladas_output_dataframe_filtra_un_mes() -> None:
    df = _base_ventas_reguladas_output_df()

    result = prepare_ventas_reguladas_output_dataframe(df, months=1)

    assert len(result) == 1
    assert result[schema.REGULADAS_MONTH_COLUMN].tolist() == [1]
    assert result[schema.REGULADAS_BLOQUE_REGULADO_COLUMN].tolist() == ["SUM_CGE_A"]


def test_prepare_ventas_reguladas_output_dataframe_filtra_varios_meses() -> None:
    df = _base_ventas_reguladas_output_df()

    result = prepare_ventas_reguladas_output_dataframe(df, months=[2])

    assert len(result) == 2
    assert result[schema.REGULADAS_MONTH_COLUMN].tolist() == [2, 2]
    assert result[schema.REGULADAS_BLOQUE_REGULADO_COLUMN].tolist() == [
        "SUM_FRONTEL_A",
        "SUM_MATAQUITO_A",
    ]


def test_prepare_ventas_reguladas_output_dataframe_filtra_meses_sin_duplicar() -> None:
    df = _base_ventas_reguladas_output_df()

    result = prepare_ventas_reguladas_output_dataframe(df, months=[2, 2, 1])

    assert len(result) == 3
    assert result[schema.REGULADAS_MONTH_COLUMN].tolist() == [1, 2, 2]


def test_prepare_ventas_reguladas_output_dataframe_retorna_vacio_si_mes_no_existe() -> None:
    df = _base_ventas_reguladas_output_df()

    result = prepare_ventas_reguladas_output_dataframe(df, months=12)

    assert result.empty
    assert tuple(result.columns) == tuple(df.columns)


def test_prepare_ventas_reguladas_output_dataframe_reset_index_en_salida() -> None:
    df = _base_ventas_reguladas_output_df()
    filtered_df = df[df[schema.REGULADAS_MONTH_COLUMN] == 2]

    result = prepare_ventas_reguladas_output_dataframe(filtered_df)

    assert result.index.tolist() == [0, 1]


def test_prepare_ventas_reguladas_output_dataframe_retorna_vacio_con_dataframe_vacio() -> None:
    df = pd.DataFrame(columns=list(schema.VENTAS_REGULADAS_REQUIRED_COLUMNS))

    result = prepare_ventas_reguladas_output_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == schema.VENTAS_REGULADAS_REQUIRED_COLUMNS


def test_prepare_ventas_reguladas_output_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(VentasReguladasOutputError):
        prepare_ventas_reguladas_output_dataframe([])  # type: ignore[arg-type]


def test_prepare_ventas_reguladas_output_dataframe_falla_si_faltan_columnas() -> None:
    df = _base_ventas_reguladas_output_df().drop(columns=[schema.REGULADAS_SUMINISTRADOR_COLUMN])

    with pytest.raises(MissingVentasReguladasOutputColumnsError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    error = exc_info.value

    assert error.missing_columns == (schema.REGULADAS_SUMINISTRADOR_COLUMN,)
    assert error.required_columns == schema.VENTAS_REGULADAS_REQUIRED_COLUMNS
    assert schema.REGULADAS_SUMINISTRADOR_COLUMN not in error.available_columns


def test_prepare_ventas_reguladas_output_dataframe_falla_con_year_no_numerico() -> None:
    df = _ventas_reguladas_output_df(year="year-invalido")

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_YEAR_COLUMN


def test_prepare_ventas_reguladas_output_dataframe_falla_con_month_no_numerico() -> None:
    df = _ventas_reguladas_output_df(month="month-invalido")

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_MONTH_COLUMN


def test_prepare_ventas_reguladas_output_dataframe_falla_con_ventar_no_numerico() -> None:
    df = _ventas_reguladas_output_df(ventar="ventar-invalido")

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_VENTAR_COLUMN


def test_prepare_ventas_reguladas_output_dataframe_falla_con_year_no_entero() -> None:
    df = _ventas_reguladas_output_df(year=2026.5)

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_YEAR_COLUMN


def test_prepare_ventas_reguladas_output_dataframe_falla_con_month_no_entero() -> None:
    df = _ventas_reguladas_output_df(month=1.5)

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_MONTH_COLUMN


def test_prepare_ventas_reguladas_output_dataframe_falla_con_ventar_nulo() -> None:
    df = _ventas_reguladas_output_df(ventar=None)

    with pytest.raises(VentasReguladasOutputNumericConversionError) as exc_info:
        prepare_ventas_reguladas_output_dataframe(df)

    assert exc_info.value.column == schema.REGULADAS_VENTAR_COLUMN


@pytest.mark.parametrize("invalid_month", [0, 13])
def test_prepare_ventas_reguladas_output_dataframe_falla_con_month_fuera_de_rango(
    invalid_month: int,
) -> None:
    df = _ventas_reguladas_output_df(month=invalid_month)

    with pytest.raises(VentasReguladasOutputMonthError):
        prepare_ventas_reguladas_output_dataframe(df)


@pytest.mark.parametrize("invalid_filter", [0, 13, True, False])
def test_prepare_ventas_reguladas_output_dataframe_falla_con_filtro_mes_invalido(
    invalid_filter: int | bool,
) -> None:
    df = _base_ventas_reguladas_output_df()

    with pytest.raises(VentasReguladasOutputMonthError):
        prepare_ventas_reguladas_output_dataframe(df, months=invalid_filter)


@pytest.mark.parametrize(
    "invalid_filter",
    [
        [1, 0],
        [1, 13],
        [1, True],
        [1, "2"],
    ],
)
def test_prepare_ventas_reguladas_output_dataframe_falla_con_lista_meses_invalida(
    invalid_filter: list[object],
) -> None:
    df = _base_ventas_reguladas_output_df()

    with pytest.raises(VentasReguladasOutputMonthError):
        prepare_ventas_reguladas_output_dataframe(df, months=invalid_filter)


def test_read_ventas_reguladas_output_lee_archivo_excel(tmp_path: Path) -> None:
    df = _base_ventas_reguladas_output_df()
    file_path = tmp_path / "ventas_reguladas_2026.xlsx"

    df.to_excel(
        file_path,
        sheet_name=schema.VENTAS_REGULADAS_INPUT_SHEET_NAME,
        index=False,
    )

    result = read_ventas_reguladas_output(file_path)

    assert len(result) == 3
    assert tuple(result.columns) == tuple(df.columns)
    assert result[schema.REGULADAS_MONTH_COLUMN].tolist() == [1, 2, 2]


def test_read_ventas_reguladas_output_acepta_ruta_string(tmp_path: Path) -> None:
    df = _base_ventas_reguladas_output_df()
    file_path = tmp_path / "ventas_reguladas_2026.xlsx"

    df.to_excel(
        file_path,
        sheet_name=schema.VENTAS_REGULADAS_INPUT_SHEET_NAME,
        index=False,
    )

    result = read_ventas_reguladas_output(str(file_path), months=2)

    assert len(result) == 2
    assert result[schema.REGULADAS_MONTH_COLUMN].tolist() == [2, 2]


def test_read_ventas_reguladas_output_falla_si_archivo_no_existe(tmp_path: Path) -> None:
    file_path = tmp_path / "no_existe.xlsx"

    with pytest.raises(VentasReguladasOutputFileNotFoundError):
        read_ventas_reguladas_output(file_path)


def test_read_ventas_reguladas_output_falla_si_ruta_es_directorio(tmp_path: Path) -> None:
    with pytest.raises(VentasReguladasOutputInvalidFileError):
        read_ventas_reguladas_output(tmp_path)


def test_read_ventas_reguladas_output_falla_con_extension_invalida(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "ventas_reguladas_2026.csv"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(VentasReguladasOutputInvalidFileError):
        read_ventas_reguladas_output(file_path)


def test_read_ventas_reguladas_output_falla_con_tipo_ruta_invalido() -> None:
    with pytest.raises(VentasReguladasOutputInvalidFileError):
        read_ventas_reguladas_output(123)  # type: ignore[arg-type]


def test_read_ventas_reguladas_output_falla_si_no_existe_hoja_requerida(
    tmp_path: Path,
) -> None:
    df = _base_ventas_reguladas_output_df()
    file_path = tmp_path / "ventas_reguladas_2026.xlsx"

    df.to_excel(file_path, sheet_name="otra_hoja", index=False)

    with pytest.raises(VentasReguladasOutputReadError):
        read_ventas_reguladas_output(file_path)


def test_read_ventas_reguladas_output_permite_hoja_parametrizada(
    tmp_path: Path,
) -> None:
    df = _base_ventas_reguladas_output_df()
    file_path = tmp_path / "ventas_reguladas_2026.xlsx"

    df.to_excel(file_path, sheet_name="mi_hoja", index=False)

    result = read_ventas_reguladas_output(file_path, sheet_name="mi_hoja")

    assert len(result) == 3
    assert result[schema.REGULADAS_VENTAR_COLUMN].tolist() == [
        pytest.approx(1000.25),
        pytest.approx(2000.50),
        pytest.approx(3000.75),
    ]
