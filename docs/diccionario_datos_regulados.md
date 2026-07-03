# Diccionario de datos regulados

## Objetivo

Este documento define los campos utilizados en el flujo v0.1 de Ventas Interno para ventas reguladas.

El objetivo es mantener un contrato claro entre las etapas de:

```text
ingesta
normalización
homologación
cálculo VENTAR
salida regulada
```

---

## Orden operacional recomendado v0.1

El flujo recomendado es:

```text
read_asignacion_dx()
-> normalize_regulados()
-> homologate_regulados()
-> calculate_ventar()
-> salida regulada
```

La homologación ocurre antes del cálculo de VENTAR porque reglas de negocio posteriores pueden depender del campo `empresa`.

---

## 1. Campos crudos desde Balance

Fuente:

```text
Balance_YYMMD.xlsm
```

Hoja:

```text
Asignación DX
```

Encabezados:

```text
fila 4
```

Columnas crudas mínimas utilizadas:

| columna original         | descripción                                                                                |
| ------------------------ | ------------------------------------------------------------------------------------------ |
| `Bloque Regulado`        | Identificador de bloque regulado. Es la llave para homologar `empresa` y `grupo_empresas`. |
| `Suministrador`          | Identificador original de suministrador. Es la llave para homologar `suministrador`.       |
| `kWh Punto Suministro 1` | Energía en kWh en punto de suministro.                                                     |
| `%`                      | Porcentaje asociado al registro.                                                           |
| `Físico [KWh]`           | Valor físico en kWh.                                                                       |
| `Monetario [$]`          | Valor monetario en pesos.                                                                  |

---

## 2. Dataset `raw_asignacion_dx`

Dataset producido por:

```text
read_asignacion_dx()
```

Este dataset conserva los nombres crudos provenientes de la hoja `Asignación DX` y agrega trazabilidad de origen.

Campos esperados de trazabilidad:

| campo          | descripción                          |
| -------------- | ------------------------------------ |
| `source_file`  | Nombre del archivo de origen.        |
| `source_path`  | Ruta del archivo de origen.          |
| `source_sheet` | Hoja de origen.                      |
| `source_row`   | Fila original aproximada en Excel.   |
| `year`         | Año operacional informado al lector. |
| `month`        | Mes operacional informado al lector. |
| `yymm`         | Periodo en formato YYMM.             |

---

## 3. Dataset `stg_regulados`

Dataset producido por:

```text
normalize_regulados()
```

Este dataset normaliza nombres de columnas y tipos básicos. No agrega campos homologados y no calcula VENTAR.

Campos esperados:

| campo                  | tipo conceptual | descripción                                               |
| ---------------------- | --------------: | --------------------------------------------------------- |
| `year`                 |          entero | Año operacional.                                          |
| `month`                |          entero | Mes operacional.                                          |
| `yymm`                 |           texto | Periodo operacional en formato YYMM.                      |
| `bloque_regulado`      |           texto | Bloque regulado normalizado desde `Bloque Regulado`.      |
| `suministrador_origen` |           texto | Suministrador original normalizado desde `Suministrador`. |
| `kwh_punto_suministro` |        numérico | Valor de `kWh Punto Suministro 1`.                        |
| `porcentaje`           |        numérico | Valor de `%`.                                             |
| `fisico_kwh`           |        numérico | Valor de `Físico [KWh]`.                                  |
| `monetario_clp`        |        numérico | Valor de `Monetario [$]`.                                 |
| `source_file`          |           texto | Nombre del archivo de origen.                             |
| `source_path`          |           texto | Ruta del archivo de origen.                               |
| `source_sheet`         |           texto | Hoja de origen.                                           |
| `source_row`           |          entero | Fila original aproximada.                                 |

Campos que no deben existir todavía en `stg_regulados`:

* `empresa`
* `grupo_empresas`
* `suministrador`
* `tipo_calculo`
* `ventar_mwh`

---

