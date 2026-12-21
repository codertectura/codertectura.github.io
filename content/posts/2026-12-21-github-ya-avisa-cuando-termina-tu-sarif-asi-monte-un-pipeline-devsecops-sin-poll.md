---
title: 'GitHub ya avisa cuando termina tu SARIF: así monté un pipeline DevSecOps sin
  polling'
date: '2026-12-21T14:59:19+00:00'
draft: true
slug: github-ya-avisa-cuando-termina-tu-sarif-asi-monte-un-pipeline-devsecops-sin-poll
description: GitHub incorpora un webhook de finalización para SARIF y, sinceramente,
  esto cambia bastante la automatización de code scanning. Te enseño un flujo reproducible
  para dejar de hacer polling y reaccionar por evento.
categories:
- Arquitectura de Software
- Azure
tags:
- GitHub
- DevSecOps
- Code Scanning
- SARIF
- Webhooks
- Seguridad
image: /images/2026-12-21-github-ya-avisa-cuando-termina-tu-sarif-asi-monte-un-pipeline-devsecops-sin-poll/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-21T14:59:19+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion
    title: Code scanning webhook for completed SARIF uploads - GitHub Changelog
    published_date: '2026-12-21'
  - url: https://blog.github.com/security/adding-custom-codeql-queries-to-code-scanning
    title: Adding custom CodeQL queries to Code Scanning - The GitHub Blog
    published_date: '2026-12-18'
  - url: https://docs.github.com/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/use-with-existing-ci-system
    title: Using code scanning with your existing CI system - GitHub Docs
    published_date: null
---

Hay mejoras pequeñas que parecen poca cosa… hasta que te quitan complejidad real de encima. A mí eso me ha pasado con el nuevo evento `code_scanning_analysis` de GitHub para saber cuándo ha terminado el procesamiento de una subida SARIF. Según el [changelog de GitHub sobre este nuevo webhook](https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion), ahora puedo esperar un evento `completed` en lugar de quedarme consultando la API en bucle para averiguar si el análisis ya está listo. **No es solo comodidad: es una forma bastante más limpia de diseñar automatización de seguridad orientada a eventos.**

Si tú ya subes resultados SARIF desde GitHub Actions o desde un CI externo, aquí hay valor inmediato. GitHub explica que el evento llega tanto si el procesamiento termina bien como si falla; que, cuando sale bien, el payload incluye una URL de API para las analíticas de esa subida; y que, cuando sale mal, devuelve errores saneados. Además, si la subida venía de GitHub Actions, el payload incorpora datos del `workflow_run` para correlacionarlo con la ejecución que generó el SARIF. Y eso encaja con un patrón que a mí me gusta mucho más: subir, esperar evento y reaccionar; no subir y luego empezar a “preguntar cada X segundos” como si el sistema no supiera avisarte.

### Por qué este cambio importa de verdad

Hasta ahora, una integración algo seria con code scanning tenía una parte bastante fea. Tú generabas SARIF, lo subías a GitHub y, si querías encadenar algo que dependiera del resultado final, te tocaba consultar la API periódicamente. Ese *polling* consume llamadas, añade latencia artificial, mete lógica de reintentos donde no debería y, sobre todo, hace que tu automatización dependa de temporizadores en lugar de depender de hechos.

La diferencia arquitectónica aquí no es estética; es de modelo mental. Con *polling*, tu sistema “supone” cuándo podría haber terminado el proceso. Con webhook, tu sistema **reacciona cuando realmente ha ocurrido**. En DevSecOps esto simplifica la correlación, reduce ruido y te deja un receptor muy pequeño y muy determinista: recibe evento, valida tipo y estado, consulta la URL de análisis si existe y ejecuta el siguiente paso.

