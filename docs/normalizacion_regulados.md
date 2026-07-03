\# Normalización de regulados



\## Objetivo



Convertir la salida cruda de la ingesta de `Asignación DX` en una tabla staging regulada con nombres internos, tipos consistentes y metadatos preservados.



\## Entrada



DataFrame crudo generado por `read\_asignacion\_dx`.



Columnas esperadas:



\- `Bloque Regulado`

\- `Suministrador`

\- `kWh Punto Suministro 1`

\- `%`

\- `Físico \[KWh]`

\- `Monetario \[$]`

\- `source\_file`

\- `source\_path`

\- `source\_sheet`

\- `source\_row`

\- `year`

\- `month`

\- `yymm`



\## Salida



DataFrame staging con columnas:



\- `year`

\- `month`

\- `yymm`

\- `bloque\_regulado`

\- `suministrador\_origen`

\- `kwh\_punto\_suministro`

\- `porcentaje`

\- `fisico\_kwh`

\- `monetario\_clp`

\- `source\_file`

\- `source\_path`

\- `source\_sheet`

\- `source\_row`



\## Reglas de normalización



\- Los nombres de columnas se convierten a nombres internos estandarizados.

\- Los campos de texto se limpian de espacios exteriores.

\- Las columnas numéricas se convierten a valores numéricos.

\- Los metadatos de trazabilidad se preservan.

\- La normalización no calcula `VENTAR`.

\- La normalización no aplica la excepción Mataquito.

\- La normalización no homologa empresa, grupo ni suministrador.



\## Fuera de alcance



\- Cálculo `VENTAR`.

\- Homologaciones.

\- Reportes.

\- Comparación contra archivo manual.

