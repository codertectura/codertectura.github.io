---
title: 'mssql-python 1.20: vectores nativos, TVP, reintentos y cancelación que sí
  cambian tu día a día'
date: '2026-12-21T15:03:35+00:00'
draft: true
slug: mssql-python-1-20-vectores-nativos-tvp-reintentos-y-cancelacion-que-si-cambian-t
description: mssql-python 1.20 añade vectores nativos y consolida TVP, reintentos
  y cancelación. Te muestro un caso reproducible de extremo a extremo sobre Azure
  SQL.
categories:
- Inteligencia Artificial
- Azure
- Arquitectura de Software
tags:
- Python
- SQL Server
- Azure SQL
- Inteligencia Artificial
- Rendimiento
- Resiliencia
image: /images/2026-12-21-mssql-python-1-20-vectores-nativos-tvp-reintentos-y-cancelacion-que-si-cambian-t/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-21T15:03:35+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441
    title: 'mssql-python 1.19 and 1.20: native vectors, table-valued parameters, retries,
      and cancellation | Microsoft Community Hub'
    published_date: '2026-12-18'
  - url: https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/data-type-mappings?view=sql-server-ver17
    title: Data Type Mappings for mssql-python - Python driver for SQL Server | Microsoft
      Learn
    published_date: null
  - url: https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/error-handling?view=sql-server-ver17
    title: Error Handling and SQLSTATE Codes for mssql-python - Python driver for
      SQL Server | Microsoft Learn
    published_date: null
  - url: https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17
    title: What's New in mssql-python Driver - Python driver for SQL Server | Microsoft
      Learn
    published_date: null
---

Si trabajas con Python contra SQL Server o Azure SQL, hay actualizaciones de driver que apenas se notan… y otras que te obligan a replantearte cómo diseñas una ruta completa de datos. Para mí, [mssql-python 1.19 y 1.20](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441) entran de lleno en esa segunda categoría: vectores nativos, *table-valued parameters*, reintentos integrados, cancelación de consultas y errores más estructurados. No lo veo como una novedad “bonita” para la diapositiva; lo veo como una mejora que toca el cableado real de la aplicación.

En este artículo voy a bajar eso a tierra con un caso pequeño, pero perfectamente reproducible: una ingesta de documentos con *embeddings* en Azure SQL. La idea es muy concreta: insertar un lote de documentos en una sola llamada con TVP, guardar el *embedding* como vector nativo y comprobar después dos comportamientos que sí importan en producción: el reintento al conectar y la cancelación de una consulta larga. Y, sí, también te voy a decir cuándo esta estrategia merece la pena y cuándo deja de ser la mejor opción.

### Qué cambia realmente en mssql-python 1.19/1.20

La novedad más visible de [estas versiones](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441) es el soporte nativo del tipo `vector` en Azure SQL Database y SQL Server 2025. Lo importante aquí no es que ahora el código quede más moderno, sino que el driver ya no transporta los *embeddings* como JSON, sino en el formato binario que SQL Server usa directamente en el *wire*. Eso reduce transformación innecesaria y, sobre todo, hace que el tipo que manejas se parezca por fin al dato que realmente estás almacenando.

La segunda mejora que a mí me parece especialmente práctica son los [TVP en mssql-python](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17). Si hoy estás insertando filas una a una desde Python, el problema no suele ser el `for`; el problema suele ser la cantidad de viajes de ida y vuelta al servidor. Con un TVP empaquetas el lote y lo envías en una sola ejecución. **No es magia ni una bala de plata**, porque para cargas masivas puras el *bulk copy* puede encajar mejor, pero cuando tu patrón es “llamo a un procedimiento y aplico lógica de negocio al lote”, el cambio es muy serio.

{{< figure src="/images/2026-12-21-mssql-python-1-20-vectores-nativos-tvp-reintentos-y-cancelacion-que-si-cambian-t/body-1.png" alt="Diagrama del flujo entre Python, TVP, vectores nativos y Azure SQL" caption="Flujo del ejemplo: Python envía un lote con TVP, guarda embeddings como vector nativo y consulta el resultado en Azure SQL." >}}{{< /figure >}}

