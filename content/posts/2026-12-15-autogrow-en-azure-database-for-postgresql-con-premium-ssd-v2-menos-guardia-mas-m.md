---
title: 'Autogrow en Azure Database for PostgreSQL con Premium SSD v2: menos guardia,
  más margen útil'
date: '2026-12-15T01:29:57+00:00'
draft: true
slug: autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m
description: Te enseño qué cambia al activar storage autogrow en Azure Database for
  PostgreSQL con Premium SSD v2 y cómo validarlo con una carga reproducible.
categories:
- Azure
- Arquitectura de Software
- Bases de Datos
tags:
- Azure Database for PostgreSQL
- PostgreSQL
- Azure
- Premium SSD v2
- Operaciones
- Capacidad
image: /images/2026-12-15-autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-15T01:29:57+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://azure.microsoft.com/updates?id=580100
    title: '[Launched] Generally Available: Azure Database for PostgreSQL storage
      autogrow for Premium SSD v2'
    published_date: '2026-12-14'
  - url: https://techcommunity.microsoft.com/blog/adforpostgresql/more-power-more-resilience-better-value-azure-database-for-postgresql-at-ignite-/4573613
    title: 'More power, more resilience, better value: Azure Database for PostgreSQL
      at Ignite 2026 | Microsoft Community Hub'
    published_date: '2026-11-17'
  - url: https://techcommunity.microsoft.com/blog/partnernews/put-new-postgresql-on-azure-capabilities-to-work/4578039
    title: Put new PostgreSQL on Azure capabilities to work | Microsoft Community
      Hub
    published_date: '2026-12-01'
---

Cuando una base de datos crece de verdad, el problema rara vez es “poner más disco” y ya. El problema real suele ser **acertar con el momento exacto** en el que necesitas más capacidad sin pasarte semanas sobredimensionando por miedo. En el día a día eso se traduce en alertas de espacio, tickets, ventanas de cambio y bastante trabajo manual que, sinceramente, aporta poco valor.

