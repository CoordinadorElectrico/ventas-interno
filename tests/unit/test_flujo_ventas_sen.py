from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import pytest

from ventas_interno.pipelines import flujo_ventas_sen as pipeline
from ventas_interno.pipelines.flujo_ventas_sen import (
    VentasSenPipelineConfigError,
    VentasSenPipelineDataError,
    VentasSenPipelineDuplicateMonthError,
    load_ventas_sen_pipeline_config,
    resolve_month_range,
    run_ventas_sen_pipeline,
)
from ventas_interno.validation import schemas_ventas_sen as schema

SEN_RETIRO_BALANCES_ORIGINAL_COLUMN = getattr(
    schema,
    "SEN_RETIRO_BALANCES_ORIGINAL_COLUMN",
    "RECONOCE EL RETIRO EN BALANCES DE TRANSFERENCIAS_O",
)
SEN_CLIENTE_SUMINISTRADO_POR_ORIGINAL_COLUMN = getattr(
    schema,
    "SEN_CLIENTE_SUMINISTRADO_POR_ORIGINAL_COLUMN",
    "CLIENTE SUMINISTRADO POR_O",
)
SEN_CLIENTE_SUMINISTRADO_POR_COLUMN = getattr(
    schema,
    "SEN_CLIENTE_SUMINISTRADO_POR_COLUMN",
    "CLIENTE SUMINISTRADO POR",
)
SEN_RUTCLIENTE_COLUMN = getattr(schema, "SEN_RUTCLIENTE_COLUMN", "RUTCLIENTE")
SEN_RUTCLIENTE_PUNTO_CONEXION_COLUMN = getattr(
    schema,
    "SEN_RUTCLIENTE_PUNTO_CONEXION_COLUMN",
    "RUTCLIENTEPUNTO DE CONEXIÓN",
)

_DICTIONARY_BLOCK_SUMINISTRADOR = "SUMINISTRADOR"
_DICTIONARY_BLOCK_CLIENTES = "CLIENTES"
_DICTIONARY_BLOCK_RETIRO_CERO = "RETIRO_CERO"


_MONTH_INPUT_FILES: dict[int, dict[str, str]] = {
    1: {
        "ens_mercado_libre": "07_ENS_Mercado_Libre_2601.xlsx",
        "tablas_conversion": "01_Tablas_conversión_2601.xlsm",
        "balance_fisico": "Balance_2601D.xlsm",
        "formato_clientes_contratos_dx": "Formato_Clientes_Contratos_Dx_2601.xlsx",
    },
    2: {
        "ens_mercado_libre": "07_ENS_Mercado_Libre_2602.xlsx",
        "tablas_conversion": "01_Tablas_conversión_2602.xlsm",
        "balance_fisico": "Balance_2602D.xlsm",
        "formato_clientes_contratos_dx": "Formato_Clientes_Contratos_Dx_2602.xlsx",
    },
    3: {
        "ens_mercado_libre": "07_ENS_Mercado_Libre_2603.xlsx",
        "tablas_conversion": "01_Tablas_conversión_2602 (version 2).xlsm",
        "balance_fisico": "Balance_2603D.xlsm",
        "formato_clientes_contratos_dx": "Formato_Clientes_Contratos_Dx_2603.xlsx",
    },
    4: {
        "ens_mercado_libre": "07_ENS_Mercado_Libre_2604.xlsx",
        "tablas_conversion": "01_Tablas_conversión_2603.xlsm",
        "balance_fisico": "Balance_2604_R01D.xlsm",
        "formato_clientes_contratos_dx": "Formato_Clientes_Contratos_Dx_2604.xlsx",
    },
    5: {
        "ens_mercado_libre": "07_ENS_Mercado_Libre_2605.xlsx",
        "tablas_conversion": "01_Tablas_conversión_2605.xlsm",
        "balance_fisico": "Balance_2605D.xlsm",
        "formato_clientes_contratos_dx": "Formato_Clientes_Contratos_Dx_2605.xlsx",
    },
}


def _as_toml_path(path: Path) -> str:
    return path.as_posix()


def _touch_file(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"")
    return path