Y luego están las mejoras menos vistosas, que en realidad son las que más se agradecen cuando algo falla. La [lógica de reintentos de conexión](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17) te ayuda con errores transitorios al abrir la conexión; la [cancelación con `cursor.cancel()`](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17) te permite cortar una operación que ya no tiene sentido dejar viva; y la [información estructurada en las excepciones](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/error-handling?view=sql-server-ver17), con `sqlstate` y `native_error`, hace que el manejo de errores sea bastante más útil que un simple texto genérico.

### Antes de empezar

Para reproducir el ejemplo, yo partiría de estos prerrequisitos:

- Python 3 instalado en tu equipo.
- El paquete `mssql-python` actualizado. En [el anuncio de Microsoft](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441) se indica este comando:

```bash
pip install --upgrade mssql-python
```

- Un Azure SQL Database accesible desde tu IP.
- Permisos para crear tablas, tipos y procedimientos almacenados en la base de datos de destino.
- El proveedor por defecto `msodbcsql18`, porque [los TVP requieren ese proveedor](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17).
- Una cadena de conexión válida en la variable de entorno `AZURE_SQL_CONNECTION_STRING`.

La restricción operativa del ejemplo también es importante: voy a usar un lote pequeño y *embeddings* cortos para que puedas verificar el flujo a mano sin perderte en ruido. La decisión de diseño es deliberada: **TVP + procedimiento almacenado** en lugar de `execute()` repetido fila a fila. Yo elijo TVP porque reduce viajes de red y concentra la lógica SQL. Esta elección deja de funcionar tan bien cuando tu escenario es ingesta masiva y muy lineal, donde *bulk copy* suele tener más sentido, o cuando necesitas APIs que los TVP todavía no soportan, porque [no funcionan con `executemany()`, `setinputsizes()`, la API async nativa ni con `mssql-odbc`](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17).

### Paso 1: preparar el esquema para documentos y lote de entrada

Primero voy a crear una tabla con una columna `vector`, un tipo tabular y un procedimiento almacenado que reciba el lote. Mantengo el ejemplo en `float32` y uso `VectorTypeSupport="v1"`, que según [la publicación oficial](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441) soporta vectores `float32`.

```sql
IF TYPE_ID(N'dbo.DocumentBatch') IS NOT NULL
    DROP TYPE dbo.DocumentBatch;
GO

IF OBJECT_ID(N'dbo.UpsertDocuments', N'P') IS NOT NULL
    DROP PROCEDURE dbo.UpsertDocuments;
GO

IF OBJECT_ID(N'dbo.Documents', N'U') IS NOT NULL
    DROP TABLE dbo.Documents;
GO

CREATE TABLE dbo.Documents
(
    document_id int NOT NULL PRIMARY KEY,
    title nvarchar(200) NOT NULL,
    embedding vector(3) NOT NULL
);
GO

CREATE TYPE dbo.DocumentBatch AS TABLE
(
    document_id int NOT NULL,
    title nvarchar(200) NOT NULL,
    embedding vector(3) NULL
);
GO

CREATE PROCEDURE dbo.UpsertDocuments
    @items dbo.DocumentBatch READONLY
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.Documents(document_id, title, embedding)
    SELECT i.document_id, i.title, i.embedding
    FROM @items AS i
    WHERE NOT EXISTS
    (
        SELECT 1
        FROM dbo.Documents AS d
        WHERE d.document_id = i.document_id
    );
END;
GO
```

Invariante esperado: al terminar este paso deben existir `dbo.Documents`, `dbo.DocumentBatch` y `dbo.UpsertDocuments`. Si aquí falla el tipo `vector`, ya sabes algo muy útil: el problema está en la compatibilidad del servidor de destino, no en el código Python ni en el driver.

{{< figure src="/images/2026-12-21-mssql-python-1-20-vectores-nativos-tvp-reintentos-y-cancelacion-que-si-cambian-t/body-2.png" alt="Esquema del tipo tabular y la tabla de documentos" caption="El contrato SQL del ejemplo: un tipo tabular para el lote y una tabla final con columna vectorial." >}}{{< /figure >}}

### Paso 2: conectar con reintento y enviar el lote con TVP y vectores nativos

Ahora viene la parte que realmente justifica el artículo: usar en el mismo flujo `RetryPolicy`, `TableValuedParameter` y `Vector`, y comprobar después que el vector vuelve como tipo nativo del driver. Aquí es donde el cambio deja de ser teoría.

