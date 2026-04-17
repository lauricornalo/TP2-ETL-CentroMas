"""
RESET — Borra y recrea la base de datos desde cero.
Usar antes de una demostración completa.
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

print("=" * 55)
print("RESET — CentroMas_DW")
print("=" * 55)

conn = get_conn("master")
cur  = conn.cursor()

# Cerrar conexiones activas antes de borrar
cur.execute("""
    ALTER DATABASE CentroMas_DW SET SINGLE_USER WITH ROLLBACK IMMEDIATE
""")
print("  Conexiones cerradas")

cur.execute("DROP DATABASE CentroMas_DW")
print("  Base de datos eliminada")

conn.close()

# Recrear desde cero
import importlib, sys, os
sys.path.insert(0, os.path.dirname(__file__))
import setup_logic

setup_logic.crear()

print("\nReset completado. Base de datos lista para nueva demostracion.")
