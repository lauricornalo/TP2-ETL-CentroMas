# TP2 - ETL CentroMas Data Warehouse

**Universidad Tecnologica Nacional - FRRe**
**Ingenieria en Sistemas de Informacion - 5to Nivel**
**Materia:** Analisis de Datos Empresariales
**Profesores:** Ing. Andres Pablo Fantin - Nestor Santander

## Equipo 3

| Integrante | 
|---|
| Cornalo, Maria Laura |
| Maidana, Maria Fatima |
| Sanchez, Franco |
| Fernandez, Matias |
| Maurel Garcete, Philippe |

---

## Descripcion del proyecto

Implementacion de un proceso ETL completo para cargar el Data Warehouse de **CentroMas**, una cadena regional de supermercados con 12 sucursales en Chaco y Formosa.

El DW fue disenado en el TP1 con arquitectura Star Schema. Este TP implementa la carga de datos desde un dataset real, incluyendo staging, transformaciones, carga de dimensiones y hechos, carga incremental y manejo de SCD.

---

## Dataset fuente

Usamos el dataset **Online Retail** del repositorio UCI Machine Learning.

**Descargar desde:**
```
https://archive.ics.uci.edu/dataset/352/online+retail
```

Una vez descargado, guardar el archivo `Online Retail.xlsx` en:
```
TP2-Grupo3/datos_fuente/Online Retail.xlsx
```

---

## Requisitos

- Python 3.x
- SQL Server Express (cualquier version)
- ODBC Driver 17 for SQL Server

### Instalar dependencias Python

```bash
pip install pandas pyodbc openpyxl
```

---

## Estructura del proyecto

```
TP2-Grupo3/
├── datos_fuente/
│   ├── Online Retail.xlsx          <- descargar aparte (ver arriba)
│   ├── ventas_incremental.csv      <- datos Enero 2012 para carga incremental
│   └── generar_incremental.py      <- script que genera ventas_incremental.csv
├── sql/
│   └── 01_crear_dw.sql             <- DDL del Data Warehouse
└── etl/
    ├── db.py                       <- configuracion de conexion a SQL Server
    ├── setup_logic.py              <- logica de creacion de tablas
    ├── reset.py                    <- borra y recrea la base desde cero
    ├── run_all.py                  <- ejecuta todos los pasos en orden
    ├── 00_setup.py                 <- Paso 0: crear base de datos y tablas
    ├── 01_staging.py               <- Paso 1: cargar fuente en staging
    ├── 02_dimensiones.py           <- Paso 2: cargar dimensiones
    ├── 03_hechos.py                <- Paso 3: cargar tabla de hechos
    ├── 04_incremental.py           <- Paso 4: carga incremental
    └── 05_scd.py                   <- Paso 5: SCD Tipo 1 y Tipo 3
```

---

## Como ejecutar

### Demostracion completa desde cero

```bash
cd TP2-Grupo3/etl

# 1. Resetear la base de datos (borrar y recrear)
python reset.py

# 2. Ejecutar todo el ETL en orden
python run_all.py
```

### Ejecutar paso por paso

```bash
python 00_setup.py        # Crea la base de datos y tablas
python 01_staging.py      # Carga el Excel en la zona de staging
python 02_dimensiones.py  # Carga las 4 dimensiones
python 03_hechos.py       # Carga la tabla de hechos Fact_Venta
python 04_incremental.py  # Carga incremental (Enero 2012)
python 05_scd.py          # Demuestra SCD Tipo 1 y Tipo 3
```

---

## Modelo del Data Warehouse

### Star Schema

```
                    Dim_Tiempo
                        |
Dim_Sucursal --- Fact_Venta --- Dim_Producto
                        |
                    Dim_Cliente
```

### Tabla de Hechos

| Columna | Tipo | Descripcion |
|---------|------|-------------|
| sk_venta | INT | Clave primaria |
| sk_tiempo | INT | FK a Dim_Tiempo |
| sk_cliente | INT | FK a Dim_Cliente |
| sk_producto | INT | FK a Dim_Producto |
| sk_sucursal | INT | FK a Dim_Sucursal |
| nro_ticket | VARCHAR | Dimension degenerada |
| cantidad_vendida | INT | Unidades vendidas |
| precio_unitario | DECIMAL | Precio de la transaccion |
| monto_bruto | DECIMAL | cantidad x precio |
| descuento_aplicado | DECIMAL | Descuento aplicado |
| monto_neto | DECIMAL | monto_bruto - descuento |

---

## Proceso ETL

### Reglas de calidad aplicadas en Staging

| Regla | Criterio | Accion |
|-------|----------|--------|
| R1 | InvoiceNo empieza con C | Rechazar (factura cancelada) |
| R2 | Quantity <= 0 | Rechazar |
| R3 | UnitPrice <= 0 | Rechazar |
| R4 | StockCode no empieza con numero | Rechazar (no es producto) |
| R5 | CustomerID nulo | Aceptar como UNKNOWN (sk=-1) |

### Resultados de la carga inicial

| Etapa | Registros |
|-------|-----------|
| Total origen | 541.909 |
| Aceptados en staging | 527.725 (97.4%) |
| Rechazados | 14.184 (2.6%) |
| Cargados en Fact_Venta | 527.404 |

### Carga incremental (Enero 2012)

| | Cantidad |
|---|---|
| Nuevas ventas | 4.170 |
| Clientes nuevos | 10 |
| Cambios SCD Tipo 2 | 1.836 productos |

---

## Slowly Changing Dimensions (SCD)

| Tipo | Dimension | Estrategia | Historial |
|------|-----------|-----------|-----------|
| Tipo 1 | Dim_Cliente | Sobrescritura del tipo de cliente | No guarda historial |
| Tipo 2 | Dim_Producto | Nueva fila al cambiar el precio | Historial completo |
| Tipo 3 | Dim_Sucursal | Columna provincia_anterior | Ultimo cambio solamente |
