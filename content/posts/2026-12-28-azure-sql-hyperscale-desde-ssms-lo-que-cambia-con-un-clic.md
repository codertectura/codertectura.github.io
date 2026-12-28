---
title: 'De SQL Server a Hyperscale con SSMS: qué compruebo después del clic'
date: '2026-12-28T18:34:42+00:00'
draft: true
slug: azure-sql-hyperscale-desde-ssms-lo-que-cambia-con-un-clic
description: Evalúa y migra una base de SQL Server a Hyperscale desde SSMS. Después,
  comprueba el grupo elástico y prueba una reserva con y sin existencias.
categories:
- Azure
- Tutorial
tags:
- Azure SQL Database
- Observabilidad
image: /images/2026-12-28-azure-sql-hyperscale-desde-ssms-lo-que-cambia-con-un-clic/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-6.2-sol
  prompt_version: 2026-12-28.2
  generated_at: '2026-12-28T18:34:42+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://azure.microsoft.com/updates?id=583246
    title: '[In preview] Public Preview: One click upgrade to Hyperscale'
    published_date: '2026-12-28'
  - url: https://github.com/MicrosoftDocs/data-tools/blob/main/ssms/release-notes-22.md
    title: data-tools/ssms/release-notes-22.md at main · MicrosoftDocs/data-tools
      · GitHub
    published_date: null
---

Lo que más me gusta del «un clic» de SSMS no es el clic: es poder pasar de la evaluación a la migración sin cambiar de herramienta. Ahora bien, si el asistente acaba sin errores, ¿le devolvería ya la conexión a la aplicación? Yo todavía no. Para explicarte por qué, voy a llevar una base de expediciones a Azure SQL Database Hyperscale y separar tres comprobaciones que es fácil meter en el mismo saco: si la base está preparada, si acaba en el destino que he elegido y si allí sigue funcionando una reserva de almacén.

### Qué une la versión preliminar

