"""
PASO 4 — Carga Incremental
Lee ventas_incremental.csv y carga solo los datos nuevos al DW.
Detecta:
  - Nuevas facturas      → se insertan en Fact_Venta
  - Nuevos clientes      → se insertan en Dim_Cliente
  - Nuevos productos     → se insertan en Dim_Producto
  - Cambios de precio    → SCD Tipo 2 en Dim_Producto
"""

import pandas as pd
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from db import get_connection

ARCHIVO = os.path.join(os.path.dirname(__file__), "..", "datos_fuente", "ventas_incremental.csv")
FECHA_CARGA = "2012-01-31"

conn = get_connection()
cur  = conn.cursor()

# ======================================================================
# 1. LEER ARCHIVO INCREMENTAL
# ======================================================================
print("Leyendo ventas_incremental.csv...")
df = pd.read_csv(ARCHIVO, dtype=str)
df["Quantity"]  = pd.to_numeric(df["Quantity"],  errors="coerce")
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")

# Aplicar mismas reglas de calidad que en staging
df = df[
    ~df["InvoiceNo"].str.startswith("C", na=False) &
    (df["Quantity"]  > 0) &
    (df["UnitPrice"] > 0) &
    df["StockCode"].str.match(r"^\d", na=False)
].copy()

df["CustomerID"] = df["CustomerID"].fillna("UNKNOWN").replace("nan", "UNKNOWN")
df["Description"] = df["Description"].fillna("Sin descripcion")

print(f"  Registros validos: {len(df):,}")

# ======================================================================
# 2. DETECTAR NUEVOS CLIENTES
# ======================================================================
print("\nDetectando nuevos clientes...")

cur.execute("SELECT id_cliente FROM Dim_Cliente WHERE es_actual = 1")
clientes_existentes = {r[0] for r in cur.fetchall()}

CIUDADES = ["Resistencia","Pres. R. Saenz Pena","Villa Angela",
            "Charata","Quitilipi","Formosa","Formosa",
            "Clorinda","Las Lomitas","Gral. Mosconi"]
GENEROS       = ["Masculino","Femenino","No Informado"]
TIPOS_CLIENTE = ["Socio Frecuente","Eventual","Corporativo"]

def datos_cliente(cid):
    h = hash(cid)
    genero = GENEROS[h % 3]
    edad   = 18 + (abs(h) % 57) if genero != "No Informado" else None
    if edad:
        if   edad < 26: rango = "18-25"
        elif edad < 36: rango = "26-35"
        elif edad < 46: rango = "36-45"
        elif edad < 56: rango = "46-55"
        else:           rango = "56+"
    else:
        rango = "No Informado"
    tipo   = TIPOS_CLIENTE[abs(h) % 3]
    ciudad = CIUDADES[abs(h) % len(CIUDADES)]
    return genero, edad, rango, tipo, ciudad

clientes_nuevos = [
    cid for cid in df["CustomerID"].unique()
    if cid not in clientes_existentes and cid != "UNKNOWN"
]

if clientes_nuevos:
    filas = []
    for cid in clientes_nuevos:
        g, e, r, t, c = datos_cliente(cid)
        filas.append((cid, g, e, r, t, c, FECHA_CARGA))
    cur.executemany("""
        INSERT INTO Dim_Cliente
            (id_cliente, genero, edad, rango_etario,
             tipo_cliente, ciudad_cliente,
             fecha_inicio, fecha_fin, es_actual)
        VALUES (?,?,?,?,?,?,?,NULL,1)
    """, filas)
    print(f"  {len(clientes_nuevos)} clientes nuevos insertados")
else:
    print("  Sin clientes nuevos")

# ======================================================================
# 3. DETECTAR NUEVOS PRODUCTOS Y CAMBIOS DE PRECIO (SCD TIPO 2)
# ======================================================================
print("\nDetectando nuevos productos y cambios de precio (SCD Tipo 2)...")

cur.execute("SELECT id_producto, sk_producto, precio_lista FROM Dim_Producto WHERE es_actual = 1")
productos_existentes = {r[0]: {"sk": r[1], "precio": float(r[2])} for r in cur.fetchall()}

MARCAS = ["HomeStyle","GiftCraft","BritishHome","RetroChic","ElegantLiving",
          "FunFactory","NaturalTouch","VintageHouse","ModernCraft","ClassicHome"]
