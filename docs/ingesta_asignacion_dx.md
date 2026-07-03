\# Ingesta Balance Asignación DX



\## Objetivo



Leer la hoja "Asignación DX" del Balance definitivo mensual y extraer los datos crudos necesarios para ventas reguladas v0.1.



\## Archivo esperado



Balance\_YYMMD.xlsm



Ejemplo:



Balance\_2605D.xlsm



\## Hoja esperada



Asignación DX



\## Encabezados esperados



Los encabezados parten en la fila 4.



Columnas requeridas:



\- Bloque Regulado

\- Suministrador

\- kWh Punto Suministro 1

\- %

\- Físico \[KWh]

\- Monetario \[$]



\## Filas de datos



Los datos comienzan bajo los encabezados.



La ingesta debe ignorar filas completamente vacías.



\## Metadatos mínimos



Cada registro leído debe conservar:



\- source\_file

\- source\_sheet

\- source\_row

\- year

\- month

\- yymm



\## Fuera de alcance



Esta ingesta no calcula VENTAR, no aplica excepciones y no genera reportes finales.

