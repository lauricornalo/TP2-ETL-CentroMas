"""
PASO 0 — Crear la base de datos y todas las tablas.
Ejecutar una sola vez al inicio, o usar reset.py para empezar de cero.
"""

import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import setup_logic

setup_logic.crear()
