---
title: 'Pásate ya a Microsoft.Data.SqlClient: la migración práctica que te ahorra
  problemas'
date: '2026-12-21T15:07:30+00:00'
draft: true
slug: pasate-ya-a-microsoft-data-sqlclient-la-migracion-practica-que-te-ahorra-problem
description: Te cuento cómo migrar una app .NET de System.Data.SqlClient a Microsoft.Data.SqlClient
  sin frenar el desarrollo y validando lo que de verdad importa.
categories:
- .NET
- Arquitectura de Software
- Azure
tags:
- SqlClient
- .NET
- SQL Server
- Azure SQL
- Migración
- Seguridad
image: /images/2026-12-21-pasate-ya-a-microsoft-data-sqlclient-la-migracion-practica-que-te-ahorra-problem/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-21T15:07:30+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069
    title: Upgrade to Microsoft.Data.SqlClient without stopping feature work | Microsoft
      Community Hub
    published_date: '2026-12-14'
  - url: https://learn.microsoft.com/en-us/sql/connect/ado-net/microsoft-data-sql-client-release-notes?view=sql-server-ver17
    title: What's New in Microsoft.Data.SqlClient - ADO.NET Provider for SQL Server
      | Microsoft Learn
    published_date: null
  - url: https://learn.microsoft.com/en-us/sql/connect/ado-net/sqlclient-driver-support-lifecycle?view=sql-server-ver17
    title: SqlClient Driver Support Lifecycle - ADO.NET Provider for SQL Server |
      Microsoft Learn
    published_date: null
  - url: https://learn.microsoft.com/en-us/sql/connect/ado-net/download-microsoft-sqlclient-data-provider?view=sql-server-ver17
    title: Install, Update, and Deploy Microsoft.Data.SqlClient - ADO.NET Provider
      for SQL Server | Microsoft Learn
    published_date: null
---

Si tienes una aplicación .NET que todavía usa `System.Data.SqlClient`, yo ya no lo trataría como una deuda técnica de esas que “ya miraremos”. **Es una migración que conviene hacer cuanto antes**: por soporte, por seguridad y porque varias capacidades actuales de SQL Server y Azure SQL ya están en `Microsoft.Data.SqlClient`, no en el proveedor antiguo.

Lo bueno es que ya no hace falta convertir esto en una mini reescritura de la capa de datos. Tal y como explica Microsoft en su guía para [migrar a Microsoft.Data.SqlClient sin parar el trabajo de producto](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069), ahora puedes apoyarte en la *skill* de Azure SQL para delegar la parte repetitiva y reservar tu tiempo para lo que sí exige criterio: revisar el diff, validar el cifrado y comprobar que la aplicación sigue comportándose como debe.

Y aquí está el matiz importante: esto no va de cambiar un `using` y salir corriendo. Va de mover el driver correcto, fijar una versión soportada para tu runtime, revisar cambios de comportamiento y verificar que tus conexiones siguen siendo válidas con una postura de seguridad más seria. Vamos, la clase de migración pequeña en líneas y grande en consecuencias.

### Por qué actuar ahora

La motivación técnica está bastante bien resumida en el propio artículo de Microsoft: requisitos como TLS 1.3, `Encrypt=Strict` o la identidad administrada viven en `Microsoft.Data.SqlClient`, no en `System.Data.SqlClient` ([fuente](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069)). Si tu organización está endureciendo seguridad —y casi todas lo están haciendo, con mayor o menor entusiasmo—, seguir con el proveedor antiguo te deja fuera de juego antes o después.

