# Reporte diario automático desde SAP Business One

Script en Python que genera cada mañana un reporte HTML con el resumen del
día anterior, directo de tu base de SAP Business One. Sin pasos manuales,
sin copiar a Excel.

## Qué trae el reporte

1. Tipo de cambio USD/MXN del día anterior
2. Facturas de venta del día anterior: cuántas y monto total en pesos
3. Pagos recibidos del día anterior: cuántos y monto total en pesos
4. Facturas de compra del día anterior: cuántas y monto total en pesos
5. Pagos efectuados del día anterior: cuántos y monto total en pesos
6. Top 5 de clientes del mes (por monto facturado)
7. Top 5 de proveedores del mes (por monto comprado)

## Requisitos

- Python 3.9 o superior
- `pip install pyodbc`
- ODBC Driver para SQL Server (el 17 por defecto; el 18 con la variable
  `SBO_DRIVER`)

## Configuración

Los datos de conexión van **solo en variables de entorno**, nunca escritos
en el script:

| Variable | Qué es |
|---|---|
| `SBO_SERVER` | Tu servidor de SQL Server (nombre o IP) |
| `SBO_DATABASE` | El nombre de tu base de SBO (tu empresa) |
| `SBO_USER` | Tu usuario de SQL Server |
| `SBO_PASSWORD` | Tu contraseña |
| `SBO_DRIVER` | Opcional, por defecto `ODBC Driver 17 for SQL Server` |

En Windows (PowerShell):

```powershell
$env:SBO_SERVER="TU_SERVIDOR"
$env:SBO_DATABASE="TU_BASE"
$env:SBO_USER="TU_USUARIO"
$env:SBO_PASSWORD="TU_CLAVE"
python reporte_diario.py
```

En macOS / Linux:

```bash
export SBO_SERVER=TU_SERVIDOR
export SBO_DATABASE=TU_BASE
export SBO_USER=TU_USUARIO
export SBO_PASSWORD=TU_CLAVE
python3 reporte_diario.py
```

Para enviarlo por correo (opcional), configura además `SMTP_SERVER`,
`SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `CORREO_ORIGEN` y `CORREO_DESTINO`.

## Programarlo todos los días

- Windows: Programador de tareas con un `.bat` que ponga las variables
  y corra el script.
- Linux/macOS: cron, por ejemplo `0 7 * * 1-5 python3 /ruta/reporte_diario.py`.

## Notas

- `DocTotal` está en moneda local (pesos). Si facturas en USD, `DocTotal`
  trae el equivalente en pesos y `DocTotalFC` el importe en dólares.
- Los documentos cancelados (`Canceled = 'Y'`) no se cuentan.
- "Del mes" = mes del día anterior. El 1ro de mes, el día anterior cae
  en el mes pasado y el Top 5 es de ese mes.
- El tipo de cambio es el último registrado hasta el día anterior.
- El reporte se verifica solo antes de generarse: el Top 5 no puede
  sumar más que el total del mes.

Tablas que usa: `ORTT`, `OINV`, `ORCT`, `OPCH`, `OVPM`, `OCRD`.

Autor: Jonathan Herrera — Especialista en Datos y BI
