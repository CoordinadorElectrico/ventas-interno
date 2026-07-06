from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from ventas_interno.ingestion.ens_mercado_libre import (
    DuplicateEnsMercadoLibreColumnsError,
    EnsMercadoLibreAmbiguousFileError,
    EnsMercadoLibreError,
    EnsMercadoLibreFileNotFoundError,
    EnsMercadoLibreInvalidFileError,
    EnsMercadoLibreNumericConversionError,
    EnsMercadoLibrePeriodError,
    EnsMercadoLibreReadError,
    MissingEnsMercadoLibreColumnsError,
    find_ens_mercado_libre_file,
    get_ens_mercado_libre_required_columns,
    prepare_ens_mercado_libre_dataframe,
    read_ens_mercado_libre,
    read_ens_mercado_libre_for_period,
)
from ventas_interno.validation import schemas_ventas_sen as schema


def _base_ens_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.ENS_CLAVE_ANIO_MES_COLUMN: ["2605", "2605"],
            schema.ENS_BARRA_INFOTECNICA_COLUMN: ["BARRA INFO A", "BARRA INFO B"],
            schema.ENS_BARRA_F_COLUMN: ["BARRA_F_A", "BARRA_F_B"],
            schema.ENS_ID_BARRA_INFOTECNICA_COLUMN: ["1001", "1002"],
            schema.ENS_TIPO_COLUMN: ["L", "L_D"],
            schema.ENS_CLAVE_COLUMN: ["CLAVE_A", "CLAVE_B"],
            schema.ENS_RZ_SOC_CLIENTE_COLUMN: ["CLIENTE A S.A.", "CLIENTE B S.A."],
            schema.ENS_RUT_CLIENTE_COLUMN: ["11111111-1", "22222222-2"],
            schema.ENS_DISTRIBUIDORA_CONEC_COLUMN: ["DISTRIBUIDORA A", "DISTRIBUIDORA B"],
            schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN: [
                "SUMINISTRADOR A S.A.",
                "SUMINISTRADOR B S.A.",
            ],
            schema.ENS_RUT_SUMINISTRADOR_COLUMN: ["76111111-1", "76222222-2"],
            schema.ENS_MWH_COLUMN: [123.45, 678.90],
            schema.ENS_ID_CLIENTE_COLUMN: ["ID_CLIENTE_A", "ID_CLIENTE_B"],
        }
    )


def _single_ens_df(
    *,
    clave_anio_mes: object = "2605",
    barra_infotecnica: object = "BARRA INFO A",
    barra_f: object = "BARRA_F_A",
    id_barra_infotecnica: object = "1001",
    tipo: object = "L",
    clave: object = "CLAVE_A",
    rz_soc_cliente: object = "CLIENTE A S.A.",
    rut_cliente: object = "11111111-1",
    distribuidora_conec: object = "DISTRIBUIDORA A",
    rz_soc_suministrador: object = "SUMINISTRADOR A S.A.",
    rut_suministrador: object = "76111111-1",
    mwh: object = 123.45,
    id_cliente: object = "ID_CLIENTE_A",
) -> pd.DataFrame:
    return pd.DataFrame(
        {
            schema.ENS_CLAVE_ANIO_MES_COLUMN: [clave_anio_mes],
            schema.ENS_BARRA_INFOTECNICA_COLUMN: [barra_infotecnica],
            schema.ENS_BARRA_F_COLUMN: [barra_f],
            schema.ENS_ID_BARRA_INFOTECNICA_COLUMN: [id_barra_infotecnica],
            schema.ENS_TIPO_COLUMN: [tipo],
            schema.ENS_CLAVE_COLUMN: [clave],
            schema.ENS_RZ_SOC_CLIENTE_COLUMN: [rz_soc_cliente],
            schema.ENS_RUT_CLIENTE_COLUMN: [rut_cliente],
            schema.ENS_DISTRIBUIDORA_CONEC_COLUMN: [distribuidora_conec],
            schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN: [rz_soc_suministrador],
            schema.ENS_RUT_SUMINISTRADOR_COLUMN: [rut_suministrador],
            schema.ENS_MWH_COLUMN: [mwh],
            schema.ENS_ID_CLIENTE_COLUMN: [id_cliente],
        }
    )