```python
import os
from mssql_python import (
    connect,
    RetryPolicy,
    TableValuedParameter,
    Vector,
    SQL_INTEGER,
    SQL_WVARCHAR,
)

connection_string = os.environ["AZURE_SQL_CONNECTION_STRING"]

retry_policy = RetryPolicy(
    max_attempts=3,
    backoff="exponential",
)

batch = TableValuedParameter(
    type_name="dbo.DocumentBatch",
    columns=[
        ("document_id", SQL_INTEGER),
        ("title", SQL_WVARCHAR, 200),
        ("embedding",),
    ],
    rows=[
        (1, "arquitectura hexagonal", Vector([0.11, 0.22, 0.33], base_type="float32")),
        (2, "event sourcing", Vector([0.91, 0.12, 0.44], base_type="float32")),
        (3, "azure sql vector search", Vector([0.51, 0.61, 0.71], base_type="float32")),
    ],
)

with connect(
    connection_string,
    RetryPolicy=retry_policy,
    VectorTypeSupport="v1",  # Activo soporte de vector nativo float32 en esta conexión
) as conn:
    with conn.cursor() as cursor:
        cursor.execute("EXEC dbo.UpsertDocuments ?", batch)
        cursor.execute(
            "SELECT document_id, title, embedding FROM dbo.Documents ORDER BY document_id"
        )
        rows = cursor.fetchall()

for document_id, title, embedding in rows:
    print(document_id, title, list(embedding), embedding.base_type, embedding.dimensions)
```

Salida esperada aproximada:

```text
1 arquitectura hexagonal [0.11, 0.22, 0.33] float32 3
2 event sourcing [0.91, 0.12, 0.44] float32 3
3 azure sql vector search [0.51, 0.61, 0.71] float32 3
```

Aquí yo miraría tres señales muy concretas:

- Las tres filas existen realmente en la tabla;
- `Embedding` vuelve como secuencia nativa, de modo que `list(embedding)` funciona;
- El objeto expone `base_type` y `dimensions`, tal y como describe [el soporte de vectores nativos](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441).

Si vienes de guardar *embeddings* como JSON, este es el momento en el que se nota el cambio de modelo. Ya no estás metiendo una lista en una cadena para volver a sacarla después. **El dato deja de fingir que es texto**.

### Paso 3: probar un caso límite real del vector

Una de las cosas que más me gustan de esta mejora es que el driver valida ciertos valores antes de enviarlos. Según [la explicación de Microsoft](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441), `NaN`, infinito y valores fuera de rango se rechazan antes del envío. Eso desplaza el fallo hacia el borde de la aplicación, que es justo donde prefiero enterarme de estas cosas.

```python
import os
from mssql_python import connect, Vector, Error

connection_string = os.environ["AZURE_SQL_CONNECTION_STRING"]

try:
    with connect(connection_string, VectorTypeSupport="v1") as conn:
        with conn.cursor() as cursor:
            invalid_vector = Vector([0.5, float("nan"), 0.9], base_type="float32")
            cursor.execute(
                "INSERT INTO dbo.Documents(document_id, title, embedding) VALUES (?, ?, ?)",
                10,
                "vector invalido",
                invalid_vector,
            )
except Error as e:
    print(type(e).__name__)
    print(str(e))
```

Salida esperada aproximada:

```text
Error
<mensaje indicando que NaN no se admite para el vector>
```

No me voy a inventar el texto exacto del error, porque no aparece literal en las fuentes y prefiero no vender precisión donde no la tengo. Lo que sí puedes verificar sin ninguna ambigüedad es esto: la fila con `document_id = 10` no debe insertarse y el fallo debe producirse al ejecutar desde el cliente. Ese rechazo previo está descrito en [la explicación del soporte nativo de vectores](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441).

{{< figure src="/images/2026-12-21-mssql-python-1-20-vectores-nativos-tvp-reintentos-y-cancelacion-que-si-cambian-t/body-3.png" alt="Diagrama de validación de un vector con un valor NaN" caption="El driver valida casos límite del vector antes del envío, evitando viajes inútiles al servidor." >}}{{< /figure >}}

### Paso 4: cancelar una consulta larga desde otro hilo

La cancelación me parece una de esas capacidades que pasan desapercibidas hasta que te salvan una tarde. [La documentación de novedades](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17) indica que `cursor.cancel()` puede llamarse desde otro hilo para detener un `execute()`, un `fetch` o `nextset()`, y que la llamada cancelada debe lanzar `OperationalError`.

