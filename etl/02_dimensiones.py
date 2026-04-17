"""
PASO 2 — Carga de Dimensiones
Transforma los datos del staging y carga:
  - Dim_Tiempo
  - Dim_Sucursal
  - Dim_Producto
  - Dim_Cliente
"""

import pandas as pd
import random
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from db import get_connection

random.seed(42)
HOY = "2025-12-31"  # fecha de referencia para SCD

conn = get_connection()
cur  = conn.cursor()

# ======================================================================
# DIMENSIÓN TIEMPO
# ======================================================================
print("Cargando Dim_Tiempo...")

# Leer todas las fechas únicas del staging
cur.execute("SELECT DISTINCT invoice_date FROM Stg_Ventas WHERE invoice_date IS NOT NULL")
fechas_raw = [r[0] for r in cur.fetchall()]

def temporada(mes):
    if mes in (12, 1, 2): return "Verano"
    if mes in (3, 4, 5):  return "Otono"
    if mes in (6, 7, 8):  return "Invierno"
    return "Primavera"

dias_es   = ["Lunes","Martes","Miercoles","Jueves","Viernes","Sabado","Domingo"]
meses_es  = ["","Enero","Febrero","Marzo","Abril","Mayo","Junio",
             "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"]

fechas_procesadas = set()
filas_tiempo = []

for f_str in fechas_raw:
    try:
        fecha = pd.to_datetime(f_str).date()
    except:
        continue
    sk = int(fecha.strftime("%Y%m%d"))
    if sk in fechas_procesadas:
        continue
    fechas_procesadas.add(sk)
    filas_tiempo.append((
        sk,
        str(fecha),
        fecha.day,
        dias_es[fecha.weekday()],
        fecha.month,
        meses_es[fecha.month],
        temporada(fecha.month),
        fecha.year
    ))

# Insertar solo las que no existen (idempotente)
cur.execute("SELECT sk_tiempo FROM Dim_Tiempo")
existentes = {r[0] for r in cur.fetchall()}
nuevas = [f for f in filas_tiempo if f[0] not in existentes]

if nuevas:
    cur.executemany("""
        INSERT INTO Dim_Tiempo
            (sk_tiempo, fecha_completa, dia_nro, dia_nombre,
             mes_nro, mes_nombre, temporada, anio)
        VALUES (?,?,?,?,?,?,?,?)
    """, nuevas)

print(f"  {len(nuevas)} fechas cargadas  |  {len(existentes)} ya existian")

# ======================================================================
# DIMENSIÓN SUCURSAL
# ======================================================================
print("\nCargando Dim_Sucursal...")

sucursales = [
    (1,  "Resistencia Centro",  1800, "Resistencia",            "3500", "Chaco"),
    (2,  "Resistencia Norte",   1200, "Resistencia",            "3506", "Chaco"),
    (3,  "Resistencia Oeste",    950, "Resistencia",            "3508", "Chaco"),
    (4,  "Saenz Pena",          1400, "Pres. R. Saenz Pena",   "3700", "Chaco"),
    (5,  "Villa Angela",         820, "Villa Angela",           "3540", "Chaco"),
    (6,  "Charata",              600, "Charata",                "3730", "Chaco"),
    (7,  "Quitilipi",            550, "Quitilipi",              "3560", "Chaco"),
    (8,  "Formosa Capital",     1600, "Formosa",                "3600", "Formosa"),
    (9,  "Formosa Norte",       1050, "Formosa",                "3602", "Formosa"),
    (10, "Clorinda",             750, "Clorinda",               "3680", "Formosa"),
    (11, "Las Lomitas",          480, "Las Lomitas",            "3630", "Formosa"),
    (12, "Gral. Mosconi",        520, "Gral. Mosconi",          "3636", "Formosa"),
]

cur.execute("SELECT id_sucursal FROM Dim_Sucursal WHERE es_actual = 1")
existentes = {r[0] for r in cur.fetchall()}

nuevas = [s for s in sucursales if s[0] not in existentes]
if nuevas:
    cur.executemany("""
        INSERT INTO Dim_Sucursal
            (id_sucursal, nombre_sucursal, superficie_m2,
             ciudad_sucursal, codigo_postal, provincia_sucursal,
             fecha_inicio, fecha_fin, es_actual)
        VALUES (?,?,?,?,?,?, '2025-01-01', NULL, 1)
    """, nuevas)

print(f"  {len(nuevas)} sucursales cargadas  |  {len(existentes)} ya existian")

# ======================================================================
# DIMENSIÓN PRODUCTO
# ======================================================================
print("\nCargando Dim_Producto...")

# Mapeo de palabras clave → categoría
CATEGORIAS = {
    "Iluminacion":     ["CANDLE","LIGHT","LANTERN","LAMP","TORCH","FAIRY"],
    "Reposteria":      ["CAKE","BAKING","COOKIE","MUFFIN","CUPCAKE","PASTRY","BREAD"],
    "Decoracion":      ["HEART","FRAME","SIGN","BUNTING","GARLAND","BANNER","WALL","MIRROR"],
    "Hogar y Textil":  ["BAG","CUSHION","BLANKET","TOWEL","CURTAIN","MAT","RUG","APRON"],
    "Juguetes":        ["TOY","GAME","DOLL","PUZZLE","BALL","KIDS","CHILDREN","PLAY"],
    "Papeleria":       ["CARD","NOTEBOOK","PEN","PENCIL","PAPER","STICKER","LETTER"],
    "Navidad":         ["CHRISTMAS","XMAS","SANTA","REINDEER","SNOWMAN","TREE","STAR"],
    "Jardin":          ["GARDEN","PLANT","FLOWER","SEED","POT","TROWEL","RAKE"],
    "Cocina":          ["MUG","CUP","PLATE","BOWL","SPOON","FORK","KNIFE","BOTTLE","JAR","TIN"],
    "Accesorios":      ["PURSE","WALLET","UMBRELLA","BELT","SCARF","GLOVE","HAT"],
}

