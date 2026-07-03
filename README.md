# \# ventas-interno

# 

# Sistema para automatizar el procesamiento mensual de Ventas Interno / Ventas Reguladas.

# 

# \## Alcance v0.1

# 

# La versión v0.1 automatiza exclusivamente la parte regulada del proceso:

# 

# \- Lectura de Balance definitivo.

# \- Extracción de hoja Asignación DX.

# \- Normalización de datos regulados.

# \- Cálculo de VENTAR.

# \- Excepción Mataquito configurable.

# \- Salida mensual regulada.

# \- Validaciones básicas.

# \- Comparación contra Ventas Reguladas.xlsx.

# 

# \## Fuera de alcance v0.1

# 

# \- Clientes libres.

# \- ENS Mercado Libre.

# \- Ventas\_SEN anual completo.

# \- Power BI.

# \- Streamlit.

# \- PostgreSQL.

# \- FastAPI.

# 

# \## Datos reales

# 

# No se deben subir archivos reales de balances, ventas, reportes, logs ni salidas productivas al repositorio.

# 

# \## Flujo Git

# 

# \- main: versión estable.

# \- dev: integración.

# \- feat/\*: desarrollo por funcionalidad.



## Configuración local

El proyecto usa archivos TOML de ejemplo versionados en `config/`.

Las rutas reales de cada usuario deben declararse en archivos `*.local.toml`, los cuales no se versionan.

Ejemplo:

- `config/paths.example.toml`: plantilla versionada.
- `config/paths.local.toml`: configuración local no versionada.

Los datos reales deben ubicarse fuera del repositorio.


## Estado actual

Rama en desarrollo: `feat/configuracion-v0.1`.

Objetivo actual: preparar configuración operativa antes de implementar lectura de Excel.