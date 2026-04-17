-- ====================================================================
-- PROYECTO: Data Warehouse "CentroMás"
-- MOTOR: Microsoft SQL Server 2025 Express
-- ARQUITECTURA: Star Schema
-- ====================================================================

-- 1. CREACIÓN DE LA BASE DE DATOS
IF NOT EXISTS (SELECT name FROM sys.databases WHERE name = 'CentroMas_DW')
BEGIN
    CREATE DATABASE CentroMas_DW;
END
GO

USE CentroMas_DW;
GO

-- ====================================================================
-- 2. TABLAS DE DIMENSIONES
-- ====================================================================

-- Dim_Tiempo
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Dim_Tiempo')
BEGIN
    CREATE TABLE Dim_Tiempo (
        sk_tiempo      INT PRIMARY KEY,   -- formato YYYYMMDD ej: 20251231
        fecha_completa DATE NOT NULL,
        dia_nro        INT NOT NULL,
        dia_nombre     VARCHAR(20) NOT NULL,
        mes_nro        INT NOT NULL,
        mes_nombre     VARCHAR(20) NOT NULL,
        temporada      VARCHAR(20) NOT NULL,
        anio           INT NOT NULL
    );
END
GO

-- Dim_Sucursal (con SCD Tipo 2)
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Dim_Sucursal')
BEGIN
    CREATE TABLE Dim_Sucursal (
        sk_sucursal        INT IDENTITY(1,1) PRIMARY KEY,
        id_sucursal        INT NOT NULL,
        nombre_sucursal    VARCHAR(100) NOT NULL,
        superficie_m2      DECIMAL(10,2) NOT NULL,
        ciudad_sucursal    VARCHAR(100) NOT NULL,
        codigo_postal      VARCHAR(20) NOT NULL,
        provincia_sucursal VARCHAR(50) NOT NULL,
        -- SCD Tipo 2
        fecha_inicio       DATE NOT NULL,
        fecha_fin          DATE NULL,
        es_actual          BIT NOT NULL DEFAULT 1
    );
END
GO

-- Dim_Producto (con SCD Tipo 2)
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Dim_Producto')
BEGIN
    CREATE TABLE Dim_Producto (
        sk_producto      INT IDENTITY(1,1) PRIMARY KEY,
        id_producto      VARCHAR(20) NOT NULL,
        nombre_producto  VARCHAR(200) NOT NULL,
        marca_nombre     VARCHAR(100) NOT NULL,
        categoria_nombre VARCHAR(100) NOT NULL,
        precio_lista     DECIMAL(12,2) NOT NULL,
        -- SCD Tipo 2
        fecha_inicio     DATE NOT NULL,
        fecha_fin        DATE NULL,
        es_actual        BIT NOT NULL DEFAULT 1
    );
END
GO

-- Dim_Cliente (con SCD Tipo 2)
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Dim_Cliente')
BEGIN
    CREATE TABLE Dim_Cliente (
        sk_cliente     INT IDENTITY(1,1) PRIMARY KEY,
        id_cliente     VARCHAR(20) NOT NULL,
        genero         VARCHAR(20) NOT NULL DEFAULT 'No Informado',
        edad           INT NULL,
        rango_etario   VARCHAR(30) NOT NULL DEFAULT 'No Informado',
        tipo_cliente   VARCHAR(50) NOT NULL DEFAULT 'Eventual',
        ciudad_cliente VARCHAR(100) NOT NULL DEFAULT 'No Informado',
        -- SCD Tipo 2
        fecha_inicio   DATE NOT NULL,
        fecha_fin      DATE NULL,
        es_actual      BIT NOT NULL DEFAULT 1
    );
END
GO

-- ====================================================================
-- 3. TABLA DE HECHOS
-- ====================================================================

IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Fact_Venta')
BEGIN
    CREATE TABLE Fact_Venta (
        sk_venta            INT IDENTITY(1,1) PRIMARY KEY,
        sk_tiempo           INT NOT NULL,
        sk_cliente          INT NOT NULL,
        sk_producto         INT NOT NULL,
        sk_sucursal         INT NOT NULL,
        nro_ticket          VARCHAR(20) NOT NULL,
        cantidad_vendida    INT NOT NULL CHECK (cantidad_vendida > 0),
        precio_unitario     DECIMAL(12,2) NOT NULL,
        monto_bruto         DECIMAL(12,2) NOT NULL,
        descuento_aplicado  DECIMAL(12,2) NOT NULL DEFAULT 0,
        monto_neto          DECIMAL(12,2) NOT NULL,

        CONSTRAINT FK_Fact_Tiempo    FOREIGN KEY (sk_tiempo)    REFERENCES Dim_Tiempo(sk_tiempo),
        CONSTRAINT FK_Fact_Cliente   FOREIGN KEY (sk_cliente)   REFERENCES Dim_Cliente(sk_cliente),
        CONSTRAINT FK_Fact_Producto  FOREIGN KEY (sk_producto)  REFERENCES Dim_Producto(sk_producto),
        CONSTRAINT FK_Fact_Sucursal  FOREIGN KEY (sk_sucursal)  REFERENCES Dim_Sucursal(sk_sucursal)
    );
END
GO

-- ====================================================================
-- 4. TABLAS DE STAGING (zona intermedia para el ETL)
-- ====================================================================

IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Stg_Ventas')
BEGIN
    CREATE TABLE Stg_Ventas (
        stg_id          INT IDENTITY(1,1) PRIMARY KEY,
        invoice_no      VARCHAR(20),
        stock_code      VARCHAR(20),
        description     VARCHAR(300),
        quantity        INT,
        invoice_date    VARCHAR(30),
        unit_price      DECIMAL(12,2),
        customer_id     VARCHAR(20),
        country         VARCHAR(50),
        -- Control ETL
        fecha_carga     DATETIME DEFAULT GETDATE(),
        estado          VARCHAR(20) DEFAULT 'PENDIENTE'  -- PENDIENTE / OK / RECHAZADO
    );
END
GO

-- Log de registros rechazados
IF NOT EXISTS (SELECT * FROM sys.tables WHERE name = 'Stg_Log_Rechazados')
BEGIN
    CREATE TABLE Stg_Log_Rechazados (
        log_id        INT IDENTITY(1,1) PRIMARY KEY,
        invoice_no    VARCHAR(20),
        stock_code    VARCHAR(20),
        motivo        VARCHAR(200),
        fecha_carga   DATETIME DEFAULT GETDATE()
    );
END
GO

PRINT 'Base de datos CentroMas_DW creada correctamente.';
