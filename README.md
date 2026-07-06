# ventas-interno

> Sistema interno para automatizar, validar y documentar el procesamiento mensual de **Ventas Reguladas** y **Ventas SEN** a partir de insumos oficiales del Coordinador Eléctrico Nacional.

`ventas-interno` transforma un proceso operacional basado en Excel, fórmulas, cruces manuales, revisiones visuales y consolidaciones mensuales en un flujo **reproducible, trazable, auditable, testeable y mantenible**.

El proyecto está diseñado para operar con datos reales fuera del repositorio, mantener reglas de negocio versionadas, registrar alertas explícitas y producir archivos Excel anuales listos para revisión operacional.

---

## Tabla de contenidos

- [1. Visión general](#1-visión-general)
- [2. Estado actual](#2-estado-actual)
- [3. Alcance funcional](#3-alcance-funcional)
- [4. Arquitectura](#4-arquitectura)
- [5. Flujos de procesamiento](#5-flujos-de-procesamiento)
- [6. Estructura del repositorio](#6-estructura-del-repositorio)
- [7. Datos locales](#7-datos-locales)
- [8. Configuración](#8-configuración)
- [9. Entorno Python](#9-entorno-python)
- [10. Ejecución operativa](#10-ejecución-operativa)
- [11. Salidas generadas](#11-salidas-generadas)
- [12. Alertas y trazabilidad](#12-alertas-y-trazabilidad)
- [13. Validaciones](#13-validaciones)
- [14. Pruebas](#14-pruebas)
- [15. Calidad de código](#15-calidad-de-código)
- [16. Flujo Git](#16-flujo-git)
- [17. Convención de commits](#17-convención-de-commits)
- [18. Checklist operacional](#18-checklist-operacional)
- [19. Roadmap](#19-roadmap)
- [20. Principios de diseño](#20-principios-de-diseño)
- [21. Seguridad y confidencialidad](#21-seguridad-y-confidencialidad)

---

## 1. Visión general

El objetivo del proyecto es reemplazar tareas manuales o semimanuales por pipelines controlados, donde cada salida pueda responder:

1. **De dónde viene el dato.**
2. **Qué transformación recibió.**
3. **Qué regla de negocio se aplicó.**
4. **Qué alertas o excepciones quedaron pendientes.**
5. **Cómo reproducir exactamente el resultado.**

El sistema no busca copiar una planilla Excel. Busca convertir Excel en **entrada y salida operacional**, pero no en el núcleo lógico del proceso.

---

## 2. Estado actual

| Componente | Estado |
|---|---:|
| Estructura base Python | Completado |
| Configuración TOML | Completado |
| Flujo Ventas Reguladas | Completado |
| Flujo Ventas SEN | Completado |
| CLI mensual y por rango | Completado |
| Excel anual acumulativo | Completado |
| Resúmenes operacionales | Completado |
| Alertas operacionales | Completado |
| Diccionarios versionables | Completado |
| Pruebas unitarias | Completado |
| Pruebas de integración | En expansión |
| Comparación automática contra archivos manuales | Pendiente |
| Auditoría formal completa de ejecución | Pendiente |
| Release formal versionado | Pendiente |

> [!IMPORTANT]
> El proyecto está preparado para operar con archivos reales ubicados fuera del repositorio. No se deben versionar balances, archivos productivos, salidas oficiales ni configuraciones locales sensibles.

---

## 3. Alcance funcional

### 3.1 Ventas Reguladas

El flujo de Ventas Reguladas automatiza:

- lectura del Balance mensual definitivo;
- extracción de hoja `Asignación DX`;
- lectura de encabezados desde fila operacional;
- normalización de columnas y tipos;
- homologación de empresa;
- homologación de grupo de empresas;
- homologación de suministrador;
- cálculo `VENTAR`;
- reglas especiales configurables;
- generación de archivo anual `ventas_reguladas_YYYY.xlsx`;
- generación de hojas operacionales;
- validaciones y alertas;
- acumulación anual con reemplazo controlado de meses existentes.

### 3.2 Ventas SEN

El flujo de Ventas SEN consolida registros regulados y libres para producir el archivo anual `Ventas_SEN_YYYY.xlsx`.

Incluye:

- lectura de ventas reguladas anuales;
- construcción de registros `R`;
- lectura de `ENS Mercado Libre`;
- filtrado de filas fuente `Tipo = LIBRE`;
- descarte de filas fuente `Tipo = REGULADO`;
- lectura de Tablas Conversión;
- enriquecimiento de región, sector, subsector y punto de conexión;
- lectura de Balance Físico;
- clasificación final de libres como `L` o `L_D`;
- lectura de Formato Clientes Contratos Dx;
- asignación de `ID_PC`;
- aplicación de diccionarios;
- generación de resúmenes y alertas;
- manejo auditable de casos especiales.

### 3.3 Casos especiales soportados

#### MWh inválido en ENS Mercado Libre

Cuando una fila `LIBRE` del ENS trae `MWh` no convertible, por ejemplo valores truncados tipo `1.75E`, el pipeline no intenta inferir el exponente. Aplica una corrección determinística desde Balance Físico:

```text
ENS.Clave = Balance Físico.clave_medidor
MWh corregido = Balance Físico.medida3 / (-1000)
```

Cada corrección queda registrada en la hoja `alertas` con trazabilidad de clave, valor original ENS, `medida3`, MWh corregido, año, mes y fila interna.

#### Libres sin clasificación L/L_D en Balance Físico

Cuando una fila libre no encuentra clasificación final `L` o `L_D` en Balance Físico:

- no se incorpora a la hoja oficial `DATA`, porque `DATA` exige tipo final válido;
- se conserva el registro completo en la hoja auxiliar `libres_sin_tipo_balance`;
- se deja `TIPO` vacío;
- se registra alerta para revisión operacional.

Esto permite revisar y corregir manualmente la fuente cuando corresponda, sin contaminar el archivo oficial con registros incompletos.

---

## 4. Arquitectura

El proyecto separa responsabilidades por capas.

| Capa | Paquete | Responsabilidad |
|---|---|---|
| Ingesta | `ventas_interno.ingestion` | Lee archivos fuente y extrae datos con contrato mínimo. |
| Staging | `ventas_interno.staging` | Normaliza nombres, tipos y estructuras intermedias. |
| Negocio | `ventas_interno.business` | Aplica reglas de negocio, homologaciones y cálculos. |
| Validación | `ventas_interno.validation` | Ejecuta controles estructurales y operacionales. |
| Salidas | `ventas_interno.outputs` | Genera Excel, hojas auxiliares, alertas y resúmenes. |
| Pipelines | `ventas_interno.pipelines` | Orquesta flujos completos por proceso. |
| CLI | `ventas_interno.cli` | Expone comandos reproducibles para operación local. |

La separación evita mezclar lectura de archivos, reglas de negocio, validaciones y escritura de Excel en una misma función.

---

## 5. Flujos de procesamiento

### 5.1 Flujo Ventas Reguladas

```text
Balance_YYMMD.xlsm
    ↓
Hoja Asignación DX
    ↓
raw_asignacion_dx
    ↓
stg_regulados
    ↓
homologación
    ↓
regulados_con_ventar
    ↓
ventas_reguladas_YYYY.xlsx
    ├─ ventas_reguladas
    ├─ resumen_envio
    ├─ alertas
    └─ diccionarios
```

### 5.2 Flujo Ventas SEN

```text
ventas_reguladas_YYYY.xlsx
        ↓
registros R
        ↓
ENS Mercado Libre
        ↓
filas fuente LIBRE
        ↓
corrección MWh especial desde Balance Físico, si aplica
        ↓
DATA libre intermedia con TIPO = LIBRE
        ↓
Tablas Conversión
        ↓
Balance Físico
        ↓
TIPO final L / L_D
        ↓
Formato Clientes Contratos Dx
        ↓
ID_PC
        ↓
diccionarios
        ↓
Ventas_SEN_YYYY.xlsx
    ├─ DATA
    ├─ resumen_tipo_mes
    ├─ resumen_detallado
    ├─ alertas
    ├─ diccionario
    └─ libres_sin_tipo_balance
```

---

## 6. Estructura del repositorio

```text
ventas-interno/
├── config/
│   ├── runs/
│   │   ├── regulados_2026.example.toml
│   │   └── ventas_sen_2026.example.toml
│   ├── periods/
│   ├── homologation.regulados.toml
│   └── ventar.regulados.toml
├── docs/
├── scripts/
├── src/
│   └── ventas_interno/
│       ├── business/
│       ├── cli/
│       ├── ingestion/
│       ├── outputs/
│       ├── pipelines/
│       ├── staging/
│       └── validation/
├── tests/
│   ├── fixtures/
│   ├── integration/
│   ├── regression/
│   └── unit/
├── CHANGELOG.md
├── README.md
├── pyproject.toml
├── requirements.txt
└── .gitignore
```

---

## 7. Datos locales

Los datos reales deben mantenerse fuera del repositorio.

```text
C:\Trabajo\ventas-interno-data
├── inputs
│   └── 2026
│       ├── 01
│       ├── 02
│       ├── 03
│       ├── 04
│       ├── 05
│       ├── 06
│       ├── 07
│       ├── 08
│       ├── 09
│       ├── 10
│       ├── 11
│       └── 12
├── manual_reference
│   └── 2026
├── outputs
│   └── 2026
├── validation
├── audit
└── logs
```

### 7.1 Insumos esperados por mes

Ejemplo para enero 2026:

```text
C:\Trabajo\ventas-interno-data\inputs\2026\01\Balance_2601D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\01\07_ENS_Mercado_Libre_2601.xlsx
C:\Trabajo\ventas-interno-data\inputs\2026\01\01_Tablas_conversión_2601.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\01\Formato_Clientes_Contratos_Dx_2601.xlsx
```

Ejemplo para febrero 2026:

```text
C:\Trabajo\ventas-interno-data\inputs\2026\02\Balance_2602D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\02\07_ENS_Mercado_Libre_2602.xlsx
C:\Trabajo\ventas-interno-data\inputs\2026\02\01_Tablas_conversión_2602.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\02\Formato_Clientes_Contratos_Dx_2602.xlsx
```

### 7.2 Salidas esperadas

```text
C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx
C:\Trabajo\ventas-interno-data\outputs\2026\Ventas_SEN_2026.xlsx
```

---

## 8. Configuración

El proyecto usa TOML para mantener reglas y rutas fuera del código.

| Archivo | Propósito | Versionable |
|---|---|---:|
| `config/homologation.regulados.toml` | Homologaciones reguladas. | Sí |
| `config/ventar.regulados.toml` | Reglas `VENTAR`. | Sí |
| `config/runs/regulados_YYYY.local.toml` | Corrida local de regulados. | No |
| `config/runs/ventas_sen_YYYY.local.toml` | Corrida local de Ventas SEN. | No |
| `config/runs/*.example.toml` | Plantillas de configuración. | Sí |

Los archivos locales se excluyen del repositorio:

```text
/config/*.local.toml
/config/local/
/config/runs/*.local.toml
/config/runs/*.private.toml
```

### 8.1 Regla VENTAR vigente

Regla estándar:

```text
VENTAR = kWh Punto Suministro / 1000
Tipo Cálculo = C
```

Regla estructural para empresa homologada igual a `0`:

```text
VENTAR = 0
Tipo Cálculo = C
```

Cualquier excepción operacional debe declararse explícitamente en configuración, no hardcodearse en el código.

---

## 9. Entorno Python

Requisito recomendado:

```text
Python 3.12
```

Crear entorno virtual:

```bat
py -3.12 -m venv .venv
```

Activar entorno en Windows CMD:

```bat
.venv\Scripts\activate.bat
```

Actualizar `pip`:

```bat
python -m pip install --upgrade pip
```

Instalar dependencias:

```bat
pip install -r requirements.txt
```

Verificar instalación:

```bat
python --version
python -m pip --version
```

Configurar `PYTHONPATH` si la instalación editable no está activa:

```bat
set PYTHONPATH=C:\Trabajo\ventas-interno\src
```

---

## 10. Ejecución operativa

Ubicarse en el repositorio:

```bat
cd /d C:\Trabajo\ventas-interno
```

Activar entorno:

```bat
.venv\Scripts\activate.bat
```

### 10.1 Ventas Reguladas

Ejecutar enero desde cero:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 1 --rebuild --debug
```

Ejecutar un mes incremental:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 2 --debug
```

Ejecutar rango:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --from-month 1 --to-month 5 --rebuild --debug
```

### 10.2 Ventas SEN

Ejecutar enero desde cero:

```bat
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --month 1 --rebuild --debug
```

Ejecutar un mes incremental:

```bat
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --month 2 --debug
```

Ejecutar rango:

```bat
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --from-month 1 --to-month 5 --rebuild --debug
```

### 10.3 Corrida oficial recomendada

Para partir desde cero en un año:

```bat
if exist "C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx" del /Q "C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx"
if exist "C:\Trabajo\ventas-interno-data\outputs\2026\Ventas_SEN_2026.xlsx" del /Q "C:\Trabajo\ventas-interno-data\outputs\2026\Ventas_SEN_2026.xlsx"
```

Orden recomendado:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 1 --rebuild --debug
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --month 1 --rebuild --debug

python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 2 --debug
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --month 2 --debug

python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 3 --debug
python -m ventas_interno.cli.ventas_sen --run-config "config\runs\ventas_sen_2026.local.toml" --month 3 --debug
```

> [!NOTE]
> En una corrida incremental mensual, usar `--rebuild` solo cuando se quiere reemplazar explícitamente el mes objetivo. Para una reconstrucción limpia del año, borrar salidas o ejecutar el rango con criterio controlado.

---

## 11. Salidas generadas

### 11.1 `ventas_reguladas_YYYY.xlsx`

Hojas esperadas:

| Hoja | Propósito |
|---|---|
| `ventas_reguladas` | Detalle oficial regulado. |
| `resumen_envio` | Matriz operacional por `GRUPO_EMPRESAS` y `MES`. |
| `alertas` | Alertas operacionales reguladas. |
| `diccionarios` | Diccionarios usados en la corrida. |

Columnas oficiales principales:

```text
AÑO
MES
EMPRESA
GRUPO_EMPRESAS
Bloque Regulado
Generador
kWh Punto Suministro
%
Físico [KWh]
Monetario [$]
SUMINISTRADOR
VENTAR
Tipo Cálculo
```

### 11.2 `Ventas_SEN_YYYY.xlsx`

Hojas esperadas:

| Hoja | Propósito |
|---|---|
| `DATA` | Detalle oficial consolidado `R`, `L`, `L_D`. |
| `resumen_tipo_mes` | Resumen mensual por tipo. |
| `resumen_detallado` | Resumen operacional ampliado. |
| `alertas` | Alertas estructurales y operacionales. |
| `diccionario` | Diccionarios aplicados. |
| `libres_sin_tipo_balance` | Registros libres sin clasificación `L/L_D` en Balance Físico. |

La hoja `DATA` solo debe contener tipos finales válidos:

```text
R
L
L_D
```

No debe contener:

```text
LIBRE
REGULADO
vacío
```

---

## 12. Alertas y trazabilidad

Las alertas se escriben en hojas Excel y permiten revisar casos que no bloquean necesariamente la generación del archivo.

### 12.1 Alertas Ventas SEN relevantes

| Código | Severidad | Descripción |
|---|---|---|
| `ENS_MWH_CORRECTED_FROM_BALANCE_FISICO_MEDIDA3` | `ADVERTENCIA` | `MWh` inválido en ENS corregido desde `Balance Físico.medida3 / (-1000)`. |
| `BALANCE_FISICO_CLAVE_MATCH_CASE_INSENSITIVE` | `ADVERTENCIA` | Clasificación resuelta con búsqueda especial sin sensibilidad a mayúsculas/minúsculas. |
| `BALANCE_FISICO_TIPO_NOT_FOUND_RECORD_HELD` | `ADVERTENCIA` | Registro libre no incorporado a `DATA`; queda completo en `libres_sin_tipo_balance`. |

### 12.2 Hoja `libres_sin_tipo_balance`

Esta hoja existe para revisión operacional. Contiene registros libres que no tienen clasificación final `L` o `L_D`.

Criterio:

- conservar el registro completo;
- dejar `TIPO` vacío;
- no incorporarlo en `DATA`;
- dejar alerta asociada;
- permitir corrección manual posterior si se identifica el match correcto.

---

## 13. Validaciones

### 13.1 Validaciones reguladas

| Regla | Severidad | Descripción |
|---|---|---|
| `KWH_TOTAL_NO_POSITIVO` | `ERROR` | El total de kWh del punto de suministro no es positivo. |
| `FISICO_INVERTIDO_MAYOR_KWH` | `ERROR` | El físico invertido supera el total de kWh. |
| `DIFERENCIA_RELATIVA_MAYOR_3_PCT` | `ADVERTENCIA` | La diferencia relativa supera el umbral operativo de 3%. |

### 13.2 Validaciones Ventas SEN

El flujo valida:

- columnas oficiales;
- tipos permitidos;
- año y mes;
- energía numérica;
- retiro numérico;
- duplicados inconsistentes en lookups;
- ausencia de `LIBRE` intermedio en salida final;
- estructura mínima de hojas auxiliares;
- integridad de diccionarios y alertas.

---

## 14. Pruebas

Ejecutar todas las pruebas:

```bat
pytest
```

Ejecutar pruebas unitarias:

```bat
pytest tests\unit
```

Ejecutar pruebas de integración:

```bat
pytest tests\integration
```

Pruebas relevantes por dominio:

```bat
pytest tests\unit\test_ingesta_asignacion_dx.py
pytest tests\unit\test_normalizacion_regulados.py
pytest tests\unit\test_reglas_ventar.py
pytest tests\unit\test_output_regulados.py
pytest tests\unit\test_validation_regulados.py
pytest tests\unit\test_ingesta_ens_mercado_libre.py
pytest tests\unit\test_ingesta_balance_fisico.py
pytest tests\unit\test_ventas_sen_libres.py
pytest tests\unit\test_ventas_sen_tipo_libre.py
pytest tests\unit\test_flujo_ventas_sen.py
pytest tests\unit\test_output_ventas_sen.py
```

Las pruebas no deben depender de balances reales ni de rutas locales personales. Deben usar fixtures sintéticos o datos controlados.

---

## 15. Calidad de código

Ejecutar Ruff:

```bat
ruff check src tests
```

Aplicar correcciones automáticas:

```bat
ruff check src tests --fix
```

Verificar formato:

```bat
ruff format --check src tests
```

Formatear:

```bat
ruff format src tests
```

Secuencia recomendada antes de commit:

```bat
ruff check src tests --fix
ruff format src tests
ruff check src tests
pytest tests\unit
```

---

## 16. Flujo Git

Ramas recomendadas:

| Rama | Uso |
|---|---|
| `main` | Versiones estables liberadas. |
| `dev` | Integración de desarrollo. |
| `feat/*` | Desarrollo de funcionalidades. |
| `fix/*` | Correcciones puntuales. |
| `release/*` | Preparación de versión. |

Verificaciones antes de commit:

```bat
git status --short
git diff --stat
git diff --check
```

No usar commits masivos sin revisar. Evitar agregar outputs, datos reales o archivos locales.

---

## 17. Convención de commits

Convención recomendada:

```text
feat: agregar corrección MWh desde Balance Físico
feat: incorporar hoja libres sin tipo balance
fix: corregir validación de TIPO libre
test: agregar pruebas de flujo Ventas SEN
docs: actualizar README operativo
chore: ordenar configuración local de ejemplo
```

Prefijos habituales:

| Prefijo | Uso |
|---|---|
| `feat` | Nueva funcionalidad. |
| `fix` | Corrección de error. |
| `test` | Pruebas. |
| `docs` | Documentación. |
| `refactor` | Cambio interno sin modificar comportamiento. |
| `chore` | Mantenimiento. |

---

## 18. Checklist operacional

Antes de correr:

- cerrar Excel;
- activar `.venv`;
- verificar `git status --short`;
- confirmar archivos fuente del mes;
- confirmar `run-config`;
- ejecutar tests relevantes;
- respaldar salidas si corresponde.

Después de correr:

- revisar que el comando terminó sin traceback;
- abrir archivo Excel generado;
- revisar `DATA` o `ventas_reguladas`;
- revisar resúmenes;
- revisar `alertas`;
- revisar `libres_sin_tipo_balance`, si existe;
- validar totales principales;
- documentar diferencias relevantes.

---

## 19. Roadmap

| Hito | Estado |
|---|---:|
| Bootstrap del proyecto | Completado |
| Ventas Reguladas v0.1 | Completado |
| Excel anual regulado | Completado |
| Alertas reguladas | Completado |
| Ventas SEN | Completado |
| Corrección MWh desde Balance Físico | Completado |
| Hoja `libres_sin_tipo_balance` | Completado |
| Tests unitarios principales | Completado |
| Comparación automática contra proceso manual | Pendiente |
| Auditoría formal de ejecución | Pendiente |
| Empaquetado/release formal | Pendiente |
| Documentación técnica extendida | Pendiente |
| Reportes de diferencias | Pendiente |

---

## 20. Principios de diseño

El proyecto se rige por estos principios:

1. **Reproducibilidad**: el mismo insumo y configuración deben generar el mismo resultado.
2. **Trazabilidad**: cada excepción debe dejar evidencia.
3. **Separación de responsabilidades**: cada capa debe hacer una sola cosa.
4. **Datos reales fuera del repositorio**: el repositorio contiene código y documentación, no información productiva.
5. **Validación explícita**: los errores deben ser detectables y explicables.
6. **Excel como frontera, no como motor**: Excel es entrada/salida, no la lógica central.
7. **Configuración antes que hardcode**: reglas especiales deben vivir en TOML o diccionarios controlados.
8. **Auditoría operacional**: una alerta no es ruido; es evidencia para revisión.

---

## 21. Seguridad y confidencialidad

Este es un proyecto interno. No publicar ni versionar:

- balances reales;
- archivos ENS;
- Tablas Conversión reales;
- Formatos Clientes Contratos Dx reales;
- archivos de salida productivos;
- rutas personales o corporativas sensibles;
- RUT;
- clientes;
- suministradores;
- logs con información sensible;
- configuraciones `*.local.toml` o `*.private.toml`.

El repositorio debe contener solamente:

- código fuente;
- pruebas sintéticas;
- documentación;
- configuración versionable sin secretos;
- plantillas de ejemplo.

---

## Licencia y uso

Proyecto interno para uso autorizado. La publicación, distribución o carga de datos reales a repositorios externos queda fuera del alcance permitido del proyecto.
