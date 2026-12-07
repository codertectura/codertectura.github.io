---
title: Cómo medir si Copilot mueve de verdad tu flujo de entrega con la nueva telemetría
  de pull requests
date: '2026-12-07T19:17:31+00:00'
draft: true
slug: como-medir-si-copilot-mueve-de-verdad-tu-flujo-de-entrega-con-la-nueva-telemetri
description: La API de métricas de uso de Copilot ya expone actividad de pull requests
  por usuario. Te enseño cómo explotarla de extremo a extremo para correlacionar uso
  de IA y flujo de entrega.
categories:
- Arquitectura de Software
- Inteligencia Artificial
- .NET
tags:
- GitHub Copilot
- Métricas
- Platform Engineering
- Pull Requests
- GitHub API
image: /images/2026-12-07-como-medir-si-copilot-mueve-de-verdad-tu-flujo-de-entrega-con-la-nueva-telemetri/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-07T19:17:31+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports
    title: Copilot usage metrics API adds user pull request activity - GitHub Changelog
    published_date: '2026-12-04'
  - url: https://github.blog/changelog/2026-11-23-usage-reports-will-include-a-user-id-column-starting-december-1
    title: Usage reports will include a user ID column starting December 1 - GitHub
      Changelog
    published_date: '2026-11-23'
  - url: https://github.com/github/docs/blob/main/content/copilot/reference/copilot-usage-metrics/repository-insights-metrics.md
    title: docs/content/copilot/reference/copilot-usage-metrics/repository-insights-metrics.md
      at main · github/docs · GitHub
    published_date: null
  - url: https://docs.github.com/en/copilot/reference/copilot-usage-metrics/copilot-usage-metrics?ref=doronkatz.com
    title: Data available in Copilot usage metrics - GitHub Docs
    published_date: null
---

Si trabajas en *platform engineering*, a estas alturas seguramente ya no te impresiona una gráfica de “usuarios activos de Copilot”. A mí, desde luego, no. La pregunta que de verdad importa es otra: si esa adopción cambia algo en el flujo real de entrega. Y justo ahí encaja el cambio que acaba de llegar a la API de métricas de uso de Copilot: los informes de usuario de 1 día y 28 días ya incluyen actividad de *pull requests* por persona, como explica el [changelog de GitHub](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports).

Mi tesis es bastante simple: **esta novedad no sirve para “demostrar ROI” con una gráfica bonita**, sino para construir una señal operativa razonable. Si tú mantienes una plataforma interna, ahora puedes relacionar adopción de IA con creación, revisión y *merge* de PRs sin tener que recomponer medio puzzle a base de llamadas separadas. No convierte la telemetría en verdad revelada (ojalá todo fuera tan fácil), pero sí te da una base mejor para hacer preguntas útiles.

### Qué cambia exactamente y por qué a mí me parece importante

Hasta ahora, la actividad de *pull requests* estaba disponible en informes agregados de empresa, organización y repositorio. Lo relevante es que ahora también aparece en los informes por usuario, con un objeto `pull_requests` que incluye campos como `total_created`, `total_created_by_copilot`, `total_reviewed`, `total_reviewed_by_copilot`, `total_merged`, `total_merged_created_by_copilot` y `total_merged_reviewed_by_copilot`, tal y como detalla la [actualización oficial de GitHub](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports).

Para mí, eso cambia bastante la conversación. Ya no tienes por un lado señales de adopción y por otro señales de entrega; ahora puedes ver en la misma fila cuánto hizo una persona en PRs y qué parte estuvo asistida por Copilot cloud agent o por Copilot code review. **No es causalidad automática, pero sí una correlación mucho más defendible** que la que podías montar antes con piezas dispersas.

