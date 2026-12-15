/* ============================================================
   Clientes sin compra en 90 días — SAP Business One (SQL Server)
   Autor: Jonathan Herrera Navarro
   Uso: pégalo en SQL Server Management Studio, ajusta los
   parámetros y ejecútalo contra tu base de SAP Business One.
   Solo lee datos: no modifica nada.
   Importes en moneda local (OINV.DocTotal).
   ============================================================ */

DECLARE @DiasSinCompra INT = 90;                 -- cambia el umbral aquí
DECLARE @FechaCorte DATE = CAST(GETDATE() AS DATE);
DECLARE @IncluirNuncaCompraron BIT = 0;          -- 1 = también clientes sin ninguna factura válida

WITH CreditosPorFactura AS (
    -- Monto acreditado a cada factura vía notas de crédito (ORIN/RIN1)
    SELECT
        r1.BaseEntry                AS FacturaDocEntry,
        SUM(r1.LineTotal + r1.VatSum) AS MontoAcreditado
    FROM RIN1 r1
    INNER JOIN ORIN r
            ON r.DocEntry = r1.DocEntry
           AND r.Canceled = 'N'     -- fuera notas de crédito canceladas
    WHERE r1.BaseType = 13          -- 13 = factura de cliente (OINV)
    GROUP BY r1.BaseEntry
),
FacturasValidas AS (
    -- Solo facturas con venta neta real: si una nota de crédito
    -- la canceló por completo, no cuenta como compra.
    -- La tolerancia del 1% absorbe fletes/redondeos que la nota
    -- de crédito no siempre acredita línea por línea; sin ella,
    -- una factura totalmente acreditada podría dejar un residuo
    -- chico y seguir contando como "última compra".
    SELECT
        i.DocEntry,
        i.CardCode,
        i.DocDate,
        i.DocTotal - ISNULL(cr.MontoAcreditado, 0) AS VentaNeta
    FROM OINV i
    LEFT JOIN CreditosPorFactura cr
           ON cr.FacturaDocEntry = i.DocEntry
    WHERE i.Canceled = 'N'          -- fuera facturas canceladas
      AND i.DocDate <= @FechaCorte  -- fuera facturas con fecha futura
      AND i.DocTotal - ISNULL(cr.MontoAcreditado, 0)
            > CASE WHEN i.DocTotal * 0.01 > 0.01
                   THEN i.DocTotal * 0.01 ELSE 0.01 END
),
CreditosPorLinea AS (
    -- Monto acreditado a cada línea de factura (para el neto por artículo)
    SELECT
        r1.BaseEntry                AS FacturaDocEntry,
        r1.BaseLine                 AS FacturaLineNum,
        SUM(r1.LineTotal + r1.VatSum) AS MontoAcreditado
    FROM RIN1 r1
    INNER JOIN ORIN r
            ON r.DocEntry = r1.DocEntry
           AND r.Canceled = 'N'
    WHERE r1.BaseType = 13
    GROUP BY r1.BaseEntry, r1.BaseLine
),
ArticulosCliente AS (
    -- Neto histórico por artículo y cliente, solo de facturas válidas
    SELECT
        f.CardCode,
        l.ItemCode,
        MAX(l.Dscription)           AS Articulo,
        SUM(l.Quantity)             AS CantidadHistorica,
        SUM(l.LineTotal + l.VatSum
            - ISNULL(cl.MontoAcreditado, 0)) AS MontoNeto,
        MAX(f.DocDate)              AS UltimaVezComprado
    FROM FacturasValidas f
    INNER JOIN INV1 l
            ON l.DocEntry = f.DocEntry
    LEFT JOIN CreditosPorLinea cl
           ON cl.FacturaDocEntry = l.DocEntry
          AND cl.FacturaLineNum  = l.LineNum
    WHERE l.ItemCode IS NOT NULL
    GROUP BY f.CardCode, l.ItemCode
    HAVING SUM(l.LineTotal + l.VatSum
            - ISNULL(cl.MontoAcreditado, 0)) > 0.01
),
TopArticulos AS (
    -- Sin STRING_AGG: compatible con SQL Server anterior a 2017
    SELECT
        a.CardCode,
        STUFF((
            SELECT '  |  ' + CAST(t.rn AS VARCHAR(2)) + '. ' + t.Articulo
                 + ' (' + t.ItemCode + ') $'
                 + CONVERT(VARCHAR(30), CAST(t.MontoNeto AS DECIMAL(18, 2)), 1)
            FROM (
                SELECT *,
                       ROW_NUMBER() OVER (PARTITION BY CardCode
                                          ORDER BY MontoNeto DESC) AS rn
                FROM ArticulosCliente
            ) t
            WHERE t.CardCode = a.CardCode
              AND t.rn <= 3
            ORDER BY t.rn
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 5, '') AS Top3Articulos
    FROM ArticulosCliente a
    GROUP BY a.CardCode
),
UltimaCompra AS (
    SELECT
        CardCode,
        MAX(DocDate)                AS UltimaFactura,
        COUNT(*)                    AS FacturasHistorico,
        SUM(VentaNeta)              AS CompraHistorica,
        AVG(VentaNeta)              AS TicketPromedio
    FROM FacturasValidas
    GROUP BY CardCode
)
SELECT
    c.CardCode                      AS CodigoCliente,
    c.CardName                      AS Cliente,
    u.UltimaFactura,
    DATEDIFF(DAY, u.UltimaFactura, @FechaCorte) AS DiasSinComprar,
    u.FacturasHistorico,
    CAST(u.CompraHistorica AS DECIMAL(18, 2))   AS CompraHistorica,
    CAST(u.TicketPromedio  AS DECIMAL(18, 2))   AS TicketPromedio,
    t.Top3Articulos,                -- qué compraba: pista de la causa
    s.SlpName                       AS Vendedor,
    c.Phone1                        AS Telefono,
    c.E_Mail                        AS Correo
FROM OCRD c
LEFT JOIN UltimaCompra u
       ON u.CardCode = c.CardCode
LEFT JOIN TopArticulos t
       ON t.CardCode = c.CardCode
LEFT JOIN OSLP s
       ON s.SlpCode = c.SlpCode
WHERE c.CardType = 'C'              -- solo clientes
  AND c.validFor = 'Y'              -- solo clientes activos
  AND ISNULL(c.frozenFor, 'N') = 'N'
  AND (
        (@IncluirNuncaCompraron = 1 AND u.UltimaFactura IS NULL)
        OR DATEDIFF(DAY, u.UltimaFactura, @FechaCorte) >= @DiasSinCompra
      )
ORDER BY
    CASE WHEN u.UltimaFactura IS NULL THEN 1 ELSE 0 END,
    u.CompraHistorica DESC;         -- primero los que más te compraban