def _write_dictionary_files(tmp_path: Path) -> dict[str, Path]:
    diccionarios_dir = tmp_path / "inputs" / "diccionarios"
    diccionarios_dir.mkdir(parents=True, exist_ok=True)

    entidades_path = diccionarios_dir / "ventas_sen_entidades.csv"
    clientes_path = diccionarios_dir / "ventas_sen_clientes.csv"
    retiro_cero_path = diccionarios_dir / "ventas_sen_retiro_cero.txt"

    entidades_path.write_text(
        "\n".join(
            [
                "origen;homologado",
                "GENERADOR TEST S.A.;GENERADOR HOMOLOGADO S.A.",
                "GENERADOR FEBRERO S.A.;GENERADOR FEBRERO HOMOLOGADO S.A.",
                "GENERADOR LIBRE S.A.;GENERADOR LIBRE HOMOLOGADO S.A.",
            ]
        ),
        encoding="utf-8-sig",
    )
    clientes_path.write_text(
        "\n".join(
            [
                "cliente2;cliente",
                "SUM_ENERO;CLIENTE ENERO",
                "SUM_FEBRERO;CLIENTE FEBRERO",
                "SUM_FEBRERO_NUEVO;CLIENTE FEBRERO NUEVO",
                "SUM_MARZO;CLIENTE MARZO",
                "SUM_RETIRO_CERO;CLIENTE CERO",
            ]
        ),
        encoding="utf-8-sig",
    )
    retiro_cero_path.write_text("SUM_RETIRO_CERO\n", encoding="utf-8-sig")

    return {
        "dir": diccionarios_dir,
        "entidades": entidades_path,
        "clientes": clientes_path,
        "retiro_cero": retiro_cero_path,
    }


def _write_month_input_files(
    tmp_path: Path,
    *,
    year: int,
    month: int,
) -> dict[str, Path]:
    input_dir = tmp_path / "inputs" / str(year) / f"{month:02d}"
    input_dir.mkdir(parents=True, exist_ok=True)

    file_names = _MONTH_INPUT_FILES[month]

    return {key: _touch_file(input_dir / file_name) for key, file_name in file_names.items()}


def _write_run_config(
    tmp_path: Path,
    *,
    year: int = 2026,
    enabled_months: tuple[int, ...] = (1,),
    pending_months: tuple[int, ...] = (),
    output_path: Path | None = None,
) -> Path:
    inputs_dir = tmp_path / "inputs" / str(year)
    outputs_dir = tmp_path / "outputs" / str(year)
    outputs_dir.mkdir(parents=True, exist_ok=True)

    ventas_reguladas_path = outputs_dir / f"ventas_reguladas_{year}.xlsx"
    _touch_file(ventas_reguladas_path)

    dictionary_paths = _write_dictionary_files(tmp_path)

    for current_month in enabled_months:
        _write_month_input_files(tmp_path, year=year, month=current_month)

    resolved_output_path = output_path or outputs_dir / f"Ventas_SEN_{year}.xlsx"

    lines: list[str] = [
        "[run]",
        f"year = {year}",
        'name = "ventas_sen_test"',
        "",
        "[paths]",
        f'inputs_dir = "{_as_toml_path(inputs_dir)}"',
        f'outputs_dir = "{_as_toml_path(outputs_dir)}"',
        f'ventas_reguladas_path = "{_as_toml_path(ventas_reguladas_path)}"',
        f'output_path = "{_as_toml_path(resolved_output_path)}"',
        f'diccionarios_dir = "{_as_toml_path(dictionary_paths["dir"])}"',
        "",
        "[options]",
        "include_summaries = true",
        "write_alertas = true",
        "write_diccionario = true",
        "strict_missing_inputs = true",
        "warn_filename_month_mismatch = true",
        "",
        "[diccionario]",
        'mode = "files"',
        'encoding = "utf-8-sig"',
        'delimiter = ";"',
        f'entidades_path = "{_as_toml_path(dictionary_paths["entidades"])}"',
        f'clientes_path = "{_as_toml_path(dictionary_paths["clientes"])}"',
        f'retiro_cero_path = "{_as_toml_path(dictionary_paths["retiro_cero"])}"',
        'entidades_origen_column = "origen"',
        'entidades_homologado_column = "homologado"',
        'clientes_cliente2_column = "cliente2"',
        'clientes_cliente_column = "cliente"',
        "",
    ]

    months_to_write = tuple(sorted(set(enabled_months) | set(pending_months)))

    for current_month in months_to_write:
        enabled = current_month in enabled_months
        status = "ready" if enabled else "pending_inputs"
        yymm = f"{year % 100:02d}{current_month:02d}"
        input_dir = inputs_dir / f"{current_month:02d}"

        file_names = _MONTH_INPUT_FILES.get(
            current_month,
            {
                "ens_mercado_libre": "",
                "tablas_conversion": "",
                "balance_fisico": "",
                "formato_clientes_contratos_dx": "",
            },
        )
        if not enabled:
            file_names = {
                "ens_mercado_libre": "",
                "tablas_conversion": "",
                "balance_fisico": "",
                "formato_clientes_contratos_dx": "",
            }

        lines.extend(
            [
                f"[months.{current_month}]",
                f"enabled = {str(enabled).lower()}",
                f'status = "{status}"',
                f"year = {year}",
                f"month = {current_month}",
                f'yymm = "{yymm}"',
                f'input_dir = "{_as_toml_path(input_dir)}"',
                f'ens_mercado_libre = "{file_names["ens_mercado_libre"]}"',
                f'tablas_conversion = "{file_names["tablas_conversion"]}"',
                f'balance_fisico = "{file_names["balance_fisico"]}"',
                (
                    "formato_clientes_contratos_dx = "
                    f'"{file_names["formato_clientes_contratos_dx"]}"'
                ),
                "",
            ]
        )

    config_path = tmp_path / "ventas_sen_2026.local.toml"
    config_path.write_text("\n".join(lines), encoding="utf-8")

    return config_path


