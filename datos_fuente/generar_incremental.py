"""
Genera un archivo CSV con datos nuevos para la carga incremental.
Simula ventas de Enero 2012 (después del último dato del dataset original).
También incluye productos con precio modificado para demostrar SCD Tipo 2.
"""

import pandas as pd
import random
from datetime import date, timedelta

random.seed(99)

# ── Leer productos y clientes existentes del dataset original ──────────
print("Leyendo dataset original...")
df = pd.read_excel("Online Retail.xlsx", dtype=str)
df["UnitPrice"] = pd.to_numeric(df["UnitPrice"], errors="coerce")
df["Quantity"]  = pd.to_numeric(df["Quantity"],  errors="coerce")

# Productos válidos existentes
productos_validos = df[
    df["StockCode"].str.match(r"^\d", na=False) &
    (df["UnitPrice"] > 0) &
    (df["Quantity"]  > 0)
][["StockCode","Description","UnitPrice"]].drop_duplicates("StockCode")

# Clientes existentes
clientes_validos = df["CustomerID"].dropna().unique().tolist()

print(f"  Productos disponibles: {len(productos_validos)}")
print(f"  Clientes disponibles:  {len(clientes_validos)}")

# ── Generar nuevas ventas (Enero 2012) ─────────────────────────────────
print("\nGenerando ventas de Enero 2012...")

fecha_inicio = date(2012, 1, 2)
fecha_fin    = date(2012, 1, 31)
invoice_base = 600000  # número base para que no colisione con los existentes

registros = []
nro_invoice = invoice_base

for i in range((fecha_fin - fecha_inicio).days + 1):
    fecha = fecha_inicio + timedelta(days=i)
    # Saltar fines de semana
    if fecha.weekday() >= 5:
        continue
    # Entre 40 y 70 facturas por día
    n_facturas = random.randint(40, 70)
    for _ in range(n_facturas):
        n_lineas  = random.randint(1, 6)
        productos = productos_validos.sample(n_lineas)
        cliente   = random.choice(clientes_validos) if random.random() > 0.25 else None
        for _, prod in productos.iterrows():
            registros.append({
                "InvoiceNo":   str(nro_invoice),
                "StockCode":   prod["StockCode"],
                "Description": prod["Description"],
                "Quantity":    random.randint(1, 10),
                "InvoiceDate": f"{fecha} {random.randint(8,18):02d}:{random.randint(0,59):02d}:00",
                "UnitPrice":   round(float(prod["UnitPrice"]) * random.uniform(0.95, 1.05), 2),
                "CustomerID":  cliente,
                "Country":     "United Kingdom"
            })
        nro_invoice += 1

df_nuevo = pd.DataFrame(registros)
print(f"  Registros generados: {len(df_nuevo):,}")
print(f"  Facturas nuevas:     {df_nuevo['InvoiceNo'].nunique():,}")

# ── Agregar productos con precio modificado (para SCD Tipo 2) ──────────
# Tomamos 5 productos existentes y les cambiamos el precio significativamente
print("\nAgregando cambios de precio para SCD Tipo 2...")

productos_scd = productos_validos.sample(5, random_state=1)
cambios = []
for _, prod in productos_scd.iterrows():
    precio_nuevo = round(float(prod["UnitPrice"]) * random.uniform(1.15, 1.40), 2)
    cambios.append({
        "InvoiceNo":   str(nro_invoice),
        "StockCode":   prod["StockCode"],
        "Description": prod["Description"],
        "Quantity":    2,
        "InvoiceDate": f"2012-01-15 10:00:00",
        "UnitPrice":   precio_nuevo,
        "CustomerID":  random.choice(clientes_validos),
        "Country":     "United Kingdom"
    })
    print(f"  {prod['StockCode']} | precio original: {prod['UnitPrice']:.2f} -> nuevo: {precio_nuevo:.2f}")
    nro_invoice += 1

df_scd = pd.DataFrame(cambios)
df_final = pd.concat([df_nuevo, df_scd], ignore_index=True)

# ── Guardar ────────────────────────────────────────────────────────────
df_final.to_csv("ventas_incremental.csv", index=False, encoding="utf-8-sig")
print(f"\nArchivo guardado: ventas_incremental.csv ({len(df_final):,} registros)")
