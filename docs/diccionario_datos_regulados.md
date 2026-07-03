# Diccionario de datos regulados v0.1

Este documento describe los campos usados en el procesamiento de ventas reguladas para la versión `v0.1`.

La versión `v0.1` se construye por etapas:

1. Ingesta cruda desde la hoja `Asignación DX`.
2. Normalización de regulados.
3. Cálculo `VENTAR`.
4. Excepción Mataquito configurable.
5. Homologaciones reguladas.
6. Salida mensual/anual regulada.

Este documento separa los campos por etapa para evitar mezclar datos crudos, datos normalizados, datos calculados y datos finales.

---

## 1. Campos crudos de entrada desde Balance Asignación DX

Estos campos provienen directamente de la hoja `Asignación DX` del archivo `Balance_YYMMD.xlsm`.

| Campo origen | Descripción |
|---|---|
| `Bloque Regulado` | Bloque regulado informado en el Balance. |
| `Suministrador` | Suministrador informado en el Balance. |
| `kWh Punto Suministro 1` | Energía en kWh informada para el punto de suministro 1. |
| `%` | Porcentaje de asignación informado en la hoja `Asignación DX`. |
| `Físico [KWh]` | Energía física en kWh. Puede venir con signo negativo por convención de retiro. |
| `Monetario [$]` | Monto monetario en pesos chilenos. |

---

## 2. Dataset crudo de ingesta: `raw_asignacion_dx`

Este dataset corresponde a la salida de la función de ingesta `read_asignacion_dx()`.

Todavía conserva los nombres originales del Excel. Su objetivo es representar fielmente lo leído desde el archivo Balance, agregando metadatos mínimos de trazabilidad.

| Campo | Tipo esperado | Descripción |
|---|---|---|
| `Bloque Regulado` | texto | Bloque regulado leído desde la hoja `Asignación DX`. |
| `Suministrador` | texto | Suministrador original leído desde la hoja `Asignación DX`. |
| `kWh Punto Suministro 1` | crudo | Energía leída desde Excel. En esta etapa aún no se fuerza la conversión numérica final. |
| `%` | crudo | Porcentaje leído desde Excel. |
| `Físico [KWh]` | crudo | Energía física leída desde Excel. |
| `Monetario [$]` | crudo | Monto monetario leído desde Excel. |
| `source_file` | texto | Nombre del archivo Balance de origen. Ejemplo: `Balance_2605D.xlsm`. |
| `source_path` | texto | Ruta completa local del archivo Balance usado. |
| `source_sheet` | texto | Hoja de origen. Para `v0.1` debe ser `Asignación DX`. |
| `source_row` | entero | Fila original del Excel desde donde proviene el registro. |
| `year` | entero | Año de proceso. Ejemplo: `2026`. |
| `month` | entero | Mes de proceso. Ejemplo: `5`. |
| `yymm` | texto | Periodo en formato YYMM. Ejemplo: `2605`. |

---

## 3. Dataset staging regulados: `stg_regulados`

Este dataset corresponde a la salida normalizada de la ingesta de `Asignación DX`.

Todavía no contiene cálculo `VENTAR`, homologación de empresa, homologación de grupo ni homologación de suministrador.

Su objetivo es dejar los datos crudos del Balance en una estructura interna limpia, tipada y lista para las reglas de negocio posteriores.

| Campo | Tipo esperado | Descripción |
|---|---|---|
| `year` | entero | Año de proceso. Ejemplo: `2026`. |
| `month` | entero | Mes de proceso. Ejemplo: `5` para mayo. |
| `yymm` | texto | Periodo en formato YYMM. Ejemplo: `2605`. |
| `bloque_regulado` | texto | Bloque regulado informado en la hoja `Asignación DX`. Proviene de `Bloque Regulado`. |
| `suministrador_origen` | texto | Suministrador original informado en el Balance. Proviene de `Suministrador`. Todavía no está homologado. |
| `kwh_punto_suministro` | numérico | Energía informada en `kWh Punto Suministro 1`. Está en kWh. |
| `porcentaje` | numérico | Porcentaje informado en la columna `%` de `Asignación DX`. |
| `fisico_kwh` | numérico | Energía física informada en `Físico [KWh]`. Está en kWh y puede venir con signo negativo por convención de retiro. |
| `monetario_clp` | numérico | Valor monetario informado en `Monetario [$]`. Está en pesos chilenos. |
| `source_file` | texto | Nombre del archivo Balance de origen. Ejemplo: `Balance_2605D.xlsm`. |
| `source_path` | texto | Ruta completa del archivo de origen utilizado en la ejecución local. |
| `source_sheet` | texto | Hoja Excel de origen. Para `v0.1` debe ser `Asignación DX`. |
| `source_row` | entero | Fila original del Excel desde donde proviene el registro. Sirve para trazabilidad y auditoría. |

---

