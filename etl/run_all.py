"""
RUN ALL — Ejecuta todos los pasos del ETL en orden.
Usar después de reset.py para una demostración completa.

Orden:
  00_setup.py       → Crear base de datos y tablas
  01_staging.py     → Cargar fuente en staging
  02_dimensiones.py → Cargar dimensiones
  03_hechos.py      → Cargar tabla de hechos
  04_incremental.py → Carga incremental (nuevos datos)
  05_scd.py         → Demostrar SCD Tipo 1 y Tipo 3
"""

import subprocess
import sys
import time
import os

SCRIPTS = [
    ("00_setup.py",       "Crear base de datos y tablas"),
    ("01_staging.py",     "Carga de staging"),
    ("02_dimensiones.py", "Carga de dimensiones"),
    ("03_hechos.py",      "Carga de tabla de hechos"),
    ("04_incremental.py", "Carga incremental"),
    ("05_scd.py",         "Demostracion SCD Tipo 1 y Tipo 3"),
]

directorio = os.path.dirname(os.path.abspath(__file__))

print("=" * 60)
print("  ETL CENTROMAS DW — EJECUCION COMPLETA")
print("=" * 60)

tiempo_total = 0

for script, descripcion in SCRIPTS:
    print(f"\n{'='*60}")
    print(f"  PASO: {descripcion}")
    print(f"  Script: {script}")
    print(f"{'='*60}")

    inicio = time.time()
    resultado = subprocess.run(
        [sys.executable, os.path.join(directorio, script)],
        cwd=directorio
    )
    duracion = round(time.time() - inicio, 1)
    tiempo_total += duracion

    if resultado.returncode == 0:
        print(f"\n  Completado en {duracion}s")
    else:
        print(f"\n  ERROR en {script}. Abortando.")
        sys.exit(1)

print(f"\n{'='*60}")
print(f"  ETL COMPLETADO")
print(f"  Tiempo total: {tiempo_total:.1f}s")
print(f"{'='*60}")
