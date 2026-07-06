from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ventas_interno.ingestion.tablas_conversion import (
    BARRAS_LOOKUP_KEY_COLUMN,
    BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
    BARRAS_LOOKUP_REGION_COLUMN,
    CLIENTES_LOOKUP_KEY_COLUMN,
    CLIENTES_LOOKUP_SECTOR_COLUMN,
    CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
    DuplicateTablasConversionKeysError,
    TablasConversionAmbiguousFileError,
    TablasConversionData,
    TablasConversionError,
    TablasConversionFileNotFoundError,
    TablasConversionInvalidFileError,
    TablasConversionPeriodError,
    TablasConversionReadError,
    TablasConversionSheetStructureError,
    find_tablas_conversion_file,
    get_barras_conversion_columns,
    get_clientes_pto_ret_conversion_columns,
    prepare_barras_conversion_dataframe,
    prepare_clientes_pto_ret_conversion_dataframe,
    read_tablas_conversion,
    read_tablas_conversion_for_period,
)
from ventas_interno.validation import schemas_ventas_sen as schema


def _matching_tablas_conversion_filename(
    *,
    yymm: str = "2605",
    prefix: str = "01_",
) -> str:
    pattern = schema.TABLAS_CONVERSION_GLOB_PATTERN_TEMPLATE.format(yymm=yymm)

    if "*" in pattern:
        return pattern.replace("*", prefix, 1)

    return pattern


def _raw_barras_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "A": ["BARRA_F_A", "BARRA_F_B"],
            "B": ["PUNTO CONEXION A", "PUNTO CONEXION B"],
            "C": ["NO USADO A", "NO USADO B"],
            "D": ["REGION A", "REGION B"],
        }
    )


def _raw_clientes_pto_ret_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "A": ["CLAVE_A", "CLAVE_B"],
            "B": ["NO USADO B1", "NO USADO B2"],
            "C": ["NO USADO C1", "NO USADO C2"],
            "D": ["NO USADO D1", "NO USADO D2"],
            "E": ["SECTOR A", "SECTOR B"],
            "F": ["SUBSECTOR A", "SUBSECTOR B"],
        }
    )


def _write_tablas_conversion_excel(
    tmp_path: Path,
    *,
    filename: str = "01_Tablas_conversión_2605.xlsx",
    barras_df: pd.DataFrame | None = None,
    clientes_df: pd.DataFrame | None = None,
    barras_sheet_name: str = schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME,
    clientes_sheet_name: str = schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME,
) -> Path:
    file_path = tmp_path / filename
    barras = _raw_barras_df() if barras_df is None else barras_df
    clientes = _raw_clientes_pto_ret_df() if clientes_df is None else clientes_df

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        barras.to_excel(writer, sheet_name=barras_sheet_name, index=False)
        clientes.to_excel(writer, sheet_name=clientes_sheet_name, index=False)

    return file_path


def test_get_barras_conversion_columns_retorna_contrato() -> None:
    actual_columns = get_barras_conversion_columns()
    expected_columns = (
        BARRAS_LOOKUP_KEY_COLUMN,
        BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN,
        BARRAS_LOOKUP_REGION_COLUMN,
    )

    assert actual_columns == expected_columns


def test_get_clientes_pto_ret_conversion_columns_retorna_contrato() -> None:
    actual_columns = get_clientes_pto_ret_conversion_columns()
    expected_columns = (
        CLIENTES_LOOKUP_KEY_COLUMN,
        CLIENTES_LOOKUP_SECTOR_COLUMN,
        CLIENTES_LOOKUP_SUBSECTOR_COLUMN,
    )

    assert actual_columns == expected_columns


def test_prepare_barras_conversion_dataframe_normaliza_lookup() -> None:
    df = _raw_barras_df()

    result = prepare_barras_conversion_dataframe(df)

    assert tuple(result.columns) == get_barras_conversion_columns()
    assert result[BARRAS_LOOKUP_KEY_COLUMN].tolist() == ["BARRA_F_A", "BARRA_F_B"]
    assert result[BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN].tolist() == [
        "PUNTO CONEXION A",
        "PUNTO CONEXION B",
    ]
    assert result[BARRAS_LOOKUP_REGION_COLUMN].tolist() == ["REGION A", "REGION B"]


