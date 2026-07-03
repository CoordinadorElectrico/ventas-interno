# Homologación de regulados

## Objetivo

La homologación de regulados transforma identificadores operacionales provenientes del Balance mensual en campos normalizados usados por el proceso de Ventas Interno v0.1.

La etapa agrega tres campos de negocio:

* `empresa`
* `grupo_empresas`
* `suministrador`

Esta etapa no calcula energía, no calcula VENTAR, no lee Excel y no genera salidas oficiales. Su responsabilidad es exclusivamente aplicar diccionarios de homologación, detectar claves no homologadas y preservar trazabilidad.

---

## Alcance v0.1

Incluido en esta rama:

* Homologación de `empresa` desde `bloque_regulado`.
* Homologación de `grupo_empresas` desde `bloque_regulado`.
* Homologación de `suministrador` desde `suministrador_origen`.
* Uso de diccionarios configurables.
* Detección de claves no homologadas en modo estricto.
* Modo no estricto para exploración.
* Preservación de columnas previas.
* Preservación de trazabilidad de origen.
* Pruebas unitarias sin balances reales.

Fuera de alcance de esta etapa:

* Lectura directa de archivos Excel.
* Normalización de columnas crudas.
* Cálculo de `VENTAR`.
* Cálculo o recálculo de `tipo_calculo`.
* Generación de Excel oficial.
* Comparación automática contra `Ventas Reguladas.xlsx`.
* CLI operativa de v0.1.
* Ejecución anual completa.

---

## Fuente funcional

La referencia funcional proviene de la hoja `Data` del archivo manual:

```text
Ventas Reguladas.xlsx
```

En esa hoja, los campos `EMPRESA` y `GRUPO_EMPRESAS` se obtienen mediante búsquedas sobre el campo `Bloque Regulado`.

La lógica manual equivalente es:

```text
empresa = BUSCARV(bloque_regulado; diccionario; 2; 0)
grupo_empresas = BUSCARV(bloque_regulado; diccionario; 3; 0)
```

Por lo tanto, la relación correcta es:

```text
bloque_regulado -> empresa
bloque_regulado -> grupo_empresas
```

No debe usarse la relación:

```text
empresa -> grupo_empresas
```

---

## Regla correcta para EMPRESA

El campo `empresa` se obtiene buscando el valor de `bloque_regulado` en el diccionario real de bloques regulados.

Regla conceptual:

```text
empresa = diccionario_empresa_by_bloque_regulado[bloque_regulado]
```

Equivalente manual:

```text
empresa = BUSCARV(bloque_regulado; diccionario; 2; 0)
```

Ejemplos representativos:

| bloque_regulado            | empresa               |
| -------------------------- | --------------------- |
| `SUM_CEC_A`                | `CEC`                 |
| `SUM_CGED_A_N`             | `CGE`                 |
| `SUM_CGED_EX_EMELECTRIC_A` | `CGE (EX-EMELECTRIC)` |
| `SUM_CHILECTRA_L`          | ``                    |
| `SUM_FRONTEL_A`            | `Frontel`             |
| `SUM_MATAQUITO_A`          | `MATAQUITO`           |

El caso `SUM_CHILECTRA_L` tiene valor vacío en la referencia manual. Por lo tanto, no debe tratarse como clave no homologada si existe explícitamente en el diccionario con valor vacío.

---

## Regla correcta para GRUPO_EMPRESAS

El campo `grupo_empresas` también se obtiene buscando directamente el valor de `bloque_regulado` en el diccionario real.

Regla conceptual:

```text
grupo_empresas = diccionario_grupo_by_bloque_regulado[bloque_regulado]
```

Equivalente manual:

```text
grupo_empresas = BUSCARV(bloque_regulado; diccionario; 3; 0)
```

Ejemplos representativos:

| bloque_regulado            | grupo_empresas |
| -------------------------- | -------------- |
| `SUM_CEC_A`                | `OTRO`         |
| `SUM_CGED_A_N`             | `CGE`          |
| `SUM_CGED_EX_EMELECTRIC_A` | `CGE`          |
| `SUM_CHILECTRA_L`          | ``             |
| `SUM_FRONTEL_A`            | `GRUPO SAESA`  |
| `SUM_MATAQUITO_A`          | `OTRO`         |

La homologación de `grupo_empresas` no debe depender del valor de `empresa`.

---

## Regla para SUMINISTRADOR

El campo `suministrador` se obtiene desde `suministrador_origen` usando el diccionario real de suministradores.

Regla conceptual:

```text
suministrador = diccionario_suministrador_by_origen[suministrador_origen]
```

Ejemplos representativos:

| suministrador_origen | suministrador                         |
| -------------------- | ------------------------------------- |
| `ACCIONA_ENERGIA`    | `ACCIONA ENERGÍA CHILE HOLDINGS S.A.` |
| `AELA_GENERACION`    | `AELA GENERACIÓN S.A.`                |
| `CABO_LEONES`        | `PARQUE EÓLICO CABO LEONES I S.A.`    |
| `CABO_LEONES_II`     | `Ibereólica Cabo Leones II S.A.`      |
| `CABO_LEONES_III`    | `PE Cabo Leones III SpA`              |

---

## Archivo de configuración real

La configuración real de homologación queda en:

```text
config/homologation.regulados.toml
```

Debe contener estas secciones:

```toml
[homologation]

[homologation.columns]

[homologation.empresa_by_bloque_regulado]

[homologation.grupo_by_bloque_regulado]

[homologation.suministrador_by_origen]
```