def _write_ens_excel(
    tmp_path: Path,
    df: pd.DataFrame,
    *,
    filename: str = "01_ENS_Mercado_Libre_2605.xlsx",
    sheet_name: str = schema.ENS_MERCADO_LIBRE_SHEET_NAME,
) -> Path:
    file_path = tmp_path / filename
    df.to_excel(file_path, sheet_name=sheet_name, index=False)
    return file_path


def test_get_ens_mercado_libre_required_columns_retorna_contrato() -> None:
    actual_columns = get_ens_mercado_libre_required_columns()
    expected_columns = schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS

    assert actual_columns == expected_columns


def test_prepare_ens_dataframe_valida_contrato_y_ordena_columnas() -> None:
    df = _base_ens_df()
    df["columna_extra"] = "valor auxiliar"

    result = prepare_ens_mercado_libre_dataframe(df)

    expected_columns = (*schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS, "columna_extra")

    assert tuple(result.columns) == expected_columns
    assert len(result) == 2
    assert result["columna_extra"].tolist() == ["valor auxiliar", "valor auxiliar"]


def test_prepare_ens_dataframe_normaliza_encabezados_con_bom_y_espacios() -> None:
    df = pd.DataFrame(
        {
            "\ufeffClave Año_Mes ": ["2605"],
            " BarraInfotecnica ": ["BARRA INFO A"],
            " BarraF ": ["BARRA_F_A"],
            " IdBarraInfotecnica ": ["1001"],
            " Tipo ": ["L"],
            " Clave ": ["CLAVE_A"],
            " RzSocCliente ": ["CLIENTE A S.A."],
            " RUTCliente ": ["11111111-1"],
            " Distribuidora_Conec ": ["DISTRIBUIDORA A"],
            " RzSocSuministrador ": ["SUMINISTRADOR A S.A."],
            " RUTSuministrador ": ["76111111-1"],
            " MWh ": [123.45],
            " IdCliente ": ["ID_CLIENTE_A"],
        }
    )

    result = prepare_ens_mercado_libre_dataframe(df)

    assert tuple(result.columns) == schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
    assert result.loc[0, schema.ENS_CLAVE_ANIO_MES_COLUMN] == "2605"
    assert result.loc[0, schema.ENS_MWH_COLUMN] == pytest.approx(123.45)


def test_prepare_ens_dataframe_normaliza_textos_operacionales() -> None:
    df = _single_ens_df(
        barra_infotecnica="  BARRA INFO A  ",
        barra_f="  BARRA_F_A  ",
        tipo="  L  ",
        clave="  CLAVE_A  ",
        rz_soc_cliente="  CLIENTE A S.A.  ",
        rz_soc_suministrador="  SUMINISTRADOR A S.A.  ",
    )

    result = prepare_ens_mercado_libre_dataframe(df)

    row = result.iloc[0]

    assert row[schema.ENS_BARRA_INFOTECNICA_COLUMN] == "BARRA INFO A"
    assert row[schema.ENS_BARRA_F_COLUMN] == "BARRA_F_A"
    assert row[schema.ENS_TIPO_COLUMN] == "L"
    assert row[schema.ENS_CLAVE_COLUMN] == "CLAVE_A"
    assert row[schema.ENS_RZ_SOC_CLIENTE_COLUMN] == "CLIENTE A S.A."
    assert row[schema.ENS_RZ_SOC_SUMINISTRADOR_COLUMN] == "SUMINISTRADOR A S.A."


def test_prepare_ens_dataframe_normaliza_textos_numericos_no_mwh() -> None:
    df = _single_ens_df(
        clave_anio_mes=2605,
        id_barra_infotecnica=1001,
        rut_cliente=11111111,
        id_cliente=98765.0,
    )

    result = prepare_ens_mercado_libre_dataframe(df)

    row = result.iloc[0]

    assert row[schema.ENS_CLAVE_ANIO_MES_COLUMN] == "2605"
    assert row[schema.ENS_ID_BARRA_INFOTECNICA_COLUMN] == "1001"
    assert row[schema.ENS_RUT_CLIENTE_COLUMN] == "11111111"
    assert row[schema.ENS_ID_CLIENTE_COLUMN] == "98765"


@pytest.mark.parametrize(
    ("source_value", "expected_value"),
    [
        ("123,45", 123.45),
        ("1.234,56", 1234.56),
        ("1,234.56", 1234.56),
        (" 1234.56 ", 1234.56),
        (1234.56, 1234.56),
    ],
)
def test_prepare_ens_dataframe_convierte_mwh_formatos_operacionales(
    source_value: object,
    expected_value: float,
) -> None:
    df = _single_ens_df(mwh=source_value)

    result = prepare_ens_mercado_libre_dataframe(df)

    assert result.loc[0, schema.ENS_MWH_COLUMN] == pytest.approx(expected_value)