def _ventas_sen_row(
    *,
    year: object = 2026,
    month: object = 1,
    cliente2: object = "SUM_ENERO",
    retiro_balances_o: object = "GENERADOR TEST S.A.",
    cliente_suministrado_por_o: object = "",
    tipo: object = schema.TIPO_REGULADO,
    energia2: object = 100.0,
    retiro: object = 100.0,
    clave: object = "",
    rutcliente: object = "",
    punto_conexion: object = "",
    id_pc: object = "",
) -> dict[str, object]:
    return {
        schema.SEN_YEAR_COLUMN: year,
        schema.SEN_MONTH_COLUMN: month,
        SEN_RETIRO_BALANCES_ORIGINAL_COLUMN: retiro_balances_o,
        SEN_CLIENTE_SUMINISTRADO_POR_ORIGINAL_COLUMN: cliente_suministrado_por_o,
        schema.SEN_CLIENTE2_COLUMN: cliente2,
        SEN_RUTCLIENTE_COLUMN: rutcliente,
        schema.SEN_TIPO_COLUMN: tipo,
        schema.SEN_REGION_COLUMN: "",
        schema.SEN_SECTOR_COLUMN: "",
        schema.SEN_SUBSECTOR_COLUMN: "",
        schema.SEN_PUNTO_CONEXION_COLUMN: punto_conexion,
        schema.SEN_ENERGIA2_COLUMN: energia2,
        schema.SEN_RETIRO_BALANCES_COLUMN: "",
        SEN_CLIENTE_SUMINISTRADO_POR_COLUMN: "",
        SEN_RUTCLIENTE_PUNTO_CONEXION_COLUMN: "",
        schema.SEN_CLIENTE_COLUMN: "",
        schema.SEN_RETIRO_COLUMN: retiro,
        schema.SEN_CLAVE_COLUMN: clave,
        schema.SEN_ID_PC_COLUMN: id_pc,
    }


def _ventas_sen_df(*rows: dict[str, object]) -> pd.DataFrame:
    return (
        pd.DataFrame(list(rows))
        .reindex(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))
        .astype(object)
    )


def _empty_ventas_sen_df() -> pd.DataFrame:
    return pd.DataFrame(columns=list(schema.VENTAS_SEN_DATA_COLUMNS))


