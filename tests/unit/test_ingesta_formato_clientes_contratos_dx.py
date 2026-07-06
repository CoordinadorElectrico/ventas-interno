from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ventas_interno.ingestion.formato_clientes_contratos_dx import (
    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
    DuplicateFormatoClientesContratosDxKeysError,
    FormatoClientesContratosDxAmbiguousFileError,
    FormatoClientesContratosDxError,
    FormatoClientesContratosDxFileNotFoundError,
    FormatoClientesContratosDxInvalidFileError,
    FormatoClientesContratosDxPeriodError,
    FormatoClientesContratosDxReadError,
    FormatoClientesContratosDxSheetStructureError,
    find_formato_clientes_contratos_dx_file,
    get_formato_clientes_contratos_dx_columns,
    prepare_formato_clientes_contratos_dx_dataframe,
    read_formato_clientes_contratos_dx,
    read_formato_clientes_contratos_dx_for_period,
)


def _raw_formato_df() -> pd.DataFrame:
    data = {f"C{index}": ["", ""] for index in range(1, 8)}

    data["C2"] = ["CLAVE_A", "CLAVE_B"]
    data["C7"] = ["ID_PC_A", "ID_PC_B"]

    return pd.DataFrame(data)


def _single_formato_df(
    *,
    clave: object = "CLAVE_A",
    id_pc: object = "ID_PC_A",
) -> pd.DataFrame:
    data = {f"C{index}": [""] for index in range(1, 8)}

    data["C2"] = [clave]
    data["C7"] = [id_pc]

    return pd.DataFrame(data)


def _write_formato_excel(
    tmp_path: Path,
    *,
    filename: str = "01_Formato_Clientes_Contratos_Dx_2605.xlsx",
    df: pd.DataFrame | None = None,
    sheet_name: str = "CLAVES_CONTRATOS",
) -> Path:
    file_path = tmp_path / filename
    raw_df = _raw_formato_df() if df is None else df

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        raw_df.to_excel(writer, sheet_name=sheet_name, index=False)

    return file_path


def test_get_formato_clientes_contratos_dx_columns_retorna_contrato() -> None:
    actual_columns = get_formato_clientes_contratos_dx_columns()
    expected_columns = (
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN,
        FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN,
    )

    assert actual_columns == expected_columns


def test_prepare_formato_dataframe_normaliza_lookup() -> None:
    df = _raw_formato_df()

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert tuple(result.columns) == get_formato_clientes_contratos_dx_columns()
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN].tolist() == [
        "ID_PC_A",
        "ID_PC_B",
    ]


def test_prepare_formato_dataframe_usa_columnas_posicionales() -> None:
    df = pd.DataFrame({f"columna_{index}": [""] for index in range(1, 8)})
    df["columna_2"] = ["CLAVE_A"]
    df["columna_7"] = ["ID_PC_A"]

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] == ("CLAVE_A")
    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] == ("ID_PC_A")


def test_prepare_formato_dataframe_normaliza_textos() -> None:
    df = _single_formato_df(clave="  CLAVE_A  ", id_pc="  ID_PC_A  ")

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] == ("CLAVE_A")
    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] == ("ID_PC_A")


def test_prepare_formato_dataframe_normaliza_clave_numerica() -> None:
    df = _single_formato_df(clave=123456, id_pc="ID_PC_A")

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] == ("123456")


@pytest.mark.parametrize(
    ("source_id_pc", "expected_id_pc"),
    [
        (1234, "1234"),
        (1234.0, "1234"),
        ("1234", "1234"),
        (" 1234 ", "1234"),
        ("1.234,00", "1234"),
        ("1,234.00", "1234"),
        ("ID_PC_A", "ID_PC_A"),
    ],
)
def test_prepare_formato_dataframe_normaliza_id_pc_valido(
    source_id_pc: object,
    expected_id_pc: str,
) -> None:
    df = _single_formato_df(id_pc=source_id_pc)

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] == (expected_id_pc)


@pytest.mark.parametrize(
    "empty_id_pc",
    [
        0,
        0.0,
        "0",
        "0.0",
        "0,0",
        "",
        None,
        "NA",
        "N/A",
        "#N/A",
        "#REF!",
        "#VALUE!",
        "ERROR",
    ],
)
def test_prepare_formato_dataframe_normaliza_id_pc_vacio(empty_id_pc: object) -> None:
    df = _single_formato_df(id_pc=empty_id_pc)

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN] == ""