MARCAS = [
    "HomeStyle","GiftCraft","BritishHome","RetroChic","ElegantLiving",
    "FunFactory","NaturalTouch","VintageHouse","ModernCraft","ClassicHome"
]

def asignar_categoria(descripcion):
    desc = descripcion.upper()
    for cat, palabras in CATEGORIAS.items():
        if any(p in desc for p in palabras):
            return cat
    return "General"

def asignar_marca(stock_code):
    return MARCAS[hash(stock_code) % len(MARCAS)]

# Leer productos únicos del staging
cur.execute("""
    SELECT DISTINCT stock_code, description, unit_price
    FROM Stg_Ventas
    WHERE stock_code IS NOT NULL
""")
productos_stg = cur.fetchall()

# Precio de lista = promedio del precio de venta por producto
precios = {}
for stock_code, desc, precio in productos_stg:
    if stock_code not in precios:
        precios[stock_code] = []
    precios[stock_code].append(float(precio or 0))

precio_lista = {k: round(sum(v)/len(v), 2) for k, v in precios.items()}

# Productos únicos (un registro por stock_code)
productos_unicos = {}
for stock_code, desc, precio in productos_stg:
    if stock_code not in productos_unicos:
        productos_unicos[stock_code] = desc or "Sin descripcion"

cur.execute("SELECT id_producto FROM Dim_Producto WHERE es_actual = 1")
existentes = {r[0] for r in cur.fetchall()}

filas_prod = []
for stock_code, descripcion in productos_unicos.items():
    if stock_code in existentes:
        continue
    filas_prod.append((
        stock_code,
        descripcion[:200],
        asignar_marca(stock_code),
        asignar_categoria(descripcion),
        precio_lista.get(stock_code, 0.0),
        "2025-01-01"
    ))

if filas_prod:
    cur.executemany("""
        INSERT INTO Dim_Producto
            (id_producto, nombre_producto, marca_nombre,
             categoria_nombre, precio_lista,
             fecha_inicio, fecha_fin, es_actual)
        VALUES (?,?,?,?,?, ?, NULL, 1)
    """, filas_prod)

print(f"  {len(filas_prod)} productos cargados  |  {len(existentes)} ya existian")

# ======================================================================
# DIMENSIÓN CLIENTE
# ======================================================================
print("\nCargando Dim_Cliente...")

CIUDADES = [
    "Resistencia","Resistencia","Resistencia",
    "Pres. R. Saenz Pena","Villa Angela","Charata","Quitilipi",
    "Formosa","Formosa","Clorinda","Las Lomitas","Gral. Mosconi"
]
GENEROS       = ["Masculino","Femenino","No Informado"]
TIPOS_CLIENTE = ["Socio Frecuente","Eventual","Corporativo"]

def datos_cliente(customer_id):
    """Genera datos demográficos deterministas según el CustomerID"""
    h = hash(customer_id)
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

# Cliente desconocido (UNKNOWN) — SK forzado a -1
cur.execute("SELECT sk_cliente FROM Dim_Cliente WHERE id_cliente = 'UNKNOWN'")
if not cur.fetchone():
    cur.execute("SET IDENTITY_INSERT Dim_Cliente ON")
    cur.execute("""
        INSERT INTO Dim_Cliente
            (sk_cliente, id_cliente, genero, edad, rango_etario,
             tipo_cliente, ciudad_cliente,
             fecha_inicio, fecha_fin, es_actual)
        VALUES (-1, 'UNKNOWN', 'No Informado', NULL, 'No Informado',
                'Eventual', 'No Informado',
                '2025-01-01', NULL, 1)
    """)
    cur.execute("SET IDENTITY_INSERT Dim_Cliente OFF")
    print("  Cliente UNKNOWN (sk=-1) creado")

# Clientes reales del staging
cur.execute("""
    SELECT DISTINCT customer_id FROM Stg_Ventas
    WHERE customer_id IS NOT NULL AND customer_id != 'UNKNOWN'
""")
clientes_stg = [r[0] for r in cur.fetchall()]

cur.execute("SELECT id_cliente FROM Dim_Cliente WHERE es_actual = 1")
existentes = {r[0] for r in cur.fetchall()}

filas_cli = []
for cid in clientes_stg:
    if cid in existentes:
        continue
    genero, edad, rango, tipo, ciudad = datos_cliente(cid)
    filas_cli.append((
        cid, genero, edad, rango, tipo, ciudad, "2025-01-01"
    ))

if filas_cli:
    cur.executemany("""
        INSERT INTO Dim_Cliente
            (id_cliente, genero, edad, rango_etario,
             tipo_cliente, ciudad_cliente,
             fecha_inicio, fecha_fin, es_actual)
        VALUES (?,?,?,?,?,?, ?, NULL, 1)
    """, filas_cli)

print(f"  {len(filas_cli)} clientes cargados  |  {len(existentes)-1} ya existian")

# ======================================================================
# RESUMEN FINAL
# ======================================================================
print("\n" + "="*50)
print("RESUMEN DIMENSIONES")
print("="*50)
for tabla in ["Dim_Tiempo","Dim_Sucursal","Dim_Producto","Dim_Cliente"]:
    cur.execute(f"SELECT COUNT(*) FROM {tabla}")
    n = cur.fetchone()[0]
    print(f"  {tabla:<20} {n:>6,} registros")

conn.close()
print("\nDimensiones cargadas correctamente.")
