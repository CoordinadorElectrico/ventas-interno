"""
Pruebas unitarias para la ingesta de Balance Asignación DX.

Estas pruebas validan exclusivamente la capa de ingesta:

- Lectura de hoja "Asignación DX".
- Detección de encabezados en fila 4.
- Validación de columnas obligatorias.
- Eliminación de filas completamente vacías.
- Preservación de fila original Excel.
- Agregado de metadatos de origen y periodo.
- Errores controlados ante estructura inválida.

No se usan balances reales.
No se suben archivos Excel productivos al repositorio.
Los workbooks se generan sintéticamente en `tmp_path`.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook

from ventas_interno.ingestion.balance_asignacion_dx import (
    DEFAULT_REQUIRED_COLUMNS,
    DEFAULT_SHEET_NAME,
    AsignacionDxIngestionConfig,
    BalanceFileNotFoundError,
    BalanceSheetNotFoundError,
    InvalidPeriodError,
    RequiredColumnsMissingError,
    format_yymm,
    read_asignacion_dx,
    validate_asignacion_dx_structure,
)

HEADER_ROW = 4
FIRST_DATA_ROW = 5


def _create_balance_workbook(
    path: Path,
    *,
    sheet_name: str = DEFAULT_SHEET_NAME,
    headers: list[str] | None = None,
    data_rows: list[list[object]] | None = None,
    header_row: int = HEADER_ROW,
) -> Path:
    """
    Crea un archivo Excel sintético con estructura similar a Balance Asignación DX.

    Args:
        path:
            Ruta donde se guardará el archivo.
        sheet_name:
            Nombre de la hoja.
        headers:
            Encabezados a escribir en la fila `header_row`.
        data_rows:
            Filas de datos a escribir bajo los encabezados.
        header_row:
            Fila Excel donde se escribirán los encabezados.

    Returns:
        Ruta del archivo creado.
    """
    headers = headers or list(DEFAULT_REQUIRED_COLUMNS)
    data_rows = data_rows or []

    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = sheet_name

    for column_index, header in enumerate(headers, start=1):
        worksheet.cell(row=header_row, column=column_index, value=header)

    for row_offset, row_values in enumerate(data_rows, start=1):
        excel_row = header_row + row_offset
        for column_index, value in enumerate(row_values, start=1):
            worksheet.cell(row=excel_row, column=column_index, value=value)

    workbook.save(path)
    workbook.close()

    return path


def _valid_data_rows() -> list[list[object]]:
    """
    Retorna filas sintéticas válidas para la hoja Asignación DX.
    """
    return [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
            100_000.0,
            0.6,
            -97_000.0,
            12_345_678.0,
        ],
        [
            "BLOQUE_REGULADO_002",
            "SUMINISTRADOR B",
            200_000.0,
            0.4,
            -194_000.0,
            23_456_789.0,
        ],
    ]


def test_format_yymm_construye_periodo_correctamente() -> None:
    assert format_yymm(2026, 1) == "2601"
    assert format_yymm(2026, 5) == "2605"
    assert format_yymm(2027, 12) == "2712"


@pytest.mark.parametrize(
    ("year", "month"),
    [
        (1999, 1),
        (2101, 1),
        (2026, 0),
        (2026, 13),
    ],
)
def test_format_yymm_falla_con_periodo_invalido(year: int, month: int) -> None:
    with pytest.raises(InvalidPeriodError):
        format_yymm(year, month)


def test_read_asignacion_dx_lee_hoja_valida(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert isinstance(result, pd.DataFrame)
    assert len(result) == 2

    expected_columns = [
        "Bloque Regulado",
        "Suministrador",
        "kWh Punto Suministro 1",
        "%",
        "Físico [KWh]",
        "Monetario [$]",
        "source_file",
        "source_path",
        "source_sheet",
        "source_row",
        "year",
        "month",
        "yymm",
    ]

    assert list(result.columns) == expected_columns

    assert result.loc[0, "Bloque Regulado"] == "BLOQUE_REGULADO_001"
    assert result.loc[0, "Suministrador"] == "SUMINISTRADOR A"
    assert result.loc[0, "kWh Punto Suministro 1"] == 100_000.0
    assert result.loc[0, "%"] == 0.6
    assert result.loc[0, "Físico [KWh]"] == -97_000.0
    assert result.loc[0, "Monetario [$]"] == 12_345_678.0

    assert result.loc[1, "Bloque Regulado"] == "BLOQUE_REGULADO_002"
    assert result.loc[1, "Suministrador"] == "SUMINISTRADOR B"
    assert result.loc[1, "kWh Punto Suministro 1"] == 200_000.0
    assert result.loc[1, "%"] == 0.4
    assert result.loc[1, "Físico [KWh]"] == -194_000.0
    assert result.loc[1, "Monetario [$]"] == 23_456_789.0


def test_read_asignacion_dx_agrega_metadatos_de_origen_y_periodo(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert set(result["source_file"]) == {"Balance_2605D.xlsm"}
    assert set(result["source_sheet"]) == {DEFAULT_SHEET_NAME}
    assert set(result["year"]) == {2026}
    assert set(result["month"]) == {5}
    assert set(result["yymm"]) == {"2605"}

    source_paths = result["source_path"].unique()
    assert len(source_paths) == 1
    assert Path(source_paths[0]).name == "Balance_2605D.xlsm"
    assert Path(source_paths[0]).is_absolute()


def test_read_asignacion_dx_preserva_source_row_excel_original(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert result["source_row"].tolist() == [5, 6]


def test_read_asignacion_dx_ignora_filas_completamente_vacias(tmp_path: Path) -> None:
    data_rows = [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
            100_000.0,
            0.6,
            -97_000.0,
            12_345_678.0,
        ],
        [None, None, None, None, None, None],
        ["", "   ", None, None, None, None],
        [
            "BLOQUE_REGULADO_002",
            "SUMINISTRADOR B",
            200_000.0,
            0.4,
            -194_000.0,
            23_456_789.0,
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=data_rows,
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert len(result) == 2
    assert result["Bloque Regulado"].tolist() == [
        "BLOQUE_REGULADO_001",
        "BLOQUE_REGULADO_002",
    ]

    # La fila fuente conserva la posición real en Excel, aunque se descarten vacías.
    assert result["source_row"].tolist() == [5, 8]


def test_read_asignacion_dx_no_descarta_fila_con_ceros_validos(tmp_path: Path) -> None:
    data_rows = [
        ["BLOQUE_REGULADO_001", "SUMINISTRADOR A", 0, 0, 0, 0],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=data_rows,
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert len(result) == 1
    assert result.loc[0, "kWh Punto Suministro 1"] == 0
    assert result.loc[0, "Físico [KWh]"] == 0
    assert result.loc[0, "Monetario [$]"] == 0


def test_read_asignacion_dx_falla_si_archivo_no_existe(tmp_path: Path) -> None:
    missing_path = tmp_path / "Balance_2605D.xlsm"

    with pytest.raises(BalanceFileNotFoundError, match="No existe el archivo Balance"):
        read_asignacion_dx(missing_path, year=2026, month=5)


def test_read_asignacion_dx_falla_si_ruta_no_es_archivo(tmp_path: Path) -> None:
    directory_path = tmp_path / "Balance_2605D.xlsm"
    directory_path.mkdir()

    with pytest.raises(BalanceFileNotFoundError, match="no corresponde a un archivo"):
        read_asignacion_dx(directory_path, year=2026, month=5)


def test_read_asignacion_dx_falla_si_no_existe_hoja_asignacion_dx(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        sheet_name="Otra Hoja",
        data_rows=_valid_data_rows(),
    )

    with pytest.raises(BalanceSheetNotFoundError, match="No existe la hoja requerida"):
        read_asignacion_dx(balance_path, year=2026, month=5)


def test_read_asignacion_dx_falla_si_falta_columna_obligatoria(tmp_path: Path) -> None:
    headers = [
        "Bloque Regulado",
        "Suministrador",
        "kWh Punto Suministro 1",
        "%",
        "Físico [KWh]",
        # Falta "Monetario [$]"
    ]

    data_rows = [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
            100_000.0,
            0.6,
            -97_000.0,
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        headers=headers,
        data_rows=data_rows,
    )

    with pytest.raises(RequiredColumnsMissingError, match=r"Monetario \[\$\]"):
        read_asignacion_dx(balance_path, year=2026, month=5)


def test_read_asignacion_dx_falla_si_faltan_varias_columnas_obligatorias(
    tmp_path: Path,
) -> None:
    headers = [
        "Bloque Regulado",
        "Suministrador",
    ]

    data_rows = [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        headers=headers,
        data_rows=data_rows,
    )

    with pytest.raises(RequiredColumnsMissingError) as exc_info:
        read_asignacion_dx(balance_path, year=2026, month=5)

    message = str(exc_info.value)

    assert "kWh Punto Suministro 1" in message
    assert "%" in message
    assert "Físico [KWh]" in message
    assert "Monetario [$]" in message


def test_read_asignacion_dx_tolera_bom_espacios_y_acentos_en_encabezados(
    tmp_path: Path,
) -> None:
    headers = [
        "\ufeff  Bloque   Regulado  ",
        " SUMINISTRADOR ",
        "kWh   Punto   Suministro   1",
        "%",
        "Fisico [KWh]",
        "Monetario [$]",
    ]

    data_rows = [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
            100_000.0,
            0.6,
            -97_000.0,
            12_345_678.0,
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        headers=headers,
        data_rows=data_rows,
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert len(result) == 1
    assert result.loc[0, "Bloque Regulado"] == "BLOQUE_REGULADO_001"
    assert result.loc[0, "Físico [KWh]"] == -97_000.0


def test_read_asignacion_dx_respeta_configuracion_personalizada(tmp_path: Path) -> None:
    custom_sheet = "Asignacion_DX_Custom"
    custom_header_row = 6

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        sheet_name=custom_sheet,
        header_row=custom_header_row,
        data_rows=_valid_data_rows(),
    )

    config = AsignacionDxIngestionConfig(
        sheet_name=custom_sheet,
        header_row=custom_header_row,
        required_columns=DEFAULT_REQUIRED_COLUMNS,
        preserve_source_row=True,
    )

    result = read_asignacion_dx(
        balance_path,
        year=2026,
        month=5,
        config=config,
    )

    assert len(result) == 2
    assert result["source_sheet"].tolist() == [custom_sheet, custom_sheet]
    assert result["source_row"].tolist() == [7, 8]


def test_read_asignacion_dx_puede_no_preservar_source_row(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    config = AsignacionDxIngestionConfig(preserve_source_row=False)

    result = read_asignacion_dx(
        balance_path,
        year=2026,
        month=5,
        config=config,
    )

    assert "source_row" not in result.columns
    assert len(result) == 2


def test_read_asignacion_dx_falla_con_mes_invalido(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    with pytest.raises(InvalidPeriodError, match="Mes inválido"):
        read_asignacion_dx(balance_path, year=2026, month=13)


def test_read_asignacion_dx_falla_con_anio_invalido(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    with pytest.raises(InvalidPeriodError, match="Año fuera de rango"):
        read_asignacion_dx(balance_path, year=1999, month=5)


def test_validate_asignacion_dx_structure_no_retorna_datos_si_estructura_es_valida(
    tmp_path: Path,
) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=_valid_data_rows(),
    )

    result = validate_asignacion_dx_structure(balance_path)

    assert result is None


def test_validate_asignacion_dx_structure_falla_si_falta_hoja(tmp_path: Path) -> None:
    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        sheet_name="Hoja Incorrecta",
        data_rows=_valid_data_rows(),
    )

    with pytest.raises(BalanceSheetNotFoundError):
        validate_asignacion_dx_structure(balance_path)


def test_validate_asignacion_dx_structure_falla_si_falta_columna(tmp_path: Path) -> None:
    headers = [
        "Bloque Regulado",
        "Suministrador",
        "kWh Punto Suministro 1",
        "%",
        "Físico [KWh]",
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        headers=headers,
        data_rows=[
            [
                "BLOQUE_REGULADO_001",
                "SUMINISTRADOR A",
                100_000.0,
                0.6,
                -97_000.0,
            ],
        ],
    )

    with pytest.raises(RequiredColumnsMissingError):
        validate_asignacion_dx_structure(balance_path)


def test_read_asignacion_dx_no_modifica_valores_crudos_de_texto(tmp_path: Path) -> None:
    data_rows = [
        [
            "  BLOQUE_REGULADO_001  ",
            "  SUMINISTRADOR A  ",
            100_000.0,
            0.6,
            -97_000.0,
            12_345_678.0,
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=data_rows,
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert result.loc[0, "Bloque Regulado"] == "  BLOQUE_REGULADO_001  "
    assert result.loc[0, "Suministrador"] == "  SUMINISTRADOR A  "


def test_read_asignacion_dx_no_normaliza_tipos_numericos_en_ingesta(
    tmp_path: Path,
) -> None:
    data_rows = [
        [
            "BLOQUE_REGULADO_001",
            "SUMINISTRADOR A",
            "100000",
            "0.6",
            "-97000",
            "12345678",
        ],
    ]

    balance_path = _create_balance_workbook(
        tmp_path / "Balance_2605D.xlsm",
        data_rows=data_rows,
    )

    result = read_asignacion_dx(balance_path, year=2026, month=5)

    assert result.loc[0, "kWh Punto Suministro 1"] == "100000"
    assert result.loc[0, "%"] == "0.6"
    assert result.loc[0, "Físico [KWh]"] == "-97000"
    assert result.loc[0, "Monetario [$]"] == "12345678"