def test_prepare_ens_dataframe_no_muta_dataframe_original() -> None:
    df = _base_ens_df()
    original = df.copy(deep=True)

    prepare_ens_mercado_libre_dataframe(df)

    pd.testing.assert_frame_equal(df, original)


def test_prepare_ens_dataframe_retorna_vacio_con_contrato_valido() -> None:
    df = pd.DataFrame(columns=list(schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS))

    result = prepare_ens_mercado_libre_dataframe(df)

    assert result.empty
    assert tuple(result.columns) == schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS


def test_prepare_ens_dataframe_falla_si_input_no_es_dataframe() -> None:
    with pytest.raises(EnsMercadoLibreError):
        prepare_ens_mercado_libre_dataframe([])  # type: ignore[arg-type]


def test_prepare_ens_dataframe_falla_si_faltan_columnas() -> None:
    df = _base_ens_df().drop(columns=[schema.ENS_CLAVE_COLUMN])

    with pytest.raises(MissingEnsMercadoLibreColumnsError) as exc_info:
        prepare_ens_mercado_libre_dataframe(df)

    error = exc_info.value

    assert error.missing_columns == (schema.ENS_CLAVE_COLUMN,)
    assert error.required_columns == schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
    assert schema.ENS_CLAVE_COLUMN not in error.available_columns


def test_prepare_ens_dataframe_falla_con_columnas_duplicadas_post_normalizacion() -> None:
    df = _base_ens_df()
    df["\ufeffClave Año_Mes "] = "2605"

    with pytest.raises(DuplicateEnsMercadoLibreColumnsError) as exc_info:
        prepare_ens_mercado_libre_dataframe(df)

    assert exc_info.value.duplicate_columns == (schema.ENS_CLAVE_ANIO_MES_COLUMN,)


def test_prepare_ens_dataframe_falla_con_mwh_no_numerico() -> None:
    df = _single_ens_df(mwh="mwh-invalido")

    with pytest.raises(EnsMercadoLibreNumericConversionError) as exc_info:
        prepare_ens_mercado_libre_dataframe(df)

    assert exc_info.value.column == schema.ENS_MWH_COLUMN


def test_prepare_ens_dataframe_falla_con_mwh_nulo() -> None:
    df = _single_ens_df(mwh=None)

    with pytest.raises(EnsMercadoLibreNumericConversionError) as exc_info:
        prepare_ens_mercado_libre_dataframe(df)

    assert exc_info.value.column == schema.ENS_MWH_COLUMN


def test_read_ens_mercado_libre_lee_archivo_excel(tmp_path: Path) -> None:
    df = _base_ens_df()
    file_path = _write_ens_excel(tmp_path, df)

    result = read_ens_mercado_libre(file_path)

    assert len(result) == 2
    assert tuple(result.columns) == schema.ENS_MERCADO_LIBRE_REQUIRED_COLUMNS
    assert result[schema.ENS_MWH_COLUMN].tolist() == pytest.approx([123.45, 678.90])


def test_read_ens_mercado_libre_acepta_ruta_string(tmp_path: Path) -> None:
    df = _base_ens_df()
    file_path = _write_ens_excel(tmp_path, df)

    result = read_ens_mercado_libre(str(file_path))

    assert len(result) == 2
    assert result[schema.ENS_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]


def test_read_ens_mercado_libre_permite_hoja_parametrizada(tmp_path: Path) -> None:
    df = _base_ens_df()
    file_path = _write_ens_excel(tmp_path, df, sheet_name="MI_DATA")

    result = read_ens_mercado_libre(file_path, sheet_name="MI_DATA")

    assert len(result) == 2
    assert result[schema.ENS_TIPO_COLUMN].tolist() == ["L", "L_D"]


def test_read_ens_mercado_libre_falla_si_archivo_no_existe(tmp_path: Path) -> None:
    file_path = tmp_path / "no_existe.xlsx"

    with pytest.raises(EnsMercadoLibreFileNotFoundError):
        read_ens_mercado_libre(file_path)


