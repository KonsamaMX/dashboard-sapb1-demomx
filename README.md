# Dashboard SAP Business One - DemoMx

Dashboard de Power BI replicado con herramientas open source: Python genera los datos y un HTML estático los muestra. Sin licencia de BI, sin backend, sin servidor.

**Demo en vivo:** https://KonsamaMX.github.io/dashboard-sapb1-demomx/
**Versión Power BI (.pbix):** https://jherrerait.com/Downloads/Dashboard_SAPB1_DemoMx_Ejemplo.pbix

## ¿Qué muestra?

- **Resumen:** ¿Qué pedidos están pendientes por surtir y cuánto dinero representan, y qué artículos están sin stock?
- **Inventario:** ¿Dónde está concentrado el stock y qué artículos están sin stock?
- **Qué pedir:** ¿Qué artículos hay que surtir primero por monto pendiente?

## Cifras validadas

- Monto pendiente por surtir: **$42,341,670.98**
- Pedidos abiertos: **61**
- Unidades pendientes: **1,029**
- % sin stock: **76.34%** (271 de 355 combinaciones artículo-almacén)
- Stock concentrado en el almacén 01, con solo ~11% sin stock, mientras el 03 y el 04 están al 100% sin stock.
- Top 5 pendientes suman más de la mitad del monto. El primero, P10002 PC - 12x core, 64GB, 5 x 150GB SSD, es de $6,739,841.85.

Fuente: SAP Business One DemoMx. Datos demo de SAP, sin datos reales.

## Cómo funciona

```
SQL Server (DemoMx)
  -> extract.py (Python + pyodbc)
  -> data/resumen.json, data/inventario.json, data/que_pedir.json, data/meta.json
  -> index.html + app.js (fetch a los JSONs, gráficas con Apache ECharts)
```

El HTML no se conecta a SQL Server. Solo lee los JSONs.

## Cómo correrlo en local

```bash
# 1. Copia .env.example a .env y llena tus credenciales (nunca subas .env)
cp .env.example .env

# 2. Genera los JSONs
python3 extract.py
python3 validate.py

# 3. Sirve el HTML (no lo abras con doble clic, el fetch a los JSONs falla con file://)
python3 -m http.server 8765
# Abre http://localhost:8765
```

## Estructura

```
.
├── index.html
├── style.css
├── app.js
├── extract.py
├── validate.py
├── data/
│   ├── resumen.json
│   ├── inventario.json
│   ├── que_pedir.json
│   └── meta.json
├── .env.example
├── .gitignore
└── README.md
```

## Actualización periódica

`update.sh` corre `extract.py` y `validate.py`. Si la validación falla, no se publican los JSONs. Programa la corrida diaria con un LaunchAgent en macOS, cron en Linux o el Programador de Tareas en Windows.

## Seguridad

- Las credenciales solo viven en `.env`, que está en `.gitignore` y nunca se sube.
- No hay IP de servidor, usuario `sa` ni contraseñas en el código, en los JSONs ni en el HTML.
- Si al abrir el .pbix o al correr el extractor te pide credenciales, es lo esperado: no van guardadas.

## Licencia

MIT
