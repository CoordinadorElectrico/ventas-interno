# Changelog

Todos los cambios relevantes del proyecto `ventas-interno` serán documentados en este archivo.

El formato está inspirado en [Keep a Changelog](https://keepachangelog.com), usando secciones por tipo de cambio: `Added`, `Changed`, `Fixed` y `Pending`.

El proyecto usa versionado semántico cuando corresponde a entregas formales.

---

## Unreleased

### Added

#### Estructura base del proyecto

- Se agrega estructura inicial del proyecto para la versión objetivo `v0.1.0`.
- Se configura el proyecto Python mediante `pyproject.toml`.
- Se agrega archivo `.gitignore` para excluir:
  - entornos virtuales;
  - datos productivos locales;
  - reportes generados;
  - logs;
  - bases locales;
  - archivos temporales;
  - outputs locales;
  - configuración local no versionada;
  - archivos propios de IDE y sistema operativo.
- Se agrega configuración base para:
  - settings;
  - rutas;
  - reglas de negocio;
  - periodos;
  - validaciones;
  - corridas locales.
- Se excluyen archivos `*.local.toml` y `*.private.toml` para mantener fuera del repositorio configuraciones locales o privadas.
- Se corrige `.gitignore` para no ignorar paquetes fuente llamados `outputs`.

#### Documentación funcional y técnica

- Se agrega documentación inicial de configuración `v0.1`.
- Se documenta el alcance funcional de `v0.1`.
- Se documentan las reglas de negocio reguladas.
- Se documenta el contrato de ingesta de la hoja `Asignación DX`.
- Se documenta la normalización de datos regulados.
- Se define el diccionario de datos regulados separado por etapas:
  - datos crudos de entrada;
  - dataset crudo de ingesta `raw_asignacion_dx`;
  - dataset staging `stg_regulados`;
  - dataset de negocio `regulados_con_ventar`;
  - homologaciones;
  - salida oficial regulada.
- Se documentan reglas de cálculo `VENTAR`.
- Se agrega configuración ejemplo para:
  - regla estándar `VENTAR`;
  - regla estructural de empresa homologada igual a `0`;
  - reglas especiales configurables, incluyendo Mataquito.

#### Ingesta de Balance `Asignación DX`

- Se implementa ingesta funcional de la hoja `Asignación DX` desde el Balance mensual definitivo.
- Se valida la existencia del archivo Balance.
- Se valida la existencia de la hoja `Asignación DX`.
- Se validan columnas obligatorias de la hoja `Asignación DX`.
- Se implementa lectura de encabezados desde la fila 4.
- Se eliminan filas completamente vacías durante la ingesta.
- Se preservan metadatos de trazabilidad:
  - `source_file`;
  - `source_path`;
  - `source_sheet`;
  - `source_row`;
  - `year`;
  - `month`;
  - `yymm`.
- Se agregan pruebas unitarias de ingesta con archivos Excel sintéticos.

#### Normalización de regulados

- Se implementa normalización funcional desde datos crudos de `Asignación DX` hacia `stg_regulados`.
- Se renombran columnas crudas a nombres internos normalizados.
- Se aplica limpieza básica de campos de texto.
- Se implementa conversión estricta de columnas numéricas críticas.
- Se implementa conversión estricta de metadatos enteros.
- Se preserva trazabilidad en staging.
- Se rechazan columnas pertenecientes a etapas posteriores dentro de `stg_regulados`, tales como:
  - `ventar_mwh`;
  - `tipo_calculo`;
  - `empresa`;
  - `grupo_empresas`;
  - `suministrador`.
- Se agregan pruebas unitarias para normalización de regulados.

#### Homologaciones

- Se agrega configuración real para el diccionario `bloque_regulado -> empresa`.
- Se agrega configuración real para el diccionario `bloque_regulado -> grupo_empresas`.
- Se agrega configuración real para el diccionario `suministrador_origen -> suministrador`.
- Se implementa homologación funcional de `empresa` desde `bloque_regulado`.
- Se implementa homologación funcional de `grupo_empresas` desde `bloque_regulado`.
- Se implementa homologación funcional de `suministrador` desde `suministrador_origen`.

#### Cálculo VENTAR

- Se implementa cálculo funcional de `ventar_mwh` mediante regla estándar:

  ```text
  ventar_mwh = kwh_punto_suministro / 1000
  ```

- Se implementa asignación funcional de `tipo_calculo`.
- Se implementa regla estructural para empresa homologada igual a `0`:

  ```text
  ventar_mwh = 0
  tipo_calculo = C
  ```

- Se agrega soporte para reglas especiales configurables mediante criterios de matching.
- Se permite configurar reglas especiales por:
  - `bloque_regulado`;
  - `empresa`;
  - `grupo_empresas`;
  - `suministrador`;
  - `suministrador_origen`;
  - `match_column` / `match_values`;
  - criterios explícitos.
- Se soportan operaciones configurables:
  - `divide`;
  - `negative_divide`;
  - `constant`.
- Se permite configurar Mataquito como regla especial solo mediante TOML, sin regla interna fija en el código.
- Se preservan columnas staging y metadatos de trazabilidad después del cálculo `VENTAR`.
- Se implementa validación de columnas requeridas para cálculo `VENTAR`.
- Se implementa conversión numérica estricta en reglas `VENTAR`.
- Se implementa validación de configuración de reglas especiales.
- Se agregan pruebas unitarias para reglas `VENTAR`.

#### Flujo integrado regulado v0.1

- Se implementa flujo integrado de regulados v0.1 para orquestar:
  - ingesta;
  - normalización;
  - homologación;
  - cálculo `VENTAR`;
  - preparación de salida.
- Se agregan pruebas de integración del flujo regulado v0.1 sin balances reales.
- Se agrega CLI operativa para ejecutar corridas reguladas por periodo.
- Se soporta ejecución mensual y por rango de meses.
- Se soporta reconstrucción del archivo anual mediante `--rebuild`.
- Se soporta modo acumulativo con reemplazo de periodos existentes.

#### Salidas oficiales y técnicas

- Se agrega módulo de salida para regulados v0.1.
- Se implementa generación de Excel anual oficial acumulativo.
- Se implementa generación de CSV técnico.
- Se define nombre estándar de archivo anual:

  ```text
  ventas_reguladas_YYYY.xlsx
  ```

- Se define hoja oficial `ventas_reguladas` con columnas limpias para uso operacional.
- Se excluyen de la salida oficial:
  - rutas locales;
  - columnas técnicas;
  - columnas de trazabilidad interna;
  - hojas de control no requeridas para entrega.
- Se agrega hoja `diccionarios` cuando el flujo recibe los diccionarios usados en la corrida.
- Se implementa reemplazo de periodos ya existentes para evitar duplicados al recalcular meses.
- Se agregan validaciones de:
  - columnas mínimas;
  - extensión de archivo;
  - nombres de hojas Excel;
  - protección contra sobrescritura accidental.

#### Resumen de envío

- Se agrega hoja `resumen_envio`.
- Se construye una matriz equivalente a la tabla dinámica operacional:
  - filas por `GRUPO_EMPRESAS`;
  - columnas por `MES`;
  - valores como suma de `Físico [KWh]`;
  - columna `Total general`;
  - fila `Total general`.
- Se excluyen grupos inválidos solo en `resumen_envio`, manteniendo intacto el detalle oficial.
- Se filtran valores no válidos tales como:
  - vacío;
  - `0`;
  - `ERROR`;
  - `NO_HOMOLOG`;
  - `SIN_HOMOLOG`;
  - variantes equivalentes.

#### Alertas operacionales

- Se agrega módulo de validaciones operacionales para regulados.
- Se agrega hoja `alertas` al Excel oficial.
- Se recalculan alertas usando el detalle anual completo, no solo el último mes procesado.
- Se implementan reglas agregadas por periodo, bloque y empresa:
  - `KWH_TOTAL_NO_POSITIVO`;
  - `FISICO_INVERTIDO_MAYOR_KWH`;
  - `DIFERENCIA_RELATIVA_MAYOR_3_PCT`.
- Se agregan severidades:
  - `ERROR`;
  - `ADVERTENCIA`.
- Se estandarizan columnas de salida de la hoja `alertas`.
- Se garantiza que la hoja `alertas` exista aunque no existan alertas.
- Se agregan pruebas unitarias para validaciones y alertas.

#### Pruebas

- Se agregan pruebas unitarias para:
  - ingesta;
  - normalización;
  - homologación;
  - reglas `VENTAR`;
  - salidas Excel;
  - salida CSV;
  - acumulación anual;
  - resumen de envío;
  - diccionarios;
  - alertas operacionales;
  - validaciones de configuración;
  - nombres de archivo;
  - protección contra sobrescritura.
- Se actualizan pruebas de `VENTAR` para reflejar la regla operacional vigente:
  - todo queda `C` por defecto;
  - empresa `0` mantiene `VENTAR = 0`;
  - Mataquito queda `C` salvo configuración explícita como regla especial.

### Changed

- Se ajusta el comportamiento base de `VENTAR` para que Mataquito no quede hardcodeado como `R`.
- Se deja Mataquito como cálculo `C` por defecto.
- Se mueve cualquier comportamiento especial de Mataquito a configuración explícita en `config/ventar.regulados.toml`.
- Se actualiza el contrato mínimo de columnas requeridas para `VENTAR`:
  - `kwh_punto_suministro` es obligatorio para cálculo estándar;
  - `fisico_kwh` solo es obligatorio cuando existe una regla activa que lo usa.
- Se ordenan las hojas del Excel oficial como:

  ```text
  ventas_reguladas
  resumen_envio
  alertas
  diccionarios
  ```

- Se mejora el formateo de hojas Excel:
  - encabezados;
  - filtros;
  - congelamiento de paneles;
  - anchos de columnas;
  - formatos numéricos para kWh, MWh, dinero, porcentajes y enteros.
- Se mejora `.gitignore` para dejarlo más legible, ordenado y mantenible sin modificar los patrones funcionales existentes.

### Fixed

- Se corrige error en el formateo de ancho de columnas Excel cuando la hoja `alertas` contiene valores numéricos, nulos o mixtos.

  ```text
  TypeError: object of type 'float' has no len()
  ```

- Se robustece el cálculo de ancho visible de columnas para no asumir que todos los valores son texto.
- Se corrige la escritura acumulativa del Excel anual al procesar más de un mes con hoja `alertas`.
- Se corrigen pruebas unitarias obsoletas que esperaban Mataquito como `R` por defecto.
- Se corrige el contrato de pruebas asociado a `fisico_kwh`, dejándolo condicionado al uso de reglas especiales.

### Pending

- Comparación automática contra archivo manual `Ventas Reguladas.xlsx`.
- Auditoría completa de ejecución.
- Reporte formal de diferencias contra proceso manual.
- Validaciones adicionales de negocio que puedan definirse después de revisar corridas oficiales.
- Empaquetado de una versión formal `v0.1.0`.

---

## v0.1.0 - Pendiente

Primera versión formal objetivo para automatización de ventas reguladas.

### Alcance previsto

- Lectura de Balance mensual definitivo desde hoja `Asignación DX`.
- Normalización de regulados.
- Homologación de:
  - empresa;
  - grupo de empresas;
  - suministrador.
- Cálculo `VENTAR`.
- Reglas especiales configurables.
- Generación de Excel anual oficial acumulativo.
- Generación de hoja `ventas_reguladas`.
- Generación de hoja `resumen_envio`.
- Generación de hoja `alertas`.
- Generación de hoja `diccionarios`.
- Generación de CSV técnico.
- CLI operativa para corridas mensuales y por rango.
- Validaciones básicas y alertas operacionales.
- Pruebas unitarias e integración sin balances reales.

### Criterio de cierre

La versión `v0.1.0` podrá cerrarse cuando se cumplan las siguientes condiciones:

- tests completos pasan correctamente;
- corrida anual oficial se ejecuta sin errores;
- Excel oficial contiene las hojas esperadas;
- resultados son revisados contra el proceso manual vigente;
- diferencias relevantes quedan explicadas o corregidas;
- configuración local sensible queda fuera de Git;
- no se versionan outputs productivos ni archivos temporales;
- el commit de cierre queda etiquetado con tag formal.
