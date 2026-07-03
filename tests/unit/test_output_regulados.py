from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import load_workbook
from pandas.testing import assert_frame_equal

from ventas_interno.outputs.regulados import (
    DEFAULT_DICTIONARY_SHEET_NAME,
    DEFAULT_EXCEL_SHEET_NAME,
    DEFAULT_SEND_SUMMARY_SHEET_NAME,
    DEFAULT_SUMMARY_SHEET_NAME,
    DICTIONARY_SHEET_COLUMNS,
    OFFICIAL_OUTPUT_COLUMNS,
    SEND_SUMMARY_INVALID_GROUP_PATTERNS,
    SEND_SUMMARY_INVALID_GROUP_VALUES,
    SEND_SUMMARY_MONTH_COLUMN,
    SEND_SUMMARY_ROW_COLUMN,
    SEND_SUMMARY_TOTAL_COLUMN,
    SEND_SUMMARY_TOTAL_ROW_LABEL,
    SEND_SUMMARY_VALUE_COLUMN,
    OutputReguladosError,
    build_regulados_output_filename,
    build_regulados_output_path,
    build_regulados_v01_resumen_envio_dataframe,
    prepare_regulados_v01_dictionary_dataframe,
    prepare_regulados_v01_output_dataframe,
    prepare_regulados_v01_technical_dataframe,
    write_regulados_v01_csv,
    write_regulados_v01_excel,
)
from ventas_interno.validation.schemas_regulados import (
    REGULADOS_ALERTAS_OUTPUT_COLUMNS,
    REGULADOS_ALERTAS_SHEET_NAME,
)


@dataclass(frozen=True)
class FakeDictionaries:
    empresa_by_bloque_regulado: Mapping[str, str]
    grupo_by_bloque_regulado: Mapping[str, str]
    suministrador_by_origen: Mapping[str, str]


@dataclass(frozen=True)
class FakeHomologationConfig:
    dictionaries: FakeDictionaries


def test_build_regulados_output_filename_default_anual_xlsx() -> None:
    result = build_regulados_output_filename(2026)

    assert result == "ventas_reguladas_2026.xlsx"


def test_build_regulados_output_filename_mensual_explicitamente() -> None:
    result = build_regulados_output_filename(
        2026,
        5,
        annual=False,
    )

    assert result == "ventas_reguladas_202605.xlsx"


def test_build_regulados_output_filename_csv_tecnico_anual() -> None:
    result = build_regulados_output_filename(
        2026,
        suffix="csv",
        technical=True,
    )

    assert result == "ventas_reguladas_2026_tecnico.csv"


def test_build_regulados_output_filename_valida_mes_en_modo_mensual() -> None:
    with pytest.raises(ValueError, match="month"):
        build_regulados_output_filename(
            2026,
            13,
            annual=False,
        )


def test_build_regulados_output_filename_rechaza_sufijo_invalido() -> None:
    with pytest.raises(OutputReguladosError, match="debe ser .xlsx o .csv"):
        build_regulados_output_filename(2026, suffix=".txt")


def test_build_regulados_output_path_anual() -> None:
    result = build_regulados_output_path(
        Path("C:/tmp/salidas"),
        year=2026,
    )

    assert result == Path("C:/tmp/salidas") / "ventas_reguladas_2026.xlsx"


def test_build_regulados_output_path_mensual_explicitamente() -> None:
    result = build_regulados_output_path(
        Path("C:/tmp/salidas"),
        year=2026,
        month=5,
        annual=False,
    )

    assert result == Path("C:/tmp/salidas") / "ventas_reguladas_202605.xlsx"


def test_prepare_regulados_v01_output_dataframe_entrega_columnas_oficiales() -> None:
    source = _regulados_con_ventar_base()

    result = prepare_regulados_v01_output_dataframe(source)

    assert list(result.columns) == list(OFFICIAL_OUTPUT_COLUMNS)
    assert list(result.columns) == [
        "AÑO",
        "MES",
        "EMPRESA",
        "GRUPO_EMPRESAS",
        "Bloque Regulado",
        "Generador",
        "kWh Punto Suministro",
        "%",
        "Físico [KWh]",
        "Monetario [$]",
        "SUMINISTRADOR",
        "VENTAR",
        "Tipo Cálculo",
    ]


