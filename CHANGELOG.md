# Changelog

Todos los cambios relevantes del proyecto `ventas-interno` serán documentados en este archivo.

El formato sigue una estructura simple inspirada en Keep a Changelog, separando cambios no liberados de versiones formales.

---

## Unreleased

### Added

- Estructura base del proyecto para la versión `v0.1`.
- Configuración inicial del proyecto Python mediante `pyproject.toml`.
- Archivo `.gitignore` con exclusión de entorno virtual, datos productivos, reportes, logs, archivos temporales y configuración local.
- Configuración base para settings, rutas, reglas de negocio, validaciones y periodos.
- Exclusión de archivos `*.local.toml` para configuración local no versionada.
- Documentación inicial de configuración `v0.1`.
- Documentación del alcance funcional de `v0.1`.
- Documentación de reglas de negocio reguladas.
- Diccionario de datos regulados separado por etapas:
  - datos crudos de entrada;
  - dataset crudo de ingesta `raw_asignacion_dx`;
  - dataset staging `stg_regulados`;
  - dataset de negocio `regulados_con_ventar`;
  - campos futuros de homologación y salida regulada.
- Documentación del contrato de ingesta de `Asignación DX`.
- Ingesta funcional de la hoja `Asignación DX` desde el Balance mensual definitivo.
- Validación de existencia de archivo Balance.
- Validación de existencia de hoja `Asignación DX`.
- Validación de columnas obligatorias de `Asignación DX`.
- Lectura de encabezados desde fila 4.
- Eliminación de filas completamente vacías en la ingesta.
- Preservación de metadatos de trazabilidad en la ingesta:
  - `source_file`;
  - `source_path`;
  - `source_sheet`;
  - `source_row`;
  - `year`;
  - `month`;
  - `yymm`.
- Pruebas unitarias de ingesta de `Asignación DX` con archivos Excel sintéticos.
- Documentación de normalización de datos regulados.
- Definición del dataset staging `stg_regulados`.
- Normalización funcional de datos crudos desde `Asignación DX`.
- Renombrado de columnas crudas a nombres internos.
- Limpieza básica de campos de texto.
- Conversión estricta de columnas numéricas críticas.
- Conversión estricta de metadatos enteros.
- Preservación de trazabilidad en staging.
- Rechazo de columnas pertenecientes a etapas posteriores dentro de `stg_regulados`, como `ventar_mwh`, `tipo_calculo`, `empresa`, `grupo_empresas` y `suministrador`.
- Pruebas unitarias para normalización de regulados.
- Documentación de reglas de cálculo `VENTAR`.
- Configuración ejemplo para regla estándar `VENTAR`.
- Configuración ejemplo para reglas especiales configurables:
  - empresa homologada igual a `0`;
  - excepción Mataquito.
- Cálculo funcional de `ventar_mwh` mediante regla estándar:
  - `ventar_mwh = kwh_punto_suministro / 1000`.
- Asignación funcional de `tipo_calculo`.
- Soporte configurable para regla especial de empresa cero:
  - `ventar_mwh = 0`.
- Soporte configurable para excepción Mataquito:
  - `ventar_mwh = -fisico_kwh / 1000`;
  - `tipo_calculo = R`.
- Preservación de columnas staging y metadatos de trazabilidad después del cálculo `VENTAR`.
- Validación de columnas requeridas para cálculo `VENTAR`.
- Conversión numérica estricta en reglas `VENTAR`.
- Validación de configuración de reglas especiales.
- Pruebas unitarias para reglas `VENTAR`.
- Configuración real para diccionario `bloque_regulado -> empresa`.
- Configuración real para diccionario `bloque_regulado -> grupo_empresas`.
- Homologación funcional de `empresa` desde `bloque_regulado`.
- Homologación funcional de `grupo_empresas` desde `bloque_regulado`.
- Flujo integrado de regulados v0.1 para orquestar ingesta, normalización, homologación y cálculo VENTAR.
- Pruebas de integración del flujo regulado v0.1 sin balances reales.
- Se agrega módulo de salida para regulados v0.1, con generación de Excel revisable y CSV técnico desde el dataset `regulados_con_ventar`.
- Se incorporan validaciones de columnas mínimas, nombre de archivo estándar por periodo y protección contra sobrescritura accidental.
- Se agrega módulo de salida para regulados v0.1, con generación de Excel anual oficial acumulativo.
- El archivo oficial `ventas_reguladas_YYYY.xlsx` contiene hoja `ventas_reguladas` limpia y hoja `diccionarios`, sin rutas locales, sin columnas técnicas y sin hoja de resumen.
- La escritura anual reemplaza periodos ya existentes para evitar duplicados al recalcular un mes.
- Se incorporan tests unitarios para nombre de salida, columnas oficiales, escritura Excel, acumulación anual y validaciones.
- Se corrige `.gitignore` para no ignorar paquetes fuente llamados `outputs`.

### Not included yet

- Homologación de empresa.
- Homologación de grupo de empresas.
- Homologación de suministrador.
- Aplicación productiva completa de reglas especiales dependientes de homologación real de empresa.
- Validaciones de negocio completas.
- Salida mensual/anual regulada.
- Comparación automática contra `Ventas Reguladas.xlsx`.
- CLI operativa de `v0.1`.
- Auditoría completa de ejecución.

---

## v0.1.0 - Pendiente

Primera versión objetivo para automatización de ventas reguladas.

### Alcance previsto

- Lectura de Balance `Asignación DX`.
- Normalización de regulados.
- Cálculo `VENTAR`.
- Excepción Mataquito configurable.
- Salida mensual/anual regulada.
- Validaciones básicas.
- Comparación contra `Ventas Reguladas.xlsx`.
- Confirmación o implementación del criterio real para `suministrador`.