def _patch_pipeline_sources(
    monkeypatch: pytest.MonkeyPatch,
    *,
    rows_by_month: dict[int, list[dict[str, object]]],
    used_manifests: list[dict[str, Any]] | None = None,
) -> None:
    def fake_read_ventas_reguladas_source(file_path: Path) -> pd.DataFrame:
        assert file_path.name.startswith("ventas_reguladas_")
        return pd.DataFrame({"source": ["mocked"]})

    def fake_build_regulated_month_dataframe(
        *,
        regulated_source_df: pd.DataFrame,
        year: int,
        month: int,
    ) -> pd.DataFrame:
        assert not regulated_source_df.empty
        rows = rows_by_month.get(month, [])
        return _ventas_sen_df(*rows)

    def fake_build_free_month_dataframe(
        *,
        manifest: pipeline.VentasSenMonthInputManifest,
    ) -> pd.DataFrame:
        if used_manifests is not None:
            used_manifests.append(
                {
                    "month": manifest.month,
                    "yymm": manifest.yymm,
                    "ens_mercado_libre": manifest.ens_mercado_libre_file.name,
                    "tablas_conversion": manifest.tablas_conversion_file.name,
                    "balance_fisico": manifest.balance_fisico_file.name,
                    "formato_clientes_contratos_dx": (
                        manifest.formato_clientes_contratos_dx_file.name
                    ),
                }
            )

        return _empty_ventas_sen_df()

    monkeypatch.setattr(
        pipeline,
        "_read_ventas_reguladas_source",
        fake_read_ventas_reguladas_source,
    )
    monkeypatch.setattr(
        pipeline,
        "_build_regulated_month_dataframe",
        fake_build_regulated_month_dataframe,
    )
    monkeypatch.setattr(
        pipeline,
        "_build_free_month_dataframe",
        fake_build_free_month_dataframe,
    )


def _read_output_data(output_path: Path) -> pd.DataFrame:
    return pd.read_excel(
        output_path,
        sheet_name=schema.VENTAS_SEN_DATA_SHEET_NAME,
        dtype=object,
    )


def test_load_config_resuelve_manifiesto_mensual_y_diccionarios(
    tmp_path: Path,
) -> None:
    config_path = _write_run_config(
        tmp_path,
        enabled_months=(1, 2, 3, 4, 5),
        pending_months=(6,),
    )

    config = load_ventas_sen_pipeline_config(config_path)

    assert config.year == 2026
    assert config.inputs_dir == tmp_path / "inputs" / "2026"
    assert config.outputs_dir == tmp_path / "outputs" / "2026"
    assert config.output_file == tmp_path / "outputs" / "2026" / "Ventas_SEN_2026.xlsx"
    assert config.ventas_reguladas_file.name == "ventas_reguladas_2026.xlsx"

    assert set(config.monthly_manifests) == {1, 2, 3, 4, 5, 6}
    assert config.monthly_manifests[1].enabled is True
    assert config.monthly_manifests[6].enabled is False
    assert config.monthly_manifests[6].status == "pending_inputs"

    assert (
        config.monthly_manifests[3].tablas_conversion_file.name
        == "01_Tablas_conversión_2602 (version 2).xlsm"
    )
    assert config.monthly_manifests[4].balance_fisico_file.name == "Balance_2604_R01D.xlsm"

    dictionary_df = config.dictionary_publication_df

    assert not dictionary_df.empty
    assert set(dictionary_df["bloque"]) == {
        _DICTIONARY_BLOCK_SUMINISTRADOR,
        _DICTIONARY_BLOCK_CLIENTES,
        _DICTIONARY_BLOCK_RETIRO_CERO,
    }
    assert "GENERADOR TEST S.A." in dictionary_df["origen"].tolist()
    assert "SUM_RETIRO_CERO" in dictionary_df["cliente2"].tolist()


@pytest.mark.parametrize(
    ("kwargs", "expected"),
    [
        ({"month": 2}, (2,)),
        ({"from_month": 1, "to_month": 3}, (1, 2, 3)),
        ({"from_month": 4}, (4,)),
        ({}, (1,)),
    ],
)
def test_resolve_month_range_resuelve_casos_validos(
    kwargs: dict[str, int],
    expected: tuple[int, ...],
) -> None:
    assert resolve_month_range(**kwargs) == expected


@pytest.mark.parametrize(
    "kwargs",
    [
        {"month": 0},
        {"month": 13},
        {"month": True},
        {"from_month": 3, "to_month": 2},
        {"month": 1, "from_month": 1},
        {"month": 1, "to_month": 1},
    ],
)
def test_resolve_month_range_falla_con_casos_invalidos(
    kwargs: dict[str, object],
) -> None:
    with pytest.raises(VentasSenPipelineConfigError):
        resolve_month_range(**kwargs)  # type: ignore[arg-type]


