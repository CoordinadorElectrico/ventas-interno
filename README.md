# ventas-interno

Sistema para automatizar el procesamiento de **Ventas Interno / Ventas Reguladas** a partir de los Balances mensuales definitivos del Coordinador Eléctrico Nacional.

El objetivo del proyecto es transformar un proceso actualmente manual o semimanual, basado en archivos Excel, copias, pegados, fórmulas y revisiones visuales, en un flujo reproducible, trazable, auditable y mantenible.

---

## Estado del proyecto

Versión objetivo actual: `v0.1.0`

Rama de desarrollo actual:

```text
feat/normalizacion-regulados
```

Estado funcional actual:

- Estructura base del proyecto creada.
- Configuración base definida.
- Ingesta de hoja `Asignación DX` implementada.
- Pruebas unitarias de ingesta implementadas.
- Normalización de regulados en desarrollo.
- Cálculo `VENTAR` pendiente.
- Excepción Mataquito pendiente.
- Salida regulada anual pendiente.
- Comparación contra `Ventas Reguladas.xlsx` pendiente.

---

## Alcance de `v0.1`

La versión `v0.1` automatiza exclusivamente la parte de **ventas reguladas**.

Incluye:

- Lectura del Balance mensual definitivo `Balance_YYMMD.xlsm`.
- Extracción de la hoja `Asignación DX`.
- Normalización de datos regulados.
- Cálculo `VENTAR`.
- Excepción Mataquito configurable.
- Salida regulada anual acumulada.
- Validaciones básicas.
- Comparación contra el archivo manual `Ventas Reguladas.xlsx`.

---

## Fuera de alcance de `v0.1`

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

---

## Estructura general del proyecto

```text
ventas-interno/
├── config/
├── docs/
├── scripts/
├── src/
│   └── ventas_interno/
│       ├── ingestion/
│       ├── staging/
│       ├── business/
│       ├── validation/
│       ├── reporting/
│       ├── comparison/
│       └── audit/
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── regression/
│   └── fixtures/
├── README.md
├── CHANGELOG.md
├── pyproject.toml
├── requirements.txt
└── .gitignore
```

---

## Capas del procesamiento

El proyecto se organiza por capas para evitar mezclar responsabilidades.

| Capa | Responsabilidad |
|---|---|
| `ingestion` | Leer archivos fuente y extraer datos crudos. |
| `staging` | Normalizar nombres, tipos y estructura de datos. |
| `business` | Aplicar reglas de negocio, cálculos y excepciones. |
| `validation` | Ejecutar controles de calidad y consistencia. |
| `reporting` | Generar salidas Excel, CSV y reportes. |
| `comparison` | Comparar resultados automatizados contra referencias manuales. |
| `audit` | Registrar trazabilidad, insumos, ejecución y evidencia. |

---

## Flujo actual de `v0.1`

El flujo previsto para ventas reguladas es:

```text
Balance_YYMMD.xlsm
→ hoja Asignación DX
→ raw_asignacion_dx
→ stg_regulados
→ cálculo VENTAR
→ salida regulada anual
→ validaciones
→ comparación contra referencia manual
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
- Outputs oficiales o preliminares.

La carpeta recomendada para datos reales es externa al repositorio:

```text
C:\Trabajo\ventas-interno-data
```

El repositorio debe contener código, documentación, configuración ejemplo y pruebas.  
Los datos reales deben permanecer fuera del control de versiones.

---

## Estructura local recomendada para datos reales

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

Salida anual generada por el desarrollo:

```text
C:\Trabajo\ventas-interno-data\outputs\2026\Ventas_Interno_Regulados_2026.xlsx
```

---

## Configuración local

El proyecto usa archivos TOML de ejemplo versionados en `config/`.

Ejemplos versionados:

```text
config/settings.example.toml
config/paths.example.toml
config/business_rules.example.toml
config/validation_rules.example.toml
config/periods/2026.example.toml
```

Las rutas reales de cada usuario deben declararse en archivos locales no versionados:

```text
config/paths.local.toml
config/settings.local.toml
```

Los archivos `*.local.toml` están excluidos por `.gitignore`.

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

---

## Pruebas

Ejecutar todas las pruebas:

```bat
pytest
```

Ejecutar pruebas de ingesta:

```bat
pytest tests\unit\test_ingesta_asignacion_dx.py
```

Ejecutar pruebas de normalización:

```bat
pytest tests\unit\test_normalizacion_regulados.py
```

---

## Calidad de código

Ejecutar revisión con Ruff:

```bat
ruff check .
```

Aplicar correcciones automáticas cuando corresponda:

```bat
ruff check . --fix
```

---

## Flujo Git

El proyecto usa el siguiente flujo de ramas:

| Rama | Uso |
|---|---|
| `main` | Versiones estables liberadas. |
| `dev` | Integración de desarrollo. |
| `feat/*` | Desarrollo por funcionalidad. |
| `fix/*` | Correcciones puntuales. |
| `release/*` | Preparación de versiones. |

Ejemplos:

```text
feat/ingesta-asignacion-dx
feat/normalizacion-regulados
feat/reglas-ventar
feat/validaciones-regulados
feat/salida-mensual-regulados
```

Las ramas `feat/*` deben salir desde `dev` y volver a `dev` mediante Pull Request.

---

## Convención de commits

Ejemplos de commits profesionales:

```text
docs: definir normalización de regulados
feat: implementar lectura de hoja Asignación DX
feat: implementar normalización de regulados
test: agregar pruebas de ingesta Asignación DX
test: agregar pruebas de normalización de regulados
fix: corregir conversión numérica de regulados
```

---

## Roadmap de `v0.1`

| Etapa | Estado |
|---|---|
| Bootstrap del proyecto | Completado |
| Configuración base | Completado |
| Ingesta `Asignación DX` | Completado |
| Normalización regulados | En desarrollo |
| Cálculo `VENTAR` | Pendiente |
| Excepción Mataquito configurable | Pendiente |
| Validaciones básicas | Pendiente |
| Salida regulada anual | Pendiente |
| Comparación contra referencia manual | Pendiente |
| Auditoría de ejecución | Pendiente |
| CLI operativa | Pendiente |

---

## Principio de diseño

El proyecto no busca replicar mecánicamente una planilla Excel.

El objetivo es separar claramente:

- datos crudos;
- datos normalizados;
- reglas de negocio;
- cálculos;
- validaciones;
- reportes;
- evidencia de auditoría.

Excel puede seguir existiendo como entrada o salida, pero no debe ser el núcleo lógico del sistema.