def test_read_ens_mercado_libre_falla_si_ruta_es_directorio(tmp_path: Path) -> None:
    with pytest.raises(EnsMercadoLibreInvalidFileError):
        read_ens_mercado_libre(tmp_path)


def test_read_ens_mercado_libre_falla_con_extension_invalida(tmp_path: Path) -> None:
    file_path = tmp_path / "ENS_Mercado_Libre_2605.csv"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(EnsMercadoLibreInvalidFileError):
        read_ens_mercado_libre(file_path)


def test_read_ens_mercado_libre_falla_con_tipo_ruta_invalido() -> None:
    with pytest.raises(EnsMercadoLibreInvalidFileError):
        read_ens_mercado_libre(123)  # type: ignore[arg-type]


def test_read_ens_mercado_libre_falla_si_ruta_string_vacia() -> None:
    with pytest.raises(EnsMercadoLibreInvalidFileError):
        read_ens_mercado_libre("")


def test_read_ens_mercado_libre_falla_si_no_existe_hoja_requerida(
    tmp_path: Path,
) -> None:
    df = _base_ens_df()
    file_path = _write_ens_excel(tmp_path, df, sheet_name="OTRA_HOJA")

    with pytest.raises(EnsMercadoLibreReadError):
        read_ens_mercado_libre(file_path)


def test_find_ens_mercado_libre_file_encuentra_archivo_por_periodo(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "07_ENS_Mercado_Libre_2605.xlsx"
    file_path.write_text("contenido", encoding="utf-8")

    result = find_ens_mercado_libre_file(tmp_path, yymm="2605")

    assert result == file_path


def test_find_ens_mercado_libre_file_acepta_periodo_int(tmp_path: Path) -> None:
    file_path = tmp_path / "07_ENS_Mercado_Libre_2605.xlsx"
    file_path.write_text("contenido", encoding="utf-8")

    result = find_ens_mercado_libre_file(str(tmp_path), yymm=2605)

    assert result == file_path


def test_find_ens_mercado_libre_file_falla_si_no_encuentra_archivo(
    tmp_path: Path,
) -> None:
    with pytest.raises(EnsMercadoLibreFileNotFoundError):
        find_ens_mercado_libre_file(tmp_path, yymm="2605")


def test_find_ens_mercado_libre_file_falla_si_hay_multiples_archivos(
    tmp_path: Path,
) -> None:
    first_file = tmp_path / "01_ENS_Mercado_Libre_2605.xlsx"
    second_file = tmp_path / "02_ENS_Mercado_Libre_2605.xlsx"
    first_file.write_text("contenido 1", encoding="utf-8")
    second_file.write_text("contenido 2", encoding="utf-8")

    with pytest.raises(EnsMercadoLibreAmbiguousFileError):
        find_ens_mercado_libre_file(tmp_path, yymm="2605")


def test_find_ens_mercado_libre_file_falla_si_directorio_no_existe(
    tmp_path: Path,
) -> None:
    missing_dir = tmp_path / "inputs_no_existe"

    with pytest.raises(EnsMercadoLibreFileNotFoundError):
        find_ens_mercado_libre_file(missing_dir, yymm="2605")


def test_find_ens_mercado_libre_file_falla_si_inputs_dir_no_es_directorio(
    tmp_path: Path,
) -> None:
    file_path = tmp_path / "archivo.xlsx"
    file_path.write_text("contenido", encoding="utf-8")

    with pytest.raises(EnsMercadoLibreInvalidFileError):
        find_ens_mercado_libre_file(file_path, yymm="2605")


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
def test_find_ens_mercado_libre_file_falla_con_periodo_invalido(
    tmp_path: Path,
    invalid_period: object,
) -> None:
    with pytest.raises(EnsMercadoLibrePeriodError):
        find_ens_mercado_libre_file(tmp_path, yymm=invalid_period)  # type: ignore[arg-type]


def test_read_ens_mercado_libre_for_period_busca_y_lee_archivo(
    tmp_path: Path,
) -> None:
    df = _base_ens_df()
    _write_ens_excel(tmp_path, df, filename="07_ENS_Mercado_Libre_2605.xlsx")

    result = read_ens_mercado_libre_for_period(tmp_path, yymm="2605")

    assert len(result) == 2
    assert result[schema.ENS_CLAVE_COLUMN].tolist() == ["CLAVE_A", "CLAVE_B"]
    assert result[schema.ENS_MWH_COLUMN].tolist() == pytest.approx([123.45, 678.90])
