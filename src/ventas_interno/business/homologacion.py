"""
Homologación de datos regulados.

Este módulo pertenece a la capa BUSINESS de v0.1.

Responsabilidad:
    - Recibir un DataFrame ya normalizado o procesado.
    - Agregar campos homologados:
        - empresa
        - grupo_empresas
        - suministrador
    - Aplicar diccionarios configurables de homologación.
    - Detectar claves no homologadas.
    - Preservar columnas previas y trazabilidad.
    - No mutar el DataFrame de entrada.

Regla funcional actual:
    - empresa se obtiene desde bloque_regulado.
    - grupo_empresas se obtiene desde bloque_regulado.
    - suministrador se obtiene desde suministrador_origen, mediante diccionario.

Fuera de alcance:
    - No lee Excel.
    - No normaliza columnas crudas.
    - No calcula VENTAR.
    - No recalcula tipo_calculo.
    - No recalcula ventar_mwh.
    - No genera salida Excel.
    - No compara contra "Ventas Reguladas.xlsx".
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from typing import Final

import pandas as pd

DEFAULT_BLOQUE_REGULADO_COLUMN: Final[str] = "bloque_regulado"
DEFAULT_SUMINISTRADOR_ORIGEN_COLUMN: Final[str] = "suministrador_origen"

DEFAULT_EMPRESA_COLUMN: Final[str] = "empresa"
DEFAULT_GRUPO_EMPRESAS_COLUMN: Final[str] = "grupo_empresas"
DEFAULT_SUMINISTRADOR_COLUMN: Final[str] = "suministrador"

HOMOLOGATION_REQUIRED_COLUMNS: Final[tuple[str, ...]] = (
    DEFAULT_BLOQUE_REGULADO_COLUMN,
    DEFAULT_SUMINISTRADOR_ORIGEN_COLUMN,
)

HOMOLOGATION_OUTPUT_COLUMNS: Final[tuple[str, ...]] = (
    DEFAULT_EMPRESA_COLUMN,
    DEFAULT_GRUPO_EMPRESAS_COLUMN,
    DEFAULT_SUMINISTRADOR_COLUMN,
)


class HomologationError(Exception):
    """Error base para problemas de homologación de regulados."""


class MissingHomologationColumnsError(HomologationError):
    """Error cuando faltan columnas requeridas para homologar."""


class UnmatchedHomologationKeyError(HomologationError):
    """Error cuando existen claves sin homologación en modo estricto."""


class HomologationConfigError(HomologationError):
    """Error cuando la configuración de homologación no es válida."""


class OutputHomologationColumnsAlreadyExistError(HomologationError):
    """Error cuando las columnas homologadas ya existen y no se permite sobrescribir."""


@dataclass(frozen=True)
class HomologationDictionaries:
    """
    Diccionarios de homologación para regulados.

    Attributes:
        empresa_by_bloque_regulado:
            Diccionario que obtiene `empresa` desde `bloque_regulado`.
        grupo_by_bloque_regulado:
            Diccionario que obtiene `grupo_empresas` desde `bloque_regulado`.
        suministrador_by_origen:
            Diccionario que obtiene `suministrador` desde `suministrador_origen`.

    Notes:
        Por defecto los diccionarios vienen vacíos.

        Esto es intencional: el código fuente no debe contener diccionarios
        productivos incompletos ni supuestos de negocio no validados.

        Los diccionarios reales deben inyectarse mediante configuración,
        archivo externo, tabla oficial o fuente controlada.

        Las pruebas unitarias pueden usar diccionarios sintéticos explícitos.
    """

    empresa_by_bloque_regulado: Mapping[object, object] = field(default_factory=dict)
    grupo_by_bloque_regulado: Mapping[object, object] = field(default_factory=dict)
    suministrador_by_origen: Mapping[object, object] = field(default_factory=dict)


@dataclass(frozen=True)
class HomologationConfig:
    """
    Configuración de homologación para regulados.

    Attributes:
        enabled:
            Si es False, no se permite ejecutar homologación.
        strict:
            Si es True, cualquier clave no homologada produce error.
            Si es False, las claves no homologadas quedan como valores nulos.
        bloque_regulado_column:
            Columna fuente para homologar empresa y grupo_empresas.
        suministrador_origen_column:
            Columna fuente para homologar suministrador.
        empresa_column:
            Columna de salida para empresa homologada.
        grupo_empresas_column:
            Columna de salida para grupo de empresas.
        suministrador_column:
            Columna de salida para suministrador homologado.
        dictionaries:
            Diccionarios de homologación.
        case_sensitive:
            Si es True, el matching distingue mayúsculas y minúsculas.
        strip_keys:
            Si es True, limpia espacios exteriores en claves antes de comparar.
        allow_overwrite_output_columns:
            Si es False, falla cuando las columnas de salida ya existen.
    """

    enabled: bool = True
    strict: bool = True

    bloque_regulado_column: str = DEFAULT_BLOQUE_REGULADO_COLUMN
    suministrador_origen_column: str = DEFAULT_SUMINISTRADOR_ORIGEN_COLUMN

    empresa_column: str = DEFAULT_EMPRESA_COLUMN
    grupo_empresas_column: str = DEFAULT_GRUPO_EMPRESAS_COLUMN
    suministrador_column: str = DEFAULT_SUMINISTRADOR_COLUMN

    dictionaries: HomologationDictionaries = field(default_factory=HomologationDictionaries)

    case_sensitive: bool = False
    strip_keys: bool = True
    allow_overwrite_output_columns: bool = False


def homologate_regulados(
    df: pd.DataFrame,
    config: HomologationConfig | None = None,
) -> pd.DataFrame:
    """
    Homologa datos regulados agregando empresa, grupo_empresas y suministrador.

    Args:
        df:
            DataFrame de entrada, normalmente `stg_regulados` o un dataset procesado
            que conserve `bloque_regulado` y `suministrador_origen`.
        config:
            Configuración opcional de homologación.

    Returns:
        DataFrame con las columnas originales más:
            - empresa
            - grupo_empresas
            - suministrador

    Raises:
        HomologationError:
            Si la entrada no es un DataFrame.
        HomologationConfigError:
            Si la configuración es inválida o la homologación está deshabilitada.
        MissingHomologationColumnsError:
            Si faltan columnas requeridas.
        OutputHomologationColumnsAlreadyExistError:
            Si las columnas de salida ya existen y no se permite sobrescribir.
        UnmatchedHomologationKeyError:
            Si existen claves no homologadas en modo estricto.
    """
    config = config or HomologationConfig()

    _validate_dataframe(df)
    _validate_config(config)
    _validate_required_columns(df.columns, config)
    _validate_output_columns(df.columns, config)

    result = df.copy()

    result[config.empresa_column] = _map_with_dictionary(
        source=result[config.bloque_regulado_column],
        dictionary=config.dictionaries.empresa_by_bloque_regulado,
        source_column=config.bloque_regulado_column,
        target_column=config.empresa_column,
        config=config,
    )

    result[config.grupo_empresas_column] = _map_with_dictionary(
        source=result[config.bloque_regulado_column],
        dictionary=config.dictionaries.grupo_by_bloque_regulado,
        source_column=config.bloque_regulado_column,
        target_column=config.grupo_empresas_column,
        config=config,
    )

    result[config.suministrador_column] = _map_with_dictionary(
        source=result[config.suministrador_origen_column],
        dictionary=config.dictionaries.suministrador_by_origen,
        source_column=config.suministrador_origen_column,
        target_column=config.suministrador_column,
        config=config,
    )

    return _order_output_columns(result, config)


def get_required_homologation_columns() -> tuple[str, ...]:
    """
    Retorna columnas mínimas requeridas para homologar regulados.

    Returns:
        Tupla de columnas requeridas.
    """
    return HOMOLOGATION_REQUIRED_COLUMNS


def get_homologation_output_columns() -> tuple[str, ...]:
    """
    Retorna columnas agregadas por la homologación.

    Returns:
        Tupla de columnas de salida.
    """
    return HOMOLOGATION_OUTPUT_COLUMNS


def get_default_homologation_config() -> HomologationConfig:
    """
    Retorna la configuración de homologación por defecto.

    Returns:
        Configuración por defecto con diccionarios vacíos.
    """
    return HomologationConfig()


def _validate_dataframe(df: pd.DataFrame) -> None:
    """
    Valida que la entrada sea un pandas.DataFrame.

    Args:
        df:
            Objeto recibido.

    Raises:
        HomologationError:
            Si la entrada no es un DataFrame.
    """
    if not isinstance(df, pd.DataFrame):
        raise HomologationError(
            f"homologate_regulados espera un pandas.DataFrame. Tipo recibido: {type(df).__name__}"
        )


def _validate_config(config: HomologationConfig) -> None:
    """
    Valida configuración de homologación.

    Args:
        config:
            Configuración recibida.

    Raises:
        HomologationConfigError:
            Si la configuración no es válida.
    """
    if not config.enabled:
        raise HomologationConfigError("La homologación de regulados está deshabilitada.")

    _validate_non_empty_string(config.bloque_regulado_column, "bloque_regulado_column")
    _validate_non_empty_string(
        config.suministrador_origen_column,
        "suministrador_origen_column",
    )
    _validate_non_empty_string(config.empresa_column, "empresa_column")
    _validate_non_empty_string(config.grupo_empresas_column, "grupo_empresas_column")
    _validate_non_empty_string(config.suministrador_column, "suministrador_column")

    output_columns = [
        config.empresa_column,
        config.grupo_empresas_column,
        config.suministrador_column,
    ]

    duplicated_output_columns = _find_duplicates(output_columns)

    if duplicated_output_columns:
        duplicated_text = ", ".join(duplicated_output_columns)
        raise HomologationConfigError(
            "Las columnas de salida de homologación deben ser distintas. "
            f"Columnas duplicadas: {duplicated_text}"
        )

    _validate_dictionary(
        config.dictionaries.empresa_by_bloque_regulado,
        "empresa_by_bloque_regulado",
        config,
    )
    _validate_dictionary(
        config.dictionaries.grupo_by_bloque_regulado,
        "grupo_by_bloque_regulado",
        config,
    )
    _validate_dictionary(
        config.dictionaries.suministrador_by_origen,
        "suministrador_by_origen",
        config,
    )


def _validate_non_empty_string(value: object, field_name: str) -> None:
    """
    Valida que un valor sea texto no vacío.

    Args:
        value:
            Valor a validar.
        field_name:
            Nombre del campo para mensaje de error.

    Raises:
        HomologationConfigError:
            Si el valor no es texto no vacío.
    """
    if not isinstance(value, str) or not value.strip():
        raise HomologationConfigError(
            f"El campo de configuración '{field_name}' debe ser texto no vacío."
        )


def _validate_dictionary(
    dictionary: Mapping[object, object],
    dictionary_name: str,
    config: HomologationConfig,
) -> None:
    """
    Valida un diccionario de homologación.

    Args:
        dictionary:
            Diccionario recibido.
        dictionary_name:
            Nombre del diccionario para mensajes.
        config:
            Configuración de homologación.

    Raises:
        HomologationConfigError:
            Si el diccionario no es válido.
    """
    if not isinstance(dictionary, Mapping):
        raise HomologationConfigError(
            f"El diccionario '{dictionary_name}' debe implementar Mapping."
        )

    _normalize_dictionary(dictionary, dictionary_name, config)


def _validate_required_columns(
    columns: Iterable[object],
    config: HomologationConfig,
) -> None:
    """
    Valida columnas requeridas para homologar.

    Args:
        columns:
            Columnas presentes en el DataFrame.
        config:
            Configuración de homologación.

    Raises:
        MissingHomologationColumnsError:
            Si faltan columnas requeridas.
    """
    existing = set(str(column) for column in columns)
    required = {
        config.bloque_regulado_column,
        config.suministrador_origen_column,
    }

    missing = sorted(column for column in required if column not in existing)

    if missing:
        missing_text = ", ".join(missing)
        existing_text = ", ".join(str(column) for column in columns)
        raise MissingHomologationColumnsError(
            "Faltan columnas requeridas para homologar regulados. "
            f"Columnas faltantes: {missing_text}. "
            f"Columnas disponibles: {existing_text}"
        )


def _validate_output_columns(
    columns: Iterable[object],
    config: HomologationConfig,
) -> None:
    """
    Valida que no existan columnas de salida si no se permite sobrescribir.

    Args:
        columns:
            Columnas presentes en el DataFrame.
        config:
            Configuración de homologación.

    Raises:
        OutputHomologationColumnsAlreadyExistError:
            Si las columnas de salida ya existen.
    """
    if config.allow_overwrite_output_columns:
        return

    existing = set(str(column) for column in columns)
    output_columns = {
        config.empresa_column,
        config.grupo_empresas_column,
        config.suministrador_column,
    }
    duplicated = sorted(output_columns & existing)

    if duplicated:
        duplicated_text = ", ".join(duplicated)
        raise OutputHomologationColumnsAlreadyExistError(
            "El DataFrame ya contiene columnas de salida de homologación. "
            f"Columnas existentes: {duplicated_text}. "
            "Use allow_overwrite_output_columns=True si desea recalcular."
        )


def _map_with_dictionary(
    source: pd.Series,
    dictionary: Mapping[object, object],
    source_column: str,
    target_column: str,
    config: HomologationConfig,
) -> pd.Series:
    """
    Aplica un diccionario de homologación sobre una columna fuente.

    Args:
        source:
            Serie fuente.
        dictionary:
            Diccionario de homologación.
        source_column:
            Nombre de la columna fuente.
        target_column:
            Nombre de la columna destino.
        config:
            Configuración de homologación.

    Returns:
        Serie homologada.

    Raises:
        UnmatchedHomologationKeyError:
            Si existen claves no homologadas en modo estricto.
    """
    normalized_dictionary = _normalize_dictionary(
        dictionary=dictionary,
        dictionary_name=f"{source_column}_to_{target_column}",
        config=config,
    )

    normalized_source = source.map(
        lambda value: _normalize_key(
            value,
            case_sensitive=config.case_sensitive,
            strip_key=config.strip_keys,
        )
    )

    result = normalized_source.map(normalized_dictionary)

    unmatched_mask = normalized_source.notna() & result.isna()

    if config.strict and unmatched_mask.any():
        raise _build_unmatched_error(
            source=source,
            normalized_source=normalized_source,
            unmatched_mask=unmatched_mask,
            source_column=source_column,
            target_column=target_column,
        )

    return result


def _normalize_dictionary(
    dictionary: Mapping[object, object],
    dictionary_name: str,
    config: HomologationConfig,
) -> dict[str, object]:
    """
    Normaliza claves de un diccionario para matching.

    Args:
        dictionary:
            Diccionario original.
        dictionary_name:
            Nombre lógico para mensajes.
        config:
            Configuración de homologación.

    Returns:
        Diccionario con claves normalizadas.

    Raises:
        HomologationConfigError:
            Si existen claves nulas, vacías o duplicadas luego de normalizar.
    """
    normalized: dict[str, object] = {}

    for key, value in dictionary.items():
        normalized_key = _normalize_key(
            key,
            case_sensitive=config.case_sensitive,
            strip_key=config.strip_keys,
        )

        if normalized_key is None:
            raise HomologationConfigError(
                f"El diccionario '{dictionary_name}' contiene una clave nula o vacía."
            )

        if normalized_key in normalized and normalized[normalized_key] != value:
            raise HomologationConfigError(
                f"El diccionario '{dictionary_name}' contiene claves duplicadas "
                f"luego de normalizar: {normalized_key!r}."
            )

        normalized[normalized_key] = value

    return normalized


def _normalize_key(
    value: object,
    *,
    case_sensitive: bool,
    strip_key: bool,
) -> str | None:
    """
    Normaliza una clave de homologación.

    Args:
        value:
            Valor original.
        case_sensitive:
            Si distingue mayúsculas y minúsculas.
        strip_key:
            Si limpia espacios exteriores.

    Returns:
        Clave normalizada como texto o None si es nula/vacía.
    """
    if pd.isna(value):
        return None

    normalized = str(value)

    if strip_key:
        normalized = normalized.strip()

    normalized = normalized.replace("\ufeff", "").replace("\xa0", " ")

    if strip_key:
        normalized = normalized.strip()

    if normalized == "":
        return None

    if not case_sensitive:
        normalized = normalized.upper()

    return normalized


def _build_unmatched_error(
    source: pd.Series,
    normalized_source: pd.Series,
    unmatched_mask: pd.Series,
    source_column: str,
    target_column: str,
) -> UnmatchedHomologationKeyError:
    """
    Construye error detallado para claves no homologadas.

    Args:
        source:
            Serie fuente original.
        normalized_source:
            Serie fuente normalizada.
        unmatched_mask:
            Máscara de claves no homologadas.
        source_column:
            Nombre de la columna fuente.
        target_column:
            Nombre de la columna destino.

    Returns:
        Excepción lista para lanzar.
    """
    unmatched_values = (
        pd.DataFrame(
            {
                "source_value": source.loc[unmatched_mask],
                "normalized_value": normalized_source.loc[unmatched_mask],
            }
        )
        .drop_duplicates()
        .head(20)
    )

    examples = [
        f"{row.source_value!r} -> {row.normalized_value!r}"
        for row in unmatched_values.itertuples(index=False)
    ]

    affected_rows = int(unmatched_mask.sum())
    affected_keys = int(normalized_source.loc[unmatched_mask].nunique(dropna=True))

    examples_text = "; ".join(examples)

    return UnmatchedHomologationKeyError(
        "Existen claves no homologadas en modo estricto. "
        f"Columna fuente: '{source_column}'. "
        f"Columna destino: '{target_column}'. "
        f"Filas afectadas: {affected_rows}. "
        f"Claves distintas afectadas: {affected_keys}. "
        f"Ejemplos: {examples_text}"
    )


def _order_output_columns(
    df: pd.DataFrame,
    config: HomologationConfig,
) -> pd.DataFrame:
    """
    Ubica columnas homologadas al final del DataFrame.

    Args:
        df:
            DataFrame homologado.
        config:
            Configuración de homologación.

    Returns:
        DataFrame con columnas ordenadas.
    """
    output_columns = [
        config.empresa_column,
        config.grupo_empresas_column,
        config.suministrador_column,
    ]

    base_columns = [column for column in df.columns if column not in output_columns]

    return df.loc[:, [*base_columns, *output_columns]]


def _find_duplicates(values: Iterable[str]) -> list[str]:
    """
    Retorna valores duplicados preservando orden de aparición.

    Args:
        values:
            Valores a evaluar.

    Returns:
        Lista de duplicados.
    """
    seen: set[str] = set()
    duplicates: list[str] = []

    for value in values:
        if value in seen and value not in duplicates:
            duplicates.append(value)
        seen.add(value)

    return duplicates