El [anuncio de la versión preliminar pública de Hyperscale en SSMS](https://azure.microsoft.com/updates?id=583246) presenta un recorrido integrado: puedes evaluar si una base de SQL Server está preparada para Hyperscale y continuar hacia la migración a Azure desde la misma herramienta. Lo de «upgrade» tiene su aquel: en el recorrido BACPAC que te muestro, **la instancia de origen no cambia de nivel**. Exportas el esquema y los datos de una base y los importas en otra, alojada en Azure SQL Database. Luego toca cambiar la conexión de la aplicación, y eso no te lo valida el asistente.

{{< figure src="/images/2026-12-28-azure-sql-hyperscale-desde-ssms-lo-que-cambia-con-un-clic/body-1.png" alt="Flujo desde SQL Server hasta Hyperscale con evaluación e importación dentro de SSMS." caption="SSMS reúne la evaluación y la migración; la validación de la aplicación queda al otro lado." >}}{{< /figure >}}

Las [notas de SSMS 22.13.2](https://github.com/MicrosoftDocs/data-tools/blob/main/ssms/release-notes-22.md) concretan qué hace el asistente BACPAC: permite exportar e importar hasta 25 bases en un grupo elástico Hyperscale, nuevo o existente, con verificación del recuento de filas. Al seleccionar las bases, también te muestra su tamaño y recomienda Azure Database Migration Service (DMS) para las que superan los 200 GB. Yo usaría ese umbral para orientar la elección, no para dar por hecho que BACPAC encaja por debajo. Una base más pequeña también se puede comer la ventana de corte entre la exportación, la importación y las comprobaciones.

### Antes de empezar

Mi caso es un servicio interno de expediciones. Cada reserva reduce las unidades disponibles y ninguna petición puede comprometer más de las que quedan. Supongo que puedo parar las escrituras durante un máximo de 30 minutos y que se van a incorporar más almacenes, con picos a distintas horas. Eso me da un motivo para probar un grupo elástico Hyperscale como destino compartido, no para darlo por elegido. Si el crecimiento previsto no lo justifica y «General Purpose» cumple con la misma carga a menor coste, yo elegiría «General Purpose». Y si no puedo mantener el origen sin escrituras durante la copia y la validación, descartaría este recorrido BACPAC aunque Hyperscale fuese el destino adecuado.

- **Herramienta.** Instala SSMS 22.13.2 en x64. Las [notas de la versión indican que `Migrate SQL Server` no está disponible en instalaciones ARM64 nativas](https://github.com/MicrosoftDocs/data-tools/blob/main/ssms/release-notes-22.md). No necesitas una CLI.
- **Origen.** Ten a mano una instancia de SQL Server de laboratorio accesible desde SSMS. Con una cuenta autorizada para crear bases, crea una base de usuario vacía llamada `DispatchLedger`. Para el ensayo, usa una cuenta con `db_owner` en esa base para preparar el esquema, evaluarlo y leer los datos que vas a exportar.
- **Destino.** Prepara un servidor lógico de Azure SQL y un grupo elástico Hyperscale llamado `dispatch-hs-pool` en una suscripción de pruebas. Deja libre el nombre `DispatchLedger` en ese servidor: la importación creará la base. Para el laboratorio, usa una identidad con permisos para administrar recursos en el grupo de recursos (por ejemplo, con el rol «Colaborador») y una cuenta autorizada en el servidor lógico para importar y consultar, como la de administración. El rol de Azure no da acceso a SQL por sí solo. Antes de empezar, comprueba desde SSMS que puedes conectarte tanto al origen como al servidor lógico.

### 1. Prepara una reserva que puedas comprobar

Abre una consulta nueva en `DispatchLedger`, en el SQL Server de origen. El bloque crea dos referencias y llama a `dbo.ReserveDispatchStock` para reservar 12 unidades de `CARTON-600`. Lo que me interesa del procedimiento es que **comprueba la disponibilidad en el mismo `UPDATE` que modifica el saldo**: no toma la decisión con un `SELECT` previo que puede quedarse obsoleto. Al terminar, debes ver `CARTON-600` con 40 unidades en almacén y 12 reservadas, y `TAPE-48` con 75 y ninguna reservada. Si no ves ese estado, no sigas: es la referencia con la que vas a comparar la copia.

```sql
SET NOCOUNT ON;
SET XACT_ABORT OFF;

IF @@TRANCOUNT <> 0
    THROW 51001, N'Abre una consulta nueva sin una transacción activa.', 1;

IF DB_NAME() <> N'DispatchLedger'
   OR CONVERT(int, SERVERPROPERTY(N'EngineEdition')) = 5
    THROW 51000, N'Abre la consulta en DispatchLedger, en el servidor de origen.', 1;

SET IMPLICIT_TRANSACTIONS OFF;
SET XACT_ABORT ON;

BEGIN TRY
    BEGIN TRANSACTION;

    CREATE TABLE dbo.DispatchStock
    (
        Sku varchar(24) NOT NULL CONSTRAINT PK_DispatchStock PRIMARY KEY,
        OnHandUnits int NOT NULL,
        ReservedUnits int NOT NULL,
        CONSTRAINT CK_DispatchStock_ReservedUnits
            CHECK (ReservedUnits BETWEEN 0 AND OnHandUnits)
    );

    EXEC sys.sp_executesql N'
CREATE PROCEDURE dbo.ReserveDispatchStock
    @Sku varchar(24),
    @Units int
AS
BEGIN
    SET NOCOUNT ON;

    IF @Units IS NULL OR @Units <= 0
        THROW 51011, N''La reserva debe ser positiva.'', 1;

    -- Compruebo el saldo en la propia escritura para no decidir con una lectura obsoleta.
    UPDATE dbo.DispatchStock
    SET ReservedUnits = ReservedUnits + @Units
    WHERE Sku = @Sku AND @Units <= OnHandUnits - ReservedUnits;

    IF @@ROWCOUNT = 0
        THROW 51012, N''Referencia inexistente o existencias insuficientes.'', 1;
END;';

    INSERT dbo.DispatchStock (Sku, OnHandUnits, ReservedUnits)
    VALUES ('CARTON-600', 40, 0), ('TAPE-48', 75, 0);

    EXEC dbo.ReserveDispatchStock @Sku = 'CARTON-600', @Units = 12;

    COMMIT TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;

SELECT Sku AS [Referencia],
       OnHandUnits AS [Unidades en almacén],
       ReservedUnits AS [Unidades reservadas]
FROM dbo.DispatchStock
ORDER BY Sku;
```

### 2. Evalúa primero; importa después

1. En SSMS, conéctate al SQL Server de origen y abre «Migration Assistant» con `Migrate SQL Server`. Busca `Upgrade to Hyperscale`, selecciona `DispatchLedger` y revisa la evaluación de preparación y el tamaño que muestra el asistente. Si hay algún impedimento, resuélvelo y repite la evaluación antes de copiar. Si el asistente te pide registrar en Azure una instancia que no está habilitada con Azure Arc, coordina ese paso con quien administre la instancia y la suscripción.
2. Mantén el origen sin escrituras y sigue la ruta BACPAC. Selecciona la suscripción y el servidor lógico de pruebas y elige el grupo existente `dispatch-hs-pool`. Antes de confirmar, fíjate en que el destino sea `DispatchLedger` en ese servidor lógico. En este laboratorio no hay clientes escribiendo; con una aplicación real, yo pararía también los procesos en segundo plano que puedan modificar datos.
3. Comprueba que la importación ha terminado correctamente, que la base aparece en el servidor lógico y que la verificación de recuentos no muestra discrepancias. En `dbo.DispatchStock` esperas dos filas. Si la importación falla o los recuentos no cuadran, no redirijas ninguna conexión. Y si cuadran, tampoco des el trabajo por terminado: **dos filas no te dicen cuáles son esas dos filas**.

{{< figure src="/images/2026-12-28-azure-sql-hyperscale-desde-ssms-lo-que-cambia-con-un-clic/body-2.png" alt="Árbol de decisión que separa la recomendación de DMS por tamaño del ensayo de la ventana de corte." caption="El tamaño orienta la elección de herramienta; el ensayo determina si BACPAC cabe en tu ventana." >}}{{< /figure >}}

### 3. Verifica el destino y vuelve a reservar

Abre una consulta nueva conectada directamente a `DispatchLedger` en el servidor lógico de Azure que elegiste en el asistente, no a `master` ni al origen. Todavía no conectes la aplicación. El bloque comprueba el nivel y el grupo elástico que registra Azure y compara el contenido de la copia con el estado de partida. Después reserva 8 unidades de `CARTON-600`: tienen que quedar 20 reservadas y otras 20 disponibles. Al pedir 21, espero el error de negocio `51012`, no un error de permisos ni que falte el procedimiento. La prueba comprueba que el rechazo no cambia el saldo y revierte la reserva de 8 antes de terminar.

```sql
SET NOCOUNT ON;
SET XACT_ABORT OFF; -- El rechazo esperado debe dejar la transacción utilizable para comprobar el saldo.

IF @@TRANCOUNT <> 0
    THROW 51107, N'Abre una consulta nueva sin una transacción activa.', 1;

SET IMPLICIT_TRANSACTIONS OFF;

IF DB_NAME() <> N'DispatchLedger'
   OR CONVERT(int, SERVERPROPERTY(N'EngineEdition')) <> 5
    THROW 51100, N'Conéctate a DispatchLedger en el servidor lógico de Azure.', 1;

IF NOT EXISTS (
    SELECT 1
    FROM sys.database_service_objectives
    WHERE database_id = DB_ID()
      AND edition = N'Hyperscale'
      AND elastic_pool_name = N'dispatch-hs-pool'
)
    THROW 51101, N'La base no está en el grupo elástico Hyperscale esperado.', 1;

IF (SELECT COUNT_BIG(*) FROM dbo.DispatchStock) <> 2
   OR NOT EXISTS (
       SELECT 1 FROM dbo.DispatchStock
       WHERE Sku = 'CARTON-600' AND OnHandUnits = 40 AND ReservedUnits = 12
   )
   OR NOT EXISTS (
       SELECT 1 FROM dbo.DispatchStock
       WHERE Sku = 'TAPE-48' AND OnHandUnits = 75 AND ReservedUnits = 0
   )
    THROW 51102, N'Los datos importados no coinciden con el estado de origen.', 1;

BEGIN TRY
    BEGIN TRANSACTION;

    EXEC dbo.ReserveDispatchStock @Sku = 'CARTON-600', @Units = 8;

    IF NOT EXISTS (
        SELECT 1 FROM dbo.DispatchStock
        WHERE Sku = 'CARTON-600' AND OnHandUnits = 40 AND ReservedUnits = 20
    )
        THROW 51103, N'La reserva de 8 unidades no dejó el saldo esperado.', 1;

    BEGIN TRY
        EXEC dbo.ReserveDispatchStock @Sku = 'CARTON-600', @Units = 21;
        THROW 51104, N'Se ha aceptado una reserva superior a las existencias.', 1;
    END TRY
    BEGIN CATCH
        IF ERROR_NUMBER() <> 51012 OR XACT_STATE() <> 1
            THROW;
    END CATCH;

    IF NOT EXISTS (
        SELECT 1 FROM dbo.DispatchStock
        WHERE Sku = 'CARTON-600' AND OnHandUnits = 40 AND ReservedUnits = 20
    )
        THROW 51105, N'La reserva rechazada alteró el saldo.', 1;

    ROLLBACK TRANSACTION;
END TRY
BEGIN CATCH
    IF XACT_STATE() <> 0
        ROLLBACK TRANSACTION;
    THROW;
END CATCH;

IF NOT EXISTS (
    SELECT 1 FROM dbo.DispatchStock
    WHERE Sku = 'CARTON-600' AND OnHandUnits = 40 AND ReservedUnits = 12
)
    THROW 51106, N'La prueba no restauró las 12 unidades reservadas de partida.', 1;

SELECT edition AS [Nivel de servicio],
       elastic_pool_name AS [Grupo elástico],
       N'Reserva válida, exceso rechazado y estado restaurado' AS [Resultado]
FROM sys.database_service_objectives
WHERE database_id = DB_ID();
```

El resultado esperado es una fila con `Hyperscale`, `dispatch-hs-pool` y `Reserva válida, exceso rechazado y estado restaurado`. Si el bloque termina con un error, la prueba no ha pasado, por mucho que SSMS haya dado por buena la importación. Esa es la distinción que me interesa: **llegar al grupo correcto y conservar la regla de negocio son dos comprobaciones distintas**.

{{< figure src="/images/2026-12-28-azure-sql-hyperscale-desde-ssms-lo-que-cambia-con-un-clic/body-3.png" alt="Secuencia de la reserva en Hyperscale: de 12 a 20 unidades, rechazo del exceso y vuelta a 12." caption="La prueba separa la copia de datos, la reserva válida, el rechazo del exceso y la reversión." >}}{{< /figure >}}

### Lo que todavía probaría antes de mover producción

La reserva te da una comprobación funcional en una sola sesión. No te dice cuánto tarda cuando varios terminales reservan el mismo artículo ni qué pasa cuando dos almacenes tienen un pico a la vez y sus bases comparten el grupo. Yo repetiría una carga representativa en Hyperscale y en General Purpose, con el mismo volumen de datos y la misma mezcla de operaciones. Compararía el percentil 95 de latencia de las reservas, los bloqueos, los errores y el coste de la configuración que cumpla el objetivo. También probaría la conexión y los permisos con la identidad de la aplicación: que funcione con mi cuenta de administración no demuestra que funcione con la suya.

Y ensayaría el corte con cronómetro. Contaría desde la última escritura en el origen hasta el momento en que puedo admitir la primera en Azure, incluyendo exportación, importación, comprobaciones y cambio de conexión. Si no me queda margen dentro de los 30 minutos, cambio la estrategia de migración, no el criterio de aceptación. Antes de admitir escrituras en Azure todavía puedo abortar y reabrir el origen; después, volver sin reconciliar los cambios puede hacer que pierda reservas. El clic me ahorra pasos entre evaluar y migrar. **El visto bueno para volver a escribir me lo dan la carga y el ensayo del corte**.
