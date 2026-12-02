#!/usr/bin/env python3
"""
Validación de los JSONs generados.

Valida que los archivos existan, sean JSON válidos y que la estructura
sea consistente. No compara montos, porcentajes ni top 1 contra valores
fijos: eso queda a criterio de quien use el dashboard en su base.
"""

import json
import os
import sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")


def load_json(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def check(name, condition, details=""):
    status = "PASS" if condition else "FAIL"
    msg = f"[{status}] {name}"
    if details:
        msg += f" ({details})"
    print(msg)
    return condition


def validate_structure(data_dir=None):
    data_dir = data_dir or DATA_DIR
    structure_pass = True

    try:
        resumen = load_json(os.path.join(data_dir, "resumen.json"))
        inventario = load_json(os.path.join(data_dir, "inventario.json"))
        que_pedir = load_json(os.path.join(data_dir, "que_pedir.json"))
        meta = load_json(os.path.join(data_dir, "meta.json"))
    except FileNotFoundError as exc:
        print(f"[FAIL] Archivo no encontrado: {exc.filename}")
        return False
    except json.JSONDecodeError as exc:
        print(f"[FAIL] JSON inválido: {exc}")
        return False

    # Campos obligatorios en resumen.json
    mp = resumen.get("monto_pendiente")
    pa = resumen.get("pedidos_abiertos")
    up = resumen.get("unidades_pendientes")
    ps = resumen.get("pct_sin_stock")
    ventas = resumen.get("ventas_por_anio")
    top_5 = resumen.get("top_5")

    structure_pass &= check("resumen.json contiene monto_pendiente numérico", mp is not None and isinstance(mp, (int, float)))
    structure_pass &= check("resumen.json contiene pedidos_abiertos numérico", pa is not None and isinstance(pa, (int, float)))
    structure_pass &= check("resumen.json contiene unidades_pendientes numérico", up is not None and isinstance(up, (int, float)))
    structure_pass &= check("resumen.json contiene pct_sin_stock numérico", ps is not None and isinstance(ps, (int, float)))
    structure_pass &= check("resumen.json contiene ventas_por_anio (array)", isinstance(ventas, list), f"tipo={type(ventas).__name__}")
    structure_pass &= check("resumen.json contiene top_5 (array)", isinstance(top_5, list) and len(top_5) == 5, f"len={len(top_5) if isinstance(top_5, list) else 'N/A'}")

    # Campos obligatorios en inventario.json
    pct_whscode = inventario.get("pct_sin_stock_por_almacen")
    articulos = inventario.get("articulos_sin_stock")
    tc = inventario.get("total_combinaciones")
    ss = inventario.get("sin_stock")

    structure_pass &= check("inventario.json contiene pct_sin_stock_por_almacen (array)", isinstance(pct_whscode, list))
    structure_pass &= check("inventario.json contiene articulos_sin_stock (array)", isinstance(articulos, list))
    structure_pass &= check("inventario.json contiene total_combinaciones numérico", tc is not None and isinstance(tc, (int, float)))
    structure_pass &= check("inventario.json contiene sin_stock numérico", ss is not None and isinstance(ss, (int, float)))
    structure_pass &= check("inventario.json contiene pct_sin_stock numérico", ps is not None and isinstance(ps, (int, float)))

    # Campos obligatorios en que_pedir.json
    items = que_pedir.get("items")
    qm = que_pedir.get("total_monto_pendiente")
    qu = que_pedir.get("total_unidades_pendientes")

    structure_pass &= check("que_pedir.json contiene items (array)", isinstance(items, list))
    structure_pass &= check("que_pedir.json total_monto coincide con resumen", qm == mp, f"resumen={mp}, que_pedir={qm}")
    structure_pass &= check("que_pedir.json total_unidades coincide con resumen", qu == up, f"resumen={up}, que_pedir={qu}")

    # meta.json
    gen = meta.get("generated_at")
    structure_pass &= check("meta.json contiene generated_at", bool(gen), f"generated_at={gen}")
    structure_pass &= check("meta.json contiene fuente", bool(meta.get("fuente")))

    return structure_pass


def main():
    print("=" * 50)
    print("Validación estructural de JSONs")
    print("=" * 50)
    ok = validate_structure()
    print("=" * 50)
    if ok:
        print("RESULTADO: PASS (estructura OK)")
        sys.exit(0)
    else:
        print("RESULTADO: FAIL (ver checks marcados)")
        sys.exit(1)


if __name__ == "__main__":
    main()