def test_prepare_regulados_v01_output_dataframe_no_expone_columnas_tecnicas() -> None:
    source = _regulados_con_ventar_base()

    result = prepare_regulados_v01_output_dataframe(source)

    assert "source_file" not in result.columns
    assert "source_sheet" not in result.columns
    assert "source_row" not in result.columns
    assert "suministrador_origen" not in result.columns
    assert "ventar_mwh" not in result.columns


def test_prepare_regulados_v01_output_dataframe_mapea_generador_y_suministrador() -> None:
    source = _regulados_con_ventar_base()

    result = prepare_regulados_v01_output_dataframe(source)

    mataquito = result[result["EMPRESA"] == "MATAQUITO"].iloc[0]

    assert mataquito["Generador"] == "AELA_GENERACION"
    assert mataquito["SUMINISTRADOR"] == "AELA GENERACIÓN S.A."
    assert mataquito["Tipo Cálculo"] == "R"
    assert mataquito["VENTAR"] == -5.0


def test_prepare_regulados_v01_output_dataframe_no_muta_dataframe_de_entrada() -> None:
    source = _regulados_con_ventar_base()
    original = source.copy(deep=True)

    prepare_regulados_v01_output_dataframe(source)

    assert_frame_equal(source, original)


def test_prepare_regulados_v01_output_dataframe_falla_si_falta_columna() -> None:
    source = _regulados_con_ventar_base().drop(columns=["ventar_mwh"])

    with pytest.raises(OutputReguladosError, match="ventar_mwh"):
        prepare_regulados_v01_output_dataframe(source)


def test_prepare_regulados_v01_output_dataframe_falla_con_dataframe_vacio() -> None:
    source = _regulados_con_ventar_base().iloc[0:0].copy()

    with pytest.raises(OutputReguladosError, match="DataFrame vacío"):
        prepare_regulados_v01_output_dataframe(source)


def test_prepare_regulados_v01_output_dataframe_permite_dataframe_vacio_si_se_declara() -> None:
    source = _regulados_con_ventar_base().iloc[0:0].copy()

    result = prepare_regulados_v01_output_dataframe(
        source,
        allow_empty=True,
    )

    assert result.empty
    assert list(result.columns) == list(OFFICIAL_OUTPUT_COLUMNS)


def test_prepare_regulados_v01_technical_dataframe_entrega_trazabilidad() -> None:
    source = _regulados_con_ventar_base()

    result = prepare_regulados_v01_technical_dataframe(source)

    assert "ventar_mwh" in result.columns
    assert "suministrador_origen" in result.columns
    assert "source_file" in result.columns
    assert "source_sheet" in result.columns
    assert "source_row" in result.columns


def test_prepare_regulados_v01_dictionary_dataframe_desde_config() -> None:
    result = prepare_regulados_v01_dictionary_dataframe(_fake_homologation_config())

    assert list(result.columns) == list(DICTIONARY_SHEET_COLUMNS)
    assert set(result["DICCIONARIO"]) == {
        "empresa_by_bloque_regulado",
        "grupo_by_bloque_regulado",
        "suministrador_by_origen",
    }
    assert "SUM_CEC_A" in set(result["LLAVE"])
    assert "ACCIONA_ENERGIA" in set(result["LLAVE"])