También hay límites importantes, y conviene interiorizarlos antes de sacar conclusiones grandilocuentes. Según la [documentación de métricas disponibles](https://docs.github.com/en/copilot/reference/copilot-usage-metrics/copilot-usage-metrics?ref=doronkatz.com), los informes por usuario solo incluyen a usuarios activos en Copilot ese día; además, las revisiones cuentan por revisor, así que la suma de `total_reviewed` por usuario puede superar el total agregado. Y métricas como el tiempo mediano hasta *merge* siguen estando solo en informes agregados. Si ignoras estas reglas, acabarás comparando peras con destornilladores.

{{< figure src="/images/2026-12-07-como-medir-si-copilot-mueve-de-verdad-tu-flujo-de-entrega-con-la-nueva-telemetri/source-1.jpg" alt="Dashboard oscuro con métricas de impacto y actividad relacionada con pull requests" caption="La telemetría de impacto de Copilot ya apunta a la relación entre adopción y flujo de PRs; el nuevo detalle por usuario hace esa lectura mucho más accionable. Fuente: [blog.github.com](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports)" >}}{{< /figure >}}

### El caso práctico que yo montaría en una plataforma interna

Voy a plantearlo como lo haría yo de verdad: ya tengo un pequeño *dashboard* interno que consume informes de uso de Copilot y quiero enriquecerlo con una vista diaria por equipo. No busco un producto final; busco una pieza fiable que me permita responder tres preguntas muy concretas.

1. ¿Qué usuarios activos en Copilot han creado PRs ese día?
2. ¿Qué parte de esos PRs se creó o revisó con ayuda de Copilot?
3. ¿Cómo agrupo eso por equipo sin depender de `username`, que es bastante más frágil de lo que parece?

La restricción operativa aquí manda: quiero un *pipeline* reproducible y robusto ante cambios de nombre de usuario. Por eso no me quedo solo con `username`; me apoyo también en la llegada de `user_id` a los *usage reports*, que GitHub anunció en el [cambio del campo `user_id` en usage reports](https://github.blog/changelog/2026-11-23-usage-reports-will-include-a-user-id-column-starting-december-1). Ese dato permite seguir a una persona aunque cambie el nombre o aunque el `username` ya no sea visible. Y eso, en datos históricos, vale muchísimo más de lo que parece.

La alternativa plausible sería cruzar métricas agregadas de organización, eventos de PR y una tabla interna de pertenencia a equipos. Se puede hacer, claro. Pero yo no empezaría por ahí: es más costoso, mete más puntos de fallo y complica la atribución de actividad asistida por Copilot. Mi elección aquí es mucho más pragmática: consumir el informe por usuario y enriquecerlo localmente con el mapa de equipos. ¿Cuándo deja de bastar? Cuando necesitas explicaciones causales muy finas, por ejemplo separar si Copilot reduce tiempo de revisión según el tipo de repositorio o según el resultado del code review. Ahí ya toca combinarlo con señales adicionales, como las que aparecen en [repository insights](https://github.com/github/docs/blob/main/content/copilot/reference/copilot-usage-metrics/repository-insights-metrics.md).

### Antes de empezar

Para reproducir este ejemplo, yo asumiría lo siguiente:

- Acceso a GitHub Enterprise Cloud o a una organización compatible con métricas de Copilot.
- Tener habilitada la política de métricas de uso de Copilot, tal como indica el [changelog de la API](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports).
- Disponer de permisos válidos: propietario de empresa, *billing manager*, propietario de organización o un rol personalizado con permiso para ver métricas de Copilot a nivel de organización o empresa, según el mismo [anuncio oficial](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports).
- Tener instalado .NET SDK y `curl` en tu equipo. Las fuentes no fijan una versión concreta del SDK, así que no voy a inventármela; el ejemplo está pensado para un proyecto de consola moderno en .NET.
- Tener un token de GitHub con permisos suficientes para consultar la API REST de métricas en el ámbito de tu organización o empresa.

### Paso 1: preparar un informe local y un mapa de equipos estable

Voy a construir una consola en C# que lea la respuesta JSON del informe por usuario, la una con un mapa local de equipos y calcule una vista diaria muy simple. La idea importante no es el *dashboard* en sí, sino cómo aprovechar el nuevo objeto `pull_requests` sin perder contexto organizativo.

{{< figure src="/images/2026-12-07-como-medir-si-copilot-mueve-de-verdad-tu-flujo-de-entrega-con-la-nueva-telemetri/body-2.png" alt="Diagrama del flujo de ingestión y agregación de métricas de Copilot y pull requests" caption="Yo lo plantearía así: informe por usuario, unión por user_id, enriquecimiento con equipos y agregación diaria para el dashboard interno." >}}{{< /figure >}}

Primero, guarda un ejemplo realista de respuesta en `copilot-user-report.json`. He mantenido exactamente los nombres de campos que publica GitHub; eso importa, porque aquí el problema no es “hacer que compile”, sino no romper la ingestión cuando los datos vienen de verdad.

```json
[
  {
    "date": "2026-12-04",
    "username": "ana.dev",
    "user_id": "1042",
    "pull_requests": {
      "total_created": 3,
      "total_created_by_copilot": 1,
      "total_reviewed": 2,
      "total_reviewed_by_copilot": 1,
      "total_merged": 2,
      "total_merged_created_by_copilot": 1,
      "total_merged_reviewed_by_copilot": 1
    }
  },
  {
    "date": "2026-12-04",
    "username": "bruno.ops",
    "user_id": "1043",
    "pull_requests": {
      "total_created": 1,
      "total_created_by_copilot": 0,
      "total_reviewed": 4,
      "total_reviewed_by_copilot": 0,
      "total_merged": 1,
      "total_merged_created_by_copilot": 0,
      "total_merged_reviewed_by_copilot": 0
    }
  },
  {
    "date": "2026-12-04",
    "username": "carla.api",
    "user_id": "1044",
    "pull_requests": {
      "total_created": 0,
      "total_created_by_copilot": 0,
      "total_reviewed": 0,
      "total_reviewed_by_copilot": 0,
      "total_merged": 0,
      "total_merged_created_by_copilot": 0,
      "total_merged_reviewed_by_copilot": 0
    }
  }
]
```

Ahora crea `team-map.json` usando `user_id` como clave. Esto refleja bastante bien la recomendación práctica que se desprende del anuncio del nuevo campo `user_id`.

```json
{
  "1042": "Payments",
  "1043": "Platform",
  "1044": "Payments"
}
```

Y este es `Program.cs`. Aquí he endurecido dos cosas que me parecen importantes: validación explícita de entrada y lectura de archivos con *stream* para no depender de una deserialización indulgente más de la cuenta.

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

var reportPath = args.Length > 0 ? args[0] : "copilot-user-report.json";
var teamMapPath = args.Length > 1 ? args[1] : "team-map.json";

if (!File.Exists(reportPath))
{
    Console.Error.WriteLine($"No encuentro el informe: {reportPath}");
    Environment.Exit(2);
}

if (!File.Exists(teamMapPath))
{
    Console.Error.WriteLine($"No encuentro el mapa de equipos: {teamMapPath}");
    Environment.Exit(2);
}

var jsonOptions = new JsonSerializerOptions
{
    PropertyNameCaseInsensitive = true,
    ReadCommentHandling = JsonCommentHandling.Disallow,
    AllowTrailingCommas = false
};

List<UserUsageRow>? report;
Dictionary<string, string>? teamMap;

await using (var reportStream = File.OpenRead(reportPath))
{
    report = await JsonSerializer.DeserializeAsync<List<UserUsageRow>>(reportStream, jsonOptions);
}

await using (var teamMapStream = File.OpenRead(teamMapPath))
{
    teamMap = await JsonSerializer.DeserializeAsync<Dictionary<string, string>>(teamMapStream, jsonOptions);
}

if (report is null || teamMap is null)
{
    Console.Error.WriteLine("No he podido deserializar los archivos de entrada.");
    Environment.Exit(3);
}

var rowsWithTeam = report.Select(row =>
{
    if (string.IsNullOrWhiteSpace(row.Date))
    {
        throw new InvalidDataException("He encontrado una fila sin fecha.");
    }

    if (row.PullRequests is null)
    {
        throw new InvalidDataException($"La fila del usuario '{row.Username ?? "(sin username)"}' no contiene el objeto pull_requests.");
    }

    return new
    {
        row.Date,
        Username = string.IsNullOrWhiteSpace(row.Username) ? "(sin username)" : row.Username,
        UserId = row.UserId,
        Team = !string.IsNullOrWhiteSpace(row.UserId) && teamMap.TryGetValue(row.UserId, out var team)
            ? team
            : "Unassigned", // Uso user_id para no romper la asignación si cambia el username
        row.PullRequests
    };
}).ToList();

var invalidRows = rowsWithTeam
    .Where(r => r.PullRequests.TotalCreatedByCopilot > r.PullRequests.TotalCreated
             || r.PullRequests.TotalReviewedByCopilot > r.PullRequests.TotalReviewed
             || r.PullRequests.TotalMergedCreatedByCopilot > r.PullRequests.TotalMerged
             || r.PullRequests.TotalMergedReviewedByCopilot > r.PullRequests.TotalMerged
             || r.PullRequests.TotalCreated < 0
             || r.PullRequests.TotalReviewed < 0
             || r.PullRequests.TotalMerged < 0)
    .ToList();

if (invalidRows.Count > 0)
{
    Console.Error.WriteLine("He detectado filas inconsistentes: una métrica asistida supera al total correspondiente o hay valores negativos.");
    foreach (var row in invalidRows)
    {
        Console.Error.WriteLine($"- {row.Username} ({row.UserId ?? "sin user_id"}) en {row.Date}");
    }
    Environment.Exit(4);
}

var teamSummary = rowsWithTeam
    .GroupBy(r => new { r.Date, r.Team })
    .Select(g => new
    {
        g.Key.Date,
        g.Key.Team,
        ActiveUsers = g.Count(),
        TotalCreated = g.Sum(x => x.PullRequests.TotalCreated),
        TotalCreatedByCopilot = g.Sum(x => x.PullRequests.TotalCreatedByCopilot),
        TotalReviewed = g.Sum(x => x.PullRequests.TotalReviewed),
        TotalReviewedByCopilot = g.Sum(x => x.PullRequests.TotalReviewedByCopilot),
        TotalMerged = g.Sum(x => x.PullRequests.TotalMerged),
        TotalMergedCreatedByCopilot = g.Sum(x => x.PullRequests.TotalMergedCreatedByCopilot),
        TotalMergedReviewedByCopilot = g.Sum(x => x.PullRequests.TotalMergedReviewedByCopilot)
    })
    .OrderBy(x => x.Date)
    .ThenBy(x => x.Team)
    .ToList();

foreach (var item in teamSummary)
{
    var createdRate = item.TotalCreated == 0 ? 0m : (decimal)item.TotalCreatedByCopilot / item.TotalCreated;
    var mergedCreatedRate = item.TotalMerged == 0 ? 0m : (decimal)item.TotalMergedCreatedByCopilot / item.TotalMerged;

    Console.WriteLine(
        $"Fecha={item.Date} Team={item.Team} ActiveUsers={item.ActiveUsers} " +
        $"Created={item.TotalCreated} CreatedByCopilot={item.TotalCreatedByCopilot} " +
        $"Reviewed={item.TotalReviewed} ReviewedByCopilot={item.TotalReviewedByCopilot} " +
        $"Merged={item.TotalMerged} MergedCreatedByCopilot={item.TotalMergedCreatedByCopilot} " +
        $"MergedReviewedByCopilot={item.TotalMergedReviewedByCopilot} " +
        $"CreatedByCopilotRate={createdRate:P1} MergedCreatedByCopilotRate={mergedCreatedRate:P1}");
}

public sealed class UserUsageRow
{
    [JsonPropertyName("date")]
    public string Date { get; set; } = string.Empty;

    [JsonPropertyName("username")]
    public string? Username { get; set; }

    [JsonPropertyName("user_id")]
    public string? UserId { get; set; }

    [JsonPropertyName("pull_requests")]
    public PullRequests PullRequests { get; set; } = new();
}

public sealed class PullRequests
{
    [JsonPropertyName("total_created")]
    public int TotalCreated { get; set; }

    [JsonPropertyName("total_created_by_copilot")]
    public int TotalCreatedByCopilot { get; set; }

    [JsonPropertyName("total_reviewed")]
    public int TotalReviewed { get; set; }

    [JsonPropertyName("total_reviewed_by_copilot")]
    public int TotalReviewedByCopilot { get; set; }

    [JsonPropertyName("total_merged")]
    public int TotalMerged { get; set; }

    [JsonPropertyName("total_merged_created_by_copilot")]
    public int TotalMergedCreatedByCopilot { get; set; }

    [JsonPropertyName("total_merged_reviewed_by_copilot")]
    public int TotalMergedReviewedByCopilot { get; set; }
}
```

La invariante aquí es muy simple: ninguna métrica “asistida por Copilot” puede superar a su total correspondiente. Si ocurre, prefiero fallar pronto. En telemetría, **tragarte datos malos es peor que no tener datos**.

### Paso 2: ejecutarlo con un caso correcto y comprobar qué significa el resultado

Puedes crear una consola y lanzar el programa así:

```bash
dotnet new console -n CopilotPrMetrics
cp Program.cs CopilotPrMetrics/Program.cs
cp copilot-user-report.json CopilotPrMetrics/
cp team-map.json CopilotPrMetrics/
dotnet run --project CopilotPrMetrics -- copilot-user-report.json team-map.json
```

La salida esperable sería esta:

```text
Fecha=2026-12-04 Team=Payments ActiveUsers=2 Created=3 CreatedByCopilot=1 Reviewed=2 ReviewedByCopilot=1 Merged=2 MergedCreatedByCopilot=1 MergedReviewedByCopilot=1 CreatedByCopilotRate=33,3 % MergedCreatedByCopilotRate=50,0 %
Fecha=2026-12-04 Team=Platform ActiveUsers=1 Created=1 CreatedByCopilot=0 Reviewed=4 ReviewedByCopilot=0 Merged=1 MergedCreatedByCopilot=0 MergedReviewedByCopilot=0 CreatedByCopilotRate=0,0 % MergedCreatedByCopilotRate=0,0 %
```

¿Cómo sabes que ha salido bien? Yo miraría tres cosas. La primera: los usuarios se agrupan por `user_id` en el equipo correcto, no por `username`. La segunda: Carla aparece como usuaria activa del equipo Payments aunque tenga ceros en PR, algo que encaja con la nota del [changelog de GitHub](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports) sobre usuarios activos en Copilot con actividad de PR igual a cero. Y la tercera: las tasas salen de subconjuntos coherentes, no de una fórmula improvisada para “hacer bonito” el panel.

{{< figure src="/images/2026-12-07-como-medir-si-copilot-mueve-de-verdad-tu-flujo-de-entrega-con-la-nueva-telemetri/body-3.png" alt="Comparativa visual de equipos con actividad de PR y participación de Copilot" caption="Una vista útil no rankea personas: compara equipos, mezcla actividad y asistencia de Copilot, y deja claras las limitaciones de interpretación." >}}{{< /figure >}}

### Paso 3: provocar un caso límite que debe fallar

Ahora voy a romper los datos a propósito. Cambia `copilot-user-report.json` para que Bruno tenga más *merges* creados por Copilot que *merges* totales. Si tu proceso no se queja aquí, mala señal.

```json
[
  {
    "date": "2026-12-04",
    "username": "bruno.ops",
    "user_id": "1043",
    "pull_requests": {
      "total_created": 1,
      "total_created_by_copilot": 0,
      "total_reviewed": 4,
      "total_reviewed_by_copilot": 0,
      "total_merged": 1,
      "total_merged_created_by_copilot": 2,
      "total_merged_reviewed_by_copilot": 0
    }
  }
]
```

Y ejecútalo otra vez con el mismo comando:

```bash
dotnet run --project CopilotPrMetrics -- copilot-user-report.json team-map.json
```

La salida esperable sería esta:

```text
He detectado filas inconsistentes: una métrica asistida supera al total correspondiente o hay valores negativos.
- bruno.ops (1043) en 2026-12-04
```

El criterio aquí no es solo “que falle”, sino **que falle por el motivo correcto**. Es decir: que tu capa de ingestión identifique una inconsistencia semántica antes de que esa fila acabe convertida en una gráfica perfectamente presentable y perfectamente falsa.

### Cómo conectaría esto con la API real

En un entorno real, en lugar de cargar un JSON guardado a mano, tú llamarías al endpoint de métricas correspondiente a tu organización o empresa y persistirías la respuesta. No voy a inventarme aquí una ruta concreta que no aparece en el borrador, pero sí te diría que revises los requisitos de acceso y el ámbito admitido en el [anuncio oficial de la API](https://blog.github.com/changelog/2026-12-04-copilot-usage-metrics-api-adds-pull-request-activity-to-user-reports) y que uses como referencia el catálogo de campos de la [documentación de Copilot usage metrics](https://docs.github.com/en/copilot/reference/copilot-usage-metrics/copilot-usage-metrics?ref=doronkatz.com).

Lo importante, de cara al diseño, es que tu modelo interno trate el equipo como una dimensión derivada. La propia documentación deja claro que las métricas por equipo no vienen preagregadas; se construyen uniendo el informe por usuario con la relación de equipos. Ese detalle parece pequeño, pero condiciona cómo modelas la ingesta, los históricos y las correcciones de pertenencia.

### Cómo llevarlo a un dashboard útil sin engañarte a ti mismo

Con esta base, yo construiría vistas por día, por ventana de 28 días y por equipo. Eso ya te permite plantear preguntas bastante útiles sin convertir el sistema en una tesis doctoral. Por ejemplo: equipos con alta adopción pero baja creación o *merge* asistido; equipos donde Copilot revisa bastante pero luego no ves *merge* asociado; diferencias entre adopción diaria y *throughput* a 28 días; o repositorios con huecos de cobertura de revisión, apoyándote si hace falta en [repository insights](https://github.com/github/docs/blob/main/content/copilot/reference/copilot-usage-metrics/repository-insights-metrics.md).

Lo que yo no haría es convertir esta telemetría en un *ranking* de productividad individual. En serio: **esa es la trampa habitual**. Las propias definiciones de GitHub hablan de atribución, de dobles conteos en revisiones y de límites claros de cobertura. Esta señal funciona mejor como herramienta de plataforma y de *coaching* organizativo que como sistema de evaluación de personas.

### Mi conclusión

La incorporación de actividad de *pull requests* al informe por usuario de Copilot me parece una mejora pequeña en apariencia, pero muy práctica. Reduce bastante la fricción para construir cuadros de mando internos y, sobre todo, te permite conectar adopción de IA con señales reales del flujo de entrega dentro de la misma capa de datos.

Si yo tuviera que empezar mañana, haría exactamente esto: ingestión diaria del informe por usuario, *join* por `user_id`, agregación por equipo y unas cuantas validaciones duras para no publicar inconsistencias. A partir de ahí ya puedes discutir impacto con algo más serio que intuiciones. Y en *platform engineering*, eso ya es muchísimo.
