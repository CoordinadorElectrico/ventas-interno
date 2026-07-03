from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from ventas_interno.pipelines.flujo_regulados import (
    FlujoReguladosError,
    build_regulados_v01_from_staging,
    run_flujo_regulados_mes_v01,
)


@dataclass(frozen=True)
class FakeHomologationConfig:
    empresa_by_bloque_regulado: dict[str, str]
    grupo_by_bloque_regulado: dict[str, str]
    suministrador_by_origen: dict[str, str]
    strict: bool = True


@dataclass(frozen=True)
class FakeVentarConfig:
    mataquito_empresa: str = "MATAQUITO"
    empresa_cero: str = "0"


def test_build_regulados_v01_from_staging_integra_homologacion_y_ventar() -> None:
    stg_regulados = _stg_regulados_base()

    result = build_regulados_v01_from_staging(
        stg_regulados,
        homologation_config=_homologation_config_base(),
        ventar_config=FakeVentarConfig(),
        homologate_regulados_fn=_fake_homologate_regulados,
        calculate_ventar_fn=_fake_calculate_ventar,
    )

    assert len(result) == 3

    assert result.loc[0, "empresa"] == "CEC"
    assert result.loc[0, "grupo_empresas"] == "OTRO"
    assert result.loc[0, "suministrador"] == "ACCIONA ENERGÍA CHILE HOLDINGS S.A."
    assert result.loc[0, "tipo_calculo"] == "ESTANDAR"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(10.0)

    assert result.loc[1, "empresa"] == "MATAQUITO"
    assert result.loc[1, "grupo_empresas"] == "OTRO"
    assert result.loc[1, "suministrador"] == "AELA GENERACIÓN S.A."
    assert result.loc[1, "tipo_calculo"] == "MATAQUITO"
    assert result.loc[1, "ventar_mwh"] == pytest.approx(-5.0)

    assert result.loc[2, "empresa"] == "0"
    assert result.loc[2, "grupo_empresas"] == "0"
    assert result.loc[2, "suministrador"] == "PARQUE EÓLICO CABO LEONES I S.A."
    assert result.loc[2, "tipo_calculo"] == "EMPRESA_CERO"
    assert result.loc[2, "ventar_mwh"] == pytest.approx(0.0)


def test_build_regulados_v01_from_staging_preserva_columnas_y_trazabilidad() -> None:
    result = build_regulados_v01_from_staging(
        _stg_regulados_base(),
        homologation_config=_homologation_config_base(),
        ventar_config=FakeVentarConfig(),
        homologate_regulados_fn=_fake_homologate_regulados,
        calculate_ventar_fn=_fake_calculate_ventar,
    )

    expected_columns = {
        "year",
        "month",
        "yymm",
        "bloque_regulado",
        "suministrador_origen",
        "kwh_punto_suministro",
        "porcentaje",
        "fisico_kwh",
        "monetario_clp",
        "source_file",
        "source_sheet",
        "source_row",
        "empresa",
        "grupo_empresas",
        "suministrador",
        "tipo_calculo",
        "ventar_mwh",
    }

    assert expected_columns.issubset(result.columns)
    assert result.loc[0, "source_file"] == "Balance_2601D.xlsm"
    assert result.loc[0, "source_sheet"] == "Asignación DX"
    assert result.loc[0, "source_row"] == 5


def test_build_regulados_v01_from_staging_no_muta_dataframe_de_entrada() -> None:
    stg_regulados = _stg_regulados_base()
    original = stg_regulados.copy(deep=True)

    build_regulados_v01_from_staging(
        stg_regulados,
        homologation_config=_homologation_config_base(),
        ventar_config=FakeVentarConfig(),
        homologate_regulados_fn=_fake_homologate_regulados,
        calculate_ventar_fn=_fake_calculate_ventar,
    )

    assert_frame_equal(stg_regulados, original)


def test_build_regulados_v01_from_staging_falla_si_falta_columna_requerida() -> None:
    stg_regulados = _stg_regulados_base().drop(columns=["bloque_regulado"])

    with pytest.raises(FlujoReguladosError, match="bloque_regulado"):
        build_regulados_v01_from_staging(
            stg_regulados,
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=_fake_calculate_ventar,
        )


def test_build_regulados_v01_from_staging_falla_en_modo_estricto_si_falta_homologacion() -> None:
    stg_regulados = _stg_regulados_base()
    stg_regulados.loc[0, "bloque_regulado"] = "SUM_NO_EXISTE"

    with pytest.raises(FlujoReguladosError, match="Clave no homologada"):
        build_regulados_v01_from_staging(
            stg_regulados,
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=_fake_calculate_ventar,
        )


