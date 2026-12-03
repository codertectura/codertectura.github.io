---
title: 'Azure Cosmos DB con Aspire: del emulador al AppHost (parte 2)'
date: '2026-11-02T10:51:45.8644598+01:00'
draft: true
slug: azure-cosmos-db-con-aspire-del-emulador-al-apphost
description: 'Continúo el ejemplo de Cosmos DB Emulator con Aspire, una API en C# y .NET 10 y pruebas de escritura, lectura y concurrencia con ETag.'
categories:
  - Azure
  - .NET
  - Arquitectura de Software
tags:
  - Azure Cosmos DB
  - Aspire
  - .NET
  - CSharp
  - Docker
  - Pruebas de integración
image: ''
images: []
comments: true
ai:
  assisted: true
  article_type: technical
  model: 'GitHub Copilot'
  generated_at: '2026-11-02T10:51:45.8644598+01:00'
  reviewed_by: ''
  review_status: pending
  disclosure: 'Borrador asistido por IA; pendiente de revisión humana.'
  sources:
    - url: https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-host/
      title: 'Set up Azure Cosmos DB in the AppHost'
    - url: https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-connect/
      title: 'Connect to Azure Cosmos DB'
    - url: https://aspire.dev/whats-new/aspire-13-6/
      title: 'What is new in Aspire 13.6'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux
      title: 'Linux-based emulator - vNext'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-dotnet-get-started
      title: 'Get started using .NET with Azure Cosmos DB'
    - url: https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions
      title: 'CosmosClientOptions.UseSystemTextJsonSerializerWithOptions'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency
      title: 'Database transactions and optimistic concurrency control'
    - url: https://aspire.dev/testing/write-your-first-test/
      title: 'Write your first Aspire test'
---

Después de publicar [la primera parte sobre Azure Cosmos DB Emulator, desarrollo local y CI]({{< relref "posts/2026-10-26-azure-cosmos-db-emulator-el-camino-mas-sensato-de-local-a-ci.md" >}}), mi compañero Sergio Parra Guerra me sugirió mirar Cosmos DB a través de Aspire. La propuesta tiene sentido: si ya estoy levantando una API y su base de datos juntas, ¿por qué seguir repartiendo puertos, cadenas de conexión y esperas entre comandos y fixtures?

No lo veo como una elección entre Aspire y el emulador. **Aspire puede coordinar el emulador**, mientras mi aplicación sigue utilizando el SDK de Cosmos DB. Mantengo el caso de los pedidos de la primera entrega: partición por cliente, lectura puntual y rechazo de una actualización con un ETag antiguo. Lo que cambia es quién prepara el entorno.

Voy a dejar aquí la solución completa en C# y .NET 10, incluidas las pruebas. No necesitas archivos de otro repositorio para reconstruirla. Eso sí: he validado la compilación y dos pruebas sin Docker; no he podido ejecutar el emulador en esta máquina. Al final detallo esa limitación para que no confundas un ejemplo compilado con una integración comprobada de extremo a extremo.

<!-- more -->

## Qué aporta Aspire y qué sigue siendo responsabilidad del SDK

La [integración de hosting de Cosmos DB](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-host/) permite declarar la cuenta, la base de datos y el contenedor desde el AppHost. Para desarrollo local, `RunAsEmulator` configura el recurso como contenedor. Con `WithReference` suministro la conexión al proyecto consumidor; con `WaitFor` expreso su dependencia de disponibilidad.

Por separado, la [integración cliente para .NET](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-connect/) registra el `CosmosClient` en inyección de dependencias y añade comprobaciones de salud e instrumentación. No sustituye sus operaciones por una API distinta de persistencia.

| Pieza | Responsabilidad en este ejemplo |
| --- | --- |
| AppHost | Arrancar recursos, declarar el esquema y suministrar la conexión |
| Emulador vNext | Atender las operaciones locales de Cosmos DB for NoSQL |
| API | Validar pedidos, leer y escribir con el SDK y gestionar el ETag |
| Pruebas | Comprobar el contrato y, con Docker, el recorrido HTTP y la persistencia |

