#!/usr/bin/env python3
"""
cfdi_duplicados.py — Detecta CFDI duplicados en una carpeta de XML.

Uso:
    python cfdi_duplicados.py <carpeta_con_xml> [--salida duplicados.csv]

Qué revisa (solo lectura, no modifica ningún XML):
    1. UUID duplicado: el mismo folio fiscal aparece en más de un archivo.
       Es el duplicado seguro: el mismo comprobante guardado dos veces.
    2. Posible duplicado: mismo emisor, mismo receptor, mismo total y
       misma fecha, pero UUID distinto. Puede ser una refacturación o
       dos cargos iguales legítimos; queda marcado para revisión humana.

Salida:
    - Resumen en pantalla: archivos leídos, duplicados por tipo y
      totales por proveedor de los comprobantes marcados.
    - CSV con el detalle de cada comprobante marcado.

Sin dependencias: solo la librería estándar de Python 3.8+.
Compatible con CFDI 3.3 y 4.0 (se ignoran los namespaces).
"""

import argparse
import csv
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path


def nombre_local(etiqueta):
    """Quita el namespace: '{http://...}Comprobante' -> 'Comprobante'."""
    return etiqueta.rsplit("}", 1)[-1]


def leer_cfdi(ruta):
    """Extrae los datos clave de un XML CFDI. Devuelve dict o None."""
    try:
        raiz = ET.parse(ruta).getroot()
    except ET.ParseError:
        return None
    if nombre_local(raiz.tag) != "Comprobante":
        return None

    datos = {
        "archivo": ruta.name,
        "ruta": str(ruta),
        "uuid": "",
        "fecha": raiz.get("Fecha", ""),
        "total": raiz.get("Total", ""),
        "moneda": raiz.get("Moneda", ""),
        "tipo": raiz.get("TipoDeComprobante", ""),
        "serie_folio": "-".join(
            x for x in (raiz.get("Serie", ""), raiz.get("Folio", "")) if x
        ),
        "rfc_emisor": "",
        "nombre_emisor": "",
        "rfc_receptor": "",
    }
    for nodo in raiz.iter():
        nombre = nombre_local(nodo.tag)
        if nombre == "Emisor":
            datos["rfc_emisor"] = nodo.get("Rfc", "").upper()
            datos["nombre_emisor"] = nodo.get("Nombre", "")
        elif nombre == "Receptor":
            datos["rfc_receptor"] = nodo.get("Rfc", "").upper()
        elif nombre == "TimbreFiscalDigital":
            datos["uuid"] = nodo.get("UUID", "").upper()
    return datos


def main():
    parser = argparse.ArgumentParser(
        description="Detecta CFDI duplicados en una carpeta de XML."
    )
    parser.add_argument("carpeta", help="Carpeta con los XML (busca en subcarpetas)")
    parser.add_argument(
        "--salida",
        default="cfdi_duplicados.csv",
        help="CSV de detalle (default: cfdi_duplicados.csv)",
    )
    args = parser.parse_args()

    carpeta = Path(args.carpeta)
    if not carpeta.is_dir():
        print(f"No existe la carpeta: {carpeta}", file=sys.stderr)
        return 1

    comprobantes, ilegibles = [], 0
    for ruta in sorted(carpeta.rglob("*.xml")):
        datos = leer_cfdi(ruta)
        if datos is None:
            ilegibles += 1
        else:
            comprobantes.append(datos)

    # 1) UUID duplicado: mismo folio fiscal en más de un archivo.
    por_uuid = defaultdict(list)
    for c in comprobantes:
        if c["uuid"]:
            por_uuid[c["uuid"]].append(c)

    marcados = {}  # id(comprobante) -> (alerta, grupo)
    for uuid, grupo in por_uuid.items():
        if len(grupo) > 1:
            for c in grupo:
                marcados[id(c)] = ("UUID duplicado", uuid)

    # 2) Posible duplicado: emisor + receptor + total + día, UUID distinto.
    por_clave = defaultdict(list)
    for c in comprobantes:
        clave = (
            c["rfc_emisor"],
            c["rfc_receptor"],
            c["total"],
            c["fecha"][:10],
        )
        por_clave[clave].append(c)
    for clave, grupo in por_clave.items():
        uuids = {c["uuid"] for c in grupo}
        if len(grupo) > 1 and len(uuids) > 1:
            for c in grupo:
                if id(c) not in marcados:
                    marcados[id(c)] = ("Posible duplicado", "|".join(clave))

    detalle = [
        {**c, "alerta": marcados[id(c)][0], "grupo": marcados[id(c)][1]}
        for c in comprobantes
        if id(c) in marcados
    ]
    detalle.sort(key=lambda c: (c["alerta"], c["grupo"], c["archivo"]))

    # Resumen en pantalla.
    print(f"Archivos CFDI leídos: {len(comprobantes)}")
    if ilegibles:
        print(f"XML no legibles o no CFDI (omitidos): {ilegibles}")
    n_uuid = sum(1 for d in detalle if d["alerta"] == "UUID duplicado")
    n_posible = len(detalle) - n_uuid
    print(f"Comprobantes con UUID duplicado: {n_uuid}")
    print(f"Comprobantes con posible duplicado: {n_posible}")

    if detalle:
        totales = defaultdict(float)
        for d in detalle:
            try:
                totales[(d["rfc_emisor"], d["nombre_emisor"])] += float(d["total"])
            except ValueError:
                pass
        print("\nMonto marcado por proveedor (revisar, no todo es duplicado):")
        for (rfc, nombre), monto in sorted(
            totales.items(), key=lambda x: -x[1]
        ):
            print(f"  {rfc}  {nombre[:40]:<40}  ${monto:,.2f}")

        campos = [
            "alerta", "grupo", "archivo", "uuid", "fecha", "rfc_emisor",
            "nombre_emisor", "rfc_receptor", "serie_folio", "total",
            "moneda", "tipo", "ruta",
        ]
        with open(args.salida, "w", newline="", encoding="utf-8-sig") as f:
            escritor = csv.DictWriter(f, fieldnames=campos)
            escritor.writeheader()
            for d in detalle:
                escritor.writerow({k: d[k] for k in campos})
        print(f"\nDetalle guardado en: {args.salida}")
    else:
        print("\nSin duplicados. La carpeta está limpia.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