```python
import os
import threading
import time
from mssql_python import connect, OperationalError

connection_string = os.environ["AZURE_SQL_CONNECTION_STRING"]

with connect(connection_string) as conn:
    cursor = conn.cursor()

    def cancel_later():
        time.sleep(2)
        cursor.cancel()  # Cancelo la operación mientras sigue en ejecución para no esperar 10 segundos completos

    worker = threading.Thread(target=cancel_later)
    worker.start()

    try:
        cursor.execute("WAITFOR DELAY '00:00:10'; SELECT 1;")
        print(cursor.fetchone())
    except OperationalError as e:
        print("consulta cancelada")
        print(type(e).__name__)
    finally:
        worker.join()
        cursor.close()
```

Salida esperada:

```text
consulta cancelada
OperationalError
```

La señal de éxito aquí es muy fácil de leer: no esperas los diez segundos completos y la operación termina con `OperationalError`, no con un bloqueo silencioso ni con una consulta que sigue viva sin control. Si llamas a `cancel()` sobre una operación no cancelable, [la documentación indica](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17) que puede aparecer `NotSupportedError`, así que yo no aplicaría este patrón a ciegas en cualquier punto del código.

### Qué gano frente a la alternativa fila a fila

Si me preguntas por la comparación práctica, yo la resumiría así: con inserciones fila a fila el código puede parecer más directo al principio, pero multiplicas los *round trips* y haces la latencia total más frágil. Con TVP, concentras el lote en una sola llamada y eso encaja especialmente bien con procedimientos almacenados. Con vector nativo, eliminas una capa de serialización JSON que no aporta valor al dominio. Y con reintentos y cancelación, el comportamiento ante fallos transitorios y consultas largas pasa a ser más predecible.

Eso sí, conviene no vender la historia de forma ingenua. La propia [publicación de lanzamiento](https://techcommunity.microsoft.com/blog/sqlserver/mssql-python-1-19-and-1-20-native-vectors-table-valued-parameters-retries-and-ca/4583441) avisa de que muchas búsquedas de ejemplo con `ORDER BY VECTOR_DISTANCE` calculan distancia para todas las filas y no usan índice vectorial. Es decir: **tener vectores nativos no arregla por sí solo una consulta mal planteada**. Y ese matiz, para mí, vale casi más que la *feature* en sí, porque separa muy bien “capacidad nueva” de “rendimiento real”.

### Manejo de errores: ahora sí merece la pena ser específico

Otro detalle que yo aprovecharía desde ya es el modelo de excepciones. Según [la guía de manejo de errores de mssql-python](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/error-handling?view=sql-server-ver17), el driver sigue la jerarquía DB-API 2.0 y permite distinguir entre `ProgrammingError`, `OperationalError`, `IntegrityError` y otras categorías. Además, [las novedades de la versión 1.19](https://learn.microsoft.com/en-us/sql/connect/python/mssql-python/whats-new?view=sql-server-ver17) indican que ahora las excepciones incluyen `sqlstate` y `native_error`.

Eso cambia bastante la forma de observar incidentes. Ya no dependes solo de parsear mensajes más o menos humanos. Puedes registrar `sqlstate`, decidir qué fallos son reintentables y cuáles son errores de lógica o de datos, y separar con bastante más limpieza un problema transitorio de conectividad de una consulta mal escrita. Dicho de otra manera: empiezas a reaccionar al error real, no a una cadena de texto.

### Mi conclusión

Mi lectura de esta actualización es muy simple: mssql-python 1.20 no trae solo una *feature* “de IA” por el soporte de vectores; trae un conjunto bastante coherente de mejoras de driver que sí afectan al diseño cotidiano de una aplicación Python sobre Azure SQL o SQL Server. Si mueves *embeddings*, el vector nativo elimina fricción. Si envías lotes con lógica SQL, los TVP reducen viajes. Si sufres errores transitorios o consultas largas, reintentos y cancelación te dan bastante más control.

Yo empezaría por un cambio pequeño y medible: una ruta de ingesta que hoy haga inserciones fila a fila. La pasaría a TVP, activaría `VectorTypeSupport` donde toque y revisaría el manejo de excepciones para apoyarme en `sqlstate`. No hace falta rehacer toda la arquitectura para notar la diferencia. A veces basta con actualizar el driver y, simplemente, **dejar que el protocolo haga mejor su trabajo**.
