from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ventas_interno.ingestion.balance_fisico import (
    BALANCE_FISICO_LOOKUP_KEY_COLUMN,
    BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
    BalanceFisicoAmbiguousFileError,
    BalanceFisicoError,
    BalanceFisicoFileNotFoundError,
    BalanceFisicoInvalidFileError,
    BalanceFisicoPeriodError,
    BalanceFisicoReadError,
    BalanceFisicoSheetStructureError,
    BalanceFisicoTipoError,
    DuplicateBalanceFisicoKeysError,
    find_balance_fisico_file,
    get_balance_fisico_columns,
    prepare_balance_fisico_dataframe,
    read_balance_fisico,
    read_balance_fisico_for_period,
)


def _raw_balance_fisico_df() -> pd.DataFrame:
    data = {f"C{index}": ["", ""] for index in range(1, 24)}

    data["C4"] = ["CLAVE_A", "CLAVE_B"]
    data["C23"] = ["L", "L_D"]

    return pd.DataFrame(data)


def _single_balance_fisico_df(
    *,
    clave: object = "CLAVE_A",
    tipo: object = "L",
) -> pd.DataFrame:
    data = {f"C{index}": [""] for index in range(1, 24)}

    data["C4"] = [clave]
    data["C23"] = [tipo]

    return pd.DataFrame(data)


def _write_balance_fisico_excel(
    tmp_path: Path,
    *,
    filename: str = "01_Balance_Físico_2605.xlsx",
    df: pd.DataFrame | None = None,
    sheet_name: str = "Balance Físico",
) -> Path:
    file_path = tmp_path / filename
    raw_df = _raw_balance_fisico_df() if df is None else df

    with pd.ExcelWriter(file_path, engine="openpyxl") as writer:
        raw_df.to_excel(writer, sheet_name=sheet_name, index=False)

    return file_path


def test_get_balance_fisico_columns_retorna_contrato() -> None:
    actual_columns = get_balance_fisico_columns()
    expected_columns = (
        BALANCE_FISICO_LOOKUP_KEY_COLUMN,
        BALANCE_FISICO_LOOKUP_TIPO_COLUMN,
    )

    assert actual_columns == expected_columns


def test_prepare_balance_fisico_dataframe_normaliza_lookup() -> None:
    df = _raw_balance_fisico_df()

    result = prepare_balance_fisico_dataframe(df)

    assert tuple(result.columns) == get_balance_fisico_columns()
    assert result[BALANCE_FISICO_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].tolist() == ["L", "L_D"]


def test_prepare_balance_fisico_dataframe_usa_columnas_posicionales() -> None:
    df = pd.DataFrame({f"columna_{index}": [""] for index in range(1, 24)})
    df["columna_4"] = ["CLAVE_A"]
    df["columna_23"] = ["L_D"]

    result = prepare_balance_fisico_dataframe(df)

    assert result.loc[0, BALANCE_FISICO_LOOKUP_KEY_COLUMN] == "CLAVE_A"
    assert result.loc[0, BALANCE_FISICO_LOOKUP_TIPO_COLUMN] == "L_D"


def test_prepare_balance_fisico_dataframe_normaliza_textos() -> None:
    df = _single_balance_fisico_df(clave="  CLAVE_A  ", tipo="  l_d  ")

    result = prepare_balance_fisico_dataframe(df)

    assert result.loc[0, BALANCE_FISICO_LOOKUP_KEY_COLUMN] == "CLAVE_A"
    assert result.loc[0, BALANCE_FISICO_LOOKUP_TIPO_COLUMN] == "L_D"


def test_prepare_balance_fisico_dataframe_normaliza_tipo_con_guion() -> None:
    df = _single_balance_fisico_df(clave="CLAVE_A", tipo="l-d")

    result = prepare_balance_fisico_dataframe(df)

    assert result.loc[0, BALANCE_FISICO_LOOKUP_TIPO_COLUMN] == "L_D"


def test_prepare_balance_fisico_dataframe_normaliza_clave_numerica() -> None:
    df = _single_balance_fisico_df(clave=123456, tipo="L")

    result = prepare_balance_fisico_dataframe(df)

    assert result.loc[0, BALANCE_FISICO_LOOKUP_KEY_COLUMN] == "123456"
    assert result.loc[0, BALANCE_FISICO_LOOKUP_TIPO_COLUMN] == "L"


