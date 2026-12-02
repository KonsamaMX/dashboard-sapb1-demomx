#!/usr/bin/env python3
"""
Extractor SQL -> JSON para el dashboard SAP B1 DemoMx (open source).

Lee credenciales de un archivo .env local y genera 4 archivos JSON en data/.
Nunca escribe credenciales en los JSON ni en el HTML.
"""

import json
import os
import sys
from datetime import datetime, timezone, timedelta
from decimal import Decimal

import pyodbc
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
ENV_PATH = os.path.join(BASE_DIR, ".env")

# Cargar variables de entorno
load_dotenv(ENV_PATH)


def to_number(value, decimals=2):
    """Convierte Decimal/float/None a float/int serializable en JSON."""
    if value is None:
        return 0.0
    if isinstance(value, Decimal):
        value = float(value)
    if decimals == 0:
        return int(round(value))
    return round(float(value), decimals)


def get_env():
    """Obtiene y valida variables de conexión."""
    required = ["DB_SERVER", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD"]
    missing = [k for k in required if not os.getenv(k)]
    if missing:
        raise ValueError(f"Faltan variables en .env: {', '.join(missing)}")
    return {
        "server": os.getenv("DB_SERVER"),
        "port": int(os.getenv("DB_PORT", 1433)),
        "database": os.getenv("DB_NAME"),
        "user": os.getenv("DB_USER"),
        "password": os.getenv("DB_PASSWORD"),
    }


def connect_db(creds):
    """Intenta conectar con cada driver ODBC disponible."""
    drivers = pyodbc.drivers()
    if not drivers:
        raise ConnectionError("No se encontró ningún driver ODBC para SQL Server.")

    last_error = ""
    for driver in drivers:
        try:
            conn_str = (
                f"DRIVER={{{driver}}};"
                f"SERVER={creds['server']},{creds['port']};"
                f"DATABASE={creds['database']};"
                f"UID={creds['user']};"
                f"PWD={creds['password']};"
                "TrustServerCertificate=yes;"
            )
            cnx = pyodbc.connect(conn_str, timeout=10)
            return cnx
        except Exception as exc:
            last_error = str(exc)
            continue

    raise ConnectionError(f"No se pudo conectar a SQL Server. Último error: {last_error}")


def run_query(cursor, sql):
    """Ejecuta una consulta y devuelve todas las filas."""
    cursor.execute(sql)
    return cursor.fetchall()


def generate_data():
    creds = get_env()
    cnx = connect_db(creds)
    cursor = cnx.cursor()

    try:
        # 1.1 Monto pendiente por surtir
        row = run_query(cursor, """
            SELECT SUM(RDR1.OpenQty * RDR1.Price) AS monto_pendiente
            FROM RDR1
            INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
            WHERE ORDR.DocStatus = 'O' AND RDR1.OpenQty > 0
        """)[0]
        monto_pendiente = to_number(row[0], 2)

        # 1.2 Pedidos abiertos
        row = run_query(cursor, "SELECT COUNT(DocEntry) FROM ORDR WHERE DocStatus = 'O'")[0]
        pedidos_abiertos = to_number(row[0], 0)

        # 1.3 Unidades pendientes
        row = run_query(cursor, """
            SELECT SUM(RDR1.OpenQty)
            FROM RDR1 INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
            WHERE ORDR.DocStatus = 'O' AND RDR1.OpenQty > 0
        """)[0]
        unidades_pendientes = to_number(row[0], 0)

        # 1.4 % sin stock global
        row = run_query(cursor, """
            SELECT
                COUNT(*) AS total,
                COUNT(CASE WHEN OnHand = 0 THEN 1 END) AS sin_stock,
                CAST(COUNT(CASE WHEN OnHand = 0 THEN 1 END) AS FLOAT) /
                    NULLIF(COUNT(*), 0) * 100 AS pct
            FROM OITW
        """)[0]
        total_combinaciones = to_number(row[0], 0)
        sin_stock_total = to_number(row[1], 0)
        pct_sin_stock_global = to_number(row[2], 2)

        # 1.5 Ventas totales por año
        ventas_rows = run_query(cursor, """
            SELECT YEAR(OINV.DocDate) AS anio, SUM(INV1.LineTotal) AS ventas
            FROM OINV
            INNER JOIN INV1 ON OINV.DocEntry = INV1.DocEntry
            WHERE YEAR(OINV.DocDate) BETWEEN 2010 AND 2020
            GROUP BY YEAR(OINV.DocDate)
            ORDER BY anio
        """)
        ventas_por_anio = [
            {"anio": int(r[0]), "ventas": to_number(r[1], 2)}
            for r in ventas_rows
        ]

        # 1.6 Top 5 artículos pendientes
        top_rows = run_query(cursor, """
            SELECT TOP 5
                OITM.ItemCode,
                OITM.ItemName,
                SUM(RDR1.OpenQty) AS u,
                SUM(RDR1.OpenQty * RDR1.Price) AS m
            FROM RDR1
            INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
            INNER JOIN OITM ON RDR1.ItemCode = OITM.ItemCode
            WHERE ORDR.DocStatus = 'O' AND RDR1.OpenQty > 0
            GROUP BY OITM.ItemCode, OITM.ItemName
            ORDER BY m DESC
        """)
        top_5 = [
            {
                "item_code": r[0].strip(),
                "item_name": r[1].strip(),
                "unidades_pendientes": to_number(r[2], 0),
                "monto_pendiente": to_number(r[3], 2),
            }
            for r in top_rows
        ]

        # 1.7 % sin stock por almacén
        whs_rows = run_query(cursor, """
            SELECT
                WhsCode,
                COUNT(*) AS total,
                COUNT(CASE WHEN OnHand = 0 THEN 1 END) AS sin_stock,
                CAST(COUNT(CASE WHEN OnHand = 0 THEN 1 END) AS FLOAT) /
                    NULLIF(COUNT(*), 0) * 100 AS pct
            FROM OITW
            GROUP BY WhsCode
            ORDER BY WhsCode
        """)
        pct_whscode = [
            {
                "whs_code": r[0].strip(),
                "total": to_number(r[1], 0),
                "sin_stock": to_number(r[2], 0),
                "pct_sin_stock": to_number(r[3], 2),
            }
            for r in whs_rows
        ]

        # 1.8 Artículos sin stock
        sin_stock_rows = run_query(cursor, """
            SELECT
                OITM.ItemCode,
                OITM.ItemName,
                OITW.WhsCode,
                OITW.OnHand
            FROM OITW
            INNER JOIN OITM ON OITW.ItemCode = OITM.ItemCode
            WHERE OITW.OnHand = 0 AND OITM.InvntItem = 'Y'
            ORDER BY OITW.WhsCode, OITM.ItemCode
        """)
        articulos_sin_stock = [
            {
                "item_code": r[0].strip(),
                "item_name": r[1].strip(),
                "whs_code": r[2].strip(),
                "on_hand": to_number(r[3], 2),
            }
            for r in sin_stock_rows
        ]

        # 1.9 Qué pedir (tabla completa)
        que_rows = run_query(cursor, """
            SELECT
                OITM.ItemCode,
                OITM.ItemName,
                SUM(RDR1.OpenQty) AS u,
                SUM(RDR1.OpenQty * RDR1.Price) AS m
            FROM RDR1
            INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
            INNER JOIN OITM ON RDR1.ItemCode = OITM.ItemCode
            WHERE ORDR.DocStatus = 'O' AND RDR1.OpenQty > 0
            GROUP BY OITM.ItemCode, OITM.ItemName
            ORDER BY m DESC
        """)
        que_pedir_items = [
            {
                "item_code": r[0].strip(),
                "item_name": r[1].strip(),
                "unidades_pendientes": to_number(r[2], 0),
                "monto_pendiente": to_number(r[3], 2),
            }
            for r in que_rows
        ]
        total_lineas = len(que_pedir_items)

    finally:
        cursor.close()
        cnx.close()

    # Fecha de generación con zona horaria UTC-6 (México Central Standard Time)
    tz = timezone(timedelta(hours=-6))
    generated_at = datetime.now(tz).isoformat()

    resumen = {
        "monto_pendiente": monto_pendiente,
        "pedidos_abiertos": pedidos_abiertos,
        "unidades_pendientes": unidades_pendientes,
        "pct_sin_stock": pct_sin_stock_global,
        "ventas_por_anio": ventas_por_anio,
        "top_5": top_5,
    }

    inventario = {
        "pct_sin_stock_por_almacen": pct_whscode,
        "articulos_sin_stock": articulos_sin_stock,
        "total_combinaciones": total_combinaciones,
        "sin_stock": sin_stock_total,
        "pct_sin_stock": pct_sin_stock_global,
    }

    que_pedir = {
        "items": que_pedir_items,
        "total_monto_pendiente": monto_pendiente,
        "total_unidades_pendientes": unidades_pendientes,
        "total_lineas": total_lineas,
    }

    meta = {
        "generated_at": generated_at,
        "fuente": "SAP Business One DemoMx",
        "version": "1.0.0",
        "validacion": {
            "monto_pendiente": monto_pendiente,
            "pedidos_abiertos": pedidos_abiertos,
            "unidades_pendientes": unidades_pendientes,
            "pct_sin_stock": pct_sin_stock_global,
            "total_combinaciones_oitw": total_combinaciones,
            "sin_stock_oitw": sin_stock_total,
        },
    }

    return {
        "resumen.json": resumen,
        "inventario.json": inventario,
        "que_pedir.json": que_pedir,
        "meta.json": meta,
    }


def write_json(data):
    os.makedirs(DATA_DIR, exist_ok=True)
    for filename, payload in data.items():
        path = os.path.join(DATA_DIR, filename)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)


def main():
    args = parse_args()
    try:
        data = generate_data()
        write_json(data)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)

    resumen = data["resumen.json"]
    print("=" * 50)
    print("Extracción completada.")
    print(f"Monto pendiente: ${resumen['monto_pendiente']:,.2f}")
    print(f"Pedidos abiertos: {resumen['pedidos_abiertos']}")
    print(f"Unidades pendientes: {resumen['unidades_pendientes']}")
    print(f"% sin stock: {resumen['pct_sin_stock']:.2f}%")
    print(f"Generado en: {data['meta.json']['generated_at']}")
    print(f"JSONs guardados en: {DATA_DIR}")
    print("=" * 50)

    # Validación estructural automática: JSONs válidos y coherentes
    import validate as _validate
    print()
    structure_pass = _validate.validate_structure(DATA_DIR)
    print("=" * 50)
    if not structure_pass:
        print("ERROR: La estructura de los JSONs no es válida. Revisa los datos.")
        sys.exit(2)
    print("Validación estructural: PASS")


def parse_args():
    import argparse
    parser = argparse.ArgumentParser(description="Extrae datos de SAP B1 a JSON")
    return parser.parse_args()


if __name__ == "__main__":
    main()
