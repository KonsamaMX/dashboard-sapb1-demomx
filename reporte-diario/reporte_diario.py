#!/usr/bin/env python3
"""
reporte_diario.py — Reporte diario automático desde SAP Business One

Qué hace:
  1. Se conecta a SQL Server y lee tu base de SAP Business One:
     1.1 Tipo de cambio USD/MXN del día anterior
     1.2 Facturas de venta del día anterior: cuántas y monto total en pesos
     1.3 Pagos recibidos del día anterior: cuántos y monto total en pesos
     1.4 Facturas de compra del día anterior: cuántas y monto total en pesos
     1.5 Pagos efectuados del día anterior: cuántos y monto total en pesos
     1.6 Top 5 de clientes del mes (por monto facturado)
     1.7 Top 5 de proveedores del mes (por monto comprado)
  2. Genera reporte_diario.html (diseño profesional) y lo imprime en consola.
  3. Si configuras SMTP_*, además lo envía por correo.

Uso:
    pip install pyodbc
    SBO_SERVER=tu-servidor SBO_DATABASE=tu-base
    SBO_USER=tu-usuario SBO_PASSWORD=tu-clave python reporte_diario.py

    Para programarlo todos los días:
    Windows: Programador de tareas -> python reporte_diario.py
    Linux/macOS: cron -> 0 7 * * 1-5 python3 /ruta/reporte_diario.py

    Para enviarlo por correo (opcional), configura antes:
    SMTP_SERVER, SMTP_PORT, SMTP_USER, SMTP_PASS,
    CORREO_ORIGEN, CORREO_DESTINO

Conexión:
  Los datos de conexión van SOLO en variables de entorno, nunca
  escritos en este archivo. Antes de publicarlo, verifica que no
  hayas dejado credenciales ni nombres de tus servidores.

Tablas de SAP Business One que usa:
  ORTT  Tipo de cambio (RateDate, Currency, Rate)
  OINV  Facturas de venta (DocDate, DocTotal, CardCode, Canceled)
  ORCT  Pagos recibidos (DocDate, DocTotal, Canceled)
  OPCH  Facturas de compra (DocDate, DocTotal, CardCode, Canceled)
  OVPM  Pagos efectuados (DocDate, DocTotal, Canceled)
  OCRD  Socios de negocio (CardCode, CardName, CardType C=cliente, S=proveedor)

Notas:
  - DocTotal está en moneda local (pesos). Si facturas en USD,
    DocTotal trae el equivalente en pesos y DocTotalFC el importe en dólares.
  - Los documentos cancelados (Canceled = 'Y') no se cuentan.
  - "Del mes" = mes del día anterior. El 1ro de mes, el día anterior
    cae en el mes pasado y el Top 5 es de ese mes.
  - El tipo de cambio es el último registrado hasta el día anterior.

Autor: Jonathan Herrera — Especialista en Datos y BI
"""

import os
import smtplib
import sys
from datetime import date, timedelta
from email.message import EmailMessage

REPORTE_HTML = "reporte_diario.html"


def fechas_reporte(hoy=None):
    """Día anterior y rango del mes (mes del día anterior)."""
    hoy = hoy or date.today()
    ayer = hoy - timedelta(days=1)
    mes_inicio = date(ayer.year, ayer.month, 1)
    return ayer, mes_inicio


# ---------------------------------------------------------------------------
# Conexión a SQL Server (tu base de SAP Business One)
# ---------------------------------------------------------------------------
def conectar_sbo():
    try:
        import pyodbc
    except ImportError:
        print("Falta pyodbc: instálalo con pip install pyodbc")
        sys.exit(1)
    servidor = os.environ.get("SBO_SERVER")
    base = os.environ.get("SBO_DATABASE")
    usuario = os.environ.get("SBO_USER")
    clave = os.environ.get("SBO_PASSWORD")
    driver = os.environ.get("SBO_DRIVER", "ODBC Driver 17 for SQL Server")
    if not all([servidor, base, usuario, clave]):
        print("Configura SBO_SERVER, SBO_DATABASE, SBO_USER y SBO_PASSWORD.")
        sys.exit(1)
    return pyodbc.connect(
        f"DRIVER={{{driver}}};SERVER={servidor};DATABASE={base};"
        f"UID={usuario};PWD={clave}"
    )