def test_prepare_clientes_pto_ret_conversion_dataframe_normaliza_lookup() -> None:
    df = _raw_clientes_pto_ret_df()

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert tuple(result.columns) == get_clientes_pto_ret_conversion_columns()
    assert result[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[CLIENTES_LOOKUP_SECTOR_COLUMN].tolist() == [
        "SECTOR A",
        "SECTOR B",
    ]
    assert result[CLIENTES_LOOKUP_SUBSECTOR_COLUMN].tolist() == [
        "SUBSECTOR A",
        "SUBSECTOR B",
    ]


def test_prepare_barras_conversion_dataframe_usa_columnas_posicionales() -> None:
    df = pd.DataFrame(
        {
            "nombre_irrelevante_1": ["BARRA_F_A"],
            "nombre_irrelevante_2": ["PUNTO CONEXION A"],
            "nombre_irrelevante_3": ["NO USADO"],
            "nombre_irrelevante_4": ["REGION A"],
        }
    )

    result = prepare_barras_conversion_dataframe(df)

    assert result.loc[0, BARRAS_LOOKUP_KEY_COLUMN] == "BARRA_F_A"
    assert result.loc[0, BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN] == "PUNTO CONEXION A"
    assert result.loc[0, BARRAS_LOOKUP_REGION_COLUMN] == "REGION A"


def test_prepare_clientes_pto_ret_conversion_dataframe_usa_columnas_posicionales() -> None:
    df = pd.DataFrame(
        {
            "nombre_irrelevante_1": ["CLAVE_A"],
            "nombre_irrelevante_2": ["NO USADO"],
            "nombre_irrelevante_3": ["NO USADO"],
            "nombre_irrelevante_4": ["NO USADO"],
            "nombre_irrelevante_5": ["SECTOR A"],
            "nombre_irrelevante_6": ["SUBSECTOR A"],
        }
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert result.loc[0, CLIENTES_LOOKUP_KEY_COLUMN] == "CLAVE_A"
    assert result.loc[0, CLIENTES_LOOKUP_SECTOR_COLUMN] == "SECTOR A"
    assert result.loc[0, CLIENTES_LOOKUP_SUBSECTOR_COLUMN] == "SUBSECTOR A"


def test_prepare_barras_conversion_dataframe_normaliza_textos() -> None:
    df = pd.DataFrame(
        {
            "A": ["  BARRA_F_A  ", 123],
            "B": ["  PUNTO CONEXION A  ", "  PUNTO CONEXION B  "],
            "C": ["NO USADO", "NO USADO"],
            "D": ["  REGION A  ", "  REGION B  "],
        }
    )

    result = prepare_barras_conversion_dataframe(df)

    assert result[BARRAS_LOOKUP_KEY_COLUMN].tolist() == ["BARRA_F_A", "123"]
    assert result[BARRAS_LOOKUP_PUNTO_CONEXION_COLUMN].tolist() == [
        "PUNTO CONEXION A",
        "PUNTO CONEXION B",
    ]
    assert result[BARRAS_LOOKUP_REGION_COLUMN].tolist() == ["REGION A", "REGION B"]


def test_prepare_clientes_pto_ret_conversion_dataframe_normaliza_textos() -> None:
    df = pd.DataFrame(
        {
            "A": ["  CLAVE_A  ", 123],
            "B": ["NO USADO", "NO USADO"],
            "C": ["NO USADO", "NO USADO"],
            "D": ["NO USADO", "NO USADO"],
            "E": ["  SECTOR A  ", "  SECTOR B  "],
            "F": ["  SUBSECTOR A  ", "  SUBSECTOR B  "],
        }
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert result[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == ["CLAVE_A", "123"]
    assert result[CLIENTES_LOOKUP_SECTOR_COLUMN].tolist() == ["SECTOR A", "SECTOR B"]
    assert result[CLIENTES_LOOKUP_SUBSECTOR_COLUMN].tolist() == [
        "SUBSECTOR A",
        "SUBSECTOR B",
    ]


def test_prepare_barras_conversion_dataframe_elimina_filas_sin_clave() -> None:
    df = pd.DataFrame(
        {
            "A": ["BARRA_F_A", None, ""],
            "B": ["PUNTO CONEXION A", "PUNTO SIN CLAVE", "PUNTO SIN CLAVE 2"],
            "C": ["NO USADO", "NO USADO", "NO USADO"],
            "D": ["REGION A", "REGION X", "REGION Y"],
        }
    )

    result = prepare_barras_conversion_dataframe(df)

    assert len(result) == 1
    assert result.loc[0, BARRAS_LOOKUP_KEY_COLUMN] == "BARRA_F_A"


def test_prepare_clientes_pto_ret_conversion_dataframe_elimina_filas_sin_clave() -> None:
    df = pd.DataFrame(
        {
            "A": ["CLAVE_A", None, ""],
            "B": ["NO USADO", "NO USADO", "NO USADO"],
            "C": ["NO USADO", "NO USADO", "NO USADO"],
            "D": ["NO USADO", "NO USADO", "NO USADO"],
            "E": ["SECTOR A", "SECTOR X", "SECTOR Y"],
            "F": ["SUBSECTOR A", "SUBSECTOR X", "SUBSECTOR Y"],
        }
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert len(result) == 1
    assert result.loc[0, CLIENTES_LOOKUP_KEY_COLUMN] == "CLAVE_A"


def test_prepare_barras_conversion_dataframe_deduplica_filas_identicas() -> None:
    df = pd.concat(
        [_raw_barras_df(), _raw_barras_df().iloc[[0]]],
        ignore_index=True,
    )

    result = prepare_barras_conversion_dataframe(df)

    assert len(result) == 2
    assert result[BARRAS_LOOKUP_KEY_COLUMN].tolist() == ["BARRA_F_A", "BARRA_F_B"]


def test_prepare_clientes_pto_ret_conversion_dataframe_deduplica_filas_identicas() -> None:
    df = pd.concat(
        [_raw_clientes_pto_ret_df(), _raw_clientes_pto_ret_df().iloc[[0]]],
        ignore_index=True,
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert len(result) == 2
    assert result[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]


def test_prepare_barras_conversion_dataframe_falla_con_clave_duplicada_inconsistente() -> None:
    df = pd.DataFrame(
        {
            "A": ["BARRA_F_A", "BARRA_F_A"],
            "B": ["PUNTO CONEXION A", "PUNTO CONEXION DISTINTO"],
            "C": ["NO USADO", "NO USADO"],
            "D": ["REGION A", "REGION A"],
        }
    )

    with pytest.raises(DuplicateTablasConversionKeysError) as exc_info:
        prepare_barras_conversion_dataframe(df)

    error = exc_info.value

    assert error.key_column == BARRAS_LOOKUP_KEY_COLUMN
    assert error.duplicate_keys == ("BARRA_F_A",)


def test_prepare_clientes_pto_ret_conserva_primera_clave_duplicada_inconsistente() -> None:
    df = pd.DataFrame(
        {
            "A": ["CLAVE_A", "CLAVE_A", "CLAVE_B"],
            "B": ["NO USADO", "NO USADO", "NO USADO"],
            "C": ["NO USADO", "NO USADO", "NO USADO"],
            "D": ["NO USADO", "NO USADO", "NO USADO"],
            "E": ["SECTOR A", "SECTOR DISTINTO", "SECTOR B"],
            "F": ["SUBSECTOR A", "SUBSECTOR DISTINTO", "SUBSECTOR B"],
        }
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert len(result) == 2
    assert result[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[CLIENTES_LOOKUP_SECTOR_COLUMN].tolist() == ["SECTOR A", "SECTOR B"]
    assert result[CLIENTES_LOOKUP_SUBSECTOR_COLUMN].tolist() == [
        "SUBSECTOR A",
        "SUBSECTOR B",
    ]


def test_prepare_clientes_pto_ret_conserva_orden_fuente_en_duplicados() -> None:
    df = pd.DataFrame(
        {
            "A": ["CLAVE_A", "CLAVE_B", "CLAVE_A"],
            "B": ["NO USADO", "NO USADO", "NO USADO"],
            "C": ["NO USADO", "NO USADO", "NO USADO"],
            "D": ["NO USADO", "NO USADO", "NO USADO"],
            "E": ["SECTOR PRIMERO", "SECTOR B", "SECTOR SEGUNDO"],
            "F": ["SUBSECTOR PRIMERO", "SUBSECTOR B", "SUBSECTOR SEGUNDO"],
        }
    )

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert result[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result.loc[0, CLIENTES_LOOKUP_SECTOR_COLUMN] == "SECTOR PRIMERO"
    assert result.loc[0, CLIENTES_LOOKUP_SUBSECTOR_COLUMN] == "SUBSECTOR PRIMERO"


def test_prepare_barras_conversion_dataframe_retorna_vacio_con_estructura_valida() -> None:
    df = pd.DataFrame(columns=["A", "B", "C", "D"])

    result = prepare_barras_conversion_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == get_barras_conversion_columns()


def test_prepare_clientes_pto_ret_conversion_dataframe_retorna_vacio_con_estructura_valida() -> (
    None
):
    df = pd.DataFrame(columns=["A", "B", "C", "D", "E", "F"])

    result = prepare_clientes_pto_ret_conversion_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == get_clientes_pto_ret_conversion_columns()


def test_prepare_barras_conversion_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(TablasConversionError):
        prepare_barras_conversion_dataframe([])  # type: ignore[arg-type]


def test_prepare_clientes_pto_ret_conversion_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(TablasConversionError):
        prepare_clientes_pto_ret_conversion_dataframe([])  # type: ignore[arg-type]


def test_prepare_barras_conversion_dataframe_falla_con_estructura_insuficiente() -> None:
    df = pd.DataFrame({"A": ["BARRA_F_A"]})

    with pytest.raises(TablasConversionSheetStructureError) as exc_info:
        prepare_barras_conversion_dataframe(df)

    error = exc_info.value

    assert error.sheet_name == schema.TABLAS_CONVERSION_BARRAS_SHEET_NAME
    assert error.available_column_count == 1


def test_prepare_clientes_pto_ret_conversion_dataframe_falla_con_estructura_insuficiente() -> None:
    df = pd.DataFrame({"A": ["CLAVE_A"]})

    with pytest.raises(TablasConversionSheetStructureError) as exc_info:
        prepare_clientes_pto_ret_conversion_dataframe(df)

    error = exc_info.value

    assert error.sheet_name == schema.TABLAS_CONVERSION_CLIENTES_SHEET_NAME
    assert error.available_column_count == 1


def test_read_tablas_conversion_lee_archivo_excel(tmp_path: Path) -> None:
    file_path = _write_tablas_conversion_excel(tmp_path)

    result = read_tablas_conversion(file_path)

    assert isinstance(result, TablasConversionData)
    assert result.barras[BARRAS_LOOKUP_KEY_COLUMN].tolist() == [
        "BARRA_F_A",
        "BARRA_F_B",
    ]
    assert result.clientes_pto_ret[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]


def test_read_tablas_conversion_acepta_ruta_string(tmp_path: Path) -> None:
    file_path = _write_tablas_conversion_excel(tmp_path)

    result = read_tablas_conversion(str(file_path))

    assert len(result.barras) == 2
    assert len(result.clientes_pto_ret) == 2


def test_read_tablas_conversion_permite_hojas_parametrizadas(tmp_path: Path) -> None:
    file_path = _write_tablas_conversion_excel(
        tmp_path,
        barras_sheet_name="BARRAS_TEST",
        clientes_sheet_name="CLIENTES_TEST",
    )

    result = read_tablas_conversion(
        file_path,
        barras_sheet_name="BARRAS_TEST",
        clientes_sheet_name="CLIENTES_TEST",
    )

    assert len(result.barras) == 2
    assert len(result.clientes_pto_ret) == 2


def test_read_tablas_conversion_falla_si_archivo_no_existe(tmp_path: Path) -> None:
    file_path = tmp_path / "no_existe.xlsx"

    with pytest.raises(TablasConversionFileNotFoundError):
        read_tablas_conversion(file_path)


def test_read_tablas_conversion_falla_si_ruta_es_directorio(tmp_path: Path) -> None:
    with pytest.raises(TablasConversionInvalidFileError):
        read_tablas_conversion(tmp_path)


def test_read_tablas_conversion_falla_con_extension_invalida(tmp_path: Path) -> None:
    file_path = tmp_path / "Tablas_conversión_2605.csv"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(TablasConversionInvalidFileError):
        read_tablas_conversion(file_path)


def test_read_tablas_conversion_falla_con_tipo_ruta_invalido() -> None:
    with pytest.raises(TablasConversionInvalidFileError):
        read_tablas_conversion(123)  # type: ignore[arg-type]


def test_read_tablas_conversion_falla_si_ruta_string_vacia() -> None:
    with pytest.raises(TablasConversionInvalidFileError):
        read_tablas_conversion("")


def test_read_tablas_conversion_falla_si_falta_hoja_requerida(tmp_path: Path) -> None:
    file_path = tmp_path / "01_Tablas_conversión_2605.xlsx"

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        _raw_barras_df().to_excel(writer, sheet_name="OTRA_HOJA", index=False)

    with pytest.raises(TablasConversionReadError):
        read_tablas_conversion(file_path)


def test_find_tablas_conversion_file_encuentra_archivo_por_periodo(
    tmp_path: Path,
) -> None:
    filename = _matching_tablas_conversion_filename(yymm="2605", prefix="01_")
    file_path = tmp_path / filename
    file_path.touch()

    result = find_tablas_conversion_file(tmp_path, yymm="2605")

    assert result == file_path


def test_find_tablas_conversion_file_acepta_periodo_int(tmp_path: Path) -> None:
    filename = _matching_tablas_conversion_filename(yymm="2605", prefix="01_")
    file_path = tmp_path / filename
    file_path.touch()

    result = find_tablas_conversion_file(str(tmp_path), yymm=2605)

    assert result == file_path


def test_find_tablas_conversion_file_falla_si_no_encuentra_archivo(
    tmp_path: Path,
) -> None:
    with pytest.raises(TablasConversionFileNotFoundError):
        find_tablas_conversion_file(tmp_path, yymm="2605")


def test_find_tablas_conversion_file_falla_si_hay_multiples_archivos(
    tmp_path: Path,
) -> None:
    first_file = tmp_path / _matching_tablas_conversion_filename(
        yymm="2605",
        prefix="01_",
    )
    second_file = tmp_path / _matching_tablas_conversion_filename(
        yymm="2605",
        prefix="02_",
    )
    first_file.touch()
    second_file.touch()

    with pytest.raises(TablasConversionAmbiguousFileError):
        find_tablas_conversion_file(tmp_path, yymm="2605")


def test_find_tablas_conversion_file_falla_si_directorio_no_existe(
    tmp_path: Path,
) -> None:
    missing_dir = tmp_path / "inputs_no_existe"

    with pytest.raises(TablasConversionFileNotFoundError):
        find_tablas_conversion_file(missing_dir, yymm="2605")


def test_find_tablas_conversion_file_falla_si_inputs_dir_no_es_directorio(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "archivo.xlsx"
    file_path.touch()

    with pytest.raises(TablasConversionInvalidFileError):
        find_tablas_conversion_file(file_path, yymm="2605")


@pytest.mark.parametrize(
    "invalid_period",
    [
        True,
        "2600",
        "2613",
        "26A5",
        "260",
        "26051",
        object(),
    ],
)
def test_find_tablas_conversion_file_falla_con_periodo_invalido(
    tmp_path: Path,
    invalid_period: object,
) -> None:
    with pytest.raises(TablasConversionPeriodError):
        find_tablas_conversion_file(tmp_path, yymm=invalid_period)  # type: ignore[arg-type]


def test_read_tablas_conversion_for_period_busca_y_lee_archivo(
    tmp_path: Path,
) -> None:
    filename = _matching_tablas_conversion_filename(yymm="2605", prefix="01_")
    _write_tablas_conversion_excel(tmp_path, filename=filename)

    result = read_tablas_conversion_for_period(tmp_path, yymm="2605")

    assert result.barras[BARRAS_LOOKUP_KEY_COLUMN].tolist() == [
        "BARRA_F_A",
        "BARRA_F_B",
    ]
    assert result.clientes_pto_ret[CLIENTES_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