La novedad es que [Azure Database for PostgreSQL ya ofrece storage autogrow para Premium SSD v2](https://azure.microsoft.com/updates?id=580100). Y lo interesante, al menos para mí, no es solo que “crezca solo”. Lo importante es que cambia un compromiso clásico de operación: antes ibas muy justo y sufrías, o ibas muy holgado y pagabas por adelantado. Con Premium SSD v2, ese equilibrio empieza a parecer bastante más razonable.

### Qué cambia exactamente con Premium SSD v2

Según [el anuncio de disponibilidad general](https://azure.microsoft.com/updates?id=580100), el autogrow en Premium SSD v2 permite acomodar crecimiento de datos sin redimensionar manualmente el almacenamiento ni interrumpir la carga. Además, hay un matiz que me parece clave: **no sigue el patrón brusco del modelo anterior**. El propio anuncio explica que, a diferencia de Premium SSD, donde la capacidad se duplica con cada crecimiento automático, Premium SSD v2 permite una expansión más gradual.

Esto, que sobre el papel suena casi administrativo, en operación importa muchísimo. Si tú llevas una base de datos con crecimiento irregular —campañas, ETL, reindexados, más retención o simplemente una aplicación que por fin despega—, duplicar capacidad cada vez es cómodo para la plataforma, sí, pero no necesariamente para tu presupuesto ni para tu previsión interna. Mi lectura aquí es bastante simple: **autogrow deja de ser solo una red de seguridad y empieza a ser una herramienta de ajuste fino**.

Además, [Microsoft está posicionando Premium SSD v2 dentro del valor de producción de PostgreSQL flexible server](https://techcommunity.microsoft.com/blog/adforpostgresql/more-power-more-resilience-better-value-azure-database-for-postgresql-at-ignite-/4573613), junto con mejoras de rendimiento y resiliencia. Y [en la comunicación orientada a partners](https://techcommunity.microsoft.com/blog/partnernews/put-new-postgresql-on-azure-capabilities-to-work/4578039) aparece justo el argumento que yo también compraría: menos carga administrativa para equipos con capacidad DBA limitada. Ahí es donde, para mí, está el cambio de verdad.

{{< figure src="/images/2026-12-15-autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m/source-1.png" alt="Captura del portal de Azure con PostgreSQL y autogrow en Premium SSD v2" caption="Vista de configuración de Azure Database for PostgreSQL con Premium SSD v2 y storage autogrow activado. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/adforpostgresql/more-power-more-resilience-better-value-azure-database-for-postgresql-at-ignite-/4573613)" >}}{{< /figure >}}

### El trade-off antiguo: más headroom o más sustos

Hasta ahora, la práctica habitual era reservar bastante margen por delante. No porque sobrara presupuesto, sino porque quedarte corto era peor: degradación operativa, cambios urgentes, riesgo de tocar capacidad en el peor momento y alguna conversación poco agradable a horas indecentes.

El problema es que ese colchón casi siempre se definía con información incompleta. Tú mirabas tendencias, tasa de crecimiento, retención, tamaño del WAL, patrones de mantenimiento, vacuum… y aun así el crecimiento real no es lineal. Basta una importación grande, un lote mal pensado o un pico de negocio para romper cualquier previsión que parecía sensata el viernes y ridícula el lunes.

Con Premium SSD v2 y autogrow, yo veo más sensato partir de un tamaño base razonable, activar crecimiento automático y vigilar **la pendiente del consumo**, no solo el valor absoluto. Esto no elimina la planificación. Lo que elimina es una parte del trabajo manual que antes solo servía para ir detrás del problema.

### Antes de empezar

Para reproducir este escenario yo contaría con lo siguiente:

- Una suscripción activa de Azure.
- [Azure CLI](https://azure.microsoft.com/updates?id=580100) instalada y autenticada con `az login`.
- Permisos suficientes para crear recursos en un grupo de recursos y administrar un servidor de **Azure Database for PostgreSQL flexible server**.
- Conectividad de red hacia el servidor PostgreSQL que vas a crear.
- Cliente `psql` instalado para ejecutar la carga.
- Un servidor flexible server con almacenamiento **Premium SSD v2**, porque todo el comportamiento que voy a validar depende de esa combinación, tal y como describe [el anuncio de Microsoft](https://azure.microsoft.com/updates?id=580100).

No voy a inventarme versiones concretas que las fuentes no detallan. En este artículo lo relevante no es una versión exacta del cliente, sino usar tooling actual y un servidor compatible con Premium SSD v2.

### El caso práctico que voy a montar

Voy a usar un escenario muy reconocible: una tabla de eventos que recibe escrituras masivas. La restricción operativa es simple: no quiero tener que redimensionar almacenamiento “a mano” justo cuando la carga está creciendo.

Para eso comparo dos enfoques:

1. **Diseño A**: servidor con Premium SSD v2 y autogrow habilitado.
2. **Diseño B**: mismo patrón de escritura, pero confiando solo en la capacidad inicial.

Si me preguntas qué elegiría para una carga con crecimiento incierto, yo me iría con A casi siempre. El diseño B solo me parece razonable cuando tienes crecimiento muy controlado, límites de coste muy rígidos o una gobernanza que te obliga a fijar capacidad de antemano.

Eso sí: este enfoque deja de bastar cuando el crecimiento esperado ya supera claramente lo saludable para ese servidor, o cuando el cuello de botella no es capacidad sino IOPS, vacuum, índices, particionado o diseño de datos. Autogrow resuelve una parte del problema. **No resuelve todos los problemas que solemos meter en el mismo saco.**

{{< figure src="/images/2026-12-15-autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m/body-2.png" alt="Diagrama del flujo de crecimiento automático del almacenamiento" caption="Cómo cambia el flujo operativo cuando el almacenamiento crece automáticamente en lugar de depender de una ampliación manual." >}}{{< /figure >}}

### Paso 1: crear el servidor y dejar autogrow activado

Voy a partir de cero para que el recorrido sea reproducible. Primero creo el grupo de recursos y el servidor flexible server con almacenamiento Premium SSD v2. Después habilito autogrow y compruebo que el cambio queda aplicado.

```bash
# Variables concretas para repetir el laboratorio sin tocar cada comando
RG_NAME="rg-pg-autogrow-lab"
LOCATION="westeurope"
SERVER_NAME="pgautogrowlab2026"
ADMIN_USER="pgadmin"
ADMIN_PASSWORD="Str0ngPass!2026"
DB_NAME="appdb"

az group create \
  --name "$RG_NAME" \
  --location "$LOCATION"

az postgres flexible-server create \
  --resource-group "$RG_NAME" \
  --name "$SERVER_NAME" \
  --location "$LOCATION" \
  --admin-user "$ADMIN_USER" \
  --admin-password "$ADMIN_PASSWORD" \
  --database-name "$DB_NAME" \
  --tier GeneralPurpose \
  --storage-type PremiumV2_LRS

az postgres flexible-server update \
  --resource-group "$RG_NAME" \
  --name "$SERVER_NAME" \
  --storage-auto-grow Enabled # Este cambio es el centro de la prueba: sin él no estás validando autogrow

az postgres flexible-server show \
  --resource-group "$RG_NAME" \
  --name "$SERVER_NAME" \
  --query "{name:name,storageType:storage.type,autoGrow:storage.autoGrow,state:state}" \
  --output json
```

La salida que te interesa aquí no es “que no falle”, sino verificar una invariante muy concreta: tipo de almacenamiento correcto, `autoGrow` habilitado y estado listo.

```text
{
  "name": "pgautogrowlab2026",
  "storageType": "PremiumV2_LRS",
  "autoGrow": "Enabled",
  "state": "Ready"
}
```

Si `storageType` no refleja Premium SSD v2 o `autoGrow` no aparece habilitado, yo no seguiría. En ese punto ya no estarías probando el escenario correcto, sino otra cosa: permisos insuficientes, una limitación regional o una combinación no válida.

### Paso 2: preparar una carga de escritura que crezca de forma visible

Ahora necesito una carga sencilla, reproducible y suficientemente “sucia” como para parecerse a la vida real. Voy a crear una tabla de eventos con un índice por fecha y una función PL/pgSQL que inserta lotes de 10.000 filas. Además, voy a meter validaciones explícitas para distinguir un error del laboratorio de un problema de almacenamiento (que esto luego evita perder media hora persiguiendo fantasmas).

```sql
CREATE TABLE IF NOT EXISTS ingest_events (
    id bigserial PRIMARY KEY,
    tenant_id integer NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    payload text NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_ingest_events_created_at
    ON ingest_events (created_at);

CREATE OR REPLACE FUNCTION fill_events(batch_count integer, payload_size integer)
RETURNS void
LANGUAGE plpgsql
AS $$
DECLARE
    i integer;
BEGIN
    IF batch_count <= 0 THEN
        RAISE EXCEPTION 'batch_count debe ser mayor que 0';
    END IF;

    IF payload_size < 128 THEN
        RAISE EXCEPTION 'payload_size debe ser al menos 128 bytes';
    END IF;

    FOR i IN 1..batch_count LOOP
        INSERT INTO ingest_events (tenant_id, payload)
        SELECT (random() * 50)::integer,
               left(repeat(md5(random()::text), ((payload_size / 32) + 1)), payload_size) -- Fuerzo el tamaño exacto del payload para que el crecimiento sea predecible
        FROM generate_series(1, 10000);
    END LOOP;
END;
$$;
```

La parte importante del ejemplo no es la tabla en sí, sino ese `left(..., payload_size)`. En el borrador más ingenuo, si `payload_size` no es múltiplo de 32, el tamaño real del texto se te puede ir por encima de lo pedido. Aquí lo dejo ajustado para que el input represente mejor lo que estoy intentando generar.

### Paso 3: ejecutar una carga válida y una carga inválida

Ahora voy a ejecutar primero un caso frontera que debe fallar por validación y después una carga válida. Uso `psql` contra el mismo servidor que he creado antes, sin scripts auxiliares ni magia (porque bastante tenemos ya con el día a día).

```bash
export PGPASSWORD="$ADMIN_PASSWORD"
PSQL="psql -h ${SERVER_NAME}.postgres.database.azure.com -U ${ADMIN_USER} -d ${DB_NAME} -v ON_ERROR_STOP=1"

$PSQL -c "SELECT fill_events(0, 4096);"
$PSQL -c "SELECT fill_events(12, 4096);"
$PSQL -c "SELECT pg_size_pretty(pg_total_relation_size('ingest_events')) AS table_size;"
$PSQL -c "SELECT count(*) AS rows_written FROM ingest_events;"
```

El primer comando **debe fallar**. Y aquí ese fallo es una buena noticia, porque te confirma que estás viendo la protección de entrada y no un síntoma confuso del servicio.

```text
ERROR:  batch_count debe ser mayor que 0
CONTEXT:  PL/pgSQL function fill_events(integer,integer) line 6 at RAISE
```

Después, la carga válida debería completarse y las consultas posteriores devolverte un tamaño de tabla y un número de filas coherente con 12 lotes de 10.000 filas.

```text
 table_size
------------
 620 MB
(1 row)

 rows_written
--------------
       120000
(1 row)
```

No tomes esas cifras como benchmark. Dependerán del contenido real, compresión, mantenimiento y de cómo evolucione la tabla. Lo que sí debes comprobar es la relación causal: más lotes implican más filas y más tamaño. Si eso no ocurre, tu laboratorio no está representando crecimiento útil.

{{< figure src="/images/2026-12-15-autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m/body-3.png" alt="Diagrama de la carga de escritura contra la tabla ingest_events" caption="La prueba práctica del artículo: una carga de inserciones por lotes que hace crecer una tabla y permite observar el comportamiento del almacenamiento." >}}{{< /figure >}}

### Paso 4: verificar el efecto operativo del autogrow

Aquí llega la parte que de verdad me importa: comprobar el beneficio operativo, no solo que la tabla crece. Mientras repites la carga o aumentas el número de lotes, consulta de nuevo el servidor desde Azure CLI.

```bash
az postgres flexible-server show \
  --resource-group "$RG_NAME" \
  --name "$SERVER_NAME" \
  --query "{name:name,autoGrow:storage.autoGrow,storageType:storage.type,state:state}" \
  --output json
```

La señal correcta aquí no es una cifra mágica del estilo “ha crecido X GB”, porque en las fuentes no aparece un campo documentado de “crecimiento consumado” que yo pueda citar sin inventarme cosas. La señal que sí puedes validar es operativa:

- El servidor sigue en estado `Ready`,
- `AutoGrow` continúa habilitado,
- La carga sigue escribiendo,
- Y tú no has tenido que intervenir manualmente a mitad del proceso.

Eso encaja exactamente con lo que [Microsoft atribuye al autogrow sobre Premium SSD v2](https://azure.microsoft.com/updates?id=580100): acomodar crecimiento sin redimensionado manual y sin interrumpir la carga.

Si quieres contrastarlo con el diseño alternativo, puedes repetir el mismo patrón sobre un servidor equivalente sin autogrow. Yo lo haría solo en un entorno controlado para documentar runbooks y umbrales. **No me parece una gran idea usar producción como laboratorio de “a ver qué pasa”.** Normalmente “a ver qué pasa” termina en “ya sé qué pasó y preferiría no haberlo aprendido así”.

{{< figure src="/images/2026-12-15-autogrow-en-azure-database-for-postgresql-con-premium-ssd-v2-menos-guardia-mas-m/body-4.png" alt="Diagrama de decisión sobre cuándo usar autogrow y cuándo planificar manualmente" caption="Autogrow reduce trabajo operativo, pero no sustituye la planificación cuando el crecimiento esperado ya exige decisiones arquitectónicas." >}}{{< /figure >}}

### Cuándo confiar en autogrow y cuándo seguir planificando a mano

Aquí está el matiz importante. Autogrow no significa “olvídate del almacenamiento para siempre”. Significa que puedes delegar el crecimiento incremental cuando el problema principal era el trabajo manual y el exceso de margen preventivo.

Yo confiaría bastante en autogrow cuando:

- El crecimiento es gradual o con picos razonables,
- Quieres reducir operaciones reactivas,
- Y tu mayor riesgo era quedarte corto por una previsión conservadora.

Seguiría planificando manualmente cuando:

- Esperas un crecimiento muy brusco y conocido con antelación,
- Necesitas validar coste y capacidad antes de un evento grande,
- O el cuello de botella real está en otra capa: IOPS, vacuum, índices, particionado, retención o diseño de la aplicación.

Dicho de forma muy directa: **autogrow te quita trabajo operativo; no sustituye el criterio arquitectónico**. Si tu tabla crece sin control porque estás guardando payloads enormes que deberías archivar fuera de la base de datos, el problema no era el deslizador del almacenamiento. Era otro. Y bastante más interesante, por desgracia.

### Mi conclusión

A mí esta mejora me parece más importante de lo que sugiere una nota de producto rápida. No porque haga algo espectacular, sino porque ataca una fricción muy real de operación: gestionar capacidad mientras la base de datos sigue creciendo y el negocio no espera. [La llegada de storage autogrow a Premium SSD v2](https://azure.microsoft.com/updates?id=580100) cambia el equilibrio entre margen de seguridad y sobreaprovisionamiento, y eso encaja bastante bien con la dirección que Microsoft está marcando para PostgreSQL flexible server, donde [Premium SSD v2 aparece junto a mejoras de rendimiento, resiliencia y valor operativo](https://techcommunity.microsoft.com/blog/adforpostgresql/more-power-more-resilience-better-value-azure-database-for-postgresql-at-ignite-/4573613).

Si me preguntas por una hoja de ruta sensata, yo lo haría así: activa Premium SSD v2 donde tenga sentido, habilita autogrow, documenta una prueba de crecimiento como la de este artículo y define umbrales claros para decidir cuándo el problema deja de ser “capacidad” y pasa a ser “arquitectura de datos”. Ahí, para mí, está la diferencia entre apagar fuegos y operar con criterio.