## 4. Dataset `regulados_homologados`

Dataset producido por:

```text
homologate_regulados()
```

Este dataset conserva todas las columnas de `stg_regulados` y agrega campos homologados.

Campos agregados:

| campo            | descripción                                            |
| ---------------- | ------------------------------------------------------ |
| `empresa`        | Empresa homologada desde `bloque_regulado`.            |
| `grupo_empresas` | Grupo empresarial homologado desde `bloque_regulado`.  |
| `suministrador`  | Suministrador homologado desde `suministrador_origen`. |

---

## 5. Regla de homologación de `empresa`

El campo `empresa` se obtiene desde `bloque_regulado`.

Regla equivalente al archivo manual:

```text
empresa = BUSCARV(bloque_regulado; diccionario; 2; 0)
```

Relación correcta:

```text
bloque_regulado -> empresa
```

Ejemplos:

| bloque_regulado            | empresa               |
| -------------------------- | --------------------- |
| `SUM_CEC_A`                | `CEC`                 |
| `SUM_CGED_A_N`             | `CGE`                 |
| `SUM_CGED_EX_EMELECTRIC_A` | `CGE (EX-EMELECTRIC)` |
| `SUM_CHILECTRA_L`          | ``                    |
| `SUM_FRONTEL_A`            | `Frontel`             |
| `SUM_MATAQUITO_A`          | `MATAQUITO`           |

---

## 6. Regla de homologación de `grupo_empresas`

El campo `grupo_empresas` se obtiene directamente desde `bloque_regulado`.

Regla equivalente al archivo manual:

```text
grupo_empresas = BUSCARV(bloque_regulado; diccionario; 3; 0)
```

Relación correcta:

```text
bloque_regulado -> grupo_empresas
```

Relación incorrecta:

```text
empresa -> grupo_empresas
```

La relación incorrecta no debe usarse en código, configuración, documentación ni tests.

Ejemplos:

| bloque_regulado            | grupo_empresas |
| -------------------------- | -------------- |
| `SUM_CEC_A`                | `OTRO`         |
| `SUM_CGED_A_N`             | `CGE`          |
| `SUM_CGED_EX_EMELECTRIC_A` | `CGE`          |
| `SUM_CHILECTRA_L`          | ``             |
| `SUM_FRONTEL_A`            | `GRUPO SAESA`  |
| `SUM_MATAQUITO_A`          | `OTRO`         |

---

## 7. Regla de homologación de `suministrador`

El campo `suministrador` se obtiene desde `suministrador_origen`.

Relación correcta:

```text
suministrador_origen -> suministrador
```

Ejemplos:

| suministrador_origen | suministrador                         |
| -------------------- | ------------------------------------- |
| `ACCIONA_ENERGIA`    | `ACCIONA ENERGÍA CHILE HOLDINGS S.A.` |
| `AELA_GENERACION`    | `AELA GENERACIÓN S.A.`                |
| `CABO_LEONES`        | `PARQUE EÓLICO CABO LEONES I S.A.`    |
| `CABO_LEONES_II`     | `Ibereólica Cabo Leones II S.A.`      |
| `CABO_LEONES_III`    | `PE Cabo Leones III SpA`              |

---

## 8. Configuración asociada

Archivo real:

```text
config/homologation.regulados.toml
```

Archivo ejemplo:

```text
config/homologation.example.toml
```

Secciones requeridas en el archivo real:

```toml
[homologation]

[homologation.columns]

[homologation.empresa_by_bloque_regulado]

[homologation.grupo_by_bloque_regulado]

[homologation.suministrador_by_origen]
```

No debe existir una sección de configuración que derive `grupo_empresas` desde `empresa`.

---

## 9. Dataset `regulados_con_ventar`

Dataset producido por:

```text
calculate_ventar()
```

Este dataset toma como entrada recomendada `regulados_homologados`.

Campos agregados:

