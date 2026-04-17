"""
PASO 5 — Demostración de SCD Tipo 1 y Tipo 3

SCD Tipo 1 → Dim_Cliente: sobrescribe el tipo de cliente sin guardar historial
SCD Tipo 3 → Dim_Sucursal: guarda la provincia anterior cuando una sucursal cambia
"""

import os, sys
sys.path.insert(0, os.path.dirname(__file__))
from db import get_connection

conn = get_connection()
cur  = conn.cursor()

# ======================================================================
# SCD TIPO 1 — Dim_Cliente
# Escenario: algunos clientes "Eventual" se convierten en "Socio Frecuente"
#            tras una campaña de fidelización.
#            Solo importa el estado actual, no el historial.
# ======================================================================
print("=" * 55)
print("SCD TIPO 1 — Dim_Cliente (sobrescritura)")
print("=" * 55)

# Clientes a actualizar (simulamos 5 clientes que cambian de tipo)
CLIENTES_ACTUALIZADOS = [
    ("14911", "Socio Frecuente"),
    ("12748", "Socio Frecuente"),
    ("17841", "Corporativo"),
    ("15311", "Socio Frecuente"),
    ("13089", "Corporativo"),
]

print("\nESTADO ANTES:")
ids = [c[0] for c in CLIENTES_ACTUALIZADOS]
placeholders = ",".join(["?" for _ in ids])
cur.execute(f"""
    SELECT id_cliente, tipo_cliente, ciudad_cliente
    FROM Dim_Cliente
    WHERE id_cliente IN ({placeholders})
""", ids)
filas_antes = cur.fetchall()
print(f"  {'ID Cliente':<15} {'Tipo Actual':<20} {'Ciudad'}")
print(f"  {'-'*15} {'-'*20} {'-'*15}")
for r in filas_antes:
    print(f"  {r[0]:<15} {r[1]:<20} {r[2]}")

# Aplicar SCD Tipo 1: UPDATE directo, pisa el valor anterior
print("\nAplicando SCD Tipo 1 (sobrescritura)...")
for id_cliente, nuevo_tipo in CLIENTES_ACTUALIZADOS:
    cur.execute("""
        UPDATE Dim_Cliente
        SET tipo_cliente = ?
        WHERE id_cliente = ? AND es_actual = 1
          AND tipo_cliente != ?
    """, (nuevo_tipo, id_cliente, nuevo_tipo))

print("\nESTADO DESPUÉS:")
cur.execute(f"""
    SELECT id_cliente, tipo_cliente, ciudad_cliente
    FROM Dim_Cliente
    WHERE id_cliente IN ({placeholders})
""", ids)
filas_despues = cur.fetchall()
print(f"  {'ID Cliente':<15} {'Tipo Actual':<20} {'Ciudad'}")
print(f"  {'-'*15} {'-'*20} {'-'*15}")
for r in filas_despues:
    print(f"  {r[0]:<15} {r[1]:<20} {r[2]}")

print("\n  NOTA: El valor anterior se perdio. No hay historial.")
print("  Eso es exactamente el comportamiento del SCD Tipo 1.")


# ======================================================================
# SCD TIPO 3 — Dim_Sucursal
# Escenario: la sucursal "Quitilipi" pasa a depender administrativamente
#            de Formosa en lugar de Chaco.
#            Queremos recordar a qué provincia pertenecía antes.
# ======================================================================
print("\n" + "=" * 55)
print("SCD TIPO 3 — Dim_Sucursal (valor anterior)")
print("=" * 55)

ID_SUCURSAL     = 7   # Quitilipi
PROVINCIA_NUEVA = "Formosa"

print("\nESTADO ANTES:")
cur.execute("""
    SELECT id_sucursal, nombre_sucursal, provincia_sucursal, provincia_anterior
    FROM Dim_Sucursal
    WHERE id_sucursal = ? AND es_actual = 1
""", (ID_SUCURSAL,))
fila = cur.fetchone()
print(f"  Sucursal:           {fila[1]}")
print(f"  Provincia actual:   {fila[2]}")
print(f"  Provincia anterior: {fila[3] or 'NULL (nunca cambio)'}")

# Aplicar SCD Tipo 3:
# 1. Mover provincia actual → provincia_anterior
# 2. Actualizar provincia_sucursal con el nuevo valor
# Solo si la provincia actual es distinta a la nueva (idempotente)
if fila[2] != PROVINCIA_NUEVA:
    print(f"\nAplicando SCD Tipo 3: {fila[2]} -> {PROVINCIA_NUEVA}...")
    cur.execute("""
        UPDATE Dim_Sucursal
        SET provincia_anterior  = provincia_sucursal,
            provincia_sucursal  = ?
        WHERE id_sucursal = ? AND es_actual = 1
    """, (PROVINCIA_NUEVA, ID_SUCURSAL))
else:
    print(f"\nYa aplicado anteriormente. Sin cambios.")

print("\nESTADO DESPUÉS:")
cur.execute("""
    SELECT id_sucursal, nombre_sucursal, provincia_sucursal, provincia_anterior
    FROM Dim_Sucursal
    WHERE id_sucursal = ? AND es_actual = 1
""", (ID_SUCURSAL,))
fila = cur.fetchone()
print(f"  Sucursal:           {fila[1]}")
print(f"  Provincia actual:   {fila[2]}")
print(f"  Provincia anterior: {fila[3]}")

print("\n  NOTA: El valor anterior queda guardado en provincia_anterior.")
print("  Solo se recuerda UN cambio. Eso es el SCD Tipo 3.")


# ======================================================================
# RESUMEN COMPARATIVO
# ======================================================================
print("\n" + "=" * 55)
print("RESUMEN COMPARATIVO DE TIPOS SCD")
print("=" * 55)
print(f"  {'Tipo':<10} {'Dimension':<15} {'Estrategia':<20} {'Historial'}")
print(f"  {'-'*10} {'-'*15} {'-'*20} {'-'*20}")
print(f"  {'Tipo 1':<10} {'Dim_Cliente':<15} {'Sobrescritura':<20} {'No guarda historial'}")
print(f"  {'Tipo 2':<10} {'Dim_Producto':<15} {'Nueva fila':<20} {'Historial completo'}")
print(f"  {'Tipo 3':<10} {'Dim_Sucursal':<15} {'Col. anterior':<20} {'Solo 1 cambio atras'}")

conn.close()
print("\nDemostracion SCD completada.")