def test_prepare_formato_dataframe_elimina_filas_sin_clave() -> None:
    df = pd.concat(
        [
            _single_formato_df(clave="CLAVE_A", id_pc="ID_PC_A"),
            _single_formato_df(clave=None, id_pc="ID_PC_X"),
            _single_formato_df(clave="", id_pc="ID_PC_Y"),
        ],
        ignore_index=True,
    )

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert len(result) == 1
    assert result.loc[0, FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN] == ("CLAVE_A")


def test_prepare_formato_dataframe_deduplica_filas_identicas() -> None:
    df = pd.concat(
        [
            _single_formato_df(clave="CLAVE_A", id_pc="ID_PC_A"),
            _single_formato_df(clave="CLAVE_A", id_pc="ID_PC_A"),
            _single_formato_df(clave="CLAVE_B", id_pc="ID_PC_B"),
        ],
        ignore_index=True,
    )

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert len(result) == 2
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN].tolist() == [
        "ID_PC_A",
        "ID_PC_B",
    ]


def test_prepare_formato_dataframe_falla_con_clave_duplicada_inconsistente() -> None:
    df = pd.concat(
        [
            _single_formato_df(clave="CLAVE_A", id_pc="ID_PC_A"),
            _single_formato_df(clave="CLAVE_A", id_pc="ID_PC_DISTINTO"),
        ],
        ignore_index=True,
    )

    with pytest.raises(DuplicateFormatoClientesContratosDxKeysError) as exc_info:
        prepare_formato_clientes_contratos_dx_dataframe(df)

    error = exc_info.value

    assert error.key_column == FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN
    assert error.duplicate_keys == ("CLAVE_A",)


def test_prepare_formato_dataframe_retorna_vacio_con_estructura_valida() -> None:
    df = pd.DataFrame(columns=[f"C{index}" for index in range(1, 8)])

    result = prepare_formato_clientes_contratos_dx_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == get_formato_clientes_contratos_dx_columns()


def test_prepare_formato_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(FormatoClientesContratosDxError):
        prepare_formato_clientes_contratos_dx_dataframe([])  # type: ignore[arg-type]


def test_prepare_formato_dataframe_falla_con_estructura_insuficiente() -> None:
    df = pd.DataFrame({"C1": ["CLAVE_A"]})

    with pytest.raises(FormatoClientesContratosDxSheetStructureError) as exc_info:
        prepare_formato_clientes_contratos_dx_dataframe(df)

    error = exc_info.value

    assert error.available_column_count == 1
    assert error.required_column_indexes == (2, 7)


def test_read_formato_clientes_contratos_dx_lee_archivo_excel(
    tmp_path: Path,
) -> None:
    file_path = _write_formato_excel(tmp_path)

    result = read_formato_clientes_contratos_dx(file_path)

    assert tuple(result.columns) == get_formato_clientes_contratos_dx_columns()
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN].tolist() == [
        "ID_PC_A",
        "ID_PC_B",
    ]


def test_read_formato_clientes_contratos_dx_acepta_ruta_string(
    tmp_path: Path,
) -> None:
    file_path = _write_formato_excel(tmp_path)

    result = read_formato_clientes_contratos_dx(str(file_path))

    assert len(result) == 2


def test_read_formato_clientes_contratos_dx_permite_hoja_parametrizada(
    tmp_path: Path,
) -> None:
    file_path = _write_formato_excel(tmp_path, sheet_name="CLAVES_TEST")

    result = read_formato_clientes_contratos_dx(
        file_path,
        sheet_name="CLAVES_TEST",
    )

    assert len(result) == 2


