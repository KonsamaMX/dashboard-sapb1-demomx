/* ============================================================
   Tu proveedor te subió el precio. Nadie te avisó.
   SAP Business One (SQL Server) — solo lectura

   Compara, por proveedor y artículo, el precio unitario de la
   última factura de compra contra la anterior, y marca las
   subidas mayores al porcentaje que definas.

   Precio unitario efectivo = LineTotal / Quantity, ya con el
   descuento de línea aplicado. Solo compara compras en la
   misma moneda. Excluye facturas canceladas.

   Parámetros:
     @Meses   ventana de búsqueda de la última compra
     @PctMin  subida mínima a marcar (5 = 5%)

   Compatible con SQL Server anterior a 2017.
   ============================================================ */

DECLARE @Meses  INT = 6;
DECLARE @PctMin DECIMAL(9,2) = 5;

WITH Compras AS (
    SELECT
        T0.CardCode,
        T0.CardName,
        T1.ItemCode,
        T1.Dscription,
        T1.Currency,
        T0.DocDate,
        T0.DocNum,
        CAST(T1.LineTotal / NULLIF(T1.Quantity, 0) AS DECIMAL(19,4)) AS PrecioUnitario,
        ROW_NUMBER() OVER (
            PARTITION BY T0.CardCode, T1.ItemCode, T1.Currency
            ORDER BY T0.DocDate DESC, T0.DocEntry DESC
        ) AS rn
    FROM OPCH T0
    INNER JOIN PCH1 T1 ON T1.DocEntry = T0.DocEntry
    WHERE ISNULL(T0.CANCELED, 'N') = 'N'
      AND T1.Quantity > 0
      AND T1.LineTotal > 0
)
SELECT
    A.CardCode        AS Proveedor,
    A.CardName        AS NombreProveedor,
    A.ItemCode        AS Articulo,
    A.Dscription      AS Descripcion,
    A.Currency        AS Moneda,
    B.DocDate         AS FechaAnterior,
    B.PrecioUnitario  AS PrecioAnterior,
    A.DocDate         AS FechaUltima,
    A.PrecioUnitario  AS PrecioUltimo,
    CAST((A.PrecioUnitario - B.PrecioUnitario) * 100.0
         / B.PrecioUnitario AS DECIMAL(9,2)) AS SubidaPct
FROM Compras A
INNER JOIN Compras B
    ON  B.CardCode = A.CardCode
    AND B.ItemCode = A.ItemCode
    AND B.Currency = A.Currency
    AND B.rn = 2
WHERE A.rn = 1
  AND A.DocDate >= DATEADD(MONTH, -@Meses, GETDATE())
  AND (A.PrecioUnitario - B.PrecioUnitario) * 100.0
      / B.PrecioUnitario >= @PctMin
ORDER BY SubidaPct DESC;
