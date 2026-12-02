# Contrato de datos — Dashboard SAP B1 DemoMx (open source)

Fuente: SAP Business One DemoMx (`SBODemoMX`) en SQL Server local.
Tablas base: `OITM`, `OITW`, `OINV`, `INV1`, `ORDR`, `RDR1`.
Salida: 4 archivos JSON en `data/` consumidos por `index.html`.

---

## 1. Consultas SQL por indicador

Todas las consultas son de solo lectura. Se ejecutan contra la base `SBODemoMX`.

### 1.1 Monto pendiente por surtir
```sql
SELECT SUM(RDR1.OpenQty * RDR1.Price) AS monto_pendiente
FROM RDR1
INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
WHERE ORDR.DocStatus = 'O'
  AND RDR1.OpenQty > 0;
```
Valor validado: **$42,341,670.98**

### 1.2 Pedidos abiertos
```sql
SELECT COUNT(DocEntry) AS pedidos_abiertos
FROM ORDR
WHERE DocStatus = 'O';
```
Valor validado: **61**

### 1.3 Unidades pendientes
```sql
SELECT SUM(RDR1.OpenQty) AS unidades_pendientes
FROM RDR1
INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
WHERE ORDR.DocStatus = 'O'
  AND RDR1.OpenQty > 0;
```
Valor validado: **1,029**

### 1.4 % sin stock (combinaciones artículo-almacén)
```sql
SELECT
    COUNT(*) AS total_combinaciones,
    COUNT(CASE WHEN OITW.OnHand = 0 THEN 1 END) AS sin_stock,
    CAST(COUNT(CASE WHEN OITW.OnHand = 0 THEN 1 END) AS FLOAT) / NULLIF(COUNT(*), 0) * 100 AS pct_sin_stock
FROM OITW;
```
Valor validado: **355 combinaciones, 271 sin stock, 76.34%** (76.338028... redondeado)

### 1.5 Ventas totales por año (2010-2020)
```sql
SELECT
    YEAR(OINV.DocDate) AS anio,
    SUM(INV1.LineTotal) AS ventas
FROM OINV
INNER JOIN INV1 ON OINV.DocEntry = INV1.DocEntry
WHERE YEAR(OINV.DocDate) BETWEEN 2010 AND 2020
GROUP BY YEAR(OINV.DocDate)
ORDER BY anio;
```
Restricción: solo años 2010-2020; no deben aparecer 2021, 2022 ni 2026.

### 1.6 Top 5 artículos pendientes por surtir
```sql
SELECT TOP 5
    OITM.ItemCode,
    OITM.ItemName,
    SUM(RDR1.OpenQty) AS unidades_pendientes,
    SUM(RDR1.OpenQty * RDR1.Price) AS monto_pendiente
FROM RDR1
INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
INNER JOIN OITM ON RDR1.ItemCode = OITM.ItemCode
WHERE ORDR.DocStatus = 'O'
  AND RDR1.OpenQty > 0
GROUP BY OITM.ItemCode, OITM.ItemName
ORDER BY monto_pendiente DESC;
```
Valor validado (primer lugar): **P10002 PC - 12x core, 64GB, 5 x 150GB SSD — $6,739,841.85 (17 uds)**

### 1.7 % sin stock por almacén
```sql
SELECT
    OITW.WhsCode,
    COUNT(*) AS total,
    COUNT(CASE WHEN OITW.OnHand = 0 THEN 1 END) AS sin_stock,
    CAST(COUNT(CASE WHEN OITW.OnHand = 0 THEN 1 END) AS FLOAT) / NULLIF(COUNT(*), 0) * 100 AS pct_sin_stock
FROM OITW
GROUP BY OITW.WhsCode
ORDER BY OITW.WhsCode;
```
Valores validados reales:
- 01: 6/71 = 8.45%
- 02: 53/71 = 74.65%
- 03: 71/71 = 100.00%
- 04: 71/71 = 100.00%
- 05: 70/71 = 98.59%

### 1.8 Artículos sin stock
```sql
SELECT
    OITM.ItemCode,
    OITM.ItemName,
    OITW.WhsCode,
    OITW.OnHand
FROM OITW
INNER JOIN OITM ON OITW.ItemCode = OITM.ItemCode
WHERE OITW.OnHand = 0
  AND OITM.InvntItem = 'Y'
ORDER BY OITW.WhsCode, OITM.ItemCode;
```

### 1.9 Qué pedir (tabla completa)
```sql
SELECT
    OITM.ItemCode,
    OITM.ItemName,
    SUM(RDR1.OpenQty) AS unidades_pendientes,
    SUM(RDR1.OpenQty * RDR1.Price) AS monto_pendiente
FROM RDR1
INNER JOIN ORDR ON RDR1.DocEntry = ORDR.DocEntry
INNER JOIN OITM ON RDR1.ItemCode = OITM.ItemCode
WHERE ORDR.DocStatus = 'O'
  AND RDR1.OpenQty > 0
GROUP BY OITM.ItemCode, OITM.ItemName
ORDER BY monto_pendiente DESC;
```
Total de líneas con OpenQty > 0: **135**. Total monto: **$42,341,670.98**.