def test_read_formato_clientes_contratos_dx_falla_si_archivo_no_existe(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "no_existe.xlsx"

    with pytest.raises(FormatoClientesContratosDxFileNotFoundError):
        read_formato_clientes_contratos_dx(file_path)


def test_read_formato_clientes_contratos_dx_falla_si_ruta_es_directorio(
    tmp_path: Path,
) -> None:
    with pytest.raises(FormatoClientesContratosDxInvalidFileError):
        read_formato_clientes_contratos_dx(tmp_path)


def test_read_formato_clientes_contratos_dx_falla_con_extension_invalida(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "Formato_Clientes_Contratos_Dx_2605.csv"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(FormatoClientesContratosDxInvalidFileError):
        read_formato_clientes_contratos_dx(file_path)


def test_read_formato_clientes_contratos_dx_falla_con_tipo_ruta_invalido() -> None:
    with pytest.raises(FormatoClientesContratosDxInvalidFileError):
        read_formato_clientes_contratos_dx(123)  # type: ignore[arg-type]


def test_read_formato_clientes_contratos_dx_falla_si_ruta_string_vacia() -> None:
    with pytest.raises(FormatoClientesContratosDxInvalidFileError):
        read_formato_clientes_contratos_dx("")


def test_read_formato_clientes_contratos_dx_falla_si_hoja_no_existe(
    tmp_path: Path,
) -> None:
    file_path = _write_formato_excel(tmp_path, sheet_name="OTRA_HOJA")

    with pytest.raises(FormatoClientesContratosDxReadError):
        read_formato_clientes_contratos_dx(file_path)


def test_find_formato_clientes_contratos_dx_file_encuentra_archivo(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "01_Formato_Clientes_Contratos_Dx_2605.xlsx"
    file_path.touch()

    result = find_formato_clientes_contratos_dx_file(tmp_path, yymm="2605")

    assert result == file_path


def test_find_formato_clientes_contratos_dx_file_acepta_periodo_int(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "01_CLAVES_CONTRATOS_2605.xlsm"
    file_path.touch()

    result = find_formato_clientes_contratos_dx_file(str(tmp_path), yymm=2605)

    assert result == file_path


def test_find_formato_clientes_contratos_dx_file_falla_si_no_encuentra(
    tmp_path: Path,
) -> None:
    with pytest.raises(FormatoClientesContratosDxFileNotFoundError):
        find_formato_clientes_contratos_dx_file(tmp_path, yymm="2605")


def test_find_formato_clientes_contratos_dx_file_falla_si_hay_multiples(
    tmp_path: Path,
) -> None:
    first_file = tmp_path / "01_Formato_Clientes_Contratos_Dx_2605.xlsx"
    second_file = tmp_path / "02_CLAVES_CONTRATOS_2605.xlsm"
    first_file.touch()
    second_file.touch()

    with pytest.raises(FormatoClientesContratosDxAmbiguousFileError):
        find_formato_clientes_contratos_dx_file(tmp_path, yymm="2605")


def test_find_formato_clientes_contratos_dx_file_falla_si_directorio_no_existe(
    tmp_path: Path,
) -> None:
    missing_dir = tmp_path / "inputs_no_existe"

    with pytest.raises(FormatoClientesContratosDxFileNotFoundError):
        find_formato_clientes_contratos_dx_file(missing_dir, yymm="2605")


def test_find_formato_clientes_contratos_dx_file_falla_si_inputs_no_es_directorio(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "archivo.xlsx"
    file_path.touch()

    with pytest.raises(FormatoClientesContratosDxInvalidFileError):
        find_formato_clientes_contratos_dx_file(file_path, yymm="2605")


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
def test_find_formato_clientes_contratos_dx_file_falla_con_periodo_invalido(
    tmp_path: Path,
    invalid_period: object,
) -> None:
    with pytest.raises(FormatoClientesContratosDxPeriodError):
        find_formato_clientes_contratos_dx_file(
            tmp_path,
            yymm=invalid_period,  # type: ignore[arg-type]
        )


def test_read_formato_clientes_contratos_dx_for_period_busca_y_lee_archivo(
    tmp_path: Path,
) -> None:
    _write_formato_excel(
        tmp_path,
        filename="01_Formato_Clientes_Contratos_Dx_2605.xlsx",
    )

    result = read_formato_clientes_contratos_dx_for_period(tmp_path, yymm="2605")

    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[FORMATO_CLIENTES_CONTRATOS_DX_LOOKUP_ID_PC_COLUMN].tolist() == [
        "ID_PC_A",
        "ID_PC_B",
    ]