def test_run_ventas_sen_pipeline_usa_nombre_exacto_del_manifiesto(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(3,))
    output_path = tmp_path / "outputs" / "2026" / "Ventas_SEN_2026.xlsx"
    used_manifests: list[dict[str, Any]] = []

    _patch_pipeline_sources(
        monkeypatch,
        rows_by_month={
            3: [
                _ventas_sen_row(
                    month=3,
                    cliente2="SUM_MARZO",
                    energia2=300.0,
                    retiro=300.0,
                )
            ]
        },
        used_manifests=used_manifests,
    )

    result = run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=3,
        rebuild=True,
        debug=True,
    )

    output_df = _read_output_data(output_path)

    assert result.year == 2026
    assert result.months == (3,)
    assert result.total_rows == 1
    assert output_df[schema.SEN_MONTH_COLUMN].astype(int).tolist() == [3]

    assert used_manifests == [
        {
            "month": 3,
            "yymm": "2603",
            "ens_mercado_libre": "07_ENS_Mercado_Libre_2603.xlsx",
            "tablas_conversion": "01_Tablas_conversión_2602 (version 2).xlsm",
            "balance_fisico": "Balance_2603D.xlsm",
            "formato_clientes_contratos_dx": ("Formato_Clientes_Contratos_Dx_2603.xlsx"),
        }
    ]


def test_run_ventas_sen_pipeline_aplica_diccionarios_y_retiro_cero(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1,))
    output_path = tmp_path / "outputs" / "2026" / "Ventas_SEN_2026.xlsx"

    _patch_pipeline_sources(
        monkeypatch,
        rows_by_month={
            1: [
                _ventas_sen_row(
                    month=1,
                    cliente2="SUM_RETIRO_CERO",
                    retiro_balances_o="GENERADOR TEST S.A.",
                    cliente_suministrado_por_o="",
                    energia2=123.45,
                    retiro=123.45,
                )
            ]
        },
    )

    result = run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=1,
        rebuild=True,
    )

    output_df = _read_output_data(output_path)

    assert result.months == (1,)
    assert result.total_rows == 1
    assert output_df.loc[0, schema.SEN_RETIRO_BALANCES_COLUMN] == ("GENERADOR HOMOLOGADO S.A.")
    assert output_df.loc[0, SEN_CLIENTE_SUMINISTRADO_POR_COLUMN] == ("GENERADOR HOMOLOGADO S.A.")
    assert output_df.loc[0, schema.SEN_CLIENTE_COLUMN] == "CLIENTE CERO"
    assert float(output_df.loc[0, schema.SEN_RETIRO_COLUMN]) == pytest.approx(0.0)


def test_run_ventas_sen_pipeline_incremental_agrega_mes_nuevo(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1, 2))
    output_path = tmp_path / "outputs" / "2026" / "Ventas_SEN_2026.xlsx"

    rows_by_month = {
        1: [
            _ventas_sen_row(
                month=1,
                cliente2="SUM_ENERO",
                energia2=100.0,
                retiro=100.0,
            )
        ],
        2: [
            _ventas_sen_row(
                month=2,
                cliente2="SUM_FEBRERO",
                retiro_balances_o="GENERADOR FEBRERO S.A.",
                energia2=200.0,
                retiro=200.0,
            )
        ],
    }

    _patch_pipeline_sources(monkeypatch, rows_by_month=rows_by_month)

    run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=1,
        rebuild=True,
    )
    run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=2,
        rebuild=False,
    )

    output_df = _read_output_data(output_path)

    assert output_df[schema.SEN_MONTH_COLUMN].astype(int).tolist() == [1, 2]
    assert output_df[schema.SEN_CLIENTE2_COLUMN].tolist() == [
        "SUM_ENERO",
        "SUM_FEBRERO",
    ]


def test_run_ventas_sen_pipeline_falla_si_mes_ya_existe_sin_rebuild(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(2,))

    rows_by_month = {
        2: [
            _ventas_sen_row(
                month=2,
                cliente2="SUM_FEBRERO",
                retiro_balances_o="GENERADOR FEBRERO S.A.",
                energia2=200.0,
                retiro=200.0,
            )
        ]
    }

    _patch_pipeline_sources(monkeypatch, rows_by_month=rows_by_month)

    run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=2,
        rebuild=True,
    )

    with pytest.raises(VentasSenPipelineDuplicateMonthError):
        run_ventas_sen_pipeline(
            run_config_path=config_path,
            month=2,
            rebuild=False,
        )