Para un único test del SDK, un contenedor arrancado directamente puede bastarte. Yo encuentro más valor en Aspire cuando quiero ejecutar y probar la aplicación con sus dependencias, inspeccionar los recursos juntos y evitar que el código de pruebas mantenga una segunda definición del entorno. No necesito introducir otra capa de repositorios para conseguirlo.

Hay además un cambio de versión importante: las [novedades de Aspire 13.6](https://aspire.dev/whats-new/aspire-13-6/) explican que `RunAsEmulator` selecciona ahora **vNext**, no el emulador clásico. `RunAsPreviewEmulator` queda como alias obsoleto; para conservar explícitamente el clásico existe `RunAsClassicEmulator`. Este artículo utiliza Aspire **13.6.4** y la opción vNext.

## Una corrección necesaria respecto a la primera parte

En la primera entrega mostré una conexión .NET con HTTP y una clave vacía. **Ese no es el patrón que debes trasladar a este ejemplo**: la [documentación vigente del emulador Linux](https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux) indica que el SDK de .NET necesita HTTPS, aunque vNext arranque con HTTP por defecto cuando lo ejecutas directamente.

Tampoco deduzco de «el emulador no aplica autenticación» que cualquier constructor acepte una clave vacía. Los SDK y las herramientas pueden seguir necesitando una clave en su configuración. Aquí dejo que Aspire genere e inyecte la conexión del emulador, sin escribirla a mano.

En esta versión, Aspire gestiona la configuración del certificado y el protocolo HTTPS del recurso. La integración cliente reconoce la conexión del emulador y selecciona `Gateway` y `LimitToEndpoint`. No desactivo la validación TLS, no añado supuestas llamadas a `WithGatewayMode` ni fuerzo Gateway para todos los entornos. La confianza en el certificado sigue siendo un requisito real de tu máquina.

## Preparar una solución desde cero

Necesitas .NET SDK **10.0.403**, acceso a NuGet y Docker Desktop operativo con **contenedores Linux**. Para ejecutar la aplicación también debes tener un certificado de desarrollo válido y de confianza. No necesitas una suscripción de Azure para este recorrido local ni instalar plantillas de Aspire: parto de las genéricas y especifico sus dependencias.

Estos comandos son para **PowerShell**, desde la carpeta donde quieras crear la solución. Utiliza una carpeta nueva; las instrucciones siguientes reemplazan archivos de las plantillas, no de una aplicación existente.

```powershell
New-Item -ItemType Directory -Path ./CosmosDemo -ErrorAction Stop
Set-Location ./CosmosDemo

dotnet new sln --name CosmosDemo --format slnx
dotnet new web --name CosmosDemo.Api --framework net10.0 --no-restore
dotnet new console --name CosmosDemo.AppHost --framework net10.0 --no-restore
dotnet new xunit --name CosmosDemo.Tests --framework net10.0 --no-restore

Remove-Item ./CosmosDemo.Api/Properties/launchSettings.json -ErrorAction SilentlyContinue
Remove-Item ./CosmosDemo.Tests/UnitTest1.cs -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path ./CosmosDemo.AppHost/Properties -Force
```

Quito el perfil generado de la API para que no compita con el endpoint HTTP declarado en el AppHost, y retiro el test vacío. Todos los bloques siguientes indican su ruta **relativa a `CosmosDemo`**. Sustituye íntegramente el contenido de los archivos existentes y crea los que todavía no existan.

En la raíz, crea `global.json` para seleccionar la misma familia de SDK validada:

```json
{
  "sdk": {
    "version": "10.0.403",
    "rollForward": "latestPatch",
    "allowPrerelease": false
  }
}
```

`latestPatch` permite una revisión posterior de esa banda; no es un bloqueo absoluto de cada bit del entorno. Estas son las versiones concretas de los paquetes que he compilado:

| Dependencia | Versión |
| --- | --- |
| SDK y paquetes de Aspire | 13.6.4 |
| Microsoft.Azure.Cosmos | 3.63.3 |
| Newtonsoft.Json | 13.0.4 |
| Aspire.Hosting.Testing | 13.6.4 |
| xunit | 2.9.3 |
| xunit.runner.visualstudio | 4.0.1 |
| Microsoft.NET.Test.Sdk | 18.11.0 |

## Definir los tres proyectos

En `CosmosDemo.Api/CosmosDemo.Api.csproj`, mantengo el SDK web y las dependencias del cliente. Incluyo `Newtonsoft.Json` porque la [guía de inicio del SDK de Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-dotnet-get-started) exige esa referencia, incluso aunque seleccione System.Text.Json para mis documentos.

```xml
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Aspire.Microsoft.Azure.Cosmos" Version="13.6.4" />
    <PackageReference Include="Microsoft.Azure.Cosmos" Version="3.63.3" />
    <PackageReference Include="Newtonsoft.Json" Version="13.0.4" />
  </ItemGroup>
</Project>
```

En `CosmosDemo.AppHost/CosmosDemo.AppHost.csproj`, habilito el SDK de AppHost y referencio la API. `AspireUseCliBundle` permite utilizar el arranque con `dotnet run` del ejemplo.

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <Sdk Name="Aspire.AppHost.Sdk" Version="13.6.4" />
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
    <IsAspireHost>true</IsAspireHost>
    <AspireUseCliBundle>true</AspireUseCliBundle>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Aspire.Hosting.AppHost" Version="13.6.4" />
    <PackageReference Include="Aspire.Hosting.Azure.CosmosDB" Version="13.6.4" />
    <PackageReference Include="Microsoft.Azure.Cosmos" Version="3.63.3" />
    <PackageReference Include="Newtonsoft.Json" Version="13.0.4" />
    <ProjectReference Include="../CosmosDemo.Api/CosmosDemo.Api.csproj" />
  </ItemGroup>
</Project>
```

En `CosmosDemo.Tests/CosmosDemo.Tests.csproj`, dejo explícitas las referencias al AppHost y a la API, cuyo modelo `Order` reutilizo. Uso xUnit **v2**: el número del adaptador de Visual Studio no obliga a convertir las pruebas a xUnit v3.

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
    <IsPackable>false</IsPackable>
    <IsTestProject>true</IsTestProject>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Aspire.Hosting.Testing" Version="13.6.4" />
    <PackageReference Include="Microsoft.NET.Test.Sdk" Version="18.11.0" />
    <PackageReference Include="xunit" Version="2.9.3" />
    <PackageReference Include="xunit.runner.visualstudio" Version="4.0.1" PrivateAssets="all" />
    <ProjectReference Include="../CosmosDemo.AppHost/CosmosDemo.AppHost.csproj" />
    <ProjectReference Include="../CosmosDemo.Api/CosmosDemo.Api.csproj" />
  </ItemGroup>
</Project>
```

Estas definiciones son completas; no hay paquetes pendientes de añadir con una versión implícita.

## Un AppHost para coordinar API, esquema y emulador

Sustituye `CosmosDemo.AppHost/Program.cs` por este código:

```csharp
var builder = DistributedApplication.CreateBuilder(args);

var cosmos = builder.AddAzureCosmosDB("cosmos")
    .RunAsEmulator(emulator => emulator.WithDataExplorer());

var database = cosmos.AddCosmosDatabase("shop");
database.AddContainer("orders", "/customerId");

builder.AddProject<Projects.CosmosDemo_Api>("api")
    .WithHttpEndpoint(targetPort: 8080)
    .WithHttpHealthCheck("/health")
    .WithReference(cosmos)
    .WaitFor(cosmos);

builder.Build().Run();
```

El nombre **`cosmos` debe coincidir** con el que consumiré en `AddAzureCosmosClient`. Referencio la cuenta, no un recurso hijo con otro nombre. En 13.6.4, la integración de hosting prepara las bases y contenedores declarados durante la inicialización del recurso; `WaitFor(cosmos)` condiciona el arranque de la API a su disponibilidad. No añado un segundo aprovisionador dentro de cada endpoint.

Creo también `CosmosDemo.AppHost/Properties/launchSettings.json`. Este perfil fija los puertos del dashboard y de sus servicios, no los puertos publicados del emulador:

```json
{
  "$schema": "https://json.schemastore.org/launchsettings.json",
  "profiles": {
    "https": {
      "commandName": "Project",
      "dotnetRunMessages": true,
      "launchBrowser": false,
      "applicationUrl": "https://localhost:17000;http://localhost:15000",
      "environmentVariables": {
        "ASPNETCORE_ENVIRONMENT": "Development",
        "DOTNET_ENVIRONMENT": "Development",
        "ASPIRE_DASHBOARD_OTLP_ENDPOINT_URL": "https://localhost:21000",
        "ASPIRE_RESOURCE_SERVICE_ENDPOINT_URL": "https://localhost:22000"
      }
    }
  }
}
```

Si esos puertos están ocupados, ajusta el perfil. El gateway del emulador utiliza HTTPS en su puerto interno `8081`, la disponibilidad se comprueba por HTTP en `8080` y Data Explorer tiene su endpoint en `1234`. Aspire asigna dinámicamente sus puertos de acceso desde el host: no asumas que la conexión estará en `localhost:8081` ni que la API estará en el puerto externo `8080`.

## La API sigue hablando con Cosmos DB

Sustituye `CosmosDemo.Api/Program.cs` por el código completo siguiente:

```csharp
using System.Net;
using System.Text.Json;
using Microsoft.AspNetCore.Diagnostics.HealthChecks;
using Microsoft.Azure.Cosmos;

var builder = WebApplication.CreateBuilder(args);

builder.AddAzureCosmosClient("cosmos", configureClientOptions: options =>
{
    options.UseSystemTextJsonSerializerWithOptions = new JsonSerializerOptions(JsonSerializerDefaults.Web);
});

builder.Services.AddSingleton<Container>(services =>
    services.GetRequiredService<CosmosClient>().GetContainer("shop", "orders"));

var app = builder.Build();

app.Use(async (context, next) =>
{
    try
    {
        await next(context);
    }
    catch (CosmosException exception) when (exception.StatusCode is
        HttpStatusCode.NotFound or HttpStatusCode.Conflict or HttpStatusCode.PreconditionFailed)
    {
        context.Response.StatusCode = (int)exception.StatusCode;
    }
});

app.MapHealthChecks("/health");
app.MapHealthChecks("/alive", new HealthCheckOptions { Predicate = _ => false });

app.MapPost("/orders", async Task<IResult> (
    Order order, Container container, HttpContext context, CancellationToken cancellationToken) =>
{
    if (string.IsNullOrWhiteSpace(order.Id) || string.IsNullOrWhiteSpace(order.CustomerId)
        || string.IsNullOrWhiteSpace(order.Status) || order.Total < 0)
    {
        return Results.BadRequest();
    }

    var response = await container.CreateItemAsync(
        order, new PartitionKey(order.CustomerId), cancellationToken: cancellationToken);

    context.Response.Headers.ETag = response.ETag;
    var location = $"/customers/{Uri.EscapeDataString(order.CustomerId)}/orders/{Uri.EscapeDataString(order.Id)}";
    return Results.Created(location, response.Resource);
});

app.MapGet("/customers/{customerId}/orders/{id}", async Task<IResult> (
    string customerId, string id, Container container, HttpContext context,
    CancellationToken cancellationToken) =>
{
    var response = await container.ReadItemAsync<Order>(
        id, new PartitionKey(customerId), cancellationToken: cancellationToken);

    context.Response.Headers.ETag = response.ETag;
    return Results.Ok(response.Resource);
});

app.MapPut("/customers/{customerId}/orders/{id}", async Task<IResult> (
    string customerId, string id, Order order, Container container, HttpContext context,
    CancellationToken cancellationToken) =>
{
    if (order.Id != id || order.CustomerId != customerId
        || string.IsNullOrWhiteSpace(order.Status) || order.Total < 0)
    {
        return Results.BadRequest();
    }

    var etag = context.Request.Headers.IfMatch.ToString();
    if (string.IsNullOrWhiteSpace(etag))
    {
        return Results.StatusCode(StatusCodes.Status428PreconditionRequired);
    }

    var response = await container.ReplaceItemAsync(
        order, id, new PartitionKey(customerId),
        new ItemRequestOptions { IfMatchEtag = etag }, cancellationToken);

    context.Response.Headers.ETag = response.ETag;
    return Results.Ok(response.Resource);
});

app.Run();

public sealed record Order(string Id, string CustomerId, string Status, decimal Total);
```

Hay tres detalles que yo no dejaría implícitos. Primero, `AddAzureCosmosClient` registra un **`CosmosClient` singleton**, no un `Container`. Por eso registro este último desde el mismo cliente. `GetContainer` obtiene un identificador de acceso; no crea nada en el servidor. El esquema lo declara el AppHost.

Segundo, [configurar System.Text.Json en el SDK](https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions) no equivale a configurar el JSON de ASP.NET Core. `JsonSerializerDefaults.Web` convierte `Id` en `id` y `CustomerId` en `customerId`, exactamente la ruta que he declarado como clave de partición. En Aspire 13.6.4, `configureClientOptions` recibe **un parámetro**, `CosmosClientOptions`; no el delegado de dos argumentos que puedes encontrar en ejemplos de otras revisiones.

Tercero, conservo la semántica de Cosmos: leo por `id` **y** clave de partición, devuelvo el ETag y exijo `If-Match` al reemplazar. La [documentación de concurrencia optimista](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency) explica el rechazo con HTTP `412` cuando el ETag ya no es vigente. Si no envías cabecera, mi API responde `428`. Debes devolver el ETag concreto, incluidas sus comillas; `*` no comprueba que sigas actualizando la versión que leíste.

Esta es una demostración de persistencia, no una API pública terminada: no incorpora autenticación de usuarios, un analizador completo de peticiones HTTP condicionales ni tratamiento exhaustivo de errores de Cosmos. Traduzco únicamente `404`, `409` y `412` para hacer observable el caso principal.

## Arrancar y observar sin confundir señales

Una vez escritos los archivos, ejecuta en **PowerShell, desde la raíz `CosmosDemo`**, estos comandos para registrar los proyectos y compilar:

```powershell
dotnet sln CosmosDemo.slnx add ./CosmosDemo.Api/CosmosDemo.Api.csproj ./CosmosDemo.AppHost/CosmosDemo.AppHost.csproj ./CosmosDemo.Tests/CosmosDemo.Tests.csproj
dotnet build ./CosmosDemo.Tests/CosmosDemo.Tests.csproj --nologo
```

Para el arranque local, comprueba primero que `docker info` muestra el motor Linux operativo. Comprueba también el certificado; el último comando puede pedirte confirmación para modificar la confianza de tu equipo:

```powershell
docker info
dotnet dev-certs https --check
dotnet dev-certs https --trust
dotnet run --project ./CosmosDemo.AppHost/CosmosDemo.AppHost.csproj --launch-profile https
```

Abre la URL de acceso al dashboard que indique el arranque, con su mecanismo de autenticación. Desde sus recursos puedes localizar la API y Data Explorer. Para detener la ejecución interactiva, utiliza `Ctrl+C` en esa terminal. No arranques manualmente otro emulador para esta solución: el AppHost ya es responsable de hacerlo.

`/alive` solo indica que responde el proceso. `/health` incluye la comprobación de accesibilidad de la cuenta registrada por el cliente; **ninguno demuestra una escritura y lectura correctas de un pedido**. Esa comprobación corresponde al test de integración.

Las novedades de Aspire 13.6 también describen telemetría propia del emulador hacia el dashboard. No la confundo con trazabilidad distribuida completa de la API: esta solución mínima omite `ServiceDefaults` y no configura toda la canalización OpenTelemetry y su exportador OTLP para la aplicación. Tener configurado un endpoint del dashboard no basta para exportar automáticamente cada petición ASP.NET y correlacionarla con Cosmos.

## Probar el contrato y el recorrido real

La [guía de pruebas de Aspire](https://aspire.dev/testing/write-your-first-test/) utiliza `DistributedApplicationTestingBuilder` para construir y arrancar la aplicación bajo prueba. Me interesa reutilizar el AppHost y descubrir sus endpoints, en lugar de fabricar cadenas de conexión dentro del test.

Crea `CosmosDemo.Tests/SampleTests.cs` con estas tres pruebas. Las dos primeras no arrancan recursos: verifican el JSON y el modelo del AppHost. La tercera sí necesita Docker y comprueba creación, lectura, actualización válida, rechazo del ETag antiguo y lectura final.

```csharp
using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Aspire.Hosting.ApplicationModel;
using Aspire.Hosting.Azure;
using Aspire.Hosting.Testing;
using Xunit;

public sealed class ContractTests
{
    [Fact]
    public void OrderJsonMatchesThePartitionKey()
    {
        var order = new Order("order-1001", "cust-42", "Pending", 149.95m);
        var options = new JsonSerializerOptions(JsonSerializerDefaults.Web);
        var json = JsonSerializer.Serialize(order, options);
        using var document = JsonDocument.Parse(json);

        Assert.Equal("order-1001", document.RootElement.GetProperty("id").GetString());
        Assert.Equal("cust-42", document.RootElement.GetProperty("customerId").GetString());
        Assert.False(document.RootElement.TryGetProperty("CustomerId", out _));
        Assert.Equal(order, JsonSerializer.Deserialize<Order>(json, options));
    }

    [Fact]
    public async Task AppHostModelsVNextAndThePartitionedContainer()
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(30));
        var builder = await DistributedApplicationTestingBuilder
            .CreateAsync<Projects.CosmosDemo_AppHost>(timeout.Token);

        var cosmos = builder.Resources.Single(resource => resource.Name == "cosmos");
        var image = Assert.Single(cosmos.Annotations.OfType<ContainerImageAnnotation>());
        var container = Assert.Single(builder.Resources.OfType<AzureCosmosDBContainerResource>());

        Assert.Equal("vnext-latest", image.Tag);
        Assert.Equal("orders", container.ContainerName);
        Assert.Equal("/customerId", container.PartitionKeyPath);

        await using var app = await builder.BuildAsync(timeout.Token);
    }
}

public sealed class IntegrationTests
{
    [Fact]
    [Trait("Category", "Integration")]
    public async Task CreateReadAndRejectAStaleEtag()
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(3));
        var cancellationToken = timeout.Token;
        var builder = await DistributedApplicationTestingBuilder
            .CreateAsync<Projects.CosmosDemo_AppHost>(cancellationToken);

        await using var app = await builder.BuildAsync(cancellationToken);
        await app.StartAsync(cancellationToken);
        await app.ResourceNotifications.WaitForResourceHealthyAsync("api", cancellationToken);

        using var client = app.CreateHttpClient("api", "http");
        var order = new Order($"order-{Guid.NewGuid():N}", "cust-42", "Pending", 149.95m);
        using var created = await client.PostAsJsonAsync("/orders", order, cancellationToken);
        Assert.Equal(HttpStatusCode.Created, created.StatusCode);
        Assert.NotNull(created.Headers.ETag);
        var location = Assert.IsType<Uri>(created.Headers.Location);

        using var read = await client.GetAsync(location, cancellationToken);
        Assert.Equal(HttpStatusCode.OK, read.StatusCode);
        Assert.Equal(order, await read.Content.ReadFromJsonAsync<Order>(cancellationToken));
        var etag = Assert.IsType<System.Net.Http.Headers.EntityTagHeaderValue>(read.Headers.ETag);

        using var update = new HttpRequestMessage(HttpMethod.Put, location)
        {
            Content = JsonContent.Create(order with { Status = "Confirmed" })
        };
        update.Headers.IfMatch.Add(etag);
        using var updated = await client.SendAsync(update, cancellationToken);
        Assert.Equal(HttpStatusCode.OK, updated.StatusCode);
        Assert.NotEqual(etag, updated.Headers.ETag);

        using var staleUpdate = new HttpRequestMessage(HttpMethod.Put, location)
        {
            Content = JsonContent.Create(order with { Status = "Cancelled" })
        };
        staleUpdate.Headers.IfMatch.Add(etag);
        using var rejected = await client.SendAsync(staleUpdate, cancellationToken);
        Assert.Equal(HttpStatusCode.PreconditionFailed, rejected.StatusCode);

        using var finalRead = await client.GetAsync(location, cancellationToken);
        Assert.Equal(HttpStatusCode.OK, finalRead.StatusCode);
        var persisted = await finalRead.Content.ReadFromJsonAsync<Order>(cancellationToken);
        Assert.NotNull(persisted);
        Assert.Equal("Confirmed", persisted.Status);
    }
}
```

El identificador único evita colisiones entre pedidos de ejecuciones distintas. El límite de tres minutos permite fallar de forma acotada y `await using` dispone la aplicación al terminar. No mezclo las firmas de ciclo de vida de xUnit v2 y v3: aquí las pruebas asíncronas devuelven `Task` y no necesitan fixture compartido.

Para ejecutar solo las dos pruebas sin contenedores, utiliza **PowerShell desde `CosmosDemo`**:

```powershell
dotnet test ./CosmosDemo.Tests/CosmosDemo.Tests.csproj --filter 'Category!=Integration' --nologo
```

Con Docker Linux y la confianza TLS preparados, ejecuta la integración por separado, sin mantener otro AppHost de esta misma solución arrancado:

```powershell
dotnet test ./CosmosDemo.Tests/CosmosDemo.Tests.csproj --filter 'Category=Integration' --nologo
```

La lectura final es deliberada: un `412` aislado no demuestra que permanezca el estado correcto. Quiero comprobar que el pedido sigue confirmado y que la petición rechazada no lo ha cancelado. No incluyo una salida verde ficticia de este test: su ejecución real sigue pendiente.

## Aislamiento, volúmenes y traslado a CI

En el AppHost no he añadido `WithDataVolume` ni un ciclo de vida persistente. Mi objetivo es disponer de recursos nuevos para las ejecuciones de integración. Aun así, un identificador aleatorio solo evita colisiones: no equivale a aislar completamente dos suites que compartan contenedor. Si amplías el ejemplo con varias pruebas y un host compartido, tendrás que decidir cómo separar sus datos y limpiarlos.

Para explorar manualmente quizá prefieras conservar pedidos entre arranques. La integración admite volúmenes de datos, pero **persistencia y reutilización del contenedor son decisiones distintas**. No las activaría sin más en CI; un volumen reutilizado puede conservar documentos y ocultar errores de inicialización. Tampoco daría por compatibles los datos del emulador clásico con vNext.

En un pipeline que ejecute el proceso .NET sobre el runner, mantendría las mismas dos puertas: pruebas de contrato y, después, integración con un motor de contenedores Linux accesible. Evitaría arrancar además Cosmos como servicio independiente del job: el test ya inicia su AppHost. El runner necesita recursos suficientes, acceso a las imágenes y una preparación explícita de certificados adecuada a su sistema operativo. No doy por resuelta esa confianza porque funcione en el portátil, ni presento aquí un workflow de CI no ejecutado.

Hay otra diferencia entre repetible y completamente reproducible: **`vnext-latest` es una etiqueta mutable**. Fijar NuGet y el SDK no congela el contenido de la imagen. Antes de convertirlo en una puerta de entrega, validaría una imagen concreta, registraría su digest y lo fijaría mediante la configuración de imagen del entorno. La prueba de modelo verifica la etiqueta elegida, no el digest descargado ni su comportamiento.

## Lo que todavía debo contrastar en Azure

La ausencia de autenticación en vNext no se convierte en seguridad por utilizar HTTPS. Mantendría el emulador en un entorno de confianza y sin exponerlo a redes no fiables. Para producción, necesito comprobar identidad administrada, roles de datos de Cosmos DB, conectividad y políticas de red contra una cuenta real. Un test local que acepta una conexión no valida Microsoft Entra ID ni RBAC.

También comprobaría en Azure los índices que necesita mi aplicación, distribución global, consistencia y comportamiento bajo carga. No usaría el emulador para presupuestar RU ni extrapolar latencias o rendimiento. La documentación mantiene límites específicos del SDK .NET para ejecución masiva; por eso este ejemplo no activa bulk, aunque alguna tabla general de funcionalidades pueda sugerir más soporte.

Y no hay un despliegue automático escondido en estos pasos. `RunAsEmulator` describe el recorrido local de este AppHost. Elegir infraestructura real, identidades, secretos, capacidad y destino de publicación requiere una configuración y una validación propias; quitar una llamada al emulador no constituye por sí solo un plan de producción.

## Qué he validado y qué sigue pendiente

He contrastado las APIs con los paquetes indicados y he compilado los tres proyectos con .NET SDK **10.0.403**. Las dos pruebas sin Docker han pasado, también después de reconstruir la solución desde plantillas nuevas. El código de la prueba de integración compila, pero **no se ha ejecutado**.

El impedimento concreto fue la falta del canal del motor Linux de Docker Desktop. Había un certificado localhost válido, pero no quedó verificada su confianza. Por tanto, siguen pendientes el arranque del contenedor, el handshake TLS, la preparación efectiva del esquema, las esperas de disponibilidad y el recorrido real de escritura, lectura y ETag. La prueba JSON valida la política de nombres del modelo, no una petición del SDK por la red.

Mi conclusión tras la sugerencia de Sergio es que Aspire encaja como siguiente paso cuando quiero tratar la API y Cosmos como un entorno de desarrollo conjunto. No cambia lo que debo demostrar sobre los datos; me permite declarar una sola vez cómo preparar sus dependencias. Para mí, esa es la mejora interesante respecto a la primera parte: menos configuración duplicada y una prueba de integración que sigue mirando al estado persistido, no solo a un recurso en verde.

## Referencias comentadas

Estas ocho fuentes oficiales sustentan el ejemplo y te permiten ampliar cada decisión. Las he consultado para esta segunda parte; las versiones del código quedan indicadas arriba porque la documentación puede evolucionar.

- [Integración de Cosmos DB en el AppHost](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-host/): APIs de hosting, recursos padre e hijo, Data Explorer y opciones del emulador. Es la referencia para entender qué declara el AppHost.
- [Conectar una aplicación a Cosmos DB con Aspire](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-connect/): correspondencia de nombres, inyección del cliente, configuración y comprobaciones de salud. Complementa el hosting desde el lado consumidor.
- [Novedades y cambios incompatibles de Aspire 13.6](https://aspire.dev/whats-new/aspire-13-6/): cambio a vNext, alternativa clásica, alias obsoleto y telemetría del emulador. Conviene leerlo antes de reutilizar un AppHost anterior.
- [Emulador Linux vNext de Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux): HTTPS para .NET, autenticación no aplicada, puertos, persistencia y límites de funcionalidades. Marca hasta dónde es legítimo extrapolar una prueba local.
- [Primeros pasos con el SDK .NET de Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-dotnet-get-started): dependencias, incluido Newtonsoft.Json, modelo de recursos y alternativas de identidad para una cuenta real.
- [Opciones System.Text.Json del cliente Cosmos](https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions): propiedad que selecciona el serializador del SDK. Ayuda a separar el contrato HTTP del contrato almacenado.
- [Transacciones y concurrencia optimista en Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency): relación entre `_etag`, `If-Match` y el rechazo `412`; fundamento del test que evita actualizaciones perdidas.
- [Escribir la primera prueba con Aspire](https://aspire.dev/testing/write-your-first-test/): ciclo de vida del host de pruebas, descubrimiento de endpoints y espera de salud, con ejemplos para xUnit y otros frameworks.