def test_build_regulados_v01_from_staging_permite_no_estricto_con_nulos() -> None:
    stg_regulados = _stg_regulados_base()
    stg_regulados.loc[0, "bloque_regulado"] = "SUM_NO_EXISTE"

    result = build_regulados_v01_from_staging(
        stg_regulados,
        homologation_config=_homologation_config_base(strict=False),
        ventar_config=FakeVentarConfig(),
        homologate_regulados_fn=_fake_homologate_regulados,
        calculate_ventar_fn=_fake_calculate_ventar,
    )

    assert pd.isna(result.loc[0, "empresa"])
    assert pd.isna(result.loc[0, "grupo_empresas"])
    assert result.loc[0, "tipo_calculo"] == "ESTANDAR"
    assert result.loc[0, "ventar_mwh"] == pytest.approx(10.0)


def test_build_regulados_v01_from_staging_falla_si_ventar_no_entrega_columnas_requeridas() -> None:
    def calculate_ventar_invalido(
        dataframe: pd.DataFrame,
        config: Any | None = None,
    ) -> pd.DataFrame:
        _ = config
        return dataframe.copy(deep=True)

    with pytest.raises(FlujoReguladosError, match="tipo_calculo"):
        build_regulados_v01_from_staging(
            _stg_regulados_base(),
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=calculate_ventar_invalido,
        )


def test_build_regulados_v01_from_staging_falla_con_dataframe_vacio_por_defecto() -> None:
    stg_regulados = _stg_regulados_base().iloc[0:0].copy()

    with pytest.raises(FlujoReguladosError, match="DataFrame vacío"):
        build_regulados_v01_from_staging(
            stg_regulados,
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=_fake_calculate_ventar,
        )


def test_run_flujo_regulados_mes_v01_orquesta_lectura_normalizacion_homologacion_y_ventar(
    tmp_path: Path,
) -> None:
    balance_path = tmp_path / "Balance_2601D.xlsm"
    balance_path.write_bytes(b"fake workbook content")

    calls: list[str] = []

    def read_asignacion_dx_fake(
        balance_path: Path,
        year: int,
        month: int,
        sheet_name: str,
    ) -> pd.DataFrame:
        calls.append("read")
        assert balance_path.name == "Balance_2601D.xlsm"
        assert year == 2026
        assert month == 1
        assert sheet_name == "Asignación DX"
        return pd.DataFrame(
            {
                "Bloque Regulado": ["SUM_CEC_A"],
                "Suministrador": ["ACCIONA_ENERGIA"],
                "kWh Punto Suministro 1": [10_000.0],
                "%": [1.0],
                "Físico [KWh]": [9_000.0],
                "Monetario [$]": [100_000.0],
            }
        )

    def normalize_regulados_fake(
        dataframe: pd.DataFrame,
        year: int,
        month: int,
    ) -> pd.DataFrame:
        calls.append("normalize")
        assert list(dataframe["Bloque Regulado"]) == ["SUM_CEC_A"]
        return pd.DataFrame(
            {
                "year": [year],
                "month": [month],
                "yymm": [f"{year % 100:02d}{month:02d}"],
                "bloque_regulado": dataframe["Bloque Regulado"],
                "suministrador_origen": dataframe["Suministrador"],
                "kwh_punto_suministro": dataframe["kWh Punto Suministro 1"],
                "porcentaje": dataframe["%"],
                "fisico_kwh": dataframe["Físico [KWh]"],
                "monetario_clp": dataframe["Monetario [$]"],
                "source_file": ["Balance_2601D.xlsm"],
                "source_sheet": ["Asignación DX"],
                "source_row": [5],
            }
        )

    def homologate_regulados_fake(
        dataframe: pd.DataFrame,
        config: FakeHomologationConfig,
    ) -> pd.DataFrame:
        calls.append("homologate")
        return _fake_homologate_regulados(dataframe, config=config)

    def calculate_ventar_fake(
        dataframe: pd.DataFrame,
        config: FakeVentarConfig,
    ) -> pd.DataFrame:
        calls.append("ventar")
        return _fake_calculate_ventar(dataframe, config=config)

    result = run_flujo_regulados_mes_v01(
        balance_path,
        year=2026,
        month=1,
        homologation_config=_homologation_config_base(),
        ventar_config=FakeVentarConfig(),
        read_asignacion_dx_fn=read_asignacion_dx_fake,
        normalize_regulados_fn=normalize_regulados_fake,
        homologate_regulados_fn=homologate_regulados_fake,
        calculate_ventar_fn=calculate_ventar_fake,
    )

    assert calls == ["read", "normalize", "homologate", "ventar"]
    assert len(result) == 1
    assert result.loc[0, "empresa"] == "CEC"
    assert result.loc[0, "grupo_empresas"] == "OTRO"
    assert result.loc[0, "suministrador"] == "ACCIONA ENERGÍA CHILE HOLDINGS S.A."
    assert result.loc[0, "ventar_mwh"] == pytest.approx(10.0)


