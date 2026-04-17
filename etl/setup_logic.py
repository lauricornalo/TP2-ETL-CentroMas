"""
Lógica de creación de base de datos y tablas.
Usada por 00_setup.py y reset.py.
"""

import pyodbc

SERVER = r"localhost\SQLEXPRESS"

def get_conn(database="master"):
    return pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SERVER};"
        f"DATABASE={database};"
        f"Trusted_Connection=yes;",
        autocommit=True
    )

def ejecutar(cursor, sql, descripcion=""):
    try:
        cursor.execute(sql)
        if descripcion:
            print(f"  OK: {descripcion}")
    except pyodbc.Error as e:
        msg = str(e)
        if "already exists" in msg or "ya existe" in msg or "Already exists" in msg or "2714" in msg:
            if descripcion:
                print(f"  Ya existia: {descripcion}")
        else:
            print(f"  ERROR en '{descripcion}': {msg[:120]}")
            raise

def crear():
    conn = get_conn("master")
    cur  = conn.cursor()
    ejecutar(cur, "CREATE DATABASE CentroMas_DW;", "CREATE DATABASE CentroMas_DW")
    conn.close()

    conn = get_conn("CentroMas_DW")
    cur  = conn.cursor()

    tablas = {

    "Dim_Tiempo": """
    CREATE TABLE Dim_Tiempo (
        sk_tiempo      INT PRIMARY KEY,
        fecha_completa DATE NOT NULL,
        dia_nro        INT NOT NULL,
        dia_nombre     VARCHAR(20) NOT NULL,
        mes_nro        INT NOT NULL,
        mes_nombre     VARCHAR(20) NOT NULL,
        temporada      VARCHAR(20) NOT NULL,
        anio           INT NOT NULL
    )""",

    "Dim_Sucursal": """
    CREATE TABLE Dim_Sucursal (
        sk_sucursal        INT IDENTITY(1,1) PRIMARY KEY,
        id_sucursal        INT NOT NULL,
        nombre_sucursal    VARCHAR(100) NOT NULL,
        superficie_m2      DECIMAL(10,2) NOT NULL,
        ciudad_sucursal    VARCHAR(100) NOT NULL,
        codigo_postal      VARCHAR(20) NOT NULL,
        provincia_sucursal VARCHAR(50) NOT NULL,
        provincia_anterior VARCHAR(50) NULL,
        fecha_inicio       DATE NOT NULL,
        fecha_fin          DATE NULL,
        es_actual          BIT NOT NULL DEFAULT 1
    )""",

    "Dim_Producto": """
    CREATE TABLE Dim_Producto (
        sk_producto      INT IDENTITY(1,1) PRIMARY KEY,
        id_producto      VARCHAR(20) NOT NULL,
        nombre_producto  VARCHAR(200) NOT NULL,
        marca_nombre     VARCHAR(100) NOT NULL,
        categoria_nombre VARCHAR(100) NOT NULL,
        precio_lista     DECIMAL(12,2) NOT NULL,
        fecha_inicio     DATE NOT NULL,
        fecha_fin        DATE NULL,
        es_actual        BIT NOT NULL DEFAULT 1
    )""",

    "Dim_Cliente": """
    CREATE TABLE Dim_Cliente (
        sk_cliente     INT IDENTITY(1,1) PRIMARY KEY,
        id_cliente     VARCHAR(20) NOT NULL,
        genero         VARCHAR(20) NOT NULL DEFAULT 'No Informado',
        edad           INT NULL,
        rango_etario   VARCHAR(30) NOT NULL DEFAULT 'No Informado',
        tipo_cliente   VARCHAR(50) NOT NULL DEFAULT 'Eventual',
        ciudad_cliente VARCHAR(100) NOT NULL DEFAULT 'No Informado',
        fecha_inicio   DATE NOT NULL,
        fecha_fin      DATE NULL,
        es_actual      BIT NOT NULL DEFAULT 1
    )""",

    "Fact_Venta": """
    CREATE TABLE Fact_Venta (
        sk_venta           INT IDENTITY(1,1) PRIMARY KEY,
        sk_tiempo          INT NOT NULL,
        sk_cliente         INT NOT NULL,
        sk_producto        INT NOT NULL,
        sk_sucursal        INT NOT NULL,
        nro_ticket         VARCHAR(20) NOT NULL,
        cantidad_vendida   INT NOT NULL CHECK (cantidad_vendida > 0),
        precio_unitario    DECIMAL(12,2) NOT NULL,
        monto_bruto        DECIMAL(12,2) NOT NULL,
        descuento_aplicado DECIMAL(12,2) NOT NULL DEFAULT 0,
        monto_neto         DECIMAL(12,2) NOT NULL,
        CONSTRAINT FK_Fact_Tiempo   FOREIGN KEY (sk_tiempo)   REFERENCES Dim_Tiempo(sk_tiempo),
        CONSTRAINT FK_Fact_Cliente  FOREIGN KEY (sk_cliente)  REFERENCES Dim_Cliente(sk_cliente),
        CONSTRAINT FK_Fact_Producto FOREIGN KEY (sk_producto) REFERENCES Dim_Producto(sk_producto),
        CONSTRAINT FK_Fact_Sucursal FOREIGN KEY (sk_sucursal) REFERENCES Dim_Sucursal(sk_sucursal)
    )""",

    "Stg_Ventas": """
    CREATE TABLE Stg_Ventas (
        stg_id       INT IDENTITY(1,1) PRIMARY KEY,
        invoice_no   VARCHAR(20),
        stock_code   VARCHAR(20),
        description  VARCHAR(300),
        quantity     INT,
        invoice_date VARCHAR(30),
        unit_price   DECIMAL(12,2),
        customer_id  VARCHAR(20),
        country      VARCHAR(50),
        fecha_carga  DATETIME DEFAULT GETDATE(),
        estado       VARCHAR(20) DEFAULT 'PENDIENTE'
    )""",

    "Stg_Log_Rechazados": """
    CREATE TABLE Stg_Log_Rechazados (
        log_id      INT IDENTITY(1,1) PRIMARY KEY,
        invoice_no  VARCHAR(20),
        stock_code  VARCHAR(20),
        motivo      VARCHAR(200),
        fecha_carga DATETIME DEFAULT GETDATE()
    )""",

    "ETL_Metadatos": """
    CREATE TABLE ETL_Metadatos (
        meta_id          INT IDENTITY(1,1) PRIMARY KEY,
        proceso          VARCHAR(50) NOT NULL,
        fecha_ejecucion  DATETIME NOT NULL DEFAULT GETDATE(),
        registros_leidos INT,
        registros_ok     INT,
        registros_error  INT,
        duracion_seg     DECIMAL(10,2),
        observaciones    VARCHAR(500)
    )""",
    }

    print("\nCreando tablas...")
    for nombre, ddl in tablas.items():
        ejecutar(cur, ddl, nombre)

    conn.close()

    # Verificar
    conn2 = get_conn("CentroMas_DW")
    cur2  = conn2.cursor()
    cur2.execute("""
        SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES
        WHERE TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME
    """)
    tablas_creadas = [r[0] for r in cur2.fetchall()]
    conn2.close()

    print(f"\nTablas creadas ({len(tablas_creadas)}):")
    for t in tablas_creadas:
        print(f"  - {t}")
