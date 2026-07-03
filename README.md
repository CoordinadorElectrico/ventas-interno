# ventas-interno

Sistema interno para automatizar el procesamiento de **Ventas Interno / Ventas Reguladas** a partir de los Balances mensuales definitivos del Coordinador Eléctrico Nacional.

El proyecto transforma un proceso manual o semimanual —basado en archivos Excel, copias, pegados, fórmulas y revisiones visuales— en un flujo **reproducible, trazable, auditable y mantenible**.

---

## Índice

- [Estado del proyecto](#estado-del-proyecto)
- [Alcance funcional de v0.1](#alcance-funcional-de-v01)
- [Fuera de alcance de v0.1](#fuera-de-alcance-de-v01)
- [Arquitectura del procesamiento](#arquitectura-del-procesamiento)
- [Flujo regulado v0.1](#flujo-regulado-v01)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Estructura recomendada de datos locales](#estructura-recomendada-de-datos-locales)
- [Configuración](#configuración)
- [Entorno Python](#entorno-python)
- [Ejecución](#ejecución)
- [Salidas generadas](#salidas-generadas)
- [Validaciones y alertas](#validaciones-y-alertas)
- [Pruebas](#pruebas)
- [Calidad de código](#calidad-de-código)
- [Flujo Git](#flujo-git)
- [Convención de commits](#convención-de-commits)
- [Roadmap de v0.1](#roadmap-de-v01)
- [Principios de diseño](#principios-de-diseño)

---

## Estado del proyecto

Versión objetivo actual: `v0.1.0`

Estado funcional actual:

| Componente | Estado |
|---|---|
| Estructura base del proyecto | Completado |
| Configuración base | Completado |
| Ingesta de hoja `Asignación DX` | Completado |
| Normalización de regulados | Completado |
| Homologación de empresa | Completado |
| Homologación de grupo de empresas | Completado |
| Homologación de suministrador | Completado |
| Cálculo `VENTAR` | Completado |
| Regla estructural empresa `0` | Completado |
| Reglas especiales configurables | Completado |
| Salida Excel anual oficial | Completado |
| Hoja `resumen_envio` | Completado |
| Hoja `alertas` | Completado |
| Hoja `diccionarios` | Completado |
| CLI operativa por mes y rango de meses | Completado |
| Pruebas unitarias e integración | Completado |
| Comparación automática contra archivo manual | Pendiente |
| Auditoría formal de ejecución | Pendiente |
| Release formal `v0.1.0` | Pendiente |

---

## Alcance funcional de v0.1

La versión `v0.1` automatiza exclusivamente la parte de **ventas reguladas**.

Incluye:

- Lectura del Balance mensual definitivo `Balance_YYMMD.xlsm`.
- Extracción de la hoja `Asignación DX`.
- Lectura de encabezados desde fila 4.
- Normalización de datos regulados.
- Homologación de:
  - empresa;
  - grupo de empresas;
  - suministrador.
- Cálculo `VENTAR`.
- Regla estructural para empresa homologada igual a `0`.
- Reglas especiales configurables por TOML.
- Generación de Excel anual oficial acumulativo.
- Generación de hoja `ventas_reguladas`.
- Generación de hoja `resumen_envio`.
- Generación de hoja `alertas`.
- Generación de hoja `diccionarios`.
- Generación de CSV técnico cuando corresponde.
- Validaciones básicas y alertas operacionales.
- CLI para ejecución mensual o por rango de meses.
- Pruebas automatizadas sin balances reales.

---

## Fuera de alcance de v0.1

La versión `v0.1` no incluye:

- Clientes libres.
- Archivo `ENS Mercado Libre`.
- Tablas de conversión de clientes libres.
- Balance Físico para clasificación `L` / `L_D`.
- Archivo completo `Ventas_SEN_yyyy.xlsx`.
- Power BI.
- Streamlit.
- PostgreSQL.
- FastAPI.
- Automatización de publicación web.
- Comparación productiva final contra todas las variantes históricas del proceso manual.
- Auditoría corporativa completa de ejecución.

---

## Arquitectura del procesamiento

El proyecto se organiza por capas para evitar mezclar responsabilidades.

| Capa | Responsabilidad |
|---|---|
| `ingestion` | Lee archivos fuente y extrae datos crudos. |
| `staging` | Normaliza nombres, tipos, estructura y contrato de datos. |
| `business` | Aplica reglas de negocio, cálculos y excepciones configurables. |
| `validation` | Ejecuta controles de calidad, consistencia y alertas operacionales. |
| `outputs` | Genera salidas oficiales, técnicas y hojas auxiliares. |
| `pipelines` | Orquesta el flujo completo de procesamiento. |
| `cli` | Expone comandos operativos para ejecución local. |

Separar estas capas permite que el proceso sea mantenible, testeable y auditable. El Excel queda como insumo o salida, no como núcleo lógico del cálculo.

---

## Flujo regulado v0.1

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

Flujo lógico resumido:

1. Se lee el Balance mensual definitivo.
2. Se extrae la hoja `Asignación DX`.
3. Se normalizan columnas, tipos y metadatos.
4. Se homologan empresa, grupo de empresas y suministrador.
5. Se calcula `VENTAR`.
6. Se actualiza el Excel anual acumulativo.
7. Se recalculan `resumen_envio` y `alertas` sobre el detalle anual completo.
8. Se escribe la salida oficial.

---

## Estructura del repositorio

```text
ventas-interno/
├── config/
│   ├── runs/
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
│   ├── integration/
│   ├── regression/
│   ├── unit/
│   └── fixtures/
├── CHANGELOG.md
├── README.md
├── pyproject.toml
├── requirements.txt
└── .gitignore
```

---

## Datos reales

Los datos reales no deben guardarse dentro del repositorio.

No se deben subir a GitHub:

- Balances reales.
- Archivos `Ventas Reguladas.xlsx`.
- Archivos Excel productivos.
- Reportes generados.
- Logs de ejecución.
- Archivos con RUT, clientes, suministradores o información sensible.
- Outputs oficiales, preliminares o temporales.
- Configuraciones locales con rutas personales o corporativas.

La carpeta recomendada para datos reales es externa al repositorio:

```text
C:\Trabajo\ventas-interno-data
```

El repositorio debe contener código, documentación, configuración versionable y pruebas. Los datos reales deben permanecer fuera del control de versiones.

---

## Estructura recomendada de datos locales

```text
C:\Trabajo\ventas-interno-data
├── inputs
│   ├── 2026
│   │   ├── 01
│   │   ├── 02
│   │   ├── 03
│   │   ├── 04
│   │   ├── 05
│   │   ├── 06
│   │   ├── 07
│   │   ├── 08
│   │   ├── 09
│   │   ├── 10
│   │   ├── 11
│   │   └── 12
│   └── 2027
├── manual_reference
│   └── 2026
├── outputs
│   ├── 2026
│   └── 2027
├── validation
├── audit
└── logs
```

Ejemplo de insumos reales para 2026:

```text
C:\Trabajo\ventas-interno-data\inputs\2026\01\Balance_2601D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\02\Balance_2602D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\03\Balance_2603D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\04\Balance_2604D.xlsm
C:\Trabajo\ventas-interno-data\inputs\2026\05\Balance_2605D.xlsm
```

Referencia manual histórica para validación visual:

```text
C:\Trabajo\ventas-interno-data\manual_reference\2026\Ventas Reguladas.xlsx
```

Salida anual oficial generada por el proceso:

```text
C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx
```

---

## Configuración

El proyecto usa archivos TOML para separar configuración de código.

Configuraciones relevantes:

| Archivo | Propósito |
|---|---|
| `config/homologation.regulados.toml` | Diccionarios de homologación regulada. |
| `config/ventar.regulados.toml` | Reglas de cálculo `VENTAR`. |
| `config/runs/*.local.toml` | Configuraciones locales de corrida. No se versionan. |

Los archivos locales se excluyen mediante `.gitignore`:

```text
/config/*.local.toml
/config/local/
/config/runs/*.local.toml
/config/runs/*.private.toml
```

### Regla VENTAR vigente

La regla estándar es:

```text
VENTAR = kWh Punto Suministro / 1000
Tipo Cálculo = C
```

La regla estructural de empresa `0` es:

```text
VENTAR = 0
Tipo Cálculo = C
```

Mataquito queda como cálculo `C` por defecto. Cualquier tratamiento especial debe declararse explícitamente en `config/ventar.regulados.toml`.

Ejemplo de regla especial comentada para Mataquito:

```toml
# [[ventar.overrides]]
# bloque_regulado = "SUM_MATAQUITO_A"
# tipo_calculo = "R"
# motivo = "Excepción Mataquito: usar Físico [KWh] con signo inverso para VENTAR."
```

---

## Entorno Python

El proyecto usa Python `3.12`.

Crear entorno virtual:

```bat
py -3.12 -m venv .venv
```

Activar entorno en Windows CMD:

```bat
.venv\Scripts\activate.bat
```

Instalar dependencias:

```bat
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Verificar versión:

```bat
python --version
```

Configurar `PYTHONPATH` en Windows CMD:

```bat
set PYTHONPATH=C:\Trabajo\ventas-interno\src
```

---

## Ejecución

Ubicarse en el repositorio:

```bat
cd /d C:\Trabajo\ventas-interno
set PYTHONPATH=C:\Trabajo\ventas-interno\src
```

Ejecutar un mes:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --month 1 --rebuild
```

Ejecutar rango de meses:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --from-month 1 --to-month 5 --rebuild
```

Ejecutar con traceback de depuración:

```bat
python -m ventas_interno.cli.regulados --run-config "config\runs\regulados_2026.local.toml" --from-month 1 --to-month 5 --rebuild --debug
```

### Criterio de corrida oficial

Antes de una corrida oficial:

1. Cerrar Excel si el archivo de salida está abierto.
2. Verificar que los balances definitivos existan.
3. Confirmar que el archivo `run-config` apunta a la carpeta correcta.
4. Ejecutar tests completos.
5. Respaldar la salida oficial anterior, si existe.
6. Ejecutar con `--rebuild` cuando se requiere reconstrucción anual limpia.
7. Revisar hojas y totales principales.

Ejemplo de respaldo manual:

```bat
if exist C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx copy C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026_backup_pre_corrida.xlsx
```

---

## Salidas generadas

Archivo oficial anual:

```text
ventas_reguladas_YYYY.xlsx
```

Para 2026:

```text
C:\Trabajo\ventas-interno-data\outputs\2026\ventas_reguladas_2026.xlsx
```

Hojas esperadas:

| Hoja | Descripción |
|---|---|
| `ventas_reguladas` | Detalle oficial limpio. |
| `resumen_envio` | Matriz operacional por `GRUPO_EMPRESAS` y `MES`. |
| `alertas` | Alertas operacionales agregadas. |
| `diccionarios` | Diccionarios usados en la corrida. |

### Hoja `ventas_reguladas`

Columnas oficiales esperadas:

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

Esta hoja no debe contener:

- `source_file`;
- `source_path`;
- `source_sheet`;
- `source_row`;
- rutas locales;
- columnas técnicas de staging;
- hojas auxiliares de debugging.

### Hoja `resumen_envio`

La hoja `resumen_envio` replica la tabla dinámica operacional:

- filas por `GRUPO_EMPRESAS`;
- columnas por `MES`;
- valores como suma de `Físico [KWh]`;
- columna `Total general`;
- fila `Total general`.

En esta hoja se excluyen grupos inválidos como:

- vacío;
- `0`;
- `ERROR`;
- `NO_HOMOLOG`;
- `SIN_HOMOLOG`;
- variantes equivalentes.

La exclusión aplica solo a `resumen_envio`. El detalle oficial permanece completo.

### Hoja `alertas`

La hoja `alertas` existe aunque no haya alertas. Las reglas se calculan sobre el detalle anual completo.

Columnas principales:

```text
AÑO
MES
Bloque Regulado
EMPRESA
kWh Punto Suministro
Físico [KWh]
Físico Invertido [KWh]
Diferencia [KWh]
Diferencia [%]
Severidad
Regla
Mensaje
```

### Hoja `diccionarios`

La hoja `diccionarios` registra los diccionarios usados por la corrida:

- `empresa_by_bloque_regulado`;
- `grupo_by_bloque_regulado`;
- `suministrador_by_origen`.

---

## Validaciones y alertas

El proceso implementa validaciones operacionales sobre el detalle anual.

Reglas actuales:

| Regla | Severidad | Descripción |
|---|---|---|
| `KWH_TOTAL_NO_POSITIVO` | `ERROR` | El total de kWh del punto de suministro no es positivo. |
| `FISICO_INVERTIDO_MAYOR_KWH` | `ERROR` | El físico invertido supera el total de kWh. |
| `DIFERENCIA_RELATIVA_MAYOR_3_PCT` | `ADVERTENCIA` | La diferencia relativa supera el umbral operativo de 3%. |

Las alertas no reemplazan la revisión profesional del resultado. Sirven como mecanismo temprano de control para detectar inconsistencias, casos atípicos o problemas de homologación/cálculo.

---

## Pruebas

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

Ejecutar pruebas específicas:

```bat
pytest tests\unit\test_ingesta_asignacion_dx.py
pytest tests\unit\test_normalizacion_regulados.py
pytest tests\unit\test_reglas_ventar.py
pytest tests\unit\test_output_regulados.py
pytest tests\unit\test_validation_regulados.py
```

Las pruebas no usan balances reales. Los casos unitarios deben trabajar con datos sintéticos o fixtures controlados.

---

## Calidad de código

Ejecutar revisión con Ruff:

```bat
ruff check src tests
```

Aplicar correcciones automáticas cuando corresponda:

```bat
ruff check src tests --fix
```

Verificar formato:

```bat
ruff format --check src tests
```

Formatear código:

```bat
ruff format src tests
```

Secuencia recomendada antes de commit:

```bat
ruff check src tests
ruff format --check src tests
pytest
```

---

## Flujo Git

El proyecto usa un flujo simple de ramas:

| Rama | Uso |
|---|---|
| `main` | Versiones estables liberadas. |
| `dev` | Integración de desarrollo. |
| `feat/*` | Desarrollo por funcionalidad. |
| `fix/*` | Correcciones puntuales. |
| `release/*` | Preparación de versiones. |

Las ramas `feat/*` deben salir desde `dev` y volver a `dev` mediante Pull Request.

Ejemplos de ramas:

```text
feat/ingesta-asignacion-dx
feat/normalizacion-regulados
feat/reglas-ventar
feat/validaciones-regulados
feat/salida-anual-regulados
feat/alertas-operacionales
```

Archivos que no deben agregarse al commit:

- outputs locales;
- balances reales;
- archivos Excel productivos;
- archivos `*.local.toml`;
- logs;
- respaldos manuales;
- archivos temporales de Excel.

Verificar antes de commit:

```bat
git status --short
git diff --stat
git diff --check
```

---

## Convención de commits

El proyecto usa una convención simple inspirada en Conventional Commits.

Ejemplos:

```text
docs: actualizar README de ventas reguladas
feat: implementar lectura de hoja Asignación DX
feat: implementar homologación de regulados
feat: agregar alertas operacionales a ventas reguladas
test: agregar pruebas de reglas VENTAR
test: agregar pruebas de salida Excel regulada
fix: corregir formato de columnas en hoja alertas
chore: ordenar gitignore
```

---

## Roadmap de v0.1

| Etapa | Estado |
|---|---|
| Bootstrap del proyecto | Completado |
| Configuración base | Completado |
| Ingesta `Asignación DX` | Completado |
| Normalización regulados | Completado |
| Homologación de empresa | Completado |
| Homologación de grupo de empresas | Completado |
| Homologación de suministrador | Completado |
| Cálculo `VENTAR` | Completado |
| Reglas especiales configurables | Completado |
| Validaciones básicas | Completado |
| Alertas operacionales | Completado |
| Salida Excel anual oficial | Completado |
| Hoja `resumen_envio` | Completado |
| Hoja `diccionarios` | Completado |
| CLI operativa | Completado |
| Comparación automática contra referencia manual | Pendiente |
| Auditoría formal de ejecución | Pendiente |
| Release `v0.1.0` | Pendiente |

---

## Criterio de cierre de v0.1.0

La versión `v0.1.0` podrá cerrarse cuando se cumplan estas condiciones:

- Tests completos pasan correctamente.
- Corrida anual oficial se ejecuta sin errores.
- Excel oficial contiene las hojas esperadas.
- Las columnas oficiales coinciden con el contrato definido.
- El archivo oficial no contiene rutas locales ni columnas técnicas.
- La hoja `resumen_envio` presenta totales coherentes.
- La hoja `alertas` queda revisada.
- Los resultados son comparados contra el proceso manual vigente.
- Las diferencias relevantes quedan explicadas o corregidas.
- La configuración local sensible queda fuera de Git.
- No se versionan outputs productivos ni archivos temporales.
- El commit de cierre queda etiquetado con tag formal.

---

## Principios de diseño

El proyecto no busca replicar mecánicamente una planilla Excel.

El objetivo es separar claramente:

- datos crudos;
- datos normalizados;
- homologaciones;
- reglas de negocio;
- cálculos;
- validaciones;
- reportes;
- evidencia de auditoría.

Excel puede seguir existiendo como entrada o salida, pero no debe ser el núcleo lógico del sistema.

El criterio técnico principal es que cada resultado pueda responder tres preguntas:

1. ¿De dónde viene?
2. ¿Qué regla se le aplicó?
3. ¿Cómo se puede reproducir?

---

## Licencia y uso

Proyecto interno. No publicar datos reales, rutas productivas, configuraciones privadas ni archivos sensibles en repositorios públicos o compartidos fuera del entorno autorizado.