CATEGORIAS = {
    "Iluminacion":    ["CANDLE","LIGHT","LANTERN","LAMP","TORCH","FAIRY"],
    "Reposteria":     ["CAKE","BAKING","COOKIE","MUFFIN","CUPCAKE"],
    "Decoracion":     ["HEART","FRAME","SIGN","BUNTING","GARLAND","WALL","MIRROR"],
    "Hogar y Textil": ["BAG","CUSHION","BLANKET","TOWEL","MAT","APRON"],
    "Juguetes":       ["TOY","GAME","DOLL","PUZZLE","BALL","KIDS"],
    "Papeleria":      ["CARD","NOTEBOOK","PEN","PENCIL","PAPER","STICKER"],
    "Navidad":        ["CHRISTMAS","XMAS","SANTA","REINDEER","SNOWMAN"],
    "Jardin":         ["GARDEN","PLANT","FLOWER","POT","TROWEL"],
    "Cocina":         ["MUG","CUP","PLATE","BOWL","SPOON","BOTTLE","JAR","TIN"],
    "Accesorios":     ["PURSE","WALLET","UMBRELLA","BELT","SCARF","HAT"],
}

def asignar_categoria(desc):
    d = desc.upper()
    for cat, palabras in CATEGORIAS.items():
        if any(p in d for p in palabras):
            return cat
    return "General"

def asignar_marca(stock_code):
    return MARCAS[hash(stock_code) % len(MARCAS)]

productos_unicos = df.groupby("StockCode").agg(
    Description=("Description", "first"),
    UnitPrice=("UnitPrice", "mean")
).reset_index()

nuevos_prod = 0
scd_actualizados = 0

for _, row in productos_unicos.iterrows():
    stock_code   = row["StockCode"]
    descripcion  = str(row["Description"])[:200]
    precio_nuevo = round(float(row["UnitPrice"]), 2)

    if stock_code not in productos_existentes:
        # Producto completamente nuevo
        cur.execute("""
            INSERT INTO Dim_Producto
                (id_producto, nombre_producto, marca_nombre,
                 categoria_nombre, precio_lista,
                 fecha_inicio, fecha_fin, es_actual)
            VALUES (?,?,?,?,?, ?,NULL,1)
        """, (
            stock_code, descripcion,
            asignar_marca(stock_code),
            asignar_categoria(descripcion),
            precio_nuevo, FECHA_CARGA
        ))
        nuevos_prod += 1

    else:
        # Producto existente — verificar cambio de precio (SCD Tipo 2)
        precio_actual = productos_existentes[stock_code]["precio"]
        variacion     = abs(precio_nuevo - precio_actual) / precio_actual

        if variacion > 0.10:  # cambio mayor al 10% → SCD Tipo 2
            sk_viejo = productos_existentes[stock_code]["sk"]

            # 1. Cerrar el registro anterior
            cur.execute("""
                UPDATE Dim_Producto
                SET fecha_fin = ?, es_actual = 0
                WHERE sk_producto = ?
            """, (FECHA_CARGA, sk_viejo))

            # 2. Insertar nuevo registro con precio actualizado
            cur.execute("""
                INSERT INTO Dim_Producto
                    (id_producto, nombre_producto, marca_nombre,
                     categoria_nombre, precio_lista,
                     fecha_inicio, fecha_fin, es_actual)
                VALUES (?,?,?,?,?, ?,NULL,1)
            """, (
                stock_code, descripcion,
                asignar_marca(stock_code),
                asignar_categoria(descripcion),
                precio_nuevo, FECHA_CARGA
            ))
            scd_actualizados += 1
            print(f"  SCD Tipo 2 | {stock_code} | precio: {precio_actual:.2f} -> {precio_nuevo:.2f}")

print(f"  Productos nuevos:          {nuevos_prod}")
print(f"  Cambios SCD Tipo 2:        {scd_actualizados}")

# ======================================================================
# 4. RECARGAR LOOKUPS ACTUALIZADOS
# ======================================================================
cur.execute("SELECT sk_tiempo, fecha_completa FROM Dim_Tiempo")
lookup_tiempo = {str(r[1]): r[0] for r in cur.fetchall()}

cur.execute("SELECT sk_producto, id_producto FROM Dim_Producto WHERE es_actual = 1")
lookup_producto = {r[1]: r[0] for r in cur.fetchall()}

cur.execute("SELECT sk_cliente, id_cliente FROM Dim_Cliente WHERE es_actual = 1")
lookup_cliente = {r[1]: r[0] for r in cur.fetchall()}

cur.execute("SELECT sk_sucursal, id_sucursal FROM Dim_Sucursal WHERE es_actual = 1")
lookup_sucursal = {r[1]: r[0] for r in cur.fetchall()}

