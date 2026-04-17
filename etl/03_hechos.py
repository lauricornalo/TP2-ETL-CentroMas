"""
PASO 3 — Carga de Fact_Venta
Toma los datos de Stg_Ventas, resuelve las claves foráneas
hacia las dimensiones y carga la tabla de hechos.
Es idempotente: no inserta registros ya cargados.
"""

import pandas as pd
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from db import get_connection

conn = get_connection()
cur  = conn.cursor()

# ======================================================================
# 1. CARGAR LOOKUP TABLES (dimensiones en memoria para resolver FKs)
# ======================================================================
print("Cargando dimensiones en memoria...")

# Dim_Tiempo: fecha_completa → sk_tiempo
cur.execute("SELECT sk_tiempo, fecha_completa FROM Dim_Tiempo")
lookup_tiempo = {str(r[1]): r[0] for r in cur.fetchall()}

# Dim_Producto: id_producto → sk_producto
cur.execute("SELECT sk_producto, id_producto FROM Dim_Producto WHERE es_actual = 1")
lookup_producto = {r[1]: r[0] for r in cur.fetchall()}

# Dim_Cliente: id_cliente → sk_cliente
cur.execute("SELECT sk_cliente, id_cliente FROM Dim_Cliente WHERE es_actual = 1")
lookup_cliente = {r[1]: r[0] for r in cur.fetchall()}

# Dim_Sucursal: id_sucursal → sk_sucursal
cur.execute("SELECT sk_sucursal, id_sucursal FROM Dim_Sucursal WHERE es_actual = 1")
lookup_sucursal = {r[1]: r[0] for r in cur.fetchall()}

print(f"  Tiempo:    {len(lookup_tiempo):,} fechas")
print(f"  Producto:  {len(lookup_producto):,} productos")
print(f"  Cliente:   {len(lookup_cliente):,} clientes")
print(f"  Sucursal:  {len(lookup_sucursal):,} sucursales")

# ======================================================================
# 2. LEER STAGING
# ======================================================================
print("\nLeyendo Stg_Ventas...")
cur.execute("""
    SELECT invoice_no, stock_code, quantity,
           invoice_date, unit_price, customer_id
    FROM Stg_Ventas
    WHERE estado = 'PENDIENTE'
""")
filas_stg = cur.fetchall()
print(f"  {len(filas_stg):,} registros pendientes")

# ======================================================================
# 3. VERIFICAR TICKETS YA CARGADOS (idempotencia)
# ======================================================================
cur.execute("SELECT DISTINCT nro_ticket FROM Fact_Venta")
tickets_existentes = {r[0] for r in cur.fetchall()}
print(f"  Tickets ya en Fact_Venta: {len(tickets_existentes):,}")

# ======================================================================
# 4. FUNCIÓN PARA ASIGNAR SUCURSAL
# Asigna una sucursal de forma determinista según el CustomerID
# ======================================================================
def asignar_sucursal(customer_id):
    return (abs(hash(str(customer_id))) % 12) + 1

# ======================================================================
# 5. PROCESAR Y CARGAR
# ======================================================================
print("\nCargando Fact_Venta...")

SQL_INSERT = """
    INSERT INTO Fact_Venta
        (sk_tiempo, sk_cliente, sk_producto, sk_sucursal,
         nro_ticket, cantidad_vendida, precio_unitario,
         monto_bruto, descuento_aplicado, monto_neto)
    VALUES (?,?,?,?,?,?,?,?,?,?)
"""

batch        = []
cargados     = 0
sin_tiempo   = 0
sin_producto = 0
sin_cliente  = 0
sin_sucursal = 0
duplicados   = 0

for invoice_no, stock_code, quantity, invoice_date, unit_price, customer_id in filas_stg:

    # Saltar tickets ya cargados
    if invoice_no in tickets_existentes:
        duplicados += 1
        continue

    # ── Resolver sk_tiempo ──────────────────────────────────────────
    try:
        fecha_str = str(pd.to_datetime(invoice_date).date())
    except:
        sin_tiempo += 1
        continue

    sk_tiempo = lookup_tiempo.get(fecha_str)
    if not sk_tiempo:
        sin_tiempo += 1
        continue

    # ── Resolver sk_producto ────────────────────────────────────────
    sk_producto = lookup_producto.get(str(stock_code))
    if not sk_producto:
        sin_producto += 1
        continue

    # ── Resolver sk_cliente ─────────────────────────────────────────
    cid = str(customer_id) if customer_id else "UNKNOWN"
    sk_cliente = lookup_cliente.get(cid, lookup_cliente.get("UNKNOWN", -1))

    # ── Resolver sk_sucursal ────────────────────────────────────────
    id_suc     = asignar_sucursal(cid)
    sk_sucursal = lookup_sucursal.get(id_suc)
    if not sk_sucursal:
        sin_sucursal += 1
        continue

    # ── Calcular métricas ───────────────────────────────────────────
    cantidad     = int(quantity)
    precio_u     = float(unit_price)
    monto_bruto  = round(cantidad * precio_u, 2)
    # Descuento: diferencia entre precio lista y precio de venta (si aplica)
    descuento    = 0.0
    monto_neto   = round(monto_bruto - descuento, 2)

    batch.append((
        sk_tiempo, sk_cliente, sk_producto, sk_sucursal,
        invoice_no, cantidad, precio_u,
        monto_bruto, descuento, monto_neto
    ))
    cargados += 1

    # Insertar en lotes de 1000
    if len(batch) == 1000:
        cur.executemany(SQL_INSERT, batch)
        batch = []
        print(f"  {cargados:,} registros insertados...", end="\r")

# Insertar el último lote
if batch:
    cur.executemany(SQL_INSERT, batch)

# ======================================================================
# 6. MARCAR STAGING COMO PROCESADO
# ======================================================================
cur.execute("UPDATE Stg_Ventas SET estado = 'OK' WHERE estado = 'PENDIENTE'")

# ======================================================================
# 7. RESUMEN
# ======================================================================
cur.execute("SELECT COUNT(*) FROM Fact_Venta")
total_fact = cur.fetchone()[0]

print("\n" + "="*50)
print("RESUMEN CARGA DE HECHOS")
print("="*50)
print(f"  Registros procesados:    {len(filas_stg):,}")
print(f"  Insertados en Fact_Venta:{cargados:,}")
print(f"  Duplicados ignorados:    {duplicados:,}")
print(f"  Sin fecha valida:        {sin_tiempo:,}")
print(f"  Sin producto en dim:     {sin_producto:,}")
print(f"  Sin sucursal en dim:     {sin_sucursal:,}")
print(f"  Total en Fact_Venta:     {total_fact:,}")

conn.close()
print("\nCarga de hechos completada.")
