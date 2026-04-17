"""
PASO 1 — Carga de Staging
Lee el archivo Online Retail.xlsx y carga los datos en Stg_Ventas.
Registra los rechazos en Stg_Log_Rechazados.
Es idempotente: limpia el staging antes de cada carga.
"""

import pandas as pd
import pyodbc
import os
import sys
sys.path.insert(0, os.path.dirname(__file__))
from db import get_connection

ARCHIVO = os.path.join(os.path.dirname(__file__), "..", "datos_fuente", "Online Retail.xlsx")

# ── 1. Leer el Excel ───────────────────────────────────────────────────
print("Leyendo Online Retail.xlsx...")
df = pd.read_excel(ARCHIVO, dtype=str)
total_origen = len(df)
print(f"  Registros leidos: {total_origen:,}")

# ── 2. Limpiar staging (idempotente) ───────────────────────────────────
conn = get_connection()
cur  = conn.cursor()

print("\nLimpiando staging anterior...")
cur.execute("TRUNCATE TABLE Stg_Log_Rechazados")
cur.execute("TRUNCATE TABLE Stg_Ventas")
print("  OK")

# ── 3. Clasificar registros ────────────────────────────────────────────
print("\nAnalizando calidad de datos...")

rechazados = []
aceptados  = []

for _, row in df.iterrows():
    invoice_no  = str(row.get("InvoiceNo", "") or "").strip()
    stock_code  = str(row.get("StockCode", "") or "").strip()
    description = str(row.get("Description", "") or "").strip()
    quantity    = str(row.get("Quantity", "") or "").strip()
    invoice_date= str(row.get("InvoiceDate", "") or "").strip()
    unit_price  = str(row.get("UnitPrice", "") or "").strip()
    customer_id = str(row.get("CustomerID", "") or "").strip()
    country     = str(row.get("Country", "") or "").strip()

    motivo = None

    # Regla 1: facturas canceladas (InvoiceNo empieza con C)
    if invoice_no.startswith("C"):
        motivo = "Factura cancelada (InvoiceNo con C)"

    # Regla 2: cantidad negativa o cero
    elif quantity == "" or quantity == "nan":
        motivo = "Quantity nula"
    elif float(quantity) <= 0:
        motivo = f"Quantity invalida ({quantity})"

    # Regla 3: precio cero o negativo
    elif unit_price == "" or unit_price == "nan":
        motivo = "UnitPrice nula"
    elif float(unit_price) <= 0:
        motivo = f"UnitPrice invalida ({unit_price})"

    # Regla 4: StockCode no es un producto real (POST, DOT, M, etc.)
    elif not stock_code[0].isdigit():
        motivo = f"StockCode no es producto ({stock_code})"

    # Regla 5: descripcion nula (se acepta pero se marca)
    if motivo:
        rechazados.append((invoice_no, stock_code, motivo))
    else:
        # CustomerID nulo se acepta → se carga como "UNKNOWN"
        if customer_id in ("", "nan", "None"):
            customer_id = "UNKNOWN"
        if description in ("", "nan", "None"):
            description = "Sin descripcion"

        aceptados.append((
            invoice_no, stock_code, description,
            int(float(quantity)), invoice_date,
            round(float(unit_price), 2),
            customer_id, country
        ))

print(f"  Aceptados:  {len(aceptados):,}")
print(f"  Rechazados: {len(rechazados):,}")

# ── 4. Insertar rechazados en log ──────────────────────────────────────
print("\nCargando log de rechazados...")
batch = []
for r in rechazados:
    batch.append(r)
    if len(batch) == 500:
        cur.executemany(
            "INSERT INTO Stg_Log_Rechazados (invoice_no, stock_code, motivo) VALUES (?,?,?)",
            batch
        )
        batch = []
if batch:
    cur.executemany(
        "INSERT INTO Stg_Log_Rechazados (invoice_no, stock_code, motivo) VALUES (?,?,?)",
        batch
    )
print(f"  {len(rechazados):,} registros en log")

# ── 5. Insertar aceptados en Stg_Ventas ───────────────────────────────
print("\nCargando Stg_Ventas...")
SQL_INSERT = """
    INSERT INTO Stg_Ventas
        (invoice_no, stock_code, description, quantity,
         invoice_date, unit_price, customer_id, country, estado)
    VALUES (?,?,?,?,?,?,?,?,'PENDIENTE')
"""
batch = []
for row in aceptados:
    batch.append(row)
    if len(batch) == 500:
        cur.executemany(SQL_INSERT, batch)
        batch = []
if batch:
    cur.executemany(SQL_INSERT, batch)

print(f"  {len(aceptados):,} registros cargados en Stg_Ventas")

# ── 6. Resumen ─────────────────────────────────────────────────────────
print("\n" + "="*50)
print("RESUMEN STAGING")
print("="*50)
print(f"  Total origen:   {total_origen:,}")
print(f"  Aceptados:      {len(aceptados):,}  ({len(aceptados)/total_origen*100:.1f}%)")
print(f"  Rechazados:     {len(rechazados):,}  ({len(rechazados)/total_origen*100:.1f}%)")

# Motivos de rechazo
print("\nMotivos de rechazo:")
from collections import Counter
conteo = Counter(r[2].split("(")[0].strip() for r in rechazados)
for motivo, cantidad in conteo.most_common():
    print(f"  {motivo:<40} {cantidad:>6,}")

conn.close()
print("\nStaging completado.")