La sección `empresa_by_bloque_regulado` contiene la relación:

```text
bloque_regulado -> empresa
```

La sección `grupo_by_bloque_regulado` contiene la relación:

```text
bloque_regulado -> grupo_empresas
```

La sección `suministrador_by_origen` contiene la relación:

```text
suministrador_origen -> suministrador
```

---

## Archivo de configuración ejemplo

El archivo:

```text
config/homologation.example.toml
```

solo muestra una estructura mínima ilustrativa.

No debe usarse como diccionario productivo completo.

---

## Entrada esperada

La entrada típica de homologación es `stg_regulados`.

Columnas mínimas requeridas:

| columna                | descripción                                                                          |
| ---------------------- | ------------------------------------------------------------------------------------ |
| `bloque_regulado`      | Identificador de bloque regulado usado como llave para `empresa` y `grupo_empresas`. |
| `suministrador_origen` | Identificador original de suministrador usado como llave para `suministrador`.       |

La entrada puede contener más columnas. La homologación debe preservarlas.

Ejemplo de columnas que pueden venir desde etapas previas:

* `year`
* `month`
* `yymm`
* `bloque_regulado`
* `suministrador_origen`
* `kwh_punto_suministro`
* `porcentaje`
* `fisico_kwh`
* `monetario_clp`
* `source_file`
* `source_path`
* `source_sheet`
* `source_row`

---

## Salida esperada

La salida conceptual es:

```text
regulados_homologados
```

Debe contener todas las columnas de entrada más:

| columna          | descripción                                            |
| ---------------- | ------------------------------------------------------ |
| `empresa`        | Empresa homologada desde `bloque_regulado`.            |
| `grupo_empresas` | Grupo empresarial homologado desde `bloque_regulado`.  |
| `suministrador`  | Suministrador homologado desde `suministrador_origen`. |

Las columnas homologadas deben quedar al final del DataFrame para facilitar inspección.

---

## Orden operacional recomendado

El orden recomendado para v0.1 es:

```text
read_asignacion_dx()
-> normalize_regulados()
-> homologate_regulados()
-> calculate_ventar()
-> salida regulada
```

La homologación debe ejecutarse antes de `calculate_ventar()` porque reglas posteriores, como Mataquito y empresa cero, pueden depender del campo `empresa`.

---

## Modo estricto

En modo estricto:

```toml
strict = true
```

cualquier clave no homologada debe provocar error.

Esto aplica a:

* `bloque_regulado` sin empresa.
* `bloque_regulado` sin grupo_empresas.
* `suministrador_origen` sin suministrador.

El error debe informar:

* Columna fuente.
* Columna destino.
* Cantidad de filas afectadas.
* Cantidad de claves distintas afectadas.
* Ejemplos de claves no homologadas.

---

## Modo no estricto

En modo no estricto:

```toml
strict = false
```

las claves no homologadas quedan como valores nulos.

Este modo sirve para exploración, levantamiento de brechas y diagnóstico inicial, pero no debe usarse para una ejecución oficial sin revisión.

---

## Tratamiento de valores vacíos explícitos

Si una clave existe en el diccionario y su valor homologado es vacío, debe considerarse una homologación válida.

Ejemplo:

```toml
SUM_CHILECTRA_L = ""
```

Esto no es equivalente a una clave faltante.

Una clave faltante es aquella que no existe en el diccionario.

---

## Normalización de claves

La homologación debe permitir, por defecto:

* Limpieza de espacios exteriores.
* Limpieza de BOM.
* Limpieza de espacios no separables.
* Matching no sensible a mayúsculas/minúsculas.

Esto evita fallas artificiales por detalles de formato.

---

## Criterios mínimos de aceptación

La etapa se considera correcta si:

1. `empresa` se obtiene desde `bloque_regulado`.
2. `grupo_empresas` se obtiene desde `bloque_regulado`.
3. `grupo_empresas` no se obtiene desde `empresa`.
4. `suministrador` se obtiene desde `suministrador_origen`.
5. No quedan referencias a la lógica obsoleta de grupo por empresa en código, tests ni configuración.
6. El archivo `config/homologation.regulados.toml` contiene los diccionarios reales conocidos.
7. El archivo `config/homologation.example.toml` contiene solo ejemplos mínimos.
8. Los tests unitarios no leen balances reales.
9. Las columnas previas y la trazabilidad se preservan.
10. Las claves no homologadas fallan en modo estricto.

---

## Pruebas representativas obligatorias

Los tests deben cubrir como mínimo:

| bloque_regulado            | empresa esperada      | grupo_empresas esperado |
| -------------------------- | --------------------- | ----------------------- |
| `SUM_CEC_A`                | `CEC`                 | `OTRO`                  |
| `SUM_CGED_A_N`             | `CGE`                 | `CGE`                   |
| `SUM_CGED_EX_EMELECTRIC_A` | `CGE (EX-EMELECTRIC)` | `CGE`                   |
| `SUM_CHILECTRA_L`          | ``                    | ``                      |
| `SUM_FRONTEL_A`            | `Frontel`             | `GRUPO SAESA`           |
| `SUM_MATAQUITO_A`          | `MATAQUITO`           | `OTRO`                  |

También deben cubrir:

* Bloque no homologado en modo estricto.
* Bloque sin grupo en modo estricto.
* Suministrador no homologado en modo estricto.
* Modo no estricto.
* DataFrame de entrada no mutado.
* Columnas de salida ya existentes.
* Configuración inválida.
* Diccionarios inválidos.
