/* ============================================================
   Enero empieza con datos limpios
   SAP Business One (SQL Server) — solo lectura

   Auditoría rápida de datos maestros antes de arrancar el año.
   Una sola tabla de salida: qué revisar, código, nombre y detalle.

   Revisiones incluidas:
     1. Clientes activos sin RFC
     2. Clientes con RFC genérico (XAXX / XEXX)
     3. Proveedores activos sin RFC
     4. Clientes duplicados por nombre
     5. Artículos de inventario activos sin costo promedio
     6. Clientes activos sin correo

   No modifica nada. Compatible con SQL Server anterior a 2017.
   ============================================================ */

SELECT Revision, Codigo, Nombre, Detalle
FROM (
    SELECT '1. Cliente sin RFC' AS Revision,
           CardCode AS Codigo, CardName AS Nombre,
           'LicTradNum vacío' AS Detalle
    FROM OCRD
    WHERE CardType = 'C' AND ISNULL(frozenFor, 'N') = 'N'
      AND ISNULL(LTRIM(RTRIM(LicTradNum)), '') = ''

    UNION ALL
    SELECT '2. Cliente con RFC genérico',
           CardCode, CardName, LicTradNum
    FROM OCRD
    WHERE CardType = 'C' AND ISNULL(frozenFor, 'N') = 'N'
      AND UPPER(LTRIM(RTRIM(LicTradNum))) IN ('XAXX010101000', 'XEXX010101000')

    UNION ALL
    SELECT '3. Proveedor sin RFC',
           CardCode, CardName, 'LicTradNum vacío'
    FROM OCRD
    WHERE CardType = 'S' AND ISNULL(frozenFor, 'N') = 'N'
      AND ISNULL(LTRIM(RTRIM(LicTradNum)), '') = ''

    UNION ALL
    SELECT '4. Cliente duplicado por nombre',
           MIN(CardCode), CardName,
           CAST(COUNT(*) AS VARCHAR(10)) + ' registros con el mismo nombre'
    FROM OCRD
    WHERE CardType = 'C' AND ISNULL(frozenFor, 'N') = 'N'
    GROUP BY CardName
    HAVING COUNT(*) > 1

    UNION ALL
    SELECT '5. Artículo sin costo',
           ItemCode, ItemName,
           'AvgPrice = ' + CAST(ISNULL(AvgPrice, 0) AS VARCHAR(30))
    FROM OITM
    WHERE ISNULL(InvntItem, 'Y') = 'Y'
      AND ISNULL(validFor, 'Y') = 'Y'
      AND ISNULL(AvgPrice, 0) = 0

    UNION ALL
    SELECT '6. Cliente sin correo',
           CardCode, CardName, 'E_Mail vacío'
    FROM OCRD
    WHERE CardType = 'C' AND ISNULL(frozenFor, 'N') = 'N'
      AND ISNULL(LTRIM(RTRIM(E_Mail)), '') = ''
) AS Auditoria
ORDER BY Revision, Nombre;