| campo          | descripción                           |
| -------------- | ------------------------------------- |
| `tipo_calculo` | Tipo de cálculo aplicado para VENTAR. |
| `ventar_mwh`   | Valor VENTAR en MWh.                  |

Regla general:

```text
ventar_mwh = kwh_punto_suministro / 1000
```

Regla empresa cero:

```text
si empresa == "0": ventar_mwh = 0
```

Regla Mataquito:

```text
si empresa == "MATAQUITO": ventar_mwh = -fisico_kwh / 1000
```

---

## 10. Campos pendientes de salida regulada

La salida regulada anual o mensual aún queda fuera de esta etapa.

Campos esperados para etapas posteriores pueden incluir:

| campo                  | descripción                                           |
| ---------------------- | ----------------------------------------------------- |
| `MES`                  | Mes de salida.                                        |
| `EMPRESA`              | Empresa en formato de salida manual.                  |
| `GRUPO_EMPRESAS`       | Grupo de empresas en formato de salida manual.        |
| `Bloque Regulado`      | Bloque regulado en formato de salida manual.          |
| `Generador`            | Generador o suministrador según formato manual.       |
| `kWh Punto Suministro` | Energía original de salida.                           |
| `%`                    | Porcentaje de salida.                                 |
| `Físico [KWh]`         | Físico en formato de salida.                          |
| `Monetario [$]`        | Monetario en formato de salida.                       |
| `SUMINISTRADOR`        | Suministrador homologado.                             |
| `VENTAR`               | VENTAR en MWh.                                        |
| `¿MATAQUITO?`          | Indicador manual asociado a caso Mataquito si aplica. |

---

## 11. Trazabilidad por etapa

| etapa         | dataset                 | responsabilidad                                       |
| ------------- | ----------------------- | ----------------------------------------------------- |
| Ingesta       | `raw_asignacion_dx`     | Leer hoja `Asignación DX` y preservar trazabilidad.   |
| Normalización | `stg_regulados`         | Renombrar columnas y convertir tipos.                 |
| Homologación  | `regulados_homologados` | Agregar `empresa`, `grupo_empresas`, `suministrador`. |
| Cálculo       | `regulados_con_ventar`  | Agregar `tipo_calculo` y `ventar_mwh`.                |
| Salida        | pendiente               | Generar archivo oficial regulado.                     |

---

## 12. Resumen de transformación de nombres

| origen                   | staging                | homologación/salida                     |
| ------------------------ | ---------------------- | --------------------------------------- |
| `Bloque Regulado`        | `bloque_regulado`      | llave para `empresa` y `grupo_empresas` |
| `Suministrador`          | `suministrador_origen` | llave para `suministrador`              |
| `kWh Punto Suministro 1` | `kwh_punto_suministro` | base de cálculo estándar VENTAR         |
| `%`                      | `porcentaje`           | porcentaje preservado                   |
| `Físico [KWh]`           | `fisico_kwh`           | base de cálculo caso Mataquito          |
| `Monetario [$]`          | `monetario_clp`        | valor monetario preservado              |

---

## 13. Validaciones de contrato

La homologación debe fallar si faltan columnas requeridas:

* `bloque_regulado`
* `suministrador_origen`

La homologación debe fallar si las columnas de salida ya existen y no se permite sobrescritura:

* `empresa`
* `grupo_empresas`
* `suministrador`

La homologación debe fallar en modo estricto si existen claves no homologadas.

---

## 14. Observaciones metodológicas

1. `empresa` y `grupo_empresas` se homologan desde la misma llave: `bloque_regulado`.
2. `grupo_empresas` no debe derivarse desde `empresa`.
3. Los diccionarios reales deben vivir en configuración o fuente externa controlada, no hardcodeados en Python.
4. Los tests unitarios pueden usar diccionarios sintéticos o casos reales representativos, pero no deben leer balances reales.
5. Los valores vacíos explícitos en diccionario son válidos si la clave existe.
6. La ausencia de clave es un error en modo estricto.
