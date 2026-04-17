"""
Módulo de conexión a SQL Server — usado por todos los scripts ETL
"""

import pyodbc

SERVER   = r"localhost\SQLEXPRESS"
DATABASE = "CentroMas_DW"

def get_connection(database=DATABASE):
    return pyodbc.connect(
        f"DRIVER={{ODBC Driver 17 for SQL Server}};"
        f"SERVER={SERVER};"
        f"DATABASE={database};"
        f"Trusted_Connection=yes;",
        autocommit=True
    )