# ---------------------------------------------------------------------------
# Consultas T-SQL sobre las tablas de SAP Business One
# ---------------------------------------------------------------------------
def consulta_tipo_cambio(con, ayer):
    fila = con.execute(
        """SELECT TOP 1 Rate FROM ORTT
           WHERE Currency = 'USD' AND RateDate <= ?
           ORDER BY RateDate DESC""",
        (ayer.isoformat(),),
    ).fetchone()
    # pyodbc devuelve los montos como Decimal; se convierten a float aquí.
    return float(fila[0]) if fila else None


def consulta_resumen(con, tabla, fecha):
    """(cuántos, monto total) de una tabla en una fecha, sin cancelados."""
    fila = con.execute(
        f"""SELECT COUNT(*), COALESCE(SUM(DocTotal), 0) FROM {tabla}
            WHERE DocDate = ? AND Canceled = 'N'""",
        (fecha.isoformat(),),
    ).fetchone()
    return fila[0], float(fila[1])


def consulta_top5(con, tabla, tipo_socio, mes_inicio, ayer):
    """Top 5 del mes: socio, documentos y monto total."""
    filas = con.execute(
        f"""SELECT TOP 5 o.CardCode, c.CardName,
                   COUNT(*) AS documentos, SUM(o.DocTotal) AS monto
            FROM {tabla} o
            JOIN OCRD c ON c.CardCode = o.CardCode
            WHERE c.CardType = ? AND o.DocDate >= ? AND o.DocDate <= ?
              AND o.Canceled = 'N'
            GROUP BY o.CardCode, c.CardName
            ORDER BY monto DESC""",
        (tipo_socio, mes_inicio.isoformat(), ayer.isoformat()),
    ).fetchall()
    filas = [(codigo, nombre, docs, float(monto)) for codigo, nombre, docs, monto in filas]
    total_mes = con.execute(
        f"""SELECT COALESCE(SUM(DocTotal), 0) FROM {tabla}
            WHERE DocDate >= ? AND DocDate <= ? AND Canceled = 'N'""",
        (mes_inicio.isoformat(), ayer.isoformat()),
    ).fetchone()[0]
    return filas, float(total_mes)


MESES_ES = [
    "enero", "febrero", "marzo", "abril", "mayo", "junio",
    "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre",
]


def obtener_datos(con, ayer, mes_inicio):
    return {
        "ayer": ayer,
        "mes": f"{MESES_ES[ayer.month - 1]} de {ayer.year}",
        "tipo_cambio": consulta_tipo_cambio(con, ayer),
        "ventas": consulta_resumen(con, "OINV", ayer),
        "cobros": consulta_resumen(con, "ORCT", ayer),
        "compras": consulta_resumen(con, "OPCH", ayer),
        "pagos": consulta_resumen(con, "OVPM", ayer),
        "top_clientes": consulta_top5(con, "OINV", "C", mes_inicio, ayer),
        "top_proveedores": consulta_top5(con, "OPCH", "S", mes_inicio, ayer),
    }


def verificar(datos):
    """El reporte se verifica solo antes de generarse."""
    assert datos["tipo_cambio"] and datos["tipo_cambio"] > 0, "Sin tipo de cambio"
    for clave in ("ventas", "cobros", "compras", "pagos"):
        n, total = datos[clave]
        assert n >= 0 and total >= 0, f"Valores inválidos en {clave}"
    for clave in ("top_clientes", "top_proveedores"):
        filas, total_mes = datos[clave]
        assert sum(f[3] for f in filas) <= total_mes + 0.01, f"Top 5 excede el total en {clave}"


# ---------------------------------------------------------------------------
# Reporte HTML — diseño profesional (todo el CSS va en línea)
# ---------------------------------------------------------------------------
def _pesos(valor):
    return f"${valor:,.2f}"