# ======================================================================
# 5. INSERTAR NUEVAS FECHAS EN DIM_TIEMPO
# ======================================================================
dias_es  = ["Lunes","Martes","Miercoles","Jueves","Viernes","Sabado","Domingo"]
meses_es = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
            "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]

def temporada(mes):
    if mes in (12,1,2): return "Verano"
    if mes in (3,4,5):  return "Otono"
    if mes in (6,7,8):  return "Invierno"
    return "Primavera"

fechas_nuevas = []
for fecha_str in df["InvoiceDate"].unique():
    try:
        fecha = pd.to_datetime(fecha_str).date()
    except:
        continue
    sk = int(fecha.strftime("%Y%m%d"))
    if sk not in lookup_tiempo:
        fechas_nuevas.append((
            sk, str(fecha),
            fecha.day, dias_es[fecha.weekday()],
            fecha.month, meses_es[fecha.month],
            temporada(fecha.month), fecha.year
        ))
        lookup_tiempo[str(fecha)] = sk

if fechas_nuevas:
    cur.executemany("""
        INSERT INTO Dim_Tiempo
            (sk_tiempo, fecha_completa, dia_nro, dia_nombre,
             mes_nro, mes_nombre, temporada, anio)
        VALUES (?,?,?,?,?,?,?,?)
    """, list({f[0]: f for f in fechas_nuevas}.values()))
    print(f"\n  {len(fechas_nuevas)} fechas nuevas en Dim_Tiempo")

# ======================================================================
# 6. CARGAR NUEVOS HECHOS
# ======================================================================
print("\nCargando nuevas ventas en Fact_Venta...")

cur.execute("SELECT DISTINCT nro_ticket FROM Fact_Venta")
tickets_existentes = {r[0] for r in cur.fetchall()}

def asignar_sucursal(cid):
    return (abs(hash(str(cid))) % 12) + 1

SQL_INSERT = """
    INSERT INTO Fact_Venta
        (sk_tiempo, sk_cliente, sk_producto, sk_sucursal,
         nro_ticket, cantidad_vendida, precio_unitario,
         monto_bruto, descuento_aplicado, monto_neto)
    VALUES (?,?,?,?,?,?,?,?,?,?)
"""

batch    = []
cargados = 0
omitidos = 0

for _, row in df.iterrows():
    invoice_no = str(row["InvoiceNo"])

    if invoice_no in tickets_existentes:
        omitidos += 1
        continue

    try:
        fecha_str = str(pd.to_datetime(row["InvoiceDate"]).date())
    except:
        continue

    sk_tiempo   = lookup_tiempo.get(fecha_str)
    sk_producto = lookup_producto.get(str(row["StockCode"]))
    cid         = str(row["CustomerID"])
    sk_cliente  = lookup_cliente.get(cid, lookup_cliente.get("UNKNOWN", -1))
    sk_sucursal = lookup_sucursal.get(asignar_sucursal(cid))

    if not all([sk_tiempo, sk_producto, sk_sucursal]):
        omitidos += 1
        continue

    cantidad    = int(row["Quantity"])
    precio_u    = float(row["UnitPrice"])
    monto_bruto = round(cantidad * precio_u, 2)
    monto_neto  = monto_bruto

    batch.append((
        sk_tiempo, sk_cliente, sk_producto, sk_sucursal,
        invoice_no, cantidad, precio_u,
        monto_bruto, 0.0, monto_neto
    ))
    cargados += 1

    if len(batch) == 500:
        cur.executemany(SQL_INSERT, batch)
        batch = []

if batch:
    cur.executemany(SQL_INSERT, batch)

# ======================================================================
# 7. RESUMEN
# ======================================================================
cur.execute("SELECT COUNT(*) FROM Fact_Venta")
total = cur.fetchone()[0]

print("\n" + "="*50)
print("RESUMEN CARGA INCREMENTAL")
print("="*50)
print(f"  Registros en archivo:      {len(df):,}")
print(f"  Nuevas ventas cargadas:    {cargados:,}")
print(f"  Omitidos (duplicados):     {omitidos:,}")
print(f"  Clientes nuevos:           {len(clientes_nuevos)}")
print(f"  Productos nuevos:          {nuevos_prod}")
print(f"  Cambios SCD Tipo 2:        {scd_actualizados}")
print(f"  Total Fact_Venta ahora:    {total:,}")

conn.close()
print("\nCarga incremental completada.")