---

## 2. Esquemas JSON

### 2.1 `data/resumen.json`
```json
{
  "monto_pendiente": 42341670.98,
  "pedidos_abiertos": 61,
  "unidades_pendientes": 1029,
  "pct_sin_stock": 76.34,
  "ventas_por_anio": [
    {"anio": 2010, "ventas": 171015918.04},
    {"anio": 2011, "ventas": 277101398.99},
    {"anio": 2012, "ventas": 47031032.26},
    {"anio": 2013, "ventas": 61060003.21},
    {"anio": 2014, "ventas": 43611512.26},
    {"anio": 2015, "ventas": 22618193.25},
    {"anio": 2016, "ventas": 17380880.22},
    {"anio": 2017, "ventas": 29111951.27},
    {"anio": 2018, "ventas": 27071122.43},
    {"anio": 2019, "ventas": 26657652.72},
    {"anio": 2020, "ventas": 86891517.56}
  ],
  "top_5": [
    {"item_code": "P10002", "item_name": "PC - 12x core, 64GB, 5 x 150GB SSD", "unidades_pendientes": 17, "monto_pendiente": 6739841.85},
    {"item_code": "I00010", "item_name": "SLR M-CAM 40C", "unidades_pendientes": 27, "monto_pendiente": 4651484.74},
    {"item_code": "A00004", "item_name": "Rainbow Color Printer 5.0", "unidades_pendientes": 33, "monto_pendiente": 4432723.68},
    {"item_code": "C00001", "item_name": "Motherboard BTX", "unidades_pendientes": 32, "monto_pendiente": 3745750.40},
    {"item_code": "P10004", "item_name": "PC Set 2", "unidades_pendientes": 18, "monto_pendiente": 3341196.72}
  ]
}
```

### 2.2 `data/inventario.json`
```json
{
  "pct_sin_stock_por_almacen": [
    {"whs_code": "01", "total": 71, "sin_stock": 6, "pct_sin_stock": 8.45},
    {"whs_code": "02", "total": 71, "sin_stock": 53, "pct_sin_stock": 74.65},
    {"whs_code": "03", "total": 71, "sin_stock": 71, "pct_sin_stock": 100.00},
    {"whs_code": "04", "total": 71, "sin_stock": 71, "pct_sin_stock": 100.00},
    {"whs_code": "05", "total": 71, "sin_stock": 70, "pct_sin_stock": 98.59}
  ],
  "articulos_sin_stock": [
    {"item_code": "I00013", "item_name": "SDHC 64 GB Class 10", "whs_code": "01", "on_hand": 0.00},
    {"item_code": "A00006", "item_name": "Rainbow 1200 Laser Series", "whs_code": "02", "on_hand": 0.00}
  ],
  "total_combinaciones": 355,
  "sin_stock": 271,
  "pct_sin_stock": 76.34
}
```

### 2.3 `data/que_pedir.json`
```json
{
  "items": [
    {"item_code": "P10002", "item_name": "PC - 12x core, 64GB, 5 x 150GB SSD", "unidades_pendientes": 17, "monto_pendiente": 6739841.85},
    {"item_code": "I00010", "item_name": "SLR M-CAM 40C", "unidades_pendientes": 27, "monto_pendiente": 4651484.74},
    {"item_code": "A00004", "item_name": "Rainbow Color Printer 5.0", "unidades_pendientes": 33, "monto_pendiente": 4432723.68},
    {"item_code": "C00001", "item_name": "Motherboard BTX", "unidades_pendientes": 32, "monto_pendiente": 3745750.40},
    {"item_code": "P10004", "item_name": "PC Set 2", "unidades_pendientes": 18, "monto_pendiente": 3341196.72}
  ],
  "total_monto_pendiente": 42341670.98,
  "total_unidades_pendientes": 1029,
  "total_lineas": 135
}
```

### 2.4 `data/meta.json`
```json
{
  "generated_at": "2026-12-01T17:30:00-06:00",
  "fuente": "SAP Business One DemoMx",
  "version": "1.0.0",
  "validacion": {
    "monto_pendiente": 42341670.98,
    "pedidos_abiertos": 61,
    "unidades_pendientes": 1029,
    "pct_sin_stock": 76.34,
    "total_combinaciones_oitw": 355,
    "sin_stock_oitw": 271
  }
}
```

---

## 3. Criterios de aceptación del contrato

1. Ejecutar las 9 consultas en SQL Server debe producir:
   - `$42,341,670.98` de monto pendiente.
   - `61` pedidos abiertos.
   - `1,029` unidades pendientes.
   - `76.34%` de combinaciones sin stock sobre 355 / 271.
2. Los esquemas JSON deben ser válidos y contener campos numéricos (no cadenas) para importes, cantidades y porcentajes.
3. Las fechas deben usar ISO 8601 (`YYYY-MM-DDTHH:MM:SS`).
4. Los montos deben conservar 2 decimales en el JSON.
5. El almacén 03 y 04 deben estar al 100% sin stock; el 05 al 98.59%.

