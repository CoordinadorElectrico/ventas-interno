# Changelog

Todos los cambios relevantes del proyecto `ventas-interno` serán documentados en este archivo.

El formato está inspirado en [Keep a Changelog](https://keepachangelog.com), usando secciones por tipo de cambio: `Added`, `Changed`, `Fixed`, `Deprecated`, `Removed`, `Security` y `Pending`.

El proyecto usa versionado semántico cuando corresponde a entregas formales. Mientras una entrega no esté cerrada con tag, sus cambios permanecen en `Unreleased`.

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
- Se documenta el flujo operacional mensual y acumulativo para:
  - ventas reguladas;
  - Ventas SEN;
  - reconstrucción con `--rebuild`;
  - ejecución incremental mes a mes.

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

#### Homologaciones reguladas

- Se agrega configuración real para el diccionario `bloque_regulado -> empresa`.
- Se agrega configuración real para el diccionario `bloque_regulado -> grupo_empresas`.
- Se agrega configuración real para el diccionario `suministrador_origen -> suministrador`.
- Se implementa homologación funcional de `empresa` desde `bloque_regulado`.
- Se implementa homologación funcional de `grupo_empresas` desde `bloque_regulado`.
- Se implementa homologación funcional de `suministrador` desde `suministrador_origen`.

#### Cálculo `VENTAR`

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
- Se agrega ejecución operacional mediante:

  ```text
  python -m ventas_interno.cli.regulados --run-config config/runs/regulados_2026.local.toml --month N
  ```

#### Salidas oficiales y técnicas reguladas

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

#### Resumen de envío regulado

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

#### Alertas operacionales reguladas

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

#### Ventas SEN: configuración y orquestación

- Se implementa pipeline integrado de Ventas SEN.
- Se agrega configuración operacional mediante `config/runs/ventas_sen_2026.local.toml`.
- Se agrega manifiesto mensual explícito para resolver insumos por mes.
- Se soportan corridas por:
  - mes único;
  - rango de meses;
  - reconstrucción selectiva con `--rebuild`;
  - acumulación incremental sobre archivo anual existente.
- Se agrega CLI operativa:

  ```text
  python -m ventas_interno.cli.ventas_sen --run-config config/runs/ventas_sen_2026.local.toml --month N
  ```

- Se implementa validación de insumos declarados en manifiesto mensual:
  - ENS Mercado Libre;
  - Tablas Conversión;
  - Balance Físico;
  - Formato Clientes Contratos Dx.
- Se agrega modo `--debug` para imprimir rutas de insumos mensuales y advertencias de nombre de archivo.

#### Ventas SEN: contrato de datos oficial

- Se define contrato oficial de salida para la hoja `DATA`.
- Se define dominio final de `TIPO` en Ventas SEN:
  - `R`: regulado;
  - `L`: cliente libre;
  - `L_D`: cliente libre asociado a distribuidora.
- Se define dominio de origen para ENS Mercado Libre:
  - `LIBRE`;
  - `REGULADO`.
- Se separa explícitamente el `TIPO` fuente del ENS (`LIBRE` / `REGULADO`) del `TIPO` final de Ventas SEN (`R` / `L` / `L_D`).
- Se evita tratar `L` y `L_D` como valores válidos de origen en ENS Mercado Libre.
- Se permite `TIPO = LIBRE` solo como estado intermedio antes de aplicar Balance Físico.

#### Ventas SEN: ingesta ENS Mercado Libre

- Se implementa lectura del archivo mensual `07_ENS_Mercado_Libre_YYMM.xlsx`.
- Se valida existencia del archivo, extensión y hoja esperada.
- Se normalizan encabezados, incluyendo BOM y espacios.
- Se validan columnas requeridas del ENS.
- Se normalizan campos textuales operacionales.
- Se implementa conversión estricta de `MWh`.
- Se implementa modo tolerante controlado `strict_mwh_numeric=False` para permitir correcciones auditables de `MWh` antes de la conversión final.
- Se agrega función para identificar filas cuyo `MWh` no puede convertirse a número.
- Se agrega función para forzar conversión final de `MWh` después de correcciones.
- Se filtran filas del ENS para conservar solo `Tipo = LIBRE`.
- Se descartan filas `Tipo = REGULADO` del ENS en el flujo de libres.
- Se bloquean valores fuente inválidos en `Tipo`, tales como:
  - `L`;
  - `L_D`;
  - `R`;
  - valores vacíos;
  - códigos no reconocidos.

#### Ventas SEN: corrección especial de `MWh` desde Balance Físico

- Se implementa corrección determinística de casos especiales donde `ENS.MWh` viene inválido.
- La corrección se realiza antes de construir la DATA libre.
- La regla implementada es:

  ```text
  ENS.Clave = Balance Físico.clave_medidor
  MWh corregido = Balance Físico.medida3 / (-1000)
  ```

- Se lee `clave_medidor` desde la columna D de la hoja `Balance Físico`.
- Se lee `medida3` desde la columna T de la hoja `Balance Físico`.
- Se calcula `mwh_corregido` como valor auxiliar trazable.
- Se corrigen solo filas `Tipo = LIBRE` con `MWh` no convertible.
- Se mantiene error duro si:
  - `Clave` viene vacía;
  - `Clave` no existe en el lookup correctivo;
  - `medida3` no es numérica;
  - hay claves duplicadas con `medida3` inconsistente.
- Se agrega alerta operacional por cada corrección con código:

  ```text
  ENS_MWH_CORRECTED_FROM_BALANCE_FISICO_MEDIDA3
  ```

- La alerta registra:
  - valor original inválido de `ENS.MWh`;
  - `clave_medidor`;
  - `Balance Físico.medida3`;
  - `MWh_corregido`;
  - año;
  - mes;
  - tipo fuente;
  - clave.

#### Ventas SEN: ingesta Balance Físico

- Se implementa lectura del archivo mensual `Balance_YYMMD.xlsm` o variantes equivalentes.
- Se soportan extensiones `.xlsx` y `.xlsm`.
- Se agregan patrones de búsqueda flexibles para archivos de Balance Físico.
- Se prepara lookup principal `Clave -> TIPO`.
- Se conserva solo clasificación libre permitida:
  - `L`;
  - `L_D`.
- Se descartan en modo operacional otros tipos del Balance Físico que no aplican al flujo de libres:
  - `G`;
  - `R`;
  - `T`;
  - `C_FIN`;
  - `C_FIS`;
  - `N`;
  - otros códigos no libres.
- Se agregan validaciones de duplicados:
  - duplicados idénticos tolerados;
  - duplicados inconsistentes bloqueados.
- Se agrega lookup auxiliar de corrección de MWh:
  - `clave_medidor`;
  - `medida3`;
  - `mwh_corregido`.

#### Ventas SEN: Tablas Conversión

- Se implementa ingesta y uso de `01_Tablas_conversión_YYMM.xlsm`.
- Se prepara lookup de `Barras`.
- Se prepara lookup de `CLIENTES_pto_ret`.
- Se completa desde Tablas Conversión:
  - `PUNTO DE CONEXIÓN`;
  - `REGION`;
  - `SECTOR`;
  - `SUBSECTOR`.
- Se usa `BarraF` del ENS como llave temporal cuando el punto de conexión aún está vacío.
- Se implementa política de duplicados:
  - duplicados inconsistentes en `Barras` generan error;
  - duplicados en `CLIENTES_pto_ret` se tratan con política `first` cuando corresponde al archivo real.

#### Ventas SEN: Formato Clientes Contratos Dx

- Se implementa ingesta de `Formato_Clientes_Contratos_Dx_YYMM.xlsx`.
- Se completa `ID_PC` desde el formato mensual.
- Se valida contrato mínimo de columnas para el cruce.
- Se permiten cruces sin match dejando `ID_PC` vacío, preservando continuidad operacional.

#### Ventas SEN: clasificación final `L` / `L_D`

- Se implementa reemplazo de `TIPO = LIBRE` por `L` o `L_D` desde Balance Físico.
- El cruce principal es exacto y sensible a mayúsculas/minúsculas.
- Si una clave no cruza exacto, se aplica búsqueda especial case-insensitive solo para claves faltantes.
- Se registra alerta cuando la búsqueda especial case-insensitive resuelve un match.
- Se bloquea la corrección automática si una clave case-insensitive es ambigua.
- Se agrega alerta operacional con código:

  ```text
  BALANCE_FISICO_CLAVE_MATCH_CASE_INSENSITIVE
  ```

#### Ventas SEN: registros libres sin clasificación en Balance Físico

- Se implementa tratamiento operacional para claves libres que no existen en Balance Físico.
- Estos registros no se incluyen en la hoja oficial `DATA`, porque no tienen `TIPO` final válido `L` o `L_D`.
- Se preserva el registro completo en hoja auxiliar:

  ```text
  libres_sin_tipo_balance
  ```

- En la hoja auxiliar se conserva el registro con columnas oficiales de Ventas SEN y `TIPO` vacío.
- Se agrega alerta por cada registro retenido con código:

  ```text
  BALANCE_FISICO_TIPO_NOT_FOUND_RECORD_HELD
  ```

- La alerta permite revisar el ENS fuente y corregir manualmente la clave cuando exista un match evidente en Balance Físico.

#### Ventas SEN: diccionarios

- Se implementa aplicación de diccionarios para homologar:
  - suministrador;
  - cliente;
  - retiro cero.
- Se genera hoja `diccionario` en el Excel final.
- Se publican bloques de diccionario con nombres operacionales:
  - `SUMINISTRADOR`;
  - `CLIENTES`;
  - `RETIRO_CERO`.
- Se evita publicar el bloque de suministradores con el nombre genérico `ENTIDADES`.

#### Ventas SEN: salida Excel anual

- Se implementa generación de archivo anual:

  ```text
  Ventas_SEN_YYYY.xlsx
  ```

- Se agrega hoja oficial `DATA`.
- Se agrega hoja `resumen_tipo_mes`.
- Se agrega hoja `resumen_detallado`.
- Se agrega hoja `alertas`.
- Se agrega hoja `diccionario`.
- Se agrega hoja auxiliar `libres_sin_tipo_balance`.
- Se elimina la hoja legacy `TD` de la salida oficial.
- Se agrega gráfico de columnas apiladas en `resumen_tipo_mes` para mostrar energía mensual por tipo:
  - `R`;
  - `L`;
  - `L_D`.
- Se agrega tabla fuente auxiliar oculta para alimentar el gráfico con meses legibles.
- Se estandariza zoom de hojas en 80%.
- Se desactivan gridlines en las hojas de salida.
- Se aplican formatos de encabezado, filtros, congelamiento de paneles, anchos de columnas y formatos numéricos.
- Se garantiza que las hojas operacionales existan aunque no tengan registros.

#### Ventas SEN: alertas operacionales

- Se integra la hoja `alertas` con alertas de validación y alertas propias del pipeline.
- Se estandariza estructura de alertas con columnas:
  - severidad;
  - código;
  - mensaje;
  - fila;
  - columna;
  - valor;
  - año;
  - mes;
  - tipo;
  - clave.
- Se agregan alertas para:
  - correcciones de `MWh` desde Balance Físico;
  - matches case-insensitive contra Balance Físico;
  - registros libres retenidos por falta de clasificación `L` / `L_D`.
- Se mantiene continuidad operacional cuando una condición puede ser revisada manualmente sin comprometer la DATA oficial.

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
- Se agregan y actualizan pruebas unitarias de Ventas SEN para:
  - ENS Mercado Libre;
  - Balance Físico;
  - Tablas Conversión;
  - Formato Clientes Contratos Dx;
  - enriquecimiento de REGION/SECTOR/SUBSECTOR/PUNTO;
  - clasificación final `L` / `L_D`;
  - salida Excel;
  - alertas;
  - diccionarios;
  - gráfico de resumen;
  - zoom de hojas.
- Se eliminan dependencias de tests hacia módulos legacy inexistentes:
  - `ventas_interno.business.ventas_sen_tipo_libre`;
  - `ventas_interno.business.ventas_sen_id_pc`;
  - `ventas_interno.business.ventas_sen_enriquecimiento_conversion`.
- Se reorientan tests legacy hacia funciones vigentes del pipeline.
- Se corrige la suite para eliminar skips involuntarios por `pytest.importorskip`.

### Changed

#### Regulados

- Se ajusta el comportamiento base de `VENTAR` para que Mataquito no quede hardcodeado como `R`.
- Se deja Mataquito como cálculo `C` por defecto.
- Se mueve cualquier comportamiento especial de Mataquito a configuración explícita en `config/ventar.regulados.toml`.
- Se actualiza el contrato mínimo de columnas requeridas para `VENTAR`:
  - `kwh_punto_suministro` es obligatorio para cálculo estándar;
  - `fisico_kwh` solo es obligatorio cuando existe una regla activa que lo usa.
- Se ordenan las hojas del Excel oficial de regulados como:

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

#### Ventas SEN

- Se cambia el modelo de `TIPO` fuente del ENS para usar `LIBRE` / `REGULADO`, no `L` / `L_D`.
- Se mueve la clasificación final `L` / `L_D` a la etapa de Balance Físico.
- Se cambia la lectura de ENS dentro del pipeline a modo tolerante controlado para permitir correcciones de `MWh`.
- Se mantiene la lectura estricta de ENS por defecto cuando se usa la ingesta directamente.
- Se cambia el tratamiento de registros libres sin clasificación en Balance Físico:
  - antes: error duro;
  - ahora: registro retenido en hoja auxiliar y alerta operacional.
- Se cambia el nombre publicado del bloque de diccionario desde `ENTIDADES` a `SUMINISTRADOR`.
- Se reemplaza la hoja legacy `TD` por reportes explícitos `resumen_tipo_mes` y `resumen_detallado`.
- Se mejora la presentación de la salida Excel:
  - gráfico de resumen;
  - zoom uniforme;
  - gridlines desactivados;
  - hojas ordenadas;
  - diccionario publicado en formato operacional.

### Fixed

#### Regulados

- Se corrige error en el formateo de ancho de columnas Excel cuando la hoja `alertas` contiene valores numéricos, nulos o mixtos.

  ```text
  TypeError: object of type 'float' has no len()
  ```

- Se robustece el cálculo de ancho visible de columnas para no asumir que todos los valores son texto.
- Se corrige la escritura acumulativa del Excel anual al procesar más de un mes con hoja `alertas`.
- Se corrigen pruebas unitarias obsoletas que esperaban Mataquito como `R` por defecto.
- Se corrige el contrato de pruebas asociado a `fisico_kwh`, dejándolo condicionado al uso de reglas especiales.

#### Ventas SEN

- Se corrige falla en febrero 2026 causada por valores `MWh` inválidos en ENS Mercado Libre, por ejemplo textos de notación científica incompleta.
- Se corrige el flujo para que esos casos se resuelvan con la regla oficial de respaldo `Balance Físico.medida3 / (-1000)`.
- Se corrige caída del proceso cuando claves libres del ENS no existían en Balance Físico.
- Se evita incorporar a `DATA` registros sin `TIPO` final válido.
- Se preservan registros sin clasificación en una hoja auxiliar para revisión manual.
- Se corrige la alineación entre filas ENS libres y DATA libre al usar `BarraF` como llave temporal.
- Se corrige la lectura de `Balance Físico` para soportar archivos `.xlsm` además de `.xlsx`.
- Se corrige la política de duplicados en Tablas Conversión para adaptarse a los archivos reales.
- Se corrige el contrato de `CLIENTES_pto_ret` para permitir duplicados operacionales cuando no afectan el resultado.
- Se corrige validación de salida para rechazar `TIPO = LIBRE` en la hoja final `DATA`.
- Se corrige generación de hoja `diccionario` para publicar `SUMINISTRADOR` y no `ENTIDADES`.
- Se corrige la salida Excel para eliminar la hoja legacy `TD`.
- Se corrige gráfico de `resumen_tipo_mes` para usar meses legibles y series `R`, `L`, `L_D`.
- Se corrigen tests legacy que permanecían en estado skipped por módulos eliminados.
- Se corrige la suite unitaria de Ventas SEN para que refleje el diseño vigente del pipeline.

### Pending

#### Cierre regulados

- Comparación automática contra archivo manual `Ventas Reguladas.xlsx`.
- Auditoría completa de ejecución.
- Reporte formal de diferencias contra proceso manual.
- Validaciones adicionales de negocio que puedan definirse después de revisar corridas oficiales.
- Empaquetado de una versión formal `v0.1.0`.

#### Cierre Ventas SEN

- Comparación formal de `Ventas_SEN_YYYY.xlsx` contra archivo manual vigente.
- Revisión funcional de enero a mayo 2026 contra proceso manual.
- Validación de totales mensuales por tipo `R`, `L` y `L_D`.
- Revisión operacional de hoja `alertas`.
- Revisión operacional de hoja `libres_sin_tipo_balance`.
- Decidir si la hoja `libres_sin_tipo_balance` debe formar parte permanente del contrato de salida o mantenerse como hoja auxiliar de control.
- Agregar documentación formal de:
  - regla correctiva de `MWh` desde `medida3`;
  - tratamiento de claves sin clasificación;
  - alertas operacionales Ventas SEN.
- Empaquetado de una versión formal para Ventas SEN cuando la corrida oficial completa sea revisada.

---

## v0.2.0 - Pendiente

Versión formal objetivo para automatización de Ventas SEN.

### Alcance previsto

- Lectura de ventas reguladas ya generadas.
- Lectura de ENS Mercado Libre.
- Lectura de Tablas Conversión.
- Lectura de Balance Físico.
- Lectura de Formato Clientes Contratos Dx.
- Construcción de registros `R`, `L` y `L_D`.
- Corrección trazable de `MWh` inválido desde Balance Físico.
- Tratamiento operativo de registros libres sin clasificación en Balance Físico.
- Aplicación de diccionarios.
- Generación de Excel anual oficial acumulativo.
- Generación de hojas:
  - `DATA`;
  - `resumen_tipo_mes`;
  - `resumen_detallado`;
  - `alertas`;
  - `diccionario`;
  - `libres_sin_tipo_balance`.
- CLI operativa para corridas mensuales y por rango.
- Validaciones estructurales y alertas operacionales.
- Pruebas unitarias e integración sin archivos productivos reales.

### Criterio de cierre

La versión `v0.2.0` podrá cerrarse cuando se cumplan las siguientes condiciones:

- tests completos pasan correctamente;
- corrida oficial 2026 se ejecuta sin errores para los meses habilitados;
- Excel oficial contiene las hojas esperadas;
- `DATA` contiene solo tipos válidos `R`, `L` y `L_D`;
- las correcciones de `MWh` quedan registradas en `alertas`;
- los registros sin clasificación quedan disponibles en `libres_sin_tipo_balance`;
- resultados son revisados contra el proceso manual vigente;
- diferencias relevantes quedan explicadas o corregidas;
- configuración local sensible queda fuera de Git;
- no se versionan outputs productivos ni archivos temporales;
- el commit de cierre queda etiquetado con tag formal.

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
