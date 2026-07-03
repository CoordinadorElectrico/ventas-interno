\# Diccionario de datos regulados v0.1



Este documento describe los campos usados en el procesamiento de ventas reguladas para la versión `v0.1`.



La versión `v0.1` se construye por etapas:



1\. Ingesta cruda desde la hoja `Asignación DX`.

2\. Normalización de regulados.

3\. Cálculo `VENTAR`.

4\. Excepción Mataquito configurable.

5\. Salida mensual/anual regulada.



Este documento separa los campos por etapa para evitar mezclar datos crudos, datos normalizados y datos finales.



\---



\## 1. Campos crudos de entrada desde Balance Asignación DX



Estos campos provienen directamente de la hoja `Asignación DX` del archivo `Balance\_YYMMD.xlsm`.



| Campo origen | Descripción |

|---|---|

| `Bloque Regulado` | Bloque regulado informado en el Balance. |

| `Suministrador` | Suministrador informado en el Balance. |

| `kWh Punto Suministro 1` | Energía en kWh informada para el punto de suministro 1. |

| `%` | Porcentaje de asignación informado en la hoja `Asignación DX`. |

| `Físico \[KWh]` | Energía física en kWh. Puede venir con signo negativo por convención de retiro. |

| `Monetario \[$]` | Monto monetario en pesos chilenos. |



\---



\## 2. Dataset crudo de ingesta: `raw\_asignacion\_dx`



Este dataset corresponde a la salida de la función de ingesta `read\_asignacion\_dx()`.



Todavía conserva los nombres originales del Excel. Su objetivo es representar fielmente lo leído desde el archivo Balance, agregando metadatos mínimos de trazabilidad.



| Campo | Tipo esperado | Descripción |

|---|---|---|

| `Bloque Regulado` | texto | Bloque regulado leído desde la hoja `Asignación DX`. |

| `Suministrador` | texto | Suministrador original leído desde la hoja `Asignación DX`. |

| `kWh Punto Suministro 1` | crudo | Energía leída desde Excel. En esta etapa aún no se fuerza la conversión numérica final. |

| `%` | crudo | Porcentaje leído desde Excel. |

| `Físico \[KWh]` | crudo | Energía física leída desde Excel. |

| `Monetario \[$]` | crudo | Monto monetario leído desde Excel. |

| `source\_file` | texto | Nombre del archivo Balance de origen. Ejemplo: `Balance\_2605D.xlsm`. |

| `source\_path` | texto | Ruta completa local del archivo Balance usado. |

| `source\_sheet` | texto | Hoja de origen. Para v0.1 debe ser `Asignación DX`. |

| `source\_row` | entero | Fila original del Excel desde donde proviene el registro. |

| `year` | entero | Año de proceso. Ejemplo: `2026`. |

| `month` | entero | Mes de proceso. Ejemplo: `5`. |

| `yymm` | texto | Periodo en formato YYMM. Ejemplo: `2605`. |



\---



\## 3. Dataset staging regulados: `stg\_regulados`



Este dataset corresponde a la salida normalizada de la ingesta de `Asignación DX`.



Todavía no contiene cálculo `VENTAR`, homologación de empresa, homologación de grupo, homologación de suministrador ni excepción Mataquito.



Su objetivo es dejar los datos crudos del Balance en una estructura interna limpia, tipada y lista para las reglas de negocio posteriores.



| Campo | Tipo esperado | Descripción |

|---|---|---|

| `year` | entero | Año de proceso. Ejemplo: `2026`. |

| `month` | entero | Mes de proceso. Ejemplo: `5` para mayo. |

| `yymm` | texto | Periodo en formato YYMM. Ejemplo: `2605`. |

| `bloque\_regulado` | texto | Bloque regulado informado en la hoja `Asignación DX`. Proviene de `Bloque Regulado`. |

| `suministrador\_origen` | texto | Suministrador original informado en el Balance. Proviene de `Suministrador`. Todavía no está homologado. |

| `kwh\_punto\_suministro` | numérico | Energía informada en `kWh Punto Suministro 1`. Está en kWh. |

| `porcentaje` | numérico | Porcentaje informado en la columna `%` de `Asignación DX`. |

| `fisico\_kwh` | numérico | Energía física informada en `Físico \[KWh]`. Está en kWh y puede venir con signo negativo por convención de retiro. |

| `monetario\_clp` | numérico | Valor monetario informado en `Monetario \[$]`. Está en pesos chilenos. |

| `source\_file` | texto | Nombre del archivo Balance de origen. Ejemplo: `Balance\_2605D.xlsm`. |

| `source\_path` | texto | Ruta completa del archivo de origen utilizado en la ejecución local. |

| `source\_sheet` | texto | Hoja Excel de origen. Para v0.1 debe ser `Asignación DX`. |

| `source\_row` | entero | Fila original del Excel desde donde proviene el registro. Sirve para trazabilidad y auditoría. |



\---



\## 4. Campos futuros de reglas de negocio y salida regulada



Los siguientes campos no pertenecen a la normalización. Se incorporarán en etapas posteriores de `v0.1`.



| Campo | Etapa futura | Descripción |

|---|---|---|

| `empresa` | Homologación regulados | Empresa asociada al `bloque\_regulado`, según diccionario. |

| `grupo\_empresas` | Homologación regulados | Grupo de empresas asociado al `bloque\_regulado`, según diccionario. |

| `suministrador` | Homologación regulados | Suministrador homologado o razón social normalizada. |

| `tipo\_calculo` | Reglas VENTAR | Indicador de cálculo. Por defecto `C`; excepción `R` cuando aplique, por ejemplo Mataquito. |

| `ventar\_mwh` | Cálculo VENTAR | Energía final calculada en MWh para ventas reguladas. |



\---



\## 5. Observaciones metodológicas



La etapa de normalización no debe aplicar reglas de negocio.



Por lo tanto, en `stg\_regulados` no deben existir todavía:



\- `empresa`

\- `grupo\_empresas`

\- `suministrador`

\- `tipo\_calculo`

\- `ventar\_mwh`



Estos campos se agregarán después, en módulos específicos de homologación y cálculo.



La separación es intencional: permite auditar cada etapa del proceso y distinguir claramente qué dato viene del Balance, qué dato fue normalizado y qué dato fue calculado.