def test_build_regulados_v01_resumen_envio_dataframe_replica_tabla_dinamica_manual() -> None:
    source = _regulados_con_ventar_base()
    duplicated = pd.concat([source, source.iloc[[0]]], ignore_index=True)

    resumen = build_regulados_v01_resumen_envio_dataframe(duplicated)

    assert list(resumen.columns) == _expected_resumen_envio_columns(5)
    assert "0" not in set(resumen[SEND_SUMMARY_ROW_COLUMN])

    row_otro = _resumen_row(resumen, "OTRO")
    row_total = _resumen_row(resumen, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert row_otro[5] == pytest.approx(23_000.0)
    assert row_otro[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(23_000.0)

    assert row_total[5] == pytest.approx(23_000.0)
    assert row_total[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(23_000.0)


def test_build_regulados_v01_resumen_envio_dataframe_excluye_grupos_invalidos() -> None:
    source = _regulados_con_ventar_base()

    invalid_rows = source.copy(deep=True)
    invalid_rows["grupo_empresas"] = [
        "",
        "0",
        "ERROR_HOMOLOGACION",
    ]
    invalid_rows["fisico_kwh"] = [
        100_000.0,
        200_000.0,
        300_000.0,
    ]

    combined = pd.concat([source, invalid_rows], ignore_index=True)

    resumen = build_regulados_v01_resumen_envio_dataframe(combined)

    assert "" not in set(resumen[SEND_SUMMARY_ROW_COLUMN])
    assert "0" not in set(resumen[SEND_SUMMARY_ROW_COLUMN])
    assert "ERROR_HOMOLOGACION" not in set(resumen[SEND_SUMMARY_ROW_COLUMN])

    expected_total = _expected_resumen_envio_total(combined)
    total_row = _resumen_row(resumen, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert total_row[5] == pytest.approx(expected_total)
    assert total_row[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(expected_total)


def test_write_regulados_v01_excel_crea_reporte_oficial_con_resumen_envio_alertas_y_diccionarios(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    result_path = write_regulados_v01_excel(
        _regulados_con_ventar_base(),
        output_path,
        dictionaries=_fake_homologation_config(),
    )

    assert result_path == output_path
    assert output_path.exists()

    workbook = load_workbook(output_path, read_only=True)
    try:
        assert workbook.sheetnames == [
            DEFAULT_EXCEL_SHEET_NAME,
            DEFAULT_SEND_SUMMARY_SHEET_NAME,
            REGULADOS_ALERTAS_SHEET_NAME,
            DEFAULT_DICTIONARY_SHEET_NAME,
        ]
        assert DEFAULT_SUMMARY_SHEET_NAME not in workbook.sheetnames
    finally:
        workbook.close()

    data = pd.read_excel(output_path, sheet_name=DEFAULT_EXCEL_SHEET_NAME)
    resumen_envio = pd.read_excel(
        output_path,
        sheet_name=DEFAULT_SEND_SUMMARY_SHEET_NAME,
    )
    alertas = pd.read_excel(
        output_path,
        sheet_name=REGULADOS_ALERTAS_SHEET_NAME,
    )
    dictionaries = pd.read_excel(
        output_path,
        sheet_name=DEFAULT_DICTIONARY_SHEET_NAME,
    )

    assert list(data.columns) == list(OFFICIAL_OUTPUT_COLUMNS)
    assert list(resumen_envio.columns) == _expected_resumen_envio_columns(5)
    assert list(alertas.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)
    assert list(dictionaries.columns) == list(DICTIONARY_SHEET_COLUMNS)
    assert len(data) == 3

    expected_total = _expected_resumen_envio_total(data)
    total_row = _resumen_row(resumen_envio, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert total_row[5] == pytest.approx(expected_total)
    assert total_row[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(expected_total)


def test_write_regulados_v01_excel_sin_diccionarios_crea_oficial_resumen_envio_y_alertas(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    write_regulados_v01_excel(
        _regulados_con_ventar_base(),
        output_path,
    )

    workbook = load_workbook(output_path, read_only=True)
    try:
        assert workbook.sheetnames == [
            DEFAULT_EXCEL_SHEET_NAME,
            DEFAULT_SEND_SUMMARY_SHEET_NAME,
            REGULADOS_ALERTAS_SHEET_NAME,
        ]
        assert DEFAULT_DICTIONARY_SHEET_NAME not in workbook.sheetnames
        assert DEFAULT_SUMMARY_SHEET_NAME not in workbook.sheetnames
    finally:
        workbook.close()

    data = pd.read_excel(output_path, sheet_name=DEFAULT_EXCEL_SHEET_NAME)
    resumen_envio = pd.read_excel(
        output_path,
        sheet_name=DEFAULT_SEND_SUMMARY_SHEET_NAME,
    )
    alertas = pd.read_excel(
        output_path,
        sheet_name=REGULADOS_ALERTAS_SHEET_NAME,
    )

    assert list(data.columns) == list(OFFICIAL_OUTPUT_COLUMNS)
    assert list(resumen_envio.columns) == _expected_resumen_envio_columns(5)
    assert list(alertas.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)

    expected_total = _expected_resumen_envio_total(data)
    total_row = _resumen_row(resumen_envio, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert total_row[5] == pytest.approx(expected_total)
    assert total_row[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(expected_total)


def test_write_regulados_v01_excel_permite_desactivar_resumen_envio(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    write_regulados_v01_excel(
        _regulados_con_ventar_base(),
        output_path,
        dictionaries=_fake_homologation_config(),
        include_resumen_envio=False,
    )

    workbook = load_workbook(output_path, read_only=True)
    try:
        assert workbook.sheetnames == [
            DEFAULT_EXCEL_SHEET_NAME,
            REGULADOS_ALERTAS_SHEET_NAME,
            DEFAULT_DICTIONARY_SHEET_NAME,
        ]
        assert DEFAULT_SEND_SUMMARY_SHEET_NAME not in workbook.sheetnames
    finally:
        workbook.close()

    alertas = pd.read_excel(
        output_path,
        sheet_name=REGULADOS_ALERTAS_SHEET_NAME,
    )

    assert list(alertas.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)


def test_write_regulados_v01_excel_acumula_meses_en_archivo_anual(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    write_regulados_v01_excel(
        _regulados_con_ventar_base(year=2026, month=5),
        output_path,
        dictionaries=_fake_homologation_config(),
    )
    write_regulados_v01_excel(
        _regulados_con_ventar_base(year=2026, month=6),
        output_path,
        dictionaries=_fake_homologation_config(),
    )

    data = pd.read_excel(output_path, sheet_name=DEFAULT_EXCEL_SHEET_NAME)
    resumen_envio = pd.read_excel(
        output_path,
        sheet_name=DEFAULT_SEND_SUMMARY_SHEET_NAME,
    )
    alertas = pd.read_excel(
        output_path,
        sheet_name=REGULADOS_ALERTAS_SHEET_NAME,
    )

    assert len(data) == 6
    assert set(data[SEND_SUMMARY_MONTH_COLUMN]) == {5, 6}
    assert list(resumen_envio.columns) == _expected_resumen_envio_columns(5, 6)
    assert list(alertas.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)

    data_5 = data.loc[data[SEND_SUMMARY_MONTH_COLUMN] == 5].copy()
    data_6 = data.loc[data[SEND_SUMMARY_MONTH_COLUMN] == 6].copy()

    total_5 = _expected_resumen_envio_total(data_5)
    total_6 = _expected_resumen_envio_total(data_6)
    total_all = _expected_resumen_envio_total(data)

    total_row = _resumen_row(resumen_envio, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert total_row[5] == pytest.approx(total_5)
    assert total_row[6] == pytest.approx(total_6)
    assert total_row[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(total_all)


def test_write_regulados_v01_excel_reemplaza_periodo_existente_por_defecto(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    original = _regulados_con_ventar_base(year=2026, month=5)
    recalculated = _regulados_con_ventar_base(year=2026, month=5)
    recalculated["ventar_mwh"] = [100.0, 200.0, 300.0]

    write_regulados_v01_excel(original, output_path)
    write_regulados_v01_excel(recalculated, output_path)

    data = pd.read_excel(output_path, sheet_name=DEFAULT_EXCEL_SHEET_NAME)
    resumen_envio = pd.read_excel(
        output_path,
        sheet_name=DEFAULT_SEND_SUMMARY_SHEET_NAME,
    )
    alertas = pd.read_excel(
        output_path,
        sheet_name=REGULADOS_ALERTAS_SHEET_NAME,
    )

    assert len(data) == 3
    assert data["VENTAR"].sum() == pytest.approx(600.0)
    assert list(alertas.columns) == list(REGULADOS_ALERTAS_OUTPUT_COLUMNS)

    expected_total = _expected_resumen_envio_total(data)
    total_row = _resumen_row(resumen_envio, SEND_SUMMARY_TOTAL_ROW_LABEL)

    assert total_row[5] == pytest.approx(expected_total)
    assert total_row[SEND_SUMMARY_TOTAL_COLUMN] == pytest.approx(expected_total)


def test_write_regulados_v01_excel_falla_si_periodo_existe_y_no_reemplaza(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    write_regulados_v01_excel(
        _regulados_con_ventar_base(year=2026, month=5),
        output_path,
    )

    with pytest.raises(OutputReguladosError, match="ya contiene registros"):
        write_regulados_v01_excel(
            _regulados_con_ventar_base(year=2026, month=5),
            output_path,
            replace_existing_periods=False,
        )


def test_write_regulados_v01_excel_falla_si_archivo_existe_en_modo_no_acumulativo(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_202605.xlsx"

    write_regulados_v01_excel(
        _regulados_con_ventar_base(),
        output_path,
        cumulative=False,
        overwrite=True,
    )

    with pytest.raises(FileExistsError, match="overwrite=False"):
        write_regulados_v01_excel(
            _regulados_con_ventar_base(),
            output_path,
            cumulative=False,
            overwrite=False,
        )


def test_write_regulados_v01_excel_rechaza_extension_incorrecta(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.csv"

    with pytest.raises(OutputReguladosError, match="extensión .xlsx"):
        write_regulados_v01_excel(_regulados_con_ventar_base(), output_path)


def test_write_regulados_v01_excel_rechaza_nombre_de_hoja_invalido(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    with pytest.raises(OutputReguladosError, match="caracteres inválidos"):
        write_regulados_v01_excel(
            _regulados_con_ventar_base(),
            output_path,
            sheet_name="ventas/reguladas",
        )


def test_write_regulados_v01_csv_oficial_limpio(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.csv"

    result_path = write_regulados_v01_csv(
        _regulados_con_ventar_base(),
        output_path,
    )

    assert result_path == output_path
    assert output_path.exists()

    content = output_path.read_text(encoding="utf-8-sig")
    first_line = content.splitlines()[0]

    assert ";" in first_line
    assert "," not in first_line

    data = pd.read_csv(output_path, sep=";", encoding="utf-8-sig")

    assert list(data.columns) == list(OFFICIAL_OUTPUT_COLUMNS)
    assert "Generador" in data.columns
    assert "SUMINISTRADOR" in data.columns
    assert "VENTAR" in data.columns
    assert "ventar_mwh" not in data.columns
    assert "source_file" not in data.columns


def test_write_regulados_v01_csv_tecnico_con_trazabilidad(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026_tecnico.csv"

    write_regulados_v01_csv(
        _regulados_con_ventar_base(),
        output_path,
        technical=True,
    )

    data = pd.read_csv(output_path, sep=";", encoding="utf-8-sig")

    assert "ventar_mwh" in data.columns
    assert "suministrador_origen" in data.columns
    assert "source_file" in data.columns
    assert "source_sheet" in data.columns
    assert "source_row" in data.columns


def test_write_regulados_v01_csv_falla_si_archivo_existe_y_no_overwrite(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.csv"
    write_regulados_v01_csv(_regulados_con_ventar_base(), output_path)

    with pytest.raises(FileExistsError, match="overwrite=False"):
        write_regulados_v01_csv(
            _regulados_con_ventar_base(),
            output_path,
            overwrite=False,
        )


def test_write_regulados_v01_csv_sobrescribe_si_overwrite_true(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.csv"

    write_regulados_v01_csv(_regulados_con_ventar_base(), output_path)
    result_path = write_regulados_v01_csv(
        _regulados_con_ventar_base(),
        output_path,
        overwrite=True,
    )

    assert result_path == output_path
    assert output_path.exists()


def test_write_regulados_v01_csv_rechaza_extension_incorrecta(
    tmp_path: Path,
) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.xlsx"

    with pytest.raises(OutputReguladosError, match="extensión .csv"):
        write_regulados_v01_csv(_regulados_con_ventar_base(), output_path)


def test_write_regulados_v01_csv_rechaza_separador_vacio(tmp_path: Path) -> None:
    output_path = tmp_path / "ventas_reguladas_2026.csv"

    with pytest.raises(OutputReguladosError, match="separador CSV"):
        write_regulados_v01_csv(
            _regulados_con_ventar_base(),
            output_path,
            separator="",
        )


def test_write_regulados_v01_excel_no_muta_dataframe_de_entrada(
    tmp_path: Path,
) -> None:
    source = _regulados_con_ventar_base()
    original = source.copy(deep=True)

    write_regulados_v01_excel(
        source,
        tmp_path / "ventas_reguladas_2026.xlsx",
    )

    assert_frame_equal(source, original)


def test_write_regulados_v01_csv_no_muta_dataframe_de_entrada(
    tmp_path: Path,
) -> None:
    source = _regulados_con_ventar_base()
    original = source.copy(deep=True)

    write_regulados_v01_csv(
        source,
        tmp_path / "ventas_reguladas_2026.csv",
    )

    assert_frame_equal(source, original)


def _expected_resumen_envio_columns(*months: int) -> list[str | int]:
    return [
        SEND_SUMMARY_ROW_COLUMN,
        *months,
        SEND_SUMMARY_TOTAL_COLUMN,
    ]


def _expected_resumen_envio_total(data: pd.DataFrame) -> float:
    """Calcula el total esperado para la hoja resumen_envio.

    El helper acepta:
    - DataFrame interno del pipeline, con columnas snake_case.
    - DataFrame oficial leído desde Excel, con columnas finales.

    La regla operacional es la misma del writer: el detalle oficial conserva
    todo, pero el resumen de envío excluye grupos inválidos antes de sumar.
    """
    if SEND_SUMMARY_ROW_COLUMN in data.columns:
        official = data.copy(deep=True)
    else:
        official = prepare_regulados_v01_output_dataframe(data)

    normalized = official[SEND_SUMMARY_ROW_COLUMN].fillna("").astype(str).str.strip().str.upper()

    invalid_exact = normalized.isin(SEND_SUMMARY_INVALID_GROUP_VALUES)
    invalid_pattern = normalized.apply(
        lambda value: any(pattern in value for pattern in SEND_SUMMARY_INVALID_GROUP_PATTERNS)
    )

    valid_mask = ~(invalid_exact | invalid_pattern)

    return float(official.loc[valid_mask, SEND_SUMMARY_VALUE_COLUMN].sum())


def _resumen_row(
    resumen: pd.DataFrame,
    grupo_empresas: str,
) -> pd.Series:
    matches = resumen[resumen[SEND_SUMMARY_ROW_COLUMN] == grupo_empresas]

    assert len(matches) == 1

    return matches.iloc[0]


def _regulados_con_ventar_base(
    *,
    year: int = 2026,
    month: int = 5,
) -> pd.DataFrame:
    yymm = f"{year % 100:02d}{month:02d}"

    return pd.DataFrame(
        {
            "extra_control": ["x1", "x2", "x3"],
            "source_row": [5, 6, 7],
            "source_sheet": [
                "Asignación DX",
                "Asignación DX",
                "Asignación DX",
            ],
            "source_file": [
                f"Balance_{yymm}D.xlsm",
                f"Balance_{yymm}D.xlsm",
                f"Balance_{yymm}D.xlsm",
            ],
            "monetario_clp": [100_000.0, 200_000.0, 300_000.0],
            "fisico_kwh": [9_000.0, 5_000.0, 25_000.0],
            "porcentaje": [1.0, 0.5, 1.0],
            "kwh_punto_suministro": [10_000.0, 20_000.0, 30_000.0],
            "ventar_mwh": [10.0, -5.0, 0.0],
            "tipo_calculo": ["C", "R", "C"],
            "suministrador": [
                "ACCIONA ENERGÍA CHILE HOLDINGS S.A.",
                "AELA GENERACIÓN S.A.",
                "PARQUE EÓLICO CABO LEONES I S.A.",
            ],
            "suministrador_origen": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
            ],
            "bloque_regulado": [
                "SUM_CEC_A",
                "SUM_MATAQUITO_A",
                "SUM_EMPRESA_CERO",
            ],
            "grupo_empresas": ["OTRO", "OTRO", "0"],
            "empresa": ["CEC", "MATAQUITO", "0"],
            "yymm": [yymm, yymm, yymm],
            "month": [month, month, month],
            "year": [year, year, year],
        }
    )


def _fake_homologation_config() -> FakeHomologationConfig:
    return FakeHomologationConfig(
        dictionaries=FakeDictionaries(
            empresa_by_bloque_regulado={
                "SUM_CEC_A": "CEC",
                "SUM_MATAQUITO_A": "MATAQUITO",
                "SUM_EMPRESA_CERO": "0",
            },
            grupo_by_bloque_regulado={
                "SUM_CEC_A": "OTRO",
                "SUM_MATAQUITO_A": "OTRO",
                "SUM_EMPRESA_CERO": "0",
            },
            suministrador_by_origen={
                "ACCIONA_ENERGIA": "ACCIONA ENERGÍA CHILE HOLDINGS S.A.",
                "AELA_GENERACION": "AELA GENERACIÓN S.A.",
                "CABO_LEONES": "PARQUE EÓLICO CABO LEONES I S.A.",
            },
        )
    )