def test_run_ventas_sen_pipeline_reemplaza_mes_existente_con_rebuild(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(2,))
    output_path = tmp_path / "outputs" / "2026" / "Ventas_SEN_2026.xlsx"

    rows_by_month = {
        2: [
            _ventas_sen_row(
                month=2,
                cliente2="SUM_FEBRERO",
                retiro_balances_o="GENERADOR FEBRERO S.A.",
                energia2=200.0,
                retiro=200.0,
            )
        ]
    }

    _patch_pipeline_sources(monkeypatch, rows_by_month=rows_by_month)

    run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=2,
        rebuild=True,
    )

    rows_by_month[2] = [
        _ventas_sen_row(
            month=2,
            cliente2="SUM_FEBRERO_NUEVO",
            retiro_balances_o="GENERADOR FEBRERO S.A.",
            energia2=300.0,
            retiro=300.0,
        )
    ]

    run_ventas_sen_pipeline(
        run_config_path=config_path,
        month=2,
        rebuild=True,
    )

    output_df = _read_output_data(output_path)

    assert output_df[schema.SEN_MONTH_COLUMN].astype(int).tolist() == [2]
    assert output_df[schema.SEN_CLIENTE2_COLUMN].tolist() == ["SUM_FEBRERO_NUEVO"]
    assert output_df[schema.SEN_CLIENTE_COLUMN].tolist() == ["CLIENTE FEBRERO NUEVO"]
    assert output_df[schema.SEN_ENERGIA2_COLUMN].astype(float).tolist() == pytest.approx([300.0])


def test_run_ventas_sen_pipeline_falla_si_mes_no_esta_habilitado(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(
        tmp_path,
        enabled_months=(1,),
        pending_months=(6,),
    )

    _patch_pipeline_sources(
        monkeypatch,
        rows_by_month={
            6: [
                _ventas_sen_row(
                    month=6,
                    cliente2="SUM_JUNIO",
                    energia2=600.0,
                    retiro=600.0,
                )
            ]
        },
    )

    with pytest.raises(VentasSenPipelineConfigError):
        run_ventas_sen_pipeline(
            run_config_path=config_path,
            month=6,
            rebuild=True,
        )


def test_run_ventas_sen_pipeline_falla_si_falta_archivo_del_manifiesto(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1,))

    missing_file = tmp_path / "inputs" / "2026" / "01" / _MONTH_INPUT_FILES[1]["ens_mercado_libre"]
    missing_file.unlink()

    _patch_pipeline_sources(
        monkeypatch,
        rows_by_month={
            1: [
                _ventas_sen_row(
                    month=1,
                    cliente2="SUM_ENERO",
                    energia2=100.0,
                    retiro=100.0,
                )
            ]
        },
    )

    with pytest.raises(VentasSenPipelineConfigError):
        run_ventas_sen_pipeline(
            run_config_path=config_path,
            month=1,
            rebuild=True,
        )


def test_load_config_falla_si_falta_diccionario_clientes(tmp_path: Path) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1,))
    clientes_path = tmp_path / "inputs" / "diccionarios" / "ventas_sen_clientes.csv"
    clientes_path.unlink()

    with pytest.raises(VentasSenPipelineConfigError):
        load_ventas_sen_pipeline_config(config_path)


def test_run_ventas_sen_pipeline_falla_si_mes_queda_sin_data(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1,))

    _patch_pipeline_sources(monkeypatch, rows_by_month={1: []})

    with pytest.raises(VentasSenPipelineDataError):
        run_ventas_sen_pipeline(
            run_config_path=config_path,
            month=1,
            rebuild=True,
        )


def test_load_config_falla_con_run_config_inexistente(tmp_path: Path) -> None:
    missing_config_path = tmp_path / "no_existe.local.toml"

    with pytest.raises(VentasSenPipelineConfigError):
        load_ventas_sen_pipeline_config(missing_config_path)


def test_load_config_falla_con_anio_fuera_de_rango(tmp_path: Path) -> None:
    config_path = _write_run_config(tmp_path, year=1999, enabled_months=(1,))

    with pytest.raises(VentasSenPipelineConfigError):
        load_ventas_sen_pipeline_config(config_path)


def test_load_config_falla_con_option_no_booleana(tmp_path: Path) -> None:
    config_path = _write_run_config(tmp_path, enabled_months=(1,))
    raw_config = config_path.read_text(encoding="utf-8")
    raw_config = raw_config.replace(
        "include_summaries = true",
        'include_summaries = "si"',
    )
    config_path.write_text(raw_config, encoding="utf-8")

    with pytest.raises(VentasSenPipelineConfigError):
        load_ventas_sen_pipeline_config(config_path)