## 4. Dataset de negocio regulados: `regulados_con_ventar`

Este dataset corresponde a la salida de aplicar las reglas de cálculo `VENTAR` sobre `stg_regulados`.

Conserva las columnas staging y agrega campos de negocio calculados.

| Campo | Tipo esperado | Descripción |
|---|---|---|
| `tipo_calculo` | texto | Tipo de regla aplicada para calcular `VENTAR`. Por defecto `C`. Para excepciones puede ser `R`. |
| `ventar_mwh` | numérico | Energía calculada en MWh para ventas reguladas. |

### Regla estándar

La regla estándar convierte la energía del punto de suministro desde kWh a MWh:

```text
ventar_mwh = kwh_punto_suministro / 1000
```

En esta regla:

- `kwh_punto_suministro` está en kWh.
- `ventar_mwh` queda en MWh.
- `tipo_calculo` queda como `C`.

### Regla especial: empresa cero

La regla heredada de la planilla manual indica que, si la empresa homologada es `0`, entonces `VENTAR` debe ser `0`:

```text
ventar_mwh = 0
```

En esta regla:

- Se requiere una columna futura `empresa`.
- La condición de aplicación es `empresa = 0`.
- `tipo_calculo` se mantiene como `C`.
- Esta regla debe evaluarse antes que otras excepciones.

### Regla especial: Mataquito

La excepción Mataquito usa energía física con signo invertido:

```text
ventar_mwh = -fisico_kwh / 1000
```

En esta regla:

- Se requiere una columna futura `empresa`.
- La condición de aplicación es `empresa = MATAQUITO`.
- `fisico_kwh` está en kWh.
- `ventar_mwh` queda en MWh.
- `tipo_calculo` queda como `R`.

La regla especial debe aplicarse mediante configuración, no mediante lógica dispersa en distintos módulos.

---

## 5. Campos futuros de homologación y salida regulada

Los siguientes campos no pertenecen a la ingesta, normalización ni cálculo directo de `VENTAR`.

Se incorporarán en etapas posteriores de `v0.1`, principalmente en módulos de homologación y preparación de salida.

| Campo | Etapa futura | Descripción |
|---|---|---|
| `empresa` | Homologación regulados | Empresa asociada al `bloque_regulado`, según diccionario. Será necesaria para reglas especiales como empresa cero y Mataquito. |
| `grupo_empresas` | Homologación regulados | Grupo de empresas asociado al `bloque_regulado`, según diccionario. |
| `suministrador` | Homologación regulados | Suministrador homologado o razón social normalizada. |

---

## 6. Observaciones metodológicas

La etapa de ingesta no debe aplicar reglas de negocio.

La etapa de normalización no debe calcular `VENTAR`.

La etapa de cálculo `VENTAR` no debe homologar empresa, grupo de empresas ni suministrador.

La separación por etapas es intencional: permite auditar qué dato viene del Balance, qué dato fue normalizado, qué dato fue calculado y qué dato fue homologado.

Por lo tanto, en `stg_regulados` no deben existir todavía:

- `empresa`
- `grupo_empresas`
- `suministrador`
- `tipo_calculo`
- `ventar_mwh`

En cambio, después de aplicar reglas `VENTAR`, el dataset `regulados_con_ventar` sí debe contener:

- `tipo_calculo`
- `ventar_mwh`

Pero todavía no debe contener necesariamente:

- `empresa`
- `grupo_empresas`
- `suministrador`

Estos últimos campos se incorporarán después, en módulos específicos de homologación y preparación de salida.

---

## 7. Trazabilidad esperada por etapa

| Etapa | Dataset | Campos principales agregados |
|---|---|---|
| Ingesta | `raw_asignacion_dx` | `source_file`, `source_path`, `source_sheet`, `source_row`, `year`, `month`, `yymm` |
| Normalización | `stg_regulados` | nombres internos, tipos numéricos y estructura staging |
| Reglas VENTAR | `regulados_con_ventar` | `tipo_calculo`, `ventar_mwh` |
| Homologación | pendiente | `empresa`, `grupo_empresas`, `suministrador` |
| Salida | pendiente | estructura final para archivo regulado mensual/anual |

---

## 8. Resumen de transformación de nombres

| Campo crudo | Campo staging | Etapa |
|---|---|---|
| `Bloque Regulado` | `bloque_regulado` | Normalización |
| `Suministrador` | `suministrador_origen` | Normalización |
| `kWh Punto Suministro 1` | `kwh_punto_suministro` | Normalización |
| `%` | `porcentaje` | Normalización |
| `Físico [KWh]` | `fisico_kwh` | Normalización |
| `Monetario [$]` | `monetario_clp` | Normalización |
| `kwh_punto_suministro` | `ventar_mwh` | Reglas VENTAR estándar |
| `fisico_kwh` | `ventar_mwh` | Regla especial Mataquito |