def test_prepare_balance_fisico_dataframe_elimina_filas_sin_clave() -> None:
    df = pd.concat(
        [
            _single_balance_fisico_df(clave="CLAVE_A", tipo="L"),
            _single_balance_fisico_df(clave=None, tipo="L_D"),
            _single_balance_fisico_df(clave="", tipo="L"),
        ],
        ignore_index=True,
    )

    result = prepare_balance_fisico_dataframe(df)

    assert len(result) == 1
    assert result.loc[0, BALANCE_FISICO_LOOKUP_KEY_COLUMN] == "CLAVE_A"


def test_prepare_balance_fisico_dataframe_deduplica_filas_identicas() -> None:
    df = pd.concat(
        [
            _single_balance_fisico_df(clave="CLAVE_A", tipo="L"),
            _single_balance_fisico_df(clave="CLAVE_A", tipo="L"),
            _single_balance_fisico_df(clave="CLAVE_B", tipo="L_D"),
        ],
        ignore_index=True,
    )

    result = prepare_balance_fisico_dataframe(df)

    assert len(result) == 2
    assert result[BALANCE_FISICO_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].tolist() == ["L", "L_D"]


def test_prepare_balance_fisico_dataframe_falla_con_clave_duplicada() -> None:
    df = pd.concat(
        [
            _single_balance_fisico_df(clave="CLAVE_A", tipo="L"),
            _single_balance_fisico_df(clave="CLAVE_A", tipo="L_D"),
        ],
        ignore_index=True,
    )

    with pytest.raises(DuplicateBalanceFisicoKeysError) as exc_info:
        prepare_balance_fisico_dataframe(df)

    error = exc_info.value

    assert error.key_column == BALANCE_FISICO_LOOKUP_KEY_COLUMN
    assert error.duplicate_keys == ("CLAVE_A",)


@pytest.mark.parametrize(
    ("invalid_tipo", "expected_invalid_value"),
    [
        ("R", "R"),
        ("C", "C"),
        ("", ""),
        ("NA", ""),
    ],
)
def test_prepare_balance_fisico_dataframe_falla_con_tipo_invalido(
    invalid_tipo: str,
    expected_invalid_value: str,
) -> None:
    df = _single_balance_fisico_df(tipo=invalid_tipo)

    with pytest.raises(BalanceFisicoTipoError) as exc_info:
        prepare_balance_fisico_dataframe(df)

    assert exc_info.value.invalid_values == (expected_invalid_value,)


def test_prepare_balance_fisico_dataframe_falla_con_tipo_nulo() -> None:
    df = _single_balance_fisico_df(tipo=None)

    with pytest.raises(BalanceFisicoTipoError):
        prepare_balance_fisico_dataframe(df)


def test_prepare_balance_fisico_dataframe_retorna_vacio_estructura_valida() -> None:
    df = pd.DataFrame(columns=[f"C{index}" for index in range(1, 24)])

    result = prepare_balance_fisico_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == get_balance_fisico_columns()


def test_prepare_balance_fisico_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(BalanceFisicoError):
        prepare_balance_fisico_dataframe([])  # type: ignore[arg-type]


def test_prepare_balance_fisico_dataframe_falla_con_estructura_insuficiente() -> None:
    df = pd.DataFrame({"C1": ["CLAVE_A"]})

    with pytest.raises(BalanceFisicoSheetStructureError) as exc_info:
        prepare_balance_fisico_dataframe(df)

    error = exc_info.value

    assert error.available_column_count == 1
    assert error.required_column_indexes == (4, 23)


def test_read_balance_fisico_lee_archivo_excel(tmp_path: Path) -> None:
    file_path = _write_balance_fisico_excel(tmp_path)

    result = read_balance_fisico(file_path)

    assert tuple(result.columns) == get_balance_fisico_columns()
    assert result[BALANCE_FISICO_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].tolist() == ["L", "L_D"]


def test_read_balance_fisico_acepta_ruta_string(tmp_path: Path) -> None:
    file_path = _write_balance_fisico_excel(tmp_path)

    result = read_balance_fisico(str(file_path))

    assert len(result) == 2


def test_read_balance_fisico_permite_hoja_parametrizada(tmp_path: Path) -> None:
    file_path = _write_balance_fisico_excel(tmp_path, sheet_name="BALANCE_TEST")

    result = read_balance_fisico(file_path, sheet_name="BALANCE_TEST")

    assert len(result) == 2
    assert result[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].tolist() == ["L", "L_D"]


