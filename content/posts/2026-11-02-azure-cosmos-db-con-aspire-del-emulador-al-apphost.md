---
title: 'Azure Cosmos DB con Aspire: del emulador al AppHost (parte 2)'
date: '2026-11-02T10:51:45.8644598+01:00'
draft: false
slug: azure-cosmos-db-con-aspire-del-emulador-al-apphost
description: 'Continúo el ejemplo de Cosmos DB Emulator con Aspire 17, una API en C# y .NET 10 y pruebas de escritura, lectura, consultas por partición y concurrencia con ETag.'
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
image: /images/2026-11-02-azure-cosmos-db-con-aspire-del-emulador-al-apphost/cover.png
images: []
comments: true
ai:
  assisted: true
  article_type: technical
  model: 'GitHub Copilot; Claude Opus 5.5'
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
    - url: https://aspire.dev/whats-new/aspire-17/
      title: 'What is new in Aspire 17.0'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux
      title: 'Linux-based emulator - vNext'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-dotnet-get-started
      title: 'Get started using .NET with Azure Cosmos DB'
    - url: https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions
      title: 'CosmosClientOptions.UseSystemTextJsonSerializerWithOptions'
    - url: https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency
      title: 'Database transactions and optimistic concurrency control'
    - url: https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis?view=aspnetcore-10.0#validation-support-in-minimal-apis
      title: 'Minimal APIs quick reference: validation support'
    - url: https://aspire.dev/testing/write-your-first-test/
      title: 'Write your first Aspire test'
---