Donde yo le veo más valor es cuando usas [code scanning con un sistema de CI externo](https://docs.github.com/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/use-with-existing-ci-system). Esa guía ya deja claro que puedes analizar fuera de GitHub y subir resultados SARIF después, autenticándote con un token o una GitHub App con permiso `security_events` de escritura. Lo nuevo no sustituye nada de eso. Lo completa. Ahora puedes cerrar el bucle sin meter un mecanismo de espera artificial entre medias.

{{< figure src="/images/2026-12-21-github-ya-avisa-cuando-termina-tu-sarif-asi-monte-un-pipeline-devsecops-sin-poll/body-1.png" alt="Diagrama del flujo dirigido por eventos para una subida SARIF" caption="Del SARIF al webhook: el punto clave es reaccionar al fin real del procesamiento, no a un temporizador." >}}{{< /figure >}}

### El escenario que voy a montar

Voy a montar un flujo simple y reproducible con una restricción operativa muy concreta: **quiero lanzar una automatización solo cuando GitHub haya terminado de procesar una subida SARIF, y quiero distinguir claramente éxito de fallo sin consultar la API en bucle**.

La alternativa plausible es el *polling* clásico: subir SARIF, esperar 10 segundos, consultar; si no está, volver a esperar; repetir hasta *timeout*. Funciona, claro. Pero a mí me parece un diseño peor porque acopla la integración a un tiempo de espera arbitrario. Mi elección aquí es un receptor HTTP mínimo en .NET que escucha `code_scanning_analysis`, procesa solo la acción `completed` y, si el evento trae una URL de análisis, la deja lista para el siguiente paso del pipeline.

¿Cuándo deja de ser suficiente este enfoque? Cuando necesitas alta disponibilidad, verificación criptográfica de firmas, persistencia de eventos, idempotencia fuerte y *fan-out* a varios consumidores. En ese momento yo ya no me quedaría con un proceso local escuchando HTTP: lo movería a un servicio desplegado detrás de una cola o de un bus de eventos. Pero para entender el cambio y tenerlo funcionando hoy, este enfoque es perfecto.

### Antes de empezar

Necesitas esto:

- Un repositorio en GitHub con code scanning habilitado o compatible con subida SARIF, tal y como describe [la guía para usar code scanning con un CI existente](https://docs.github.com/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/use-with-existing-ci-system).
- Un token o una GitHub App con permiso `security_events` de escritura para subir resultados SARIF, como indica [la documentación de integración con CI externo](https://docs.github.com/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/use-with-existing-ci-system).
- Un webhook configurado en el repositorio o en tu GitHub App, suscrito al evento `code_scanning_analysis`, según explica [el anuncio del nuevo webhook de finalización SARIF](https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion).
- .NET SDK instalado para ejecutar un receptor HTTP local.
- `Curl` para simular entregas del webhook y probar tanto el camino correcto como el de error.

Resultado observable esperado antes de seguir: debes tener una URL receptora configurada en GitHub o, si todavía no quieres conectarla al repositorio, al menos un servicio local preparado para recibir un `POST` JSON con la cabecera `X-GitHub-Event`.

### Paso 1: levantar un receptor mínimo para `code_scanning_analysis`

Yo voy a usar una Minimal API en .NET porque aquí encaja muy bien: poco código, lectura directa y nada de ceremonias innecesarias. El receptor hará cuatro cosas, y ninguna sobra:

1. Verificar que el evento es `code_scanning_analysis`.
2. Deserializar el payload con tolerancia a JSON incompleto.
3. Filtrar solo la acción `completed`.
4. Distinguir correctamente entre `succeeded` y `failed`, extrayendo `analyses_url` o errores saneados.

```csharp
using System.Text.Json;
using System.Text.Json.Serialization;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();

app.MapPost("/github/webhooks/code-scanning", async (HttpRequest request, ILogger<Program> logger) =>
{
    var githubEvent = request.Headers["X-GitHub-Event"].ToString();
    if (!string.Equals(githubEvent, "code_scanning_analysis", StringComparison.OrdinalIgnoreCase))
    {
        logger.LogWarning("Evento ignorado: {GitHubEvent}", githubEvent);
        return Results.Accepted(new { ignored = true, reason = "unexpected_event" });
    }

    CodeScanningAnalysisWebhook? payload;

    try
    {
        payload = await JsonSerializer.DeserializeAsync<CodeScanningAnalysisWebhook>(
            request.Body,
            new JsonSerializerOptions(JsonSerializerDefaults.Web)
        );
    }
    catch (JsonException ex)
    {
        logger.LogWarning(ex, "Payload JSON no válido");
        return Results.BadRequest(new { error = "invalid_json" });
    }

    if (payload is null)
    {
        logger.LogWarning("Payload vacío");
        return Results.BadRequest(new { error = "empty_payload" });
    }

    if (!string.Equals(payload.Action, "completed", StringComparison.OrdinalIgnoreCase))
    {
        logger.LogInformation("Acción ignorada: {Action}", payload.Action);
        return Results.Ok(new { ignored = true, reason = "action_not_completed" });
    }

    var analysis = payload.CodeScanningAnalysis;
    if (analysis is null)
    {
        logger.LogWarning("Falta el nodo code_scanning_analysis");
        return Results.BadRequest(new { error = "missing_code_scanning_analysis" });
    }

    var repository = payload.Repository?.FullName;
    var workflowRunId = payload.WorkflowRun?.Id;

    if (string.Equals(analysis.ProcessingStatus, "succeeded", StringComparison.OrdinalIgnoreCase))
    {
        if (string.IsNullOrWhiteSpace(analysis.AnalysesUrl))
        {
            logger.LogWarning(
                "Evento completed con succeeded pero sin analyses_url para {Repo}. Workflow run: {RunId}",
                repository,
                workflowRunId);

            return Results.BadRequest(new
            {
                error = "missing_analyses_url_for_succeeded_status",
                repository,
                workflow_run_id = workflowRunId
            });
        }

        logger.LogInformation(
            "SARIF procesado correctamente para {Repo}. Analysis API URL: {AnalysesUrl}. Workflow run: {RunId}",
            repository,
            analysis.AnalysesUrl,
            workflowRunId);

        return Results.Ok(new
        {
            status = "completed",
            processing_status = analysis.ProcessingStatus,
            analyses_url = analysis.AnalysesUrl,
            repository,
            workflow_run_id = workflowRunId
        });
    }

    var sanitizedErrors = analysis.SanitizedErrors?.Where(static e => !string.IsNullOrWhiteSpace(e)).ToArray()
        ?? Array.Empty<string>();

    logger.LogError(
        "SARIF procesado con error para {Repo}. Errores: {Errors}",
        repository,
        string.Join(" | ", sanitizedErrors));

    return Results.Ok(new
    {
        status = "completed",
        processing_status = analysis.ProcessingStatus,
        errors = sanitizedErrors,
        repository,
        workflow_run_id = workflowRunId
    });
});

app.Run("http://0.0.0.0:5078");

public sealed record CodeScanningAnalysisWebhook(
    [property: JsonPropertyName("action")] string? Action,
    [property: JsonPropertyName("repository")] RepositoryInfo? Repository,
    [property: JsonPropertyName("workflow_run")] WorkflowRunInfo? WorkflowRun,
    [property: JsonPropertyName("code_scanning_analysis")] CodeScanningAnalysisInfo? CodeScanningAnalysis
);

public sealed record RepositoryInfo(
    [property: JsonPropertyName("full_name")] string? FullName
);

public sealed record WorkflowRunInfo(
    [property: JsonPropertyName("id")] long? Id
);

public sealed record CodeScanningAnalysisInfo(
    [property: JsonPropertyName("processing_status")] string? ProcessingStatus,
    [property: JsonPropertyName("analyses_url")] string? AnalysesUrl,
    [property: JsonPropertyName("errors")] string[]? SanitizedErrors
);
```

Lo importante aquí no es el *hosting*; es el contrato. El [changelog de GitHub que anuncia este evento](https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion) deja claro que `completed` llega tanto en éxito como en fallo. Por eso yo no trato `completed` como “todo correcto”, sino como “ya puedes decidir”. **Ese matiz evita un error bastante clásico: confundir fin de proceso con resultado válido.**

Para arrancarlo:

```bash
dotnet run
```

Salida esperada:

```text
Now listening on: http://0.0.0.0:5078
Application started. Press Ctrl+C to shut down.
```

Si no ves el puerto escuchando, todavía no tiene sentido probar el webhook. Parece obvio, sí, pero ya sabes cómo van estas cosas a las ocho de la tarde con café frío al lado.

{{< figure src="/images/2026-12-21-github-ya-avisa-cuando-termina-tu-sarif-asi-monte-un-pipeline-devsecops-sin-poll/body-2.png" alt="Esquema del payload relevante del webhook code_scanning_analysis" caption="Los campos que yo vigilaría primero: acción, estado de procesamiento, URL de análisis, repositorio y workflow run." >}}{{< /figure >}}

### Paso 2: probar el camino correcto con un `completed` exitoso

Ahora voy a simular el caso útil: GitHub ya ha terminado de procesar la subida SARIF y devuelve una URL de análisis que mi automatización puede consumir después.

Primero creo el JSON de entrada:

```json
{
  "action": "completed",
  "repository": {
    "full_name": "codertectura/devsecops-demo"
  },
  "workflow_run": {
    "id": 8421
  },
  "code_scanning_analysis": {
    "processing_status": "succeeded",
    "analyses_url": "https://api.github.com/repos/codertectura/devsecops-demo/code-scanning/analyses?tool_name=CodeQL",
    "errors": []
  }
}
```

Y lo envío al receptor con la cabecera correcta:

```bash
curl -i \
  -X POST http://localhost:5078/github/webhooks/code-scanning \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: code_scanning_analysis" \
  --data-binary @success-event.json
```

Respuesta esperada:

```text
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"completed","processing_status":"succeeded","analyses_url":"https://api.github.com/repos/codertectura/devsecops-demo/code-scanning/analyses?tool_name=CodeQL","repository":"codertectura/devsecops-demo","workflow_run_id":8421}
```

Y en el log deberías ver algo equivalente a esto:

```text
info: Program[0]
      SARIF procesado correctamente para codertectura/devsecops-demo. Analysis API URL: https://api.github.com/repos/codertectura/devsecops-demo/code-scanning/analyses?tool_name=CodeQL. Workflow run: 8421
```

La señal de éxito aquí no es solo el `200 OK`. Lo que de verdad importa es el invariante funcional: **si `processing_status` es `succeeded`, tu receptor dispone de una `analyses_url` concreta para continuar la automatización**. A partir de ahí ya podrías consultar la API, registrar el resultado en tu sistema o correlacionarlo con `workflow_run.id` para anotar una PR o actualizar un tablero interno.

### Paso 3: probar el camino de error sin cambiar de arquitectura

Aquí es donde este webhook, sinceramente, me gana del todo. Antes, con *polling*, distinguir entre “todavía no está” y “ha terminado mal” te obligaba a meter más lógica en el cliente. Ahora el propio evento de finalización te da esa separación de forma natural.

Creo un segundo payload con fallo de procesamiento:

```json
{
  "action": "completed",
  "repository": {
    "full_name": "codertectura/devsecops-demo"
  },
  "workflow_run": {
    "id": 8421
  },
  "code_scanning_analysis": {
    "processing_status": "failed",
    "analyses_url": null,
    "errors": [
      "SARIF rechazado: el resultado no incluye runs válidos",
      "No se pudo asociar la subida al commit indicado"
    ]
  }
}
```

Lo envío exactamente igual que antes:

```bash
curl -i \
  -X POST http://localhost:5078/github/webhooks/code-scanning \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: code_scanning_analysis" \
  --data-binary @failure-event.json
```

Respuesta esperada:

```text
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"completed","processing_status":"failed","errors":["SARIF rechazado: el resultado no incluye runs válidos","No se pudo asociar la subida al commit indicado"],"repository":"codertectura/devsecops-demo","workflow_run_id":8421}
```

Y el log:

```text
fail: Program[0]
      SARIF procesado con error para codertectura/devsecops-demo. Errores: SARIF rechazado: el resultado no incluye runs válidos | No se pudo asociar la subida al commit indicado
```

Esto demuestra exactamente la mejora operativa: el flujo de éxito y el de error usan el mismo contrato de entrada y la misma señal de finalización. No necesito *timers* distintos ni umbrales de *timeout* para decidir si “probablemente algo ha salido mal”. **Cuando GitHub termina, me lo dice; y además me dice cómo ha terminado.**

### Paso 4: probar un caso límite que conviene no tragarse sin más

Hay un caso frontera que yo prefiero cortar de raíz: un evento con `processing_status = succeeded` pero sin `analyses_url`. Según el [anuncio del webhook](https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion), el caso exitoso incluye esa URL. Así que, si no llega, para mí no es un “éxito raro”; es una inconsistencia que conviene rechazar explícitamente.

Payload de prueba:

```json
{
  "action": "completed",
  "repository": {
    "full_name": "codertectura/devsecops-demo"
  },
  "workflow_run": {
    "id": 8421
  },
  "code_scanning_analysis": {
    "processing_status": "succeeded",
    "analyses_url": null,
    "errors": []
  }
}
```

Petición:

```bash
curl -i \
  -X POST http://localhost:5078/github/webhooks/code-scanning \
  -H "Content-Type: application/json" \
  -H "X-GitHub-Event: code_scanning_analysis" \
  --data-binary @success-without-url-event.json
```

Respuesta esperada:

```text
HTTP/1.1 400 Bad Request
Content-Type: application/json; charset=utf-8

{"error":"missing_analyses_url_for_succeeded_status","repository":"codertectura/devsecops-demo","workflow_run_id":8421}
```

Esta comprobación parece pequeña, pero a mí me gusta endurecerla porque evita que el siguiente paso del pipeline trabaje con un “éxito” que en realidad no se puede explotar. Y, de nuevo, **no hay magia**: solo una validación de contrato donde toca.

{{< figure src="/images/2026-12-21-github-ya-avisa-cuando-termina-tu-sarif-asi-monte-un-pipeline-devsecops-sin-poll/body-3.png" alt="Comparativa visual entre polling y webhook para esperar el resultado de code scanning" caption="Polling frente a evento: mismo objetivo, pero con costes operativos muy distintos." >}}{{< /figure >}}

### Dónde encaja con CodeQL y con CI externo

Si trabajas con [CodeQL en configuración avanzada y consultas personalizadas](https://blog.github.com/security/adding-custom-codeql-queries-to-code-scanning), este cambio viene muy bien para automatizaciones posteriores al análisis: por ejemplo, disparar una comprobación adicional solo cuando el procesamiento del SARIF ya se ha cerrado de verdad. Y si trabajas con [un CI externo que sube SARIF a GitHub](https://docs.github.com/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/use-with-existing-ci-system), yo diría que el beneficio es todavía más claro, porque ahí era muy tentador acabar montando tu propio mecanismo de espera.

La clave práctica es esta: el webhook no sustituye la subida SARIF ni el motor de análisis. Lo que hace es mejorar el punto de sincronización entre GitHub y tus automatismos. En otras palabras, **te da una frontera de consistencia mucho más útil**. Ya no reaccionas a una subida “aceptada”, sino a un procesamiento “terminado”. Y eso, en sistemas distribuidos, cambia bastante la película.

### Qué haría yo en el siguiente paso

Si después de esta prueba quieres llevarlo a un entorno serio, yo haría cuatro mejoras muy concretas:

- Verificar la firma del webhook antes de procesar el payload.
- Persistir un identificador de correlación por repositorio y `workflow_run.id`.
- Hacer idempotente la acción posterior para tolerar reintentos de entrega.
- Separar recepción y procesamiento con una cola si esperas picos de eventos.

Con eso pasas de una demo útil a una pieza bastante sólida de tu pipeline DevSecOps. Y sí, sigue siendo el mismo patrón. Solo que ya vestido para salir a producción.

### Mi conclusión

A mí este cambio me parece uno de esos detalles que mejoran muchísimo la experiencia de integración aunque no suenen espectaculares. El nuevo evento de finalización para SARIF que describe [GitHub en su changelog](https://blog.github.com/changelog/2026-12-21-new-webhook-event-for-sarif-processing-completion) elimina una necesidad muy común y muy poco elegante: estar preguntando a la API si ya ha terminado el procesamiento.

Si tú ya subes SARIF, yo no lo dudaría: migraría cualquier automatización basada en *polling* a un modelo orientado a eventos. Ganas simplicidad, reduces acoplamiento temporal y haces que tu pipeline de seguridad se comporte más como un sistema moderno y menos como un script impaciente esperando noticias.