Además, `Microsoft.Data.SqlClient` se distribuye de forma independiente del runtime de .NET y tiene su propio [ciclo de soporte](https://learn.microsoft.com/en-us/sql/connect/ado-net/sqlclient-driver-support-lifecycle?view=sql-server-ver17). Esto parece un detalle menor hasta que deja de serlo: **no basta con “estar en una versión moderna de .NET”**. También tienes que asegurarte de que la línea del driver que usas sigue soportada, porque solo las líneas soportadas reciben correcciones.

Y hay una razón más, bastante pragmática: el proveedor moderno es el que incorpora soporte para capacidades nuevas del motor, como recuerdan tanto Microsoft en el anuncio como las [notas de versión de Microsoft.Data.SqlClient](https://learn.microsoft.com/en-us/sql/connect/ado-net/microsoft-data-sql-client-release-notes?view=sql-server-ver17). Si ya estás invirtiendo en SQL Server o Azure SQL modernos, quedarte en el cliente antiguo es renunciar a parte del valor que ya estás pagando.

{{< figure src="/images/2026-12-21-pasate-ya-a-microsoft-data-sqlclient-la-migracion-practica-que-te-ahorra-problem/body-1.png" alt="Diagrama comparativo entre System.Data.SqlClient y Microsoft.Data.SqlClient" caption="Resumen visual de por qué la migración ya no es solo cosmética: soporte, seguridad y funcionalidades nuevas." >}}{{< /figure >}}

### Antes de empezar

Para reproducir este recorrido de principio a fin, yo partiría de estos prerrequisitos:

- SDK de .NET instalado para compilar y ejecutar la aplicación. Si apuntas a .NET 8 o .NET 9, la [guía de instalación y actualización](https://learn.microsoft.com/en-us/sql/connect/ado-net/download-microsoft-sqlclient-data-provider?view=sql-server-ver17) recomienda fijar `Microsoft.Data.SqlClient` `7.1.2`.
- Node.js con `npx`, porque la *skill* de Azure SQL se instala con ese comando.
- Un agente compatible con las Azure SQL skills, tal y como indica el [Azure SQL Developer Hub enlazado desde el anuncio](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069).
- Un repositorio Git con una aplicación .NET existente que use `System.Data.SqlClient`.
- Una base de datos accesible en SQL Server o Azure SQL y un usuario con permisos de conexión y lectura.
- Un certificado de servidor que el cliente pueda validar si vas a mantener `TrustServerCertificate=False`.

En mi ejemplo voy a usar una app de consola mínima y una restricción operativa muy concreta: **quiero migrar sin detener el desarrollo y sin reescribir el acceso a datos**. Podría aprovechar para cambiar también a EF Core, rehacer repositorios o “modernizar ya que estoy”. Yo no lo haría aquí. Mezclar la migración de driver con un cambio de patrón de persistencia complica mucho aislar los fallos. Este enfoque incremental deja de ser suficiente cuando dependes de APIs obsoletas, factorías de proveedor muy personalizadas o librerías transversales que te fijan indirectamente la versión efectiva del cliente.

### El punto de partida: una app con System.Data.SqlClient

Voy a partir de una carga de trabajo muy simple: abrir conexión, ejecutar una consulta y escribir el resultado. No porque ADO.NET básico necesite presentación a estas alturas, sino porque quiero una línea base observable antes de tocar nada.

Primero creo el proyecto y añado el proveedor antiguo:

```bash
dotnet new console -n SqlClientUpgradeDemo
cd SqlClientUpgradeDemo
dotnet add package System.Data.SqlClient
```

Después dejo este `Program.cs` como punto de partida:

```csharp
using System;
using System.Data.SqlClient;
using System.Threading;
using System.Threading.Tasks;

var connectionString = Environment.GetEnvironmentVariable("SQLCLIENT_DEMO_CONNECTION")
    ?? throw new InvalidOperationException("Falta la variable SQLCLIENT_DEMO_CONNECTION.");

using var cancellationTokenSource = new CancellationTokenSource(TimeSpan.FromSeconds(20));

await using var connection = new SqlConnection(connectionString);
await connection.OpenAsync(cancellationTokenSource.Token);

const string sql = "SELECT TOP (1) name FROM sys.databases ORDER BY name;";
await using var command = new SqlCommand(sql, connection)
{
    CommandTimeout = 15 // Limito el tiempo para que el fallo de conectividad sea evidente y reproducible
};

var result = await command.ExecuteScalarAsync(cancellationTokenSource.Token);

if (result is null || result is DBNull)
{
    throw new InvalidOperationException("La consulta no devolvió ningún nombre de base de datos.");
}

Console.WriteLine($"Primera base de datos visible: {result}");
```

Aquí ya tengo mi invariante observable: si la conexión es correcta y la consulta se ejecuta, obtengo un nombre de base de datos. Si falla, el mensaje me ayuda a distinguir si estoy ante un problema de credenciales, de red o de configuración de cifrado.

Por ejemplo, con una conexión válida la salida esperada sería algo así:

```text
Primera base de datos visible: master
```

Si esto ya falla antes de migrar, yo no seguiría adelante “a ver si el cambio de paquete lo arregla”. Primero estabiliza la línea base. Luego migras. Parece obvio, pero no siempre se hace (y luego llegan las sorpresas con nombre y apellidos).

### Instalar la skill y pedir una migración asistida

Aquí entra la novedad interesante. Microsoft ha añadido `dotnet-sqlclient-upgrade` a las Azure SQL skills y, según el anuncio oficial, la *skill* analiza el repositorio, detecta qué paquete controla de verdad la versión del driver, revisa cambios entre versiones, actualiza referencias, `namespaces`, configuración y registros de factorías, y recompila ejecutando pruebas antes y después ([detalle en el anuncio](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069)).

La instalación publicada por Microsoft es esta:

```bash
npx skills add microsoft/microsoft-sql
```

{{< figure src="/images/2026-12-21-pasate-ya-a-microsoft-data-sqlclient-la-migracion-practica-que-te-ahorra-problem/source-2.png" alt="Captura con varias ventanas de código durante una migración de SqlClient" caption="La skill de Azure SQL está pensada para automatizar el trabajo repetitivo de la migración y dejarte a ti la validación importante. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069)" >}}{{< /figure >}}

A partir de ahí, yo no le pediría al agente un salto a ciegas. Primero le pediría evaluación. Luego migración. En ese orden.

Una petición razonable para la fase de análisis sería:

```text
Evalúa este repositorio para migrarlo de System.Data.SqlClient a Microsoft.Data.SqlClient.
Identifica el paquete que controla la versión efectiva del driver, los cambios de comportamiento relevantes y los archivos que habría que tocar.
No modifiques archivos todavía.
```

Y cuando el informe tenga sentido, entonces sí:

```text
Migra este repositorio de System.Data.SqlClient a Microsoft.Data.SqlClient en una versión soportada para .NET 8.
Actualiza paquetes, namespaces y configuración. Ejecuta build y pruebas antes y después, y resume qué cambios de comportamiento debo validar manualmente.
```

Mi criterio de éxito aquí no es “el agente ha modificado cosas”. Mi criterio es otro:

- El paquete final queda en una línea soportada;
- El proyecto compila;
- La prueba o *smoke test* sigue pasando en el caso correcto;
- El informe destaca los cambios delicados, sobre todo cifrado y autenticación.

### La migración mínima que yo quiero ver en el diff

Aunque uses la *skill*, yo siempre revisaría a mano el cambio esencial. Y aquí hay una trampa importante. La [documentación de instalación de Microsoft.Data.SqlClient](https://learn.microsoft.com/en-us/sql/connect/ado-net/download-microsoft-sqlclient-data-provider?view=sql-server-ver17) explica que, si en un proyecto con .NET 8 o .NET 9 ejecutas simplemente `dotnet add package Microsoft.Data.SqlClient`, NuGet puede resolver `8.0.0` por el asset `netstandard2.0`, pero esa línea moderna requiere .NET 10 para la implementación moderna y puede acabar en `PlatformNotSupportedException` en tiempo de ejecución. Para .NET 8 y .NET 9, Microsoft recomienda fijar `7.1.2`.

Yo haría el cambio de paquete de forma explícita:

```bash
dotnet remove package System.Data.SqlClient
dotnet add package Microsoft.Data.SqlClient --version 7.1.2
```

Y dejaría `Program.cs` así:

```csharp
using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;

var connectionString = Environment.GetEnvironmentVariable("SQLCLIENT_DEMO_CONNECTION")
    ?? throw new InvalidOperationException("Falta la variable SQLCLIENT_DEMO_CONNECTION.");

var connectionStringBuilder = new SqlConnectionStringBuilder(connectionString)
{
    Encrypt = true,
    TrustServerCertificate = false // Mantengo validación real del certificado; no maquillo la migración para que “pase”
};

using var cancellationTokenSource = new CancellationTokenSource(TimeSpan.FromSeconds(20));

await using var connection = new SqlConnection(connectionStringBuilder.ConnectionString);
await connection.OpenAsync(cancellationTokenSource.Token);

const string sql = "SELECT TOP (1) name FROM sys.databases ORDER BY name;";
await using var command = new SqlCommand(sql, connection)
{
    CommandTimeout = 15
};

var result = await command.ExecuteScalarAsync(cancellationTokenSource.Token);

if (result is null || result is DBNull)
{
    throw new InvalidOperationException("La consulta no devolvió ningún nombre de base de datos.");
}

Console.WriteLine($"Primera base de datos visible: {result}");
```

El cambio parece pequeño, pero no lo es. Aquí ya has hecho tres cosas relevantes: has cambiado de proveedor, has fijado una versión soportada para tu runtime y has hecho explícita una política de conexión que no rebaja la seguridad para quedar bien en la demo.

### Verificación real: caso correcto y caso de fallo por cifrado

Ahora viene la parte que, para mí, separa una migración seria de un mero maquillaje de `using`. Voy a ejecutar la misma aplicación con dos cadenas de conexión: una válida y otra diseñada para fallar por validación de certificado.

Primero, un caso correcto con cifrado y validación activados:

```bash
export SQLCLIENT_DEMO_CONNECTION='Server=tcp:demo-sql-prod.database.windows.net,1433;Initial Catalog=AppDb;User ID=app_reader;Password=Str0ngPass!2026;Encrypt=True;TrustServerCertificate=False;Connection Timeout=15;'
dotnet run
```

Si todo está bien, el invariante observable es sencillo: la conexión se abre y la consulta devuelve una base de datos visible para ese usuario.

```text
Primera base de datos visible: AppDb
```

Ahora fuerzo un caso de borde útil. Mantengo `Encrypt=True` y `TrustServerCertificate=False`, pero apunto a un servidor cuyo certificado no puede validarse correctamente desde el cliente. No estoy desactivando seguridad “para que funcione”. Justo lo contrario: quiero verificar que la aplicación falla donde debe fallar.

```bash
export SQLCLIENT_DEMO_CONNECTION='Server=tcp:legacy-sql.local,1433;Initial Catalog=AppDb;User ID=app_reader;Password=Str0ngPass!2026;Encrypt=True;TrustServerCertificate=False;Connection Timeout=15;'
dotnet run
```

La salida exacta puede variar según el entorno, pero lo importante es el tipo de fallo: apertura de conexión interrumpida por un problema de SSL/TLS, cadena de confianza o certificado no válido.

```text
Unhandled exception. Microsoft.Data.SqlClient.SqlException: A connection was successfully established with the server, but then an error occurred during the login process.
Authentication failed because the remote party has closed the transport stream.
```

O un mensaje equivalente que apunte a certificado no confiable. Para mí, esto **no es un fracaso de la migración**. Es una señal de que has dejado de depender de una configuración permisiva que antes te estaba ocultando un problema real. De hecho, el artículo de Microsoft deja claro que la *skill* detecta estas cadenas y no desactiva la validación del certificado solo para dejar el build en verde ([lo explican aquí](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069)). Y sinceramente, menos mal.

{{< figure src="/images/2026-12-21-pasate-ya-a-microsoft-data-sqlclient-la-migracion-practica-que-te-ahorra-problem/body-3.png" alt="Flujo de verificación de la migración con caso correcto y caso de fallo por certificado" caption="Yo no daría por buena la migración hasta verificar tanto la conexión correcta como el fallo esperado cuando el certificado no es confiable." >}}{{< /figure >}}

### Qué revisar además del `using`

En una aplicación real, el cambio rara vez se limita al archivo que abre la conexión. Microsoft menciona varios puntos donde la *skill* suele intervenir: referencias de paquete que controlan la versión efectiva del driver, configuración, cadenas de conexión, registros de `DbProviderFactory` y diferencias de comportamiento acumuladas entre tu versión actual y la versión objetivo ([resumen del proceso](https://techcommunity.microsoft.com/blog/sqlserver/upgrade-to-microsoft-data-sqlclient-without-stopping-feature-work/4582069)).

Aquí yo haría una pausa importante: **no subas de versión “a ojo”**. Las [notas de versión de Microsoft.Data.SqlClient](https://learn.microsoft.com/en-us/sql/connect/ado-net/microsoft-data-sql-client-release-notes?view=sql-server-ver17) recogen cambios que sí pueden afectar a aplicaciones existentes, como el valor por defecto de `MultiSubnetFailover`, el modo en que se computa el tiempo de espera cuando la conexión sale del *pool* o los requisitos de framework de la línea 8.0. Nada de esto suena muy dramático cuando lo lees deprisa; hasta que te toca en producción, claro.

### Mi recomendación práctica de versión

Si me preguntas qué haría yo hoy, mi hoja de ruta sería bastante simple:

- Si la aplicación apunta a .NET 8 o .NET 9 y quieres migrar ya con el menor sobresalto posible, usaría `Microsoft.Data.SqlClient` `7.1.2`, porque la [guía oficial de instalación](https://learn.microsoft.com/en-us/sql/connect/ado-net/download-microsoft-sqlclient-data-provider?view=sql-server-ver17) la marca como la última versión compatible recomendada para esos runtimes.
- Si priorizas una ventana de soporte más larga frente a las novedades recientes, miraría `6.1` LTS según el [ciclo de soporte del driver](https://learn.microsoft.com/en-us/sql/connect/ado-net/sqlclient-driver-support-lifecycle?view=sql-server-ver17).
- Solo daría el salto a `8.0` cuando el proyecto ya esté en .NET 10 o cuando tenga perfectamente medido el impacto de sus cambios.

No hay magia aquí. Hay una decisión de compatibilidad, soporte y riesgo. Y cuanto más explícita sea, mejor.

### Dónde encaja de verdad la IA agente

Más allá del caso concreto de SqlClient, este ejemplo me gusta porque enseña una aplicación sensata de la IA agente en ingeniería. No sustituye el criterio técnico, pero sí te quita trabajo de bajo valor y alta fricción: leer años de *release notes*, rastrear `namespaces`, descubrir qué paquete manda de verdad y cruzar cambios de comportamiento con tu código.

La clave, para mí, está en usarla con límites claros: primero evaluación, luego migración acotada y, por último, validación manual de seguridad, autenticación y conectividad. **Delegar no es desentenderse**. Si el agente te devuelve un diff limpio, el proyecto compila y además te deja una lista concreta de riesgos a verificar, ya te ha ahorrado la parte más ingrata del trabajo sin quitarte el control.

### Conclusión

Yo no retrasaría esta migración salvo que tengas una dependencia muy específica que te lo impida. `System.Data.SqlClient` representa el pasado; `Microsoft.Data.SqlClient` es el proveedor soportado, el que recibe capacidades nuevas y el que te acerca a un modelo de seguridad más serio. Combinado con una línea de versión soportada, una verificación explícita del cifrado y una migración asistida por la *skill* de Azure SQL, me parece hoy el camino más pragmático.

Si tu aplicación conecta “demasiado fácilmente”, sospecha. Muchas veces la migración no destapa un problema nuevo: **destapa uno antiguo que ya tenías y que por fin estás corrigiendo**.