def test_run_flujo_regulados_mes_v01_falla_si_balance_no_existe() -> None:
    with pytest.raises(FileNotFoundError):
        run_flujo_regulados_mes_v01(
            Path("Balance_inexistente.xlsm"),
            year=2026,
            month=1,
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            read_asignacion_dx_fn=lambda **_: pd.DataFrame(),
            normalize_regulados_fn=lambda *_: pd.DataFrame(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=_fake_calculate_ventar,
        )


def test_run_flujo_regulados_mes_v01_falla_con_periodo_invalido(tmp_path: Path) -> None:
    balance_path = tmp_path / "Balance_2601D.xlsm"
    balance_path.write_bytes(b"fake workbook content")

    with pytest.raises(ValueError, match="month"):
        run_flujo_regulados_mes_v01(
            balance_path,
            year=2026,
            month=13,
            homologation_config=_homologation_config_base(),
            ventar_config=FakeVentarConfig(),
            read_asignacion_dx_fn=lambda **_: pd.DataFrame(),
            normalize_regulados_fn=lambda *_: pd.DataFrame(),
            homologate_regulados_fn=_fake_homologate_regulados,
            calculate_ventar_fn=_fake_calculate_ventar,
        )


def _stg_regulados_base() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "year": [2026, 2026, 2026],
            "month": [1, 1, 1],
            "yymm": ["2601", "2601", "2601"],
            "bloque_regulado": [
                "SUM_CEC_A",
                "SUM_MATAQUITO_A",
                "SUM_EMPRESA_CERO",
            ],
            "suministrador_origen": [
                "ACCIONA_ENERGIA",
                "AELA_GENERACION",
                "CABO_LEONES",
            ],
            "kwh_punto_suministro": [10_000.0, 20_000.0, 30_000.0],
            "porcentaje": [1.0, 0.5, 1.0],
            "fisico_kwh": [9_000.0, 5_000.0, 25_000.0],
            "monetario_clp": [100_000.0, 200_000.0, 300_000.0],
            "source_file": [
                "Balance_2601D.xlsm",
                "Balance_2601D.xlsm",
                "Balance_2601D.xlsm",
            ],
            "source_sheet": ["Asignación DX", "Asignación DX", "Asignación DX"],
            "source_row": [5, 6, 7],
        }
    )


def _homologation_config_base(*, strict: bool = True) -> FakeHomologationConfig:
    return FakeHomologationConfig(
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
        strict=strict,
    )


def _fake_homologate_regulados(
    dataframe: pd.DataFrame,
    *,
    config: FakeHomologationConfig,
) -> pd.DataFrame:
    result = dataframe.copy(deep=True)

    result["empresa"] = _map_strict(
        result["bloque_regulado"],
        config.empresa_by_bloque_regulado,
        strict=config.strict,
        source_column="bloque_regulado",
        target_column="empresa",
    )
    result["grupo_empresas"] = _map_strict(
        result["bloque_regulado"],
        config.grupo_by_bloque_regulado,
        strict=config.strict,
        source_column="bloque_regulado",
        target_column="grupo_empresas",
    )
    result["suministrador"] = _map_strict(
        result["suministrador_origen"],
        config.suministrador_by_origen,
        strict=config.strict,
        source_column="suministrador_origen",
        target_column="suministrador",
    )

    return result


def _fake_calculate_ventar(
    dataframe: pd.DataFrame,
    *,
    config: FakeVentarConfig,
) -> pd.DataFrame:
    result = dataframe.copy(deep=True)

    result["tipo_calculo"] = "ESTANDAR"
    result["ventar_mwh"] = result["kwh_punto_suministro"] / 1000

    empresa_cero_mask = result["empresa"] == config.empresa_cero
    result.loc[empresa_cero_mask, "tipo_calculo"] = "EMPRESA_CERO"
    result.loc[empresa_cero_mask, "ventar_mwh"] = 0.0

    mataquito_mask = result["empresa"] == config.mataquito_empresa
    result.loc[mataquito_mask, "tipo_calculo"] = "MATAQUITO"
    result.loc[mataquito_mask, "ventar_mwh"] = -result.loc[mataquito_mask, "fisico_kwh"] / 1000

    return result


def _map_strict(
    series: pd.Series,
    mapping: dict[str, str],
    *,
    strict: bool,
    source_column: str,
    target_column: str,
) -> pd.Series:
    mapped = series.map(mapping)

    if strict:
        missing_mask = mapped.isna()
        if missing_mask.any():
            missing_values = sorted(series.loc[missing_mask].dropna().unique())
            raise FlujoReguladosError(
                "Clave no homologada. "
                f"source_column={source_column}; "
                f"target_column={target_column}; "
                f"missing_values={missing_values}"
            )

    return mapped