Después de publicar [la primera parte sobre Azure Cosmos DB Emulator, desarrollo local y CI]({{< relref "posts/2026-10-26-azure-cosmos-db-emulator-el-camino-mas-sensato-de-local-a-ci.md" >}}), mi compañero [Sergio Parra Guerra](https://www.linkedin.com/in/sergio-parra-guerra/) me sugirió mirar Cosmos DB a través de Aspire. La propuesta tiene sentido: si ya estoy levantando una API y su base de datos juntas, ¿por qué seguir repartiendo puertos, cadenas de conexión y esperas entre comandos y fixtures?

No lo veo como una elección entre Aspire y el emulador. **Aspire puede coordinar el emulador**, mientras mi aplicación sigue utilizando el SDK de Cosmos DB. Mantengo el caso de los pedidos de la primera entrega: partición por cliente, lectura puntual y rechazo de una actualización con un ETag antiguo. Lo que cambia es quién prepara el entorno.

Voy a dejar aquí la solución completa en C# y .NET 10, incluidas las pruebas. No necesitas archivos de otro repositorio para reconstruirla. Eso sí: he compilado todo sin avisos y he verificado el comportamiento HTTP que no depende de Cosmos, pero no he podido ejecutar el emulador en esta máquina. Al final detallo esa limitación para que no confundas un ejemplo compilado con una integración comprobada de extremo a extremo.

<!-- more -->

## Qué aporta Aspire y qué sigue siendo responsabilidad del SDK

La [integración de hosting de Cosmos DB](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-host/) permite declarar la cuenta, la base de datos y el contenedor desde el AppHost. Para desarrollo local, `RunAsEmulator` configura el recurso como contenedor. Con `WithReference` suministro la conexión al proyecto consumidor; con `WaitFor` expreso su dependencia de disponibilidad.

Por separado, la [integración cliente para .NET](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-connect/) registra el `CosmosClient` en inyección de dependencias y añade comprobaciones de salud e instrumentación. No sustituye sus operaciones por una API distinta de persistencia.

| Pieza | Responsabilidad en este ejemplo |
| --- | --- |
| AppHost | Arrancar recursos, declarar el esquema y suministrar la conexión |
| Emulador vNext | Atender las operaciones locales de Cosmos DB for NoSQL |
| API | Validar pedidos, leer, consultar y escribir con el SDK y gestionar el ETag |
| Pruebas | Comprobar el contrato y, con Docker, el recorrido HTTP y la persistencia |

Para un único test del SDK, un contenedor arrancado directamente puede bastarte. Yo encuentro más valor en Aspire cuando quiero ejecutar y probar la aplicación con sus dependencias, inspeccionar los recursos juntos y evitar que el código de pruebas mantenga una segunda definición del entorno. No necesito introducir otra capa de repositorios para conseguirlo.

Hay además un cambio de versión importante: las [novedades de Aspire 13.6](https://aspire.dev/whats-new/aspire-13-6/) explican que `RunAsEmulator` selecciona ahora **vNext**, no el emulador clásico. `RunAsPreviewEmulator` queda como alias obsoleto; para conservar explícitamente el clásico existe `RunAsClassicEmulator`.

Este artículo utiliza Aspire **17.0.2**, que mantiene ese comportamiento: la prueba de modelo que verás más abajo comprueba que el emulador sigue siendo vNext. Lo que sí cambia en 17 es la forma del AppHost y la firma de la configuración del cliente Cosmos. Te señalo cada cambio en su sitio y los resumo al final para quien venga de 13.6.

## Una corrección necesaria respecto a la primera parte

En la primera entrega mostré una conexión .NET con HTTP y una clave vacía. **Ese no es el patrón que debes trasladar a este ejemplo**: la [documentación vigente del emulador Linux](https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux) indica que el SDK de .NET necesita HTTPS, aunque vNext arranque con HTTP por defecto cuando lo ejecutas directamente.

Tampoco deduzco de «el emulador no aplica autenticación» que cualquier constructor acepte una clave vacía. Los SDK y las herramientas pueden seguir necesitando una clave en su configuración. Aquí dejo que Aspire genere e inyecte la conexión del emulador, sin escribirla a mano.

En esta versión, Aspire gestiona la configuración del certificado y el protocolo HTTPS del recurso. La integración cliente reconoce la conexión del emulador y selecciona `Gateway` y `LimitToEndpoint`. No desactivo la validación TLS, no añado supuestas llamadas a `WithGatewayMode` ni fuerzo Gateway para todos los entornos. La confianza en el certificado sigue siendo un requisito real de tu máquina.

## Preparar una solución desde cero

Necesitas .NET SDK **10.0.403** o una revisión posterior de esa banda, acceso a NuGet y Docker Desktop operativo con **contenedores Linux**. Aspire 17 exige .NET 10 como mínimo, así que este es también el suelo del ejemplo. Para ejecutar la aplicación también debes tener un certificado de desarrollo válido y de confianza. No necesitas una suscripción de Azure para este recorrido local ni instalar plantillas de Aspire: parto de las genéricas y especifico sus dependencias.

Lo que sí necesitas es el **CLI de Aspire 17.0.2**. En Aspire 17, un AppHost en C# requiere el bundle del CLI: sin él la compilación falla con `ASPIRE013`, y ese error no se puede suprimir. Instálalo o actualízalo y comprueba la versión antes de seguir:

```powershell
Invoke-RestMethod -Uri "https://aspire.dev/install.ps1" | Invoke-Expression
aspire --version
```

Si ya lo tenías, `aspire update --self` lo actualiza. La versión del CLI debe coincidir con la de los paquetes; al arrancar, el AppHost la comprueba.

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
New-Item -ItemType Directory -Path ./CosmosDemo.Api/Orders -Force
```

Quito el perfil generado de la API para que no compita con el endpoint HTTP declarado en el AppHost, y retiro el test vacío. Todos los bloques siguientes indican su ruta **relativa a `CosmosDemo`**. Sustituye íntegramente el contenido de los archivos existentes y crea los que todavía no existan. Al terminar, tendrás esta estructura:

```text
CosmosDemo/
├── global.json
├── CosmosDemo.slnx
├── CosmosDemo.AppHost/
│   ├── CosmosDemo.AppHost.csproj
│   ├── Program.cs
│   └── Properties/launchSettings.json
├── CosmosDemo.Api/
│   ├── CosmosDemo.Api.csproj
│   ├── CosmosDemo.Api.http
│   ├── Program.cs
│   └── Orders/
│       ├── Order.cs
│       └── OrderEndpoints.cs
└── CosmosDemo.Tests/
    ├── CosmosDemo.Tests.csproj
    ├── ContractTests.cs
    ├── CosmosDemoAppFixture.cs
    └── OrderApiTests.cs
```

En la raíz, crea `global.json` para seleccionar la misma familia de SDK:

```json
{
  "sdk": {
    "version": "10.0.403",
    "rollForward": "latestPatch",
    "allowPrerelease": false
  }
}
```

`latestPatch` permite una revisión posterior de esa banda; no es un bloqueo absoluto de cada bit del entorno. Estas son las versiones concretas de los paquetes con las que he compilado:

| Dependencia | Versión |
| --- | --- |
| CLI y paquetes de Aspire | 17.0.2 |
| Microsoft.Azure.Cosmos | 3.63.3 |
| Newtonsoft.Json | 13.0.4 |
| YamlDotNet (dependencia transitiva fijada) | 18.1.2 |
| xunit | 2.9.3 |
| xunit.runner.visualstudio | 4.0.1 |
| Microsoft.NET.Test.Sdk | 18.11.0 |

Un aviso sobre versiones: la primera redacción de este artículo usaba Aspire 13.6.4, y al restaurar paquetes NuGet marca esa versión con avisos `NU1904` (crítico, en el SDK del dashboard) y `NU1903` (alto, en `Aspire.Hosting`). Aspire 17.0.2 no los tiene, pero todavía arrastra `YamlDotNet` 18.1.0, afectada por un fallo de agotamiento de pila. Por eso fijo **18.1.2** en el AppHost; cuando una versión de Aspire incluya la corrección, podrás quitar esa línea. No silencies estos avisos con `NoWarn`: son la forma más barata de enterarte de que tu entorno local también tiene superficie de ataque.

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
    <PackageReference Include="Aspire.Microsoft.Azure.Cosmos" Version="17.0.2" />
    <PackageReference Include="Microsoft.Azure.Cosmos" Version="3.63.3" />
    <PackageReference Include="Newtonsoft.Json" Version="13.0.4" />
  </ItemGroup>
</Project>
```

En `CosmosDemo.AppHost/CosmosDemo.AppHost.csproj` está el primer cambio de Aspire 17. El SDK de MSBuild `Aspire.AppHost.Sdk` queda obsoleto: sigue funcionando, pero emite `ASPIRE012`. El formato nuevo es un proyecto `Microsoft.NET.Sdk` normal con dos paquetes, `Aspire.Hosting.AppHost` y `Aspire.Hosting.Dotnet`. Ya **no hay `ProjectReference` a la API**: el AppHost la localiza por ruta, como verás en su `Program.cs`. Tampoco necesito `AspireUseCliBundle`: en un `.csproj` vale `true` por defecto.

```xml
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup>
    <OutputType>Exe</OutputType>
    <TargetFramework>net10.0</TargetFramework>
    <ImplicitUsings>enable</ImplicitUsings>
    <Nullable>enable</Nullable>
  </PropertyGroup>
  <ItemGroup>
    <PackageReference Include="Aspire.Hosting.AppHost" Version="17.0.2" />
    <PackageReference Include="Aspire.Hosting.Dotnet" Version="17.0.2" />
    <PackageReference Include="Aspire.Hosting.Azure.CosmosDB" Version="17.0.2" />
    <PackageReference Include="YamlDotNet" Version="18.1.2" />
  </ItemGroup>
</Project>
```

En `CosmosDemo.Tests/CosmosDemo.Tests.csproj`, dejo explícitas las referencias al AppHost y a la API. La referencia a la API ya no es opcional: además de darme los tipos `Order`, `OrderStatus` y `OrderRules`, garantiza que la API esté compilada cuando el AppHost la arranque desde las pruebas, ahora que el AppHost no la referencia. Uso xUnit **v2**: el número del adaptador de Visual Studio no obliga a convertir las pruebas a xUnit v3.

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
    <PackageReference Include="Aspire.Hosting.Testing" Version="17.0.2" />
    <PackageReference Include="Microsoft.NET.Test.Sdk" Version="18.11.0" />
    <PackageReference Include="xunit" Version="2.9.3" />
    <PackageReference Include="xunit.runner.visualstudio" Version="4.0.1" PrivateAssets="all" />
    <ProjectReference Include="../CosmosDemo.AppHost/CosmosDemo.AppHost.csproj" />
    <ProjectReference Include="../CosmosDemo.Api/CosmosDemo.Api.csproj" />
  </ItemGroup>
  <ItemGroup>
    <Using Include="Xunit" />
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

cosmos.AddCosmosDatabase("shop")
    .AddContainer("orders", "/customerId");

builder.AddDotnetProject("api", "../CosmosDemo.Api/CosmosDemo.Api.csproj")
    .WithHttpEndpoint(port: 5080, targetPort: 8080)
    .WithHttpHealthCheck("/health")
    .WithReference(cosmos)
    .WaitFor(cosmos);

builder.Build().Run();
```

`AddDotnetProject` sustituye a `AddProject<Projects.CosmosDemo_Api>`, obsoleto en Aspire 17. Recibe la ruta del proyecto **relativa al AppHost** y devuelve un `DotnetProjectResource`; el resto de la cadena (`WithHttpEndpoint`, `WithHttpHealthCheck`, `WithReference`, `WaitFor`) no cambia.

El nombre **`cosmos` debe coincidir** con el que consumiré en `AddAzureCosmosClient`. Referencio la cuenta, no un recurso hijo con otro nombre. En 17.0.2, la integración de hosting prepara las bases y contenedores declarados durante la inicialización del recurso; `WaitFor(cosmos)` condiciona el arranque de la API a su disponibilidad. No añado un segundo aprovisionador dentro de cada endpoint.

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

Si esos puertos están ocupados, ajusta el perfil. El gateway del emulador utiliza HTTPS en su puerto interno `8081`, la disponibilidad se comprueba por HTTP en `8080` y Data Explorer tiene su endpoint en `1234`. Aspire asigna dinámicamente los puertos de acceso del emulador desde el host: no asumas que la conexión estará en `localhost:8081`. Para la API sí fijo el puerto del host, `5080`, porque lo usaré en un archivo `.http`; el proceso escucha internamente en `8080` y Aspire hace de proxy. Las pruebas no dependen de ese número: descubren el endpoint a través del AppHost.

## La API sigue hablando con Cosmos DB

He dividido la API en tres archivos: la composición en `Program.cs`, el modelo en `Orders/Order.cs` y los endpoints en `Orders/OrderEndpoints.cs`. No es arquitectura por la arquitectura; es lo mínimo para que cada decisión sobre Cosmos quede en un sitio legible.

### Program.cs: cliente, contenedor y errores

Sustituye `CosmosDemo.Api/Program.cs` por:

```csharp
using CosmosDemo.Api.Orders;
using Microsoft.Azure.Cosmos;

var builder = WebApplication.CreateBuilder(args);

// "cosmos" must match the resource name in the AppHost. This registers a singleton
// CosmosClient and a health check that verifies the account is reachable.
builder.AddAzureCosmosClient("cosmos", configureClientOptions: static (_, options) =>
{
    options.UseSystemTextJsonSerializerWithOptions = OrderRules.JsonOptions;
});

// GetContainer only builds a reference; it does not call the service or create anything.
builder.Services.AddSingleton(services =>
    services.GetRequiredService<CosmosClient>().GetContainer("shop", "orders"));

builder.Services.AddProblemDetails();
builder.Services.AddValidation();

var app = builder.Build();

app.UseExceptionHandler();
app.UseStatusCodePages();

app.MapHealthChecks("/health");
app.MapOrderEndpoints();

app.Run();
```

`AddAzureCosmosClient` registra un **`CosmosClient` singleton**, no un `Container`. Por eso registro este último desde el mismo cliente. La integración también ofrece `AddAzureCosmosContainer`, que registraría directamente el `Container`, pero lo he comprobado en 17.0.2: **esa variante no registra la comprobación de salud**, y entonces `MapHealthChecks` falla al arrancar porque no existe ningún servicio de salud. Como quiero que `/health` signifique «la cuenta responde», me quedo con el cliente.

`AddProblemDetails`, `UseExceptionHandler` y `UseStatusCodePages` hacen que cualquier error, incluido uno de Cosmos que no traduzco expresamente, responda con un cuerpo `application/problem+json` en lugar de una respuesta vacía o una traza. `AddValidation` activa la [validación integrada de Minimal APIs en .NET 10](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis?view=aspnetcore-10.0#validation-support-in-minimal-apis): las peticiones inválidas se rechazan con `400` antes de ejecutar el handler y, por tanto, antes de gastar una sola RU.

### Order.cs: el documento y lo que el cliente puede enviar

Crea `CosmosDemo.Api/Orders/Order.cs`:

```csharp
using System.ComponentModel.DataAnnotations;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace CosmosDemo.Api.Orders;

[JsonConverter(typeof(JsonStringEnumConverter<OrderStatus>))]
public enum OrderStatus
{
    Pending,
    Confirmed,
    Cancelled,
}

// Document stored in Cosmos DB. With camelCase, CustomerId is written as
// "customerId": exactly the partition key path declared in the AppHost.
public sealed record Order(string Id, string CustomerId, OrderStatus Status, decimal Total);

public sealed record CreateOrderRequest(
    [property: Required, StringLength(64), RegularExpression(OrderRules.IdPattern)] string Id,
    [property: Range(0, 1_000_000)] decimal Total);

public sealed record ReplaceOrderRequest(
    [property: EnumDataType(typeof(OrderStatus))] OrderStatus Status,
    [property: Range(0, 1_000_000)] decimal Total);

public static class OrderRules
{
    // Cosmos DB does not allow '/', '\', '?' or '#' in the id.
    public const string IdPattern = @"^[^/\\?#]+$";

    // Single source of truth for the document shape, shared by the SDK and the tests.
    public static JsonSerializerOptions JsonOptions { get; } = new(JsonSerializerDefaults.Web);
}
```

Separo **el documento que guardo** (`Order`) de **lo que acepto por HTTP** (`CreateOrderRequest` y `ReplaceOrderRequest`). El cliente no elige la clave de partición en el cuerpo: llega por la ruta, y así no puede crear un pedido en la ruta de un cliente con el `customerId` de otro. Tampoco elige el estado inicial; todo pedido nace `Pending`.

[Configurar System.Text.Json en el SDK](https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions) no equivale a configurar el JSON de ASP.NET Core: son dos serializadores distintos. `JsonSerializerDefaults.Web` convierte `Id` en `id` y `CustomerId` en `customerId`, exactamente la ruta que he declarado como clave de partición. Guardo esas opciones en `OrderRules.JsonOptions` para que la prueba de contrato valide **la misma instancia** que recibe el SDK, no una copia que podría divergir. En Aspire 17, `configureClientOptions` recibe **dos parámetros**, `IServiceProvider` y `CosmosClientOptions`. Antes era `Action<CosmosClientOptions>`, así que el código de 13.6 no compila tal cual. Además, el delegado se ejecuta cuando se resuelve el `CosmosClient` por primera vez, no al registrarlo: un error de configuración aparecerá en la primera petición, no al arrancar. Lo marco como `static` porque no captura nada; si necesitaras otro servicio para configurar el cliente, ese `IServiceProvider` es la forma correcta de obtenerlo.

El atributo `JsonConverter` sobre `OrderStatus` hace que el estado viaje como texto (`"Confirmed"`) en los dos serializadores sin configurar ninguno: el documento es legible en Data Explorer y la consulta por estado compara cadenas. La expresión regular del `id` refleja una restricción real de Cosmos DB: no admite `/`, `\`, `?` ni `#`.

### OrderEndpoints.cs: partición en la ruta y resultados tipados

Crea `CosmosDemo.Api/Orders/OrderEndpoints.cs`:

```csharp
using System.Net;
using Microsoft.AspNetCore.Http.HttpResults;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Azure.Cosmos;

namespace CosmosDemo.Api.Orders;

public static class OrderEndpoints
{
    private const string GetOrderRoute = "GetOrder";

    public static IEndpointRouteBuilder MapOrderEndpoints(this IEndpointRouteBuilder endpoints)
    {
        // The partition key is part of every route: no operation needs a cross-partition query.
        var orders = endpoints.MapGroup("/customers/{customerId}/orders");

        orders.MapPost("/", CreateAsync);
        orders.MapGet("/", ListAsync);
        orders.MapGet("/{id}", GetAsync).WithName(GetOrderRoute);
        orders.MapPut("/{id}", ReplaceAsync);

        return endpoints;
    }

    private static async Task<Results<CreatedAtRoute<Order>, Conflict>> CreateAsync(
        string customerId, CreateOrderRequest request, Container container,
        HttpResponse response, CancellationToken cancellationToken)
    {
        var order = new Order(request.Id, customerId, OrderStatus.Pending, request.Total);

        try
        {
            var created = await container.CreateItemAsync(
                order, new PartitionKey(customerId), cancellationToken: cancellationToken);

            response.Headers.ETag = created.ETag;
            return TypedResults.CreatedAtRoute(
                created.Resource, GetOrderRoute, new { customerId, id = order.Id });
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.Conflict)
        {
            return TypedResults.Conflict();
        }
    }

    private static async Task<Ok<List<Order>>> ListAsync(
        string customerId, OrderStatus? status, Container container, CancellationToken cancellationToken)
    {
        var query = status is null
            ? new QueryDefinition("SELECT * FROM c")
            : new QueryDefinition("SELECT * FROM c WHERE c.status = @status")
                .WithParameter("@status", status.Value.ToString());

        // Scoping the query to one partition keeps it cheap and predictable.
        var options = new QueryRequestOptions { PartitionKey = new PartitionKey(customerId) };
        using var iterator = container.GetItemQueryIterator<Order>(query, requestOptions: options);

        var orders = new List<Order>();
        while (iterator.HasMoreResults)
        {
            var page = await iterator.ReadNextAsync(cancellationToken);
            orders.AddRange(page);
        }

        return TypedResults.Ok(orders);
    }

    private static async Task<Results<Ok<Order>, NotFound>> GetAsync(
        string customerId, string id, Container container,
        HttpResponse response, CancellationToken cancellationToken)
    {
        try
        {
            // Point read: id + partition key. The cheapest operation in Cosmos DB.
            var read = await container.ReadItemAsync<Order>(
                id, new PartitionKey(customerId), cancellationToken: cancellationToken);

            response.Headers.ETag = read.ETag;
            return TypedResults.Ok(read.Resource);
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.NotFound)
        {
            return TypedResults.NotFound();
        }
    }

    private static async Task<Results<Ok<Order>, NotFound, ProblemHttpResult>> ReplaceAsync(
        string customerId, string id, ReplaceOrderRequest request,
        [FromHeader(Name = "If-Match")] string? ifMatch, Container container,
        HttpResponse response, CancellationToken cancellationToken)
    {
        // "*" would match any version and silently bring back lost updates.
        if (string.IsNullOrWhiteSpace(ifMatch) || ifMatch.Trim() == "*")
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status428PreconditionRequired,
                title: "Send the ETag you read in the If-Match header.");
        }

        var order = new Order(id, customerId, request.Status, request.Total);

        try
        {
            var replaced = await container.ReplaceItemAsync(
                order, id, new PartitionKey(customerId),
                new ItemRequestOptions { IfMatchEtag = ifMatch }, cancellationToken);

            response.Headers.ETag = replaced.ETag;
            return TypedResults.Ok(replaced.Resource);
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.NotFound)
        {
            return TypedResults.NotFound();
        }
        catch (CosmosException exception) when (exception.StatusCode == HttpStatusCode.PreconditionFailed)
        {
            return TypedResults.Problem(
                statusCode: StatusCodes.Status412PreconditionFailed,
                title: "The order changed after you read it. Read it again before updating.");
        }
    }
}
```

Hay cuatro decisiones que yo no dejaría implícitas.

Primero, **la clave de partición forma parte de todas las rutas**: `/customers/{customerId}/orders`. Así ninguna operación de esta API necesita una consulta entre particiones, y la URL deja claro que la identidad de un pedido es la pareja `(customerId, id)`, no el `id` aislado.

Segundo, cada handler declara con `Results<...>` **todas las respuestas que puede producir**. El compilador obliga a devolver solo esas, y cualquier generador de OpenAPI las puede describir sin atributos adicionales. Solo capturo los códigos de Cosmos que tienen una traducción HTTP evidente: `404`, `409` y `412`. Un `429` o un `503` no son «pedido no encontrado»; los dejo subir hasta `UseExceptionHandler`, que responde `500` con ProblemDetails y deja la excepción en los logs.

Tercero, la consulta del listado fija `PartitionKey` en `QueryRequestOptions`. La consulta parametrizada evita concatenar valores en el SQL, y acotarla a una partición la mantiene barata y predecible. No uso `ORDER BY` ni `MaxItemCount`: en la primera parte enlacé [una incidencia del emulador vNext precisamente con esa combinación](https://github.com/Azure/azure-cosmos-db-emulator-docker/issues/347). Para un número de pedidos acotado por cliente, recorrer las páginas es suficiente; con volúmenes reales expondría el token de continuación en lugar de cargar todo en memoria.

Cuarto, conservo la semántica de Cosmos en la concurrencia: devuelvo el ETag en cada lectura y escritura, y exijo `If-Match` al reemplazar. La [documentación de concurrencia optimista](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency) explica el rechazo con HTTP `412` cuando el ETag ya no es vigente. Si no envías cabecera, o envías `*`, mi API responde `428 Precondition Required`: `*` coincide con cualquier versión y reintroduciría justo las actualizaciones perdidas que quiero evitar. Debes devolver el ETag concreto, incluidas sus comillas.

Esta es una demostración de persistencia, no una API pública terminada: no incorpora autenticación de usuarios, paginación con continuación ni un analizador completo de peticiones HTTP condicionales.

### Un archivo .http para probarla a mano

Visual Studio y la extensión REST Client de VS Code ejecutan archivos `.http`. Con el AppHost arrancado, crea `CosmosDemo.Api/CosmosDemo.Api.http` y lanza las peticiones en orden; la tercera reutiliza el ETag que devolvió la primera:

```http
@api = http://localhost:5080
@customer = cust-42

# @name create
POST {{api}}/customers/{{customer}}/orders
Content-Type: application/json

{ "id": "order-1001", "total": 149.95 }

###

GET {{api}}/customers/{{customer}}/orders/order-1001

###

PUT {{api}}/customers/{{customer}}/orders/order-1001
Content-Type: application/json
If-Match: {{create.response.headers.ETag}}

{ "status": "Confirmed", "total": 149.95 }

###

GET {{api}}/customers/{{customer}}/orders?status=Confirmed
```

Si repites el `PUT` sin volver a ejecutar el `POST`, enviarás el ETag original y verás el `412`. Es la forma más rápida de entender la concurrencia optimista: dos peticiones, la misma versión leída, solo gana la primera.

## Arrancar y observar sin confundir señales

Una vez escritos los archivos, ejecuta en **PowerShell, desde la raíz `CosmosDemo`**, estos comandos para registrar los proyectos y compilar:

```powershell
dotnet sln CosmosDemo.slnx add ./CosmosDemo.Api/CosmosDemo.Api.csproj ./CosmosDemo.AppHost/CosmosDemo.AppHost.csproj ./CosmosDemo.Tests/CosmosDemo.Tests.csproj
dotnet build ./CosmosDemo.slnx --nologo
```

La compilación debería terminar con **cero avisos**. Si aparece alguno `NU19xx`, revisa las versiones antes de seguir.

Para el arranque local, comprueba primero que `docker info` muestra el motor Linux operativo. Comprueba también el certificado; el último comando puede pedirte confirmación para modificar la confianza de tu equipo:

```powershell
docker info
dotnet dev-certs https --check
dotnet dev-certs https --trust
aspire run --apphost ./CosmosDemo.AppHost/CosmosDemo.AppHost.csproj --launch-profile https
```

Abre la URL de acceso al dashboard que indique el arranque, con su mecanismo de autenticación. Desde sus recursos puedes localizar la API y Data Explorer. Arranco con `aspire run`, el comando del propio CLI, que ya necesitas instalado. Para detener la ejecución interactiva, utiliza `Ctrl+C` en esa terminal. No arranques manualmente otro emulador para esta solución: el AppHost ya es responsable de hacerlo.

`/health` incluye la comprobación de accesibilidad de la cuenta que registra `AddAzureCosmosClient`; el AppHost la usa, mediante `WithHttpHealthCheck`, para marcar la API como sana. Pero **una cuenta accesible no demuestra una escritura y lectura correctas de un pedido**. Esa comprobación corresponde a las pruebas de integración.

Las novedades de Aspire 13.6 también describen telemetría propia del emulador hacia el dashboard. No la confundo con trazabilidad distribuida completa de la API: esta solución mínima omite `ServiceDefaults` y no configura toda la canalización OpenTelemetry y su exportador OTLP para la aplicación. Tener configurado un endpoint del dashboard no basta para exportar automáticamente cada petición ASP.NET y correlacionarla con Cosmos.

## Probar el contrato y el recorrido real

La [guía de pruebas de Aspire](https://aspire.dev/testing/write-your-first-test/) utiliza `DistributedApplicationTestingBuilder` para construir y arrancar la aplicación bajo prueba. Me interesa reutilizar el AppHost y descubrir sus endpoints, en lugar de fabricar cadenas de conexión dentro del test.

### Pruebas de contrato, sin contenedores

Crea `CosmosDemo.Tests/ContractTests.cs`. Estas dos pruebas no arrancan recursos: verifican el JSON que recibirá Cosmos y el modelo del AppHost.

```csharp
using System.Text.Json;
using Aspire.Hosting.ApplicationModel;
using Aspire.Hosting.Azure;
using Aspire.Hosting.Testing;
using CosmosDemo.Api.Orders;

namespace CosmosDemo.Tests;

public sealed class ContractTests
{
    [Fact]
    public void StoredDocumentMatchesThePartitionKeyPath()
    {
        var order = new Order("order-1001", "cust-42", OrderStatus.Pending, 149.95m);

        // The same options the API gives to the Cosmos DB SDK.
        var json = JsonSerializer.Serialize(order, OrderRules.JsonOptions);
        using var document = JsonDocument.Parse(json);
        var root = document.RootElement;

        Assert.Equal("order-1001", root.GetProperty("id").GetString());
        Assert.Equal("cust-42", root.GetProperty("customerId").GetString());
        Assert.Equal("Pending", root.GetProperty("status").GetString());
        Assert.False(root.TryGetProperty("CustomerId", out _));
        Assert.Equal(order, JsonSerializer.Deserialize<Order>(json, OrderRules.JsonOptions));
    }

    [Fact]
    public async Task AppHostDeclaresTheVNextEmulatorAndThePartitionedContainer()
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
    }
}
```

La primera prueba fallaría si alguien cambiase la política de nombres o quitase el convertidor del enum, que son los dos cambios capaces de romper silenciosamente la clave de partición o las consultas por estado. La segunda inspecciona el modelo de recursos sin arrancarlo.

### Un fixture que arranca el AppHost una sola vez

Arrancar emulador, esquema y API cuesta tiempo. En vez de pagarlo en cada prueba, lo hago una vez por clase con un fixture. Crea `CosmosDemo.Tests/CosmosDemoAppFixture.cs`:

```csharp
using Aspire.Hosting;
using Aspire.Hosting.Testing;

namespace CosmosDemo.Tests;

// Starts the AppHost once for every test in the class: emulator, schema and API.
public sealed class CosmosDemoAppFixture : IAsyncLifetime
{
    private DistributedApplication? app;

    public HttpClient Api { get; private set; } = null!;

    public async Task InitializeAsync()
    {
        using var timeout = new CancellationTokenSource(TimeSpan.FromMinutes(3));

        var builder = await DistributedApplicationTestingBuilder
            .CreateAsync<Projects.CosmosDemo_AppHost>(timeout.Token);

        app = await builder.BuildAsync(timeout.Token);
        await app.StartAsync(timeout.Token);
        await app.ResourceNotifications.WaitForResourceHealthyAsync("api", timeout.Token);

        Api = app.CreateHttpClient("api", "http");
    }

    public async Task DisposeAsync()
    {
        Api?.Dispose();

        if (app is not null)
        {
            await app.DisposeAsync();
        }
    }
}
```

El límite de tres minutos permite fallar de forma acotada si Docker o el certificado no están listos. Espero a que `api` esté sana, lo que a su vez implica que Cosmos respondía, antes de entregar el `HttpClient`.

### Pruebas de integración, una conducta por prueba

Crea `CosmosDemo.Tests/OrderApiTests.cs`:

```csharp
using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using CosmosDemo.Api.Orders;

namespace CosmosDemo.Tests;

[Trait("Category", "Integration")]
public sealed class OrderApiTests(CosmosDemoAppFixture fixture) : IClassFixture<CosmosDemoAppFixture>
{
    private readonly HttpClient api = fixture.Api;

    // Each test owns its own partition: no cleanup and no collisions between tests.
    private readonly string customerId = $"cust-{Guid.NewGuid():N}";

    [Fact]
    public async Task CreatedOrderCanBeReadWithItsETag()
    {
        using var created = await CreateOrderAsync("order-1", 149.95m);
        Assert.Equal(HttpStatusCode.Created, created.StatusCode);
        Assert.NotNull(created.Headers.ETag);

        using var read = await api.GetAsync(created.Headers.Location);
        Assert.Equal(HttpStatusCode.OK, read.StatusCode);
        Assert.Equal(created.Headers.ETag, read.Headers.ETag);
        Assert.Equal(
            new Order("order-1", customerId, OrderStatus.Pending, 149.95m),
            await read.Content.ReadFromJsonAsync<Order>());
    }

    [Fact]
    public async Task SameIdUnderAnotherCustomerIsNotFound()
    {
        using var created = await CreateOrderAsync("order-1", 10m);
        Assert.Equal(HttpStatusCode.Created, created.StatusCode);

        // The identity of an item is (partition key, id), not the id alone.
        using var read = await api.GetAsync($"/customers/cust-other-{Guid.NewGuid():N}/orders/order-1");
        Assert.Equal(HttpStatusCode.NotFound, read.StatusCode);
    }

    [Fact]
    public async Task DuplicateIdInTheSamePartitionIsAConflict()
    {
        using var first = await CreateOrderAsync("order-1", 10m);
        using var second = await CreateOrderAsync("order-1", 20m);

        Assert.Equal(HttpStatusCode.Created, first.StatusCode);
        Assert.Equal(HttpStatusCode.Conflict, second.StatusCode);
    }

    [Fact]
    public async Task InvalidOrderIsRejectedBeforeReachingCosmos()
    {
        using var response = await api.PostAsJsonAsync(
            $"/customers/{customerId}/orders", new CreateOrderRequest("bad/id", -1m));

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Equal("application/problem+json", response.Content.Headers.ContentType?.MediaType);
    }

    [Fact]
    public async Task ReplaceWithoutIfMatchIsRejected()
    {
        using var created = await CreateOrderAsync("order-1", 10m);

        using var response = await ReplaceAsync(
            created.Headers.Location!, new ReplaceOrderRequest(OrderStatus.Confirmed, 10m), etag: null);

        Assert.Equal((HttpStatusCode)428, response.StatusCode); // Precondition Required
    }

    [Fact]
    public async Task StaleETagIsRejectedAndTheConfirmedOrderSurvives()
    {
        using var created = await CreateOrderAsync("order-1", 149.95m);
        var location = created.Headers.Location!;
        var originalETag = created.Headers.ETag!;

        // First writer wins and gets a new ETag.
        using var confirmed = await ReplaceAsync(
            location, new ReplaceOrderRequest(OrderStatus.Confirmed, 149.95m), originalETag);
        Assert.Equal(HttpStatusCode.OK, confirmed.StatusCode);
        Assert.NotEqual(originalETag, confirmed.Headers.ETag);

        // Second writer still holds the old ETag: Cosmos DB answers 412.
        using var cancelled = await ReplaceAsync(
            location, new ReplaceOrderRequest(OrderStatus.Cancelled, 149.95m), originalETag);
        Assert.Equal(HttpStatusCode.PreconditionFailed, cancelled.StatusCode);

        // A 412 alone proves nothing: check what was actually persisted.
        var persisted = await api.GetFromJsonAsync<Order>(location);
        Assert.Equal(OrderStatus.Confirmed, persisted?.Status);
    }

    [Fact]
    public async Task ListReturnsOnlyTheOrdersOfThatCustomer()
    {
        using var pending = await CreateOrderAsync("order-1", 10m);
        using var toConfirm = await CreateOrderAsync("order-2", 20m);
        using var confirmation = await ReplaceAsync(
            toConfirm.Headers.Location!, new ReplaceOrderRequest(OrderStatus.Confirmed, 20m), toConfirm.Headers.ETag);
        Assert.Equal(HttpStatusCode.OK, confirmation.StatusCode);

        var all = await api.GetFromJsonAsync<List<Order>>($"/customers/{customerId}/orders");
        var confirmed = await api.GetFromJsonAsync<List<Order>>(
            $"/customers/{customerId}/orders?status=Confirmed");

        Assert.NotNull(all);
        Assert.NotNull(confirmed);
        Assert.Equal(["order-1", "order-2"], all.Select(order => order.Id).Order());
        Assert.All(all, order => Assert.Equal(customerId, order.CustomerId));
        Assert.Equal("order-2", Assert.Single(confirmed).Id);
    }

    private Task<HttpResponseMessage> CreateOrderAsync(string id, decimal total) =>
        api.PostAsJsonAsync($"/customers/{customerId}/orders", new CreateOrderRequest(id, total));

    private Task<HttpResponseMessage> ReplaceAsync(
        Uri location, ReplaceOrderRequest request, EntityTagHeaderValue? etag)
    {
        var message = new HttpRequestMessage(HttpMethod.Put, location)
        {
            Content = JsonContent.Create(request),
        };

        if (etag is not null)
        {
            message.Headers.IfMatch.Add(etag);
        }

        return api.SendAsync(message);
    }
}
```

El truco de aislamiento está en `customerId`: **cada prueba genera su propia partición**. Comparten contenedor y emulador, pero ninguna ve los pedidos de otra, no hace falta limpiar datos y el orden de ejecución deja de importar. Por eso todas pueden usar el mismo `order-1` sin colisionar.

| Prueba | Qué demuestra |
| --- | --- |
| `CreatedOrderCanBeReadWithItsETag` | Escritura, lectura puntual y ETag coherente entre ambas |
| `SameIdUnderAnotherCustomerIsNotFound` | La identidad es `(partición, id)`, no el `id` solo |
| `DuplicateIdInTheSamePartitionIsAConflict` | `CreateItemAsync` no sobrescribe: responde `409` |
| `InvalidOrderIsRejectedBeforeReachingCosmos` | La validación devuelve `400` con ProblemDetails |
| `ReplaceWithoutIfMatchIsRejected` | Sin ETag no hay reemplazo: `428` |
| `StaleETagIsRejectedAndTheConfirmedOrderSurvives` | Dos escritores, una versión: el segundo recibe `412` y el estado persistido es el del primero |
| `ListReturnsOnlyTheOrdersOfThatCustomer` | La consulta queda acotada a la partición y filtra por estado |

La lectura final de `StaleETagIsRejectedAndTheConfirmedOrderSurvives` es deliberada: un `412` aislado no demuestra que permanezca el estado correcto. Quiero comprobar que el pedido sigue confirmado y que la petición rechazada no lo ha cancelado.

El atributo `Trait` de la clase permite separar las puertas. Para ejecutar solo las dos pruebas sin contenedores, utiliza **PowerShell desde `CosmosDemo`**:

```powershell
dotnet test ./CosmosDemo.Tests/CosmosDemo.Tests.csproj --filter 'Category!=Integration' --nologo
```

xUnit solo crea el fixture de una clase si va a ejecutar alguna de sus pruebas, así que este filtro no arranca ningún contenedor. Con Docker Linux y la confianza TLS preparados, ejecuta la integración por separado, sin mantener otro AppHost de esta misma solución arrancado:

```powershell
dotnet test ./CosmosDemo.Tests/CosmosDemo.Tests.csproj --filter 'Category=Integration' --nologo
```

No incluyo una salida verde ficticia de estas pruebas: su ejecución real sigue pendiente.

## Si vienes de Aspire 13.6

Si ya tienes esta solución con 13.6, la migración a 17 se reduce a estos cambios. Revisa antes las [novedades y cambios incompatibles de Aspire 17](https://aspire.dev/whats-new/aspire-17/): `aspire update` actualiza los paquetes, pero no retira el SDK obsoleto del AppHost por ti.

| Dónde | Aspire 13.6 | Aspire 17 |
| --- | --- | --- |
| `CosmosDemo.AppHost.csproj` | `Sdk="Aspire.AppHost.Sdk/13.6.x"` y `ProjectReference` a la API | `Sdk="Microsoft.NET.Sdk"`, paquetes `Aspire.Hosting.AppHost` y `Aspire.Hosting.Dotnet`, sin `ProjectReference` |
| `CosmosDemo.AppHost/Program.cs` | `AddProject<Projects.CosmosDemo_Api>("api")` | `AddDotnetProject("api", "../CosmosDemo.Api/CosmosDemo.Api.csproj")` |
| `CosmosDemo.Api/Program.cs` | `configureClientOptions: options => ...` | `configureClientOptions: static (_, options) => ...` |
| Herramientas | CLI opcional (`AspireUseCliBundle`) | CLI 17 obligatorio para AppHosts en C# (`ASPIRE013`) |

Ojo con el tercer cambio si compartes binarios: un ensamblado compilado contra la firma antigua lanza `MissingMethodException` con Aspire 17 aunque no pase ningún delegado. Recompila todo, no actualices solo los paquetes del AppHost.

## Aislamiento, volúmenes y traslado a CI

En el AppHost no he añadido `WithDataVolume` ni un ciclo de vida persistente. Mi objetivo es disponer de recursos nuevos para cada ejecución de integración. Dentro de una ejecución, la partición por prueba separa los datos sin limpieza. Si amplías el ejemplo con operaciones que crucen particiones, como un listado global o un change feed, esa separación deja de bastar y tendrás que decidir cómo aislar y limpiar.

Para explorar manualmente quizá prefieras conservar pedidos entre arranques. La integración admite volúmenes de datos, pero **persistencia y reutilización del contenedor son decisiones distintas**. No las activaría sin más en CI; un volumen reutilizado puede conservar documentos y ocultar errores de inicialización. Tampoco daría por compatibles los datos del emulador clásico con vNext.

En un pipeline que ejecute el proceso .NET sobre el runner, mantendría las mismas dos puertas: pruebas de contrato y, después, integración con un motor de contenedores Linux accesible. Evitaría arrancar además Cosmos como servicio independiente del job: el test ya inicia su AppHost. El runner necesita recursos suficientes, acceso a las imágenes y una preparación explícita de certificados adecuada a su sistema operativo. No doy por resuelta esa confianza porque funcione en el portátil, ni presento aquí un workflow de CI no ejecutado.

Hay otra diferencia entre repetible y completamente reproducible: **`vnext-latest` es una etiqueta mutable**. Fijar NuGet y el SDK no congela el contenido de la imagen. Antes de convertirlo en una puerta de entrega, validaría una imagen concreta, registraría su digest y lo fijaría mediante la configuración de imagen del entorno. La prueba de modelo verifica la etiqueta elegida, no el digest descargado ni su comportamiento.

## Lo que todavía debo contrastar en Azure

La ausencia de autenticación en vNext no se convierte en seguridad por utilizar HTTPS. Mantendría el emulador en un entorno de confianza y sin exponerlo a redes no fiables. Para producción, necesito comprobar identidad administrada, roles de datos de Cosmos DB, conectividad y políticas de red contra una cuenta real. Un test local que acepta una conexión no valida Microsoft Entra ID ni RBAC.

También comprobaría en Azure los índices que necesita mi aplicación, distribución global, consistencia y comportamiento bajo carga. No usaría el emulador para presupuestar RU ni extrapolar latencias o rendimiento. La documentación mantiene límites específicos del SDK .NET para ejecución masiva; por eso este ejemplo no activa bulk, aunque alguna tabla general de funcionalidades pueda sugerir más soporte.

Y no hay un despliegue automático escondido en estos pasos. `RunAsEmulator` describe el recorrido local de este AppHost. Elegir infraestructura real, identidades, secretos, capacidad y destino de publicación requiere una configuración y una validación propias; quitar una llamada al emulador no constituye por sí solo un plan de producción.

## Qué he validado y qué sigue pendiente

He compilado los tres proyectos contra `net10.0` con Aspire 17.0.2 y el resto de paquetes indicados, **sin errores ni avisos**. Las dos pruebas de contrato pasan. Además, sin Cosmos de por medio, he levantado la API en memoria con `WebApplicationFactory` y comprobado que una petición inválida responde `400` con los errores de `Id` y `Total` en ProblemDetails, que un estado numérico fuera del enum también se rechaza, y que un `PUT` sin `If-Match` o con `*` responde `428`. También he comprobado que `AddAzureCosmosClient` registra la comprobación de salud y `AddAzureCosmosContainer` no.

Las siete pruebas de integración compilan, pero **no se han ejecutado**. El impedimento concreto fue la falta del motor Linux de Docker Desktop en mi máquina; tampoco he arrancado el AppHost con `aspire run`, porque mi CLI local no era la 17.0.2. Por tanto, siguen pendientes el arranque del contenedor, el handshake TLS, la preparación efectiva del esquema, las esperas de disponibilidad y el recorrido real de escritura, lectura, consulta y ETag. La prueba JSON valida la política de nombres del modelo, no una petición del SDK por la red.

Mi conclusión tras la sugerencia de Sergio es que Aspire encaja como siguiente paso cuando quiero tratar la API y Cosmos como un entorno de desarrollo conjunto. No cambia lo que debo demostrar sobre los datos; me permite declarar una sola vez cómo preparar sus dependencias. Para mí, esa es la mejora interesante respecto a la primera parte: menos configuración duplicada y unas pruebas de integración que siguen mirando al estado persistido, no solo a un recurso en verde.

## Referencias comentadas

Estas diez fuentes oficiales sustentan el ejemplo y te permiten ampliar cada decisión. Las he consultado para esta segunda parte; las versiones del código quedan indicadas arriba porque la documentación puede evolucionar.

- [Integración de Cosmos DB en el AppHost](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-host/): APIs de hosting, recursos padre e hijo, Data Explorer y opciones del emulador. Es la referencia para entender qué declara el AppHost.
- [Conectar una aplicación a Cosmos DB con Aspire](https://aspire.dev/integrations/cloud/azure/azure-cosmos-db/azure-cosmos-db-connect/): correspondencia de nombres, inyección del cliente, configuración y comprobaciones de salud. Complementa el hosting desde el lado consumidor.
- [Novedades y cambios incompatibles de Aspire 13.6](https://aspire.dev/whats-new/aspire-13-6/): cambio a vNext, alternativa clásica, alias obsoleto y telemetría del emulador. Explica por qué este ejemplo usa vNext.
- [Novedades y cambios incompatibles de Aspire 17](https://aspire.dev/whats-new/aspire-17/): mínimo .NET 10, AppHost sin `Aspire.AppHost.Sdk`, `AddDotnetProject` y la nueva firma de `configureClientOptions`. Conviene leerlo antes de reutilizar un AppHost anterior.
- [Emulador Linux vNext de Azure Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/emulator-linux): HTTPS para .NET, autenticación no aplicada, puertos, persistencia y límites de funcionalidades. Marca hasta dónde es legítimo extrapolar una prueba local.
- [Primeros pasos con el SDK .NET de Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/how-to-dotnet-get-started): dependencias, incluido Newtonsoft.Json, modelo de recursos y alternativas de identidad para una cuenta real.
- [Opciones System.Text.Json del cliente Cosmos](https://learn.microsoft.com/en-us/dotnet/api/microsoft.azure.cosmos.cosmosclientoptions.usesystemtextjsonserializerwithoptions): propiedad que selecciona el serializador del SDK. Ayuda a separar el contrato HTTP del contrato almacenado.
- [Transacciones y concurrencia optimista en Cosmos DB](https://learn.microsoft.com/en-us/azure/cosmos-db/nosql/database-transactions-optimistic-concurrency): relación entre `_etag`, `If-Match` y el rechazo `412`; fundamento de la prueba que evita actualizaciones perdidas.
- [Validación en Minimal APIs](https://learn.microsoft.com/en-us/aspnet/core/fundamentals/minimal-apis?view=aspnetcore-10.0#validation-support-in-minimal-apis): `AddValidation`, atributos de DataAnnotations en records y respuestas `400` con ProblemDetails, novedad de ASP.NET Core en .NET 10.
- [Escribir la primera prueba con Aspire](https://aspire.dev/testing/write-your-first-test/): ciclo de vida del host de pruebas, descubrimiento de endpoints y espera de salud, con ejemplos para xUnit y otros frameworks.

Imagen de cabecera: generada con IA a partir de una descripción propia.