def _tabla_top(filas, total_mes, etiqueta):
    if not filas:
        return "<p>No hubo movimientos en el mes.</p>"
    maximo = max(f[3] for f in filas)
    cuerpo = ""
    for i, (codigo, nombre, docs, monto) in enumerate(filas, start=1):
        ancho = round(monto / maximo * 100) if maximo else 0
        cuerpo += f"""
        <tr>
          <td class="pos">{i}</td>
          <td><strong>{nombre}</strong><br><span class="codigo">{codigo} · {docs} {etiqueta}</span></td>
          <td class="monto">{_pesos(monto)}</td>
        </tr>
        <tr><td></td><td colspan="2"><div class="barra"><div style="width:{ancho}%"></div></div></td></tr>"""
    return f"""
    <table class="top">
      <tr><th>#</th><th>Socio de negocio</th><th class="monto">Monto</th></tr>
      {cuerpo}
      <tr class="total"><td></td><td>Total del mes</td><td class="monto">{_pesos(total_mes)}</td></tr>
    </table>"""


def generar_html(datos):
    ayer = datos["ayer"].strftime("%d/%m/%Y")
    n_v, t_v = datos["ventas"]
    n_c, t_c = datos["cobros"]
    n_co, t_co = datos["compras"]
    n_p, t_p = datos["pagos"]
    top_c, total_c = datos["top_clientes"]
    top_p, total_p = datos["top_proveedores"]

    def tarjeta(titulo, cantidad, total, detalle):
        return f"""
        <div class="card">
          <div class="card-titulo">{titulo}</div>
          <div class="card-numero">{cantidad}</div>
          <div class="card-detalle">{detalle}</div>
          <div class="card-total">{_pesos(total)}</div>
        </div>"""

    html = f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>Reporte diario — {ayer}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: 'Segoe UI', Arial, Helvetica, sans-serif; background: #eef2f5; color: #1c2b36; }}
  .wrap {{ max-width: 720px; margin: 0 auto; background: #ffffff; }}
  .header {{ background: linear-gradient(135deg, #0b2c4a 0%, #0e7c7b 100%); color: #fff; padding: 28px 32px 22px; }}
  .header .kicker {{ font-size: 12px; letter-spacing: 2px; text-transform: uppercase; opacity: .8; }}
  .header h1 {{ font-size: 26px; margin: 6px 0 4px; }}
  .header p {{ font-size: 14px; opacity: .9; }}
  .tc {{ background: #0b2c4a; color: #fff; padding: 12px 32px; font-size: 15px; }}
  .tc strong {{ color: #7fe3d0; font-size: 19px; }}
  .body {{ padding: 24px 32px 28px; }}
  h2 {{ font-size: 16px; color: #0b2c4a; margin: 22px 0 12px; border-bottom: 2px solid #0e7c7b; padding-bottom: 6px; }}
  .grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }}
  .card {{ border: 1px solid #d9e2e8; border-left: 5px solid #0e7c7b; border-radius: 8px; padding: 16px 18px; background: #f8fbfc; }}
  .card-titulo {{ font-size: 12px; letter-spacing: 1px; text-transform: uppercase; color: #5a6b78; }}
  .card-numero {{ font-size: 38px; font-weight: 700; color: #0b2c4a; line-height: 1.1; margin: 6px 0 2px; }}
  .card-detalle {{ font-size: 13px; color: #5a6b78; }}
  .card-total {{ font-size: 20px; font-weight: 700; color: #0e7c7b; margin-top: 8px; }}
  table.top {{ width: 100%; border-collapse: collapse; font-size: 14px; }}
  table.top th {{ text-align: left; font-size: 11px; letter-spacing: 1px; text-transform: uppercase; color: #5a6b78; padding: 6px 4px; border-bottom: 2px solid #d9e2e8; }}
  table.top td {{ padding: 8px 4px 2px; vertical-align: top; }}
  table.top td.monto, table.top th.monto {{ text-align: right; white-space: nowrap; font-weight: 700; color: #0b2c4a; }}
  table.top td.pos {{ font-size: 20px; font-weight: 700; color: #0e7c7b; width: 34px; }}
  .codigo {{ font-size: 12px; color: #5a6b78; }}
  .barra {{ height: 6px; background: #e3ebef; border-radius: 3px; overflow: hidden; }}
  .barra div {{ height: 6px; background: linear-gradient(90deg, #0e7c7b, #2bb3a3); border-radius: 3px; }}
  tr.total td {{ border-top: 2px solid #d9e2e8; padding-top: 10px; font-weight: 700; }}
  .footer {{ padding: 16px 32px 22px; font-size: 12px; color: #7a8a96; text-align: center; border-top: 1px solid #e3ebef; }}
</style></head>
<body><div class="wrap">
  <div class="header">
    <div class="kicker">SAP Business One · Reporte diario</div>
    <h1>Resumen del día anterior</h1>
    <p>{ayer} · Generado automáticamente con Python</p>
  </div>
  <div class="tc">Tipo de cambio USD/MXN del día anterior: <strong>${datos["tipo_cambio"]:,.2f}</strong></div>
  <div class="body">
    <div class="grid">
      {tarjeta("Facturas de venta", n_v, t_v, "facturas del día anterior")}
      {tarjeta("Pagos recibidos", n_c, t_c, "pagos del día anterior")}
      {tarjeta("Facturas de compra", n_co, t_co, "facturas del día anterior")}
      {tarjeta("Pagos efectuados", n_p, t_p, "pagos del día anterior")}
    </div>
    <h2>Top 5 de clientes del mes — {datos["mes"]}</h2>
    {_tabla_top(top_c, total_c, "facturas")}
    <h2>Top 5 de proveedores del mes — {datos["mes"]}</h2>
    {_tabla_top(top_p, total_p, "facturas")}
  </div>
  <div class="footer">Generado automáticamente · SAP Business One · Solo se cuentan documentos no cancelados</div>
</div></body></html>"""
    with open(REPORTE_HTML, "w", encoding="utf-8") as f:
        f.write(html)
    return html


# ---------------------------------------------------------------------------
# Envío por correo (opcional, solo si SMTP_* está configurado)
# ---------------------------------------------------------------------------
def enviar_por_correo(html, ayer):
    servidor = os.environ.get("SMTP_SERVER")
    if not servidor:
        print("Correo no configurado: define SMTP_* para enviarlo.")
        return False
    msg = EmailMessage()
    msg["Subject"] = f"Reporte diario SBO — {ayer.strftime('%d/%m/%Y')}"
    msg["From"] = os.environ["CORREO_ORIGEN"]
    msg["To"] = os.environ["CORREO_DESTINO"]
    msg.set_content("Ver el reporte adjunto en HTML.")
    msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(servidor, int(os.environ.get("SMTP_PORT", "587"))) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASS"])
        s.send_message(msg)
    print(f"Reporte enviado a {os.environ['CORREO_DESTINO']}")
    return True


# ---------------------------------------------------------------------------
def main():
    ayer, mes_inicio = fechas_reporte()
    con = conectar_sbo()
    datos = obtener_datos(con, ayer, mes_inicio)
    verificar(datos)
    html = generar_html(datos)

    print(f"Reporte del día anterior: {ayer.strftime('%d/%m/%Y')}")
    print(f"Tipo de cambio USD/MXN: ${datos['tipo_cambio']:,.2f}")
    print(f"Facturas de venta: {datos['ventas'][0]} por {_pesos(datos['ventas'][1])}")
    print(f"Pagos recibidos: {datos['cobros'][0]} por {_pesos(datos['cobros'][1])}")
    print(f"Facturas de compra: {datos['compras'][0]} por {_pesos(datos['compras'][1])}")
    print(f"Pagos efectuados: {datos['pagos'][0]} por {_pesos(datos['pagos'][1])}")
    print(f"Top 5 clientes del mes: {len(datos['top_clientes'][0])} socios")
    print(f"Top 5 proveedores del mes: {len(datos['top_proveedores'][0])} socios")
    print(f"Reporte generado: {REPORTE_HTML}")
    enviar_por_correo(html, ayer)
    con.close()


if __name__ == "__main__":
    main()