def test_read_balance_fisico_falla_si_archivo_no_existe(tmp_path: Path) -> None:
    file_path = tmp_path / "no_existe.xlsx"

    with pytest.raises(BalanceFisicoFileNotFoundError):
        read_balance_fisico(file_path)


def test_read_balance_fisico_falla_si_ruta_es_directorio(tmp_path: Path) -> None:
    with pytest.raises(BalanceFisicoInvalidFileError):
        read_balance_fisico(tmp_path)


def test_read_balance_fisico_falla_con_extension_invalida(tmp_path: Path) -> None:
    file_path = tmp_path / "Balance_Físico_2605.csv"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(BalanceFisicoInvalidFileError):
        read_balance_fisico(file_path)


def test_read_balance_fisico_falla_con_tipo_ruta_invalido() -> None:
    with pytest.raises(BalanceFisicoInvalidFileError):
        read_balance_fisico(123)  # type: ignore[arg-type]


def test_read_balance_fisico_falla_si_ruta_string_vacia() -> None:
    with pytest.raises(BalanceFisicoInvalidFileError):
        read_balance_fisico("")


def test_read_balance_fisico_falla_si_hoja_no_existe(tmp_path: Path) -> None:
    file_path = _write_balance_fisico_excel(tmp_path, sheet_name="OTRA_HOJA")

    with pytest.raises(BalanceFisicoReadError):
        read_balance_fisico(file_path)


def test_find_balance_fisico_file_encuentra_archivo_por_periodo(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "01_Balance_Físico_2605.xlsx"
    file_path.touch()

    result = find_balance_fisico_file(tmp_path, yymm="2605")

    assert result == file_path


def test_find_balance_fisico_file_acepta_periodo_int(tmp_path: Path) -> None:
    file_path = tmp_path / "01_Balance_Fisico_2605.xlsm"
    file_path.touch()

    result = find_balance_fisico_file(str(tmp_path), yymm=2605)

    assert result == file_path


def test_find_balance_fisico_file_falla_si_no_encuentra_archivo(
    tmp_path: Path,
) -> None:
    with pytest.raises(BalanceFisicoFileNotFoundError):
        find_balance_fisico_file(tmp_path, yymm="2605")


def test_find_balance_fisico_file_falla_si_hay_multiples_archivos(
    tmp_path: Path,
) -> None:
    first_file = tmp_path / "01_Balance_Físico_2605.xlsx"
    second_file = tmp_path / "02_Balance_Fisico_2605.xlsm"
    first_file.touch()
    second_file.touch()

    with pytest.raises(BalanceFisicoAmbiguousFileError):
        find_balance_fisico_file(tmp_path, yymm="2605")


def test_find_balance_fisico_file_falla_si_directorio_no_existe(
    tmp_path: Path,
) -> None:
    missing_dir = tmp_path / "inputs_no_existe"

    with pytest.raises(BalanceFisicoFileNotFoundError):
        find_balance_fisico_file(missing_dir, yymm="2605")


def test_find_balance_fisico_file_falla_si_inputs_dir_no_es_directorio(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "archivo.xlsx"
    file_path.touch()

    with pytest.raises(BalanceFisicoInvalidFileError):
        find_balance_fisico_file(file_path, yymm="2605")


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
def test_find_balance_fisico_file_falla_con_periodo_invalido(
    tmp_path: Path,
    invalid_period: object,
) -> None:
    with pytest.raises(BalanceFisicoPeriodError):
        find_balance_fisico_file(
            tmp_path,
            yymm=invalid_period,  # type: ignore[arg-type]
        )


def test_read_balance_fisico_for_period_busca_y_lee_archivo(
    tmp_path: Path,
) -> None:
    _write_balance_fisico_excel(tmp_path, filename="01_Balance_Físico_2605.xlsx")

    result = read_balance_fisico_for_period(tmp_path, yymm="2605")

    assert result[BALANCE_FISICO_LOOKUP_KEY_COLUMN].tolist() == [
        "CLAVE_A",
        "CLAVE_B",
    ]
    assert result[BALANCE_FISICO_LOOKUP_TIPO_COLUMN].tolist() == ["L", "L_D"]
