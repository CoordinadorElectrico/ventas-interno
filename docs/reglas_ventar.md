\# Reglas de cálculo VENTAR



\## Objetivo



Definir las reglas de cálculo de `VENTAR` para ventas reguladas dentro de la versión `v0.1`.



La regla se aplica después de la normalización de regulados, tomando como entrada el dataset `stg\_regulados`.



\---



\## Entrada



Dataset base:



```text

stg\_regulados

```



Columnas mínimas requeridas:



| Campo | Descripción |

|---|---|

| `kwh\_punto\_suministro` | Energía en kWh usada para la regla estándar. |

| `fisico\_kwh` | Energía física en kWh usada para reglas especiales. |



Columnas opcionales para reglas especiales:



| Campo | Descripción |

|---|---|

| `empresa` | Empresa homologada. Se usará para identificar excepciones como empresa cero y Mataquito. |



\---



\## Salida



El cálculo genera una tabla de negocio con los campos staging originales más:



| Campo | Descripción |

|---|---|

| `tipo\_calculo` | Tipo de regla aplicada. Por defecto `C`. Para excepciones puede ser `R`. |

| `ventar\_mwh` | Energía calculada en MWh. |



Dataset de salida:



```text

regulados\_con\_ventar

```



\---



\## Regla estándar



La regla estándar es:



```text

ventar\_mwh = kwh\_punto\_suministro / 1000

```



Donde:



\- `kwh\_punto\_suministro` está expresado en kWh.

\- `ventar\_mwh` queda expresado en MWh.

\- `tipo\_calculo` queda con valor `C`.



\---



\## Regla especial: empresa cero



Regla heredada de la planilla manual:



```text

si empresa == 0:

&#x20;   ventar\_mwh = 0

```



Esta regla representa el caso en que la empresa homologada es `0`.



Condiciones:



\- Requiere que exista una columna futura `empresa`.

\- Debe evaluarse antes que otras reglas especiales.

\- Mantiene `tipo\_calculo = C`.



En la versión `v0.1`, esta regla debe quedar configurable y no dispersa en el código.



\---



\## Regla especial: Mataquito



La excepción Mataquito usa energía física con signo invertido:



```text

ventar\_mwh = -fisico\_kwh / 1000

```



Condiciones:



\- Requiere que exista una columna futura `empresa`.

\- Aplica cuando la empresa homologada corresponde a `MATAQUITO`.

\- Cambia `tipo\_calculo` a `R`.



La regla especial debe aplicarse mediante configuración, no mediante lógica dispersa en distintos módulos.



\---



\## Prioridad de reglas



El orden recomendado de evaluación es:



| Prioridad | Regla | Resultado |

|---|---|---|

| 1 | Empresa cero | `ventar\_mwh = 0` |

| 2 | Mataquito | `ventar\_mwh = -fisico\_kwh / 1000` |

| 3 | Regla estándar | `ventar\_mwh = kwh\_punto\_suministro / 1000` |



La regla estándar se aplica a todos los registros inicialmente.  

Luego, las reglas especiales sobrescriben `ventar\_mwh` y `tipo\_calculo` solo cuando cumplen sus condiciones.



\---



\## Configuración asociada



La configuración ejemplo se declara en:



```text

config/business\_rules.example.toml

```



Secciones principales:



```text

\[ventar]

\[ventar.standard\_rule]

\[\[ventar.special\_rules]]

```



La configuración debe permitir definir:



\- columna de salida `ventar\_mwh`;

\- columna de tipo de cálculo `tipo\_calculo`;

\- divisor kWh a MWh;

\- regla estándar;

\- reglas especiales;

\- columna de match;

\- valores de match;

\- operación;

\- prioridad.



\---



\## Fuera de alcance



Este módulo no debe:



\- Homologar empresa.

\- Homologar grupo de empresas.

\- Homologar suministrador.

\- Leer Excel.

\- Generar salida anual.

\- Comparar contra archivo manual.

\- Crear reportes.

\- Ejecutar el proceso anual completo.



La responsabilidad del módulo es exclusivamente calcular `tipo\_calculo` y `ventar\_mwh` sobre un dataset ya preparado.



\---



\## Observaciones metodológicas



El cálculo `VENTAR` debe estar aislado en la capa `business`.



La ingesta no debe calcular `VENTAR`.  

La normalización no debe calcular `VENTAR`.  

La salida Excel no debe recalcular `VENTAR`.



Esto permite auditar claramente cada etapa:



```text

raw\_asignacion\_dx

→ stg\_regulados

→ regulados\_con\_ventar

```



Cada campo calculado debe poder trazarse hacia sus columnas de origen:



| Campo calculado | Fuente principal |

|---|---|

| `tipo\_calculo` | regla aplicada |

| `ventar\_mwh` estándar | `kwh\_punto\_suministro` |

| `ventar\_mwh` Mataquito | `fisico\_kwh` |



