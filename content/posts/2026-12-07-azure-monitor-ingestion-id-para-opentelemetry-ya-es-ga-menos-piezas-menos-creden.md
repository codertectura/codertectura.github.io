---
title: 'Azure Monitor Ingestion ID para OpenTelemetry ya es GA: menos piezas, menos
  credenciales, la misma telemetría'
date: '2026-12-07T19:08:34+00:00'
draft: true
slug: azure-monitor-ingestion-id-para-opentelemetry-ya-es-ga-menos-piezas-menos-creden
description: 'Te enseño por qué Azure Monitor Ingestion ID para OpenTelemetry me parece
  una mejora práctica: quita tokens y proxies del camino sin cambiar tu modelo OTLP.'
categories:
- Azure
- Arquitectura de Software
- Inteligencia Artificial
tags:
- Azure Monitor
- OpenTelemetry
- Observabilidad
- Application Insights
- OTLP
- Azure
image: /images/2026-12-07-azure-monitor-ingestion-id-para-opentelemetry-ya-es-ga-menos-piezas-menos-creden/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-07T19:08:34+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/blog/azureobservabilityblog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally-available/4576683
    title: Azure Monitor Ingestion ID for OpenTelemetry is now generally available
      | Microsoft Community Hub
    published_date: '2026-11-25'
  - url: https://techcommunity.microsoft.com/t5/azure-observability-blog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally/ba-p/4576683
    title: Azure Monitor Ingestion ID for OpenTelemetry is now generally available
    published_date: '2026-12-06'
  - url: https://learn.microsoft.com/en-us/azure/azure-monitor/containers/opentelemetry-summary
    title: OpenTelemetry ingestion options - Azure Monitor | Microsoft Learn
    published_date: null
---

Si trabajas con OpenTelemetry de verdad —no solo en diagramas bonitos— seguramente te has pegado con el mismo muro que yo: OTLP es un estándar limpio, razonable y bastante agradecido… hasta que quieres enviar la telemetría directamente a tu backend de observabilidad. Ahí empiezan a aparecer identidades, tokens, proxies y una pequeña colección de piezas auxiliares que **no mejoran tu producto**; simplemente mantienen viva la tubería.

Por eso la disponibilidad general de [Azure Monitor Ingestion ID para OpenTelemetry](https://techcommunity.microsoft.com/blog/azureobservabilityblog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally-available/4576683) me parece relevante. No porque venga a reinventar OpenTelemetry, sino porque elimina fricción exactamente donde más molestaba. Y eso, en arquitectura, suele valer bastante más que una gran novedad con nombre rimbombante.

Mi tesis es muy simple: **esto no cambia OpenTelemetry; cambia quién soporta la complejidad**. Y esa diferencia importa muchísimo cuando el emisor no puede, o directamente no debe, gestionar credenciales de Microsoft Entra ID: navegador, móvil, edge, IoT, *runners* efímeros de CI o agentes de IA que solo saben hablar OTLP.

### Qué cambia exactamente con Ingestion ID

Tal y como explica el anuncio de [general availability de Azure Monitor Ingestion ID](https://techcommunity.microsoft.com/t5/azure-observability-blog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally/ba-p/4576683), ahora puedes enviar datos OTLP directamente a Azure Monitor sin configurar Entra ID, sin adquirir ni refrescar tokens y sin desplegar un servicio intermedio solo para adjuntar credenciales. La pieza central es una Data Collection Rule, o DCR: habilitas la ingesta no autenticada en esa DCR, defines uno o varios Ingestion IDs con nombre y los clientes apuntan al endpoint de ingesta de esa regla.

La consecuencia práctica es muy buena: tus SDKs y exportadores de OpenTelemetry **no tienen que aprender un modelo nuevo**. Tú sigues emitiendo trazas, logs o métricas por OTLP; lo único que cambia es el destino. Las transformaciones, los destinos y la experiencia posterior en Application Insights o Log Analytics siguen funcionando como hasta ahora.

{{< figure src="/images/2026-12-07-azure-monitor-ingestion-id-para-opentelemetry-ya-es-ga-menos-piezas-menos-creden/source-1.png" alt="Diagrama de la canalización de ingesta OpenTelemetry en Azure Monitor" caption="La idea clave es esta: instrumentación OpenTelemetry, endpoint OTLP, DCR y destinos de Azure Monitor, sin cambiar la experiencia posterior de análisis. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/azureobservabilityblog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally-available/4576683)" >}}{{< /figure >}}

### Dónde le veo más valor: navegador, edge y agentes de IA

Lo interesante aquí no es solo que “se pueda”, sino qué problemas deja de obligarte a resolver. El propio anuncio menciona [navegadores, móviles, IoT, CI/CD y agentes de código asistidos por IA](https://techcommunity.microsoft.com/blog/azureobservabilityblog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally-available/4576683), y justo ahí es donde yo veo el mayor desbloqueo.

En un backend clásico desplegado en Azure, puedes seguir usando identidades administradas, agentes o collectors centralizados. Perfecto. Pero en el navegador no quieres secretos; en móvil distribuir y rotar credenciales es un dolor operativo; en edge aprovisionar identidad a gran escala no sale gratis; y en muchos agentes de IA o herramientas de automatización lo único que tienes disponible es un exportador OTLP y poco más.

Hasta ahora, en esos casos, era muy fácil acabar montando un collector o un proxy solo para traducir “cliente sin identidad” a “backend con credenciales”. Ese patrón funciona, sí. Pero añade infraestructura, rutas de red, puntos de fallo y una responsabilidad operativa que muchas veces no tiene nada que ver con la observabilidad en sí.

**Si tu collector existe solo para pegar una credencial en tránsito, probablemente ya no debería existir.**

### El caso práctico que voy a montar

Voy a centrarme en un escenario muy concreto y reproducible: una aplicación web instrumentada con OpenTelemetry que envía una traza por OTLP/HTTP directamente a Azure Monitor usando una DCR con Ingestion ID habilitado.

La restricción operativa es la clave del ejercicio: **el cliente no puede gestionar tokens de Entra ID ni depender de un collector intermedio**. Esa es precisamente la situación donde esta novedad tiene sentido. La alternativa razonable sería exponer un OpenTelemetry Collector como pasarela, autenticado frente a Azure Monitor y usado por el frontend o por un servicio edge. Yo elegiría el nuevo enfoque cuando ese collector no aporta transformación, *routing* avanzado ni *buffering* relevante.

¿Cuándo deja de ser buena idea ir directo? Cuando sí necesitas capacidades propias del collector: filtrado complejo, *sampling* centralizado, *fan-out* a varios backends, colas persistentes, enriquecimiento avanzado o control fino de la salida en redes realmente inestables. OTLP directo simplifica mucho, pero **no sustituye todos los patrones de observabilidad**.

### Antes de empezar

Para seguir este recorrido necesitas lo siguiente:

- Una suscripción de Azure con permisos para leer y actualizar una Data Collection Rule y para consultar el recurso de Application Insights asociado.
- Una DCR de ingesta OTLP ya creada. Según [la guía publicada por Microsoft](https://techcommunity.microsoft.com/t5/azure-observability-blog/azure-monitor-ingestion-id-for-opentelemetry-is-now-generally/ba-p/4576683), la forma más rápida de tenerla es crear un recurso de Application Insights con soporte OTLP, que a su vez crea la DCR y los *workspaces* necesarios.
- Azure CLI instalada y una sesión iniciada con `az login`.
- `Jq` para modificar la definición JSON de la DCR sin romper el resto de la configuración.
- `Curl` para validar el comportamiento CORS del endpoint.
- Python 3 instalado para servir una página estática localmente.
- Un navegador moderno.
- Importante: el portal todavía no soporta esta configuración, así que la activación del Ingestion ID se hace mediante la API de Data Collection Rules con la versión **2025-05-11 o posterior**, tal y como indica el anuncio de GA.

Antes de tocar nada, da por hecho esta invariante: ya debes tener identificado el `resourceGroup`, el nombre de la DCR y el endpoint de ingesta que aparece en su definición actual. Si todavía no tienes eso claro, aún no estás en el punto de habilitar este flujo.

### Paso 1: leer la DCR actual y habilitar Ingestion ID

Aquí hay un detalle importante que Microsoft remarca en el anuncio: la operación de creación o actualización **reemplaza la DCR completa**. O sea, nada de improvisar un JSON nuevo “rápido” y cruzar los dedos. Yo leería primero la definición actual y después añadiría solo las propiedades necesarias, conservando streams, destinos y *data flows*.

```bash
RESOURCE_GROUP="rg-codertectura-observability"
DCR_NAME="dcr-retail-web-otlp"
SUBSCRIPTION_ID="11111111-2222-3333-4444-555555555555"
API_VERSION="2025-05-11"

# Leo la DCR actual para no perder streams, destinos ni data flows existentes
az monitor data-collection rule show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$DCR_NAME" \
  --output json > dcr-current.json

jq '.properties.enableUnauthenticatedIngestion = true
  | .properties.unauthenticatedIngestion = {
      "ingestionIds": [
        {
          "name": "otlp-browser",
          "allowedOrigins": [
            "http://localhost:8080",
            "https://app.contoso.com"
          ]
        }
      ]
    }' dcr-current.json > dcr-updated.json

az rest \
  --method put \
  --uri "https://management.azure.com/subscriptions/$SUBSCRIPTION_ID/resourceGroups/$RESOURCE_GROUP/providers/Microsoft.Insights/dataCollectionRules/$DCR_NAME?api-version=$API_VERSION" \
  --headers "Content-Type=application/json" \
  --body @dcr-updated.json
```

La línea importante de verdad es `enableUnauthenticatedIngestion = true`, porque es la que habilita este modo. Y `allowedOrigins` no es un adorno: en navegador define tu perímetro mínimo. Si lo abres de más, la simplificación arquitectónica te puede salir cara.

La salida esperada del `PUT` es la DCR actualizada. Lo que quieres ver es algo como esto dentro de `properties`:

```text
"properties": {
  "enableUnauthenticatedIngestion": true,
  "unauthenticatedIngestion": {
    "ingestionIds": [
      {
        "name": "otlp-browser",
        "allowedOrigins": [
          "http://localhost:8080",
          "https://app.contoso.com"
        ]
      }
    ]
  }
}
```

Cómo distinguir éxito de fracaso aquí es bastante directo:

- Si aparece `enableUnauthenticatedIngestion: true` y ves el `ingestionId`, el cambio se ha aplicado.
- Si no aparece esa sección, no has actualizado la DCR como esperabas.
- Si desaparecen streams o destinos anteriores, has sobrescrito mal la regla y toca reconstruir el JSON a partir del original.

{{< figure src="/images/2026-12-07-azure-monitor-ingestion-id-para-opentelemetry-ya-es-ga-menos-piezas-menos-creden/body-2.png" alt="Diagrama de una DCR con Ingestion ID y orígenes permitidos" caption="Habilitar la ingesta no autenticada en la DCR no elimina el control: desplaza el perímetro hacia la propia regla y sus orígenes permitidos." >}}{{< /figure >}}

### Paso 2: comprobar el borde de seguridad antes de instrumentar nada

Antes de meter un SDK en una aplicación, yo prefiero validar primero el borde más delicado: CORS. Como este modelo introduce `allowedOrigins`, tiene todo el sentido comprobar que el endpoint responde de forma distinta según el origen.

Voy a reutilizar la misma DCR y el mismo `ingestionId`. Para este paso necesitas el endpoint de ingesta OTLP de la DCR y la ruta de trazas. Después haré una petición `OPTIONS` simulando el *preflight* desde un origen permitido y desde otro que no lo está.

```bash
INGESTION_ENDPOINT="https://westeurope.ingest.monitor.azure.com"
OTLP_TRACES_PATH="/dataCollectionRules/dcr-retail-web-otlp/streams/Custom-OTLPTraces/api/v1/traces"

# Caso permitido: el origen está en allowedOrigins
curl -i -X OPTIONS "${INGESTION_ENDPOINT}${OTLP_TRACES_PATH}" \
  -H "Origin: http://localhost:8080" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type"

# Caso no permitido: mismo endpoint, origen distinto
curl -i -X OPTIONS "${INGESTION_ENDPOINT}${OTLP_TRACES_PATH}" \
  -H "Origin: http://localhost:9090" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type"
```

¿Qué espero observar? En el caso permitido, cabeceras CORS coherentes con el origen autorizado. En el no permitido, ausencia de esas cabeceras o una respuesta que no habilite el `POST` desde ese origen. No necesito fingir un código HTTP exacto para demostrar nada: lo que realmente separa éxito y fallo aquí es el comportamiento CORS que verá después el navegador.

Si ambos casos se comportan igual, revisa `allowedOrigins`. **El error más común en este escenario no será OpenTelemetry; será la política de origen.**

### Paso 3: instrumentar una página web y enviar una traza por OTLP/HTTP

Ahora sí. Voy a montar una página HTML mínima que crea una traza manual y la exporta por OTLP/HTTP directamente a Azure Monitor. El objetivo no es hacer un frontend serio; es demostrar el cambio arquitectónico: el navegador habla con Azure Monitor sin tokens y sin collector de por medio.

```html
<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>OTLP directo a Azure Monitor</title>
  <script type="module">
    import { WebTracerProvider } from 'https://esm.sh/@opentelemetry/sdk-trace-web';
    import { BatchSpanProcessor } from 'https://esm.sh/@opentelemetry/sdk-trace-base';
    import { OTLPTraceExporter } from 'https://esm.sh/@opentelemetry/exporter-trace-otlp-http';
    import { trace, SpanStatusCode } from 'https://esm.sh/@opentelemetry/api';

    const exporter = new OTLPTraceExporter({
      url: 'https://westeurope.ingest.monitor.azure.com/dataCollectionRules/dcr-retail-web-otlp/streams/Custom-OTLPTraces/api/v1/traces'
    });

    const provider = new WebTracerProvider({
      spanProcessors: [new BatchSpanProcessor(exporter)] // Agrupo y envío por lotes, que es lo razonable en navegador
    });

    provider.register();

    const tracer = trace.getTracer('retail-web');

    async function sendDemoSpan() {
      const span = tracer.startSpan('checkout-preview');
      span.setAttribute('app.section', 'cart');
      span.setAttribute('feature.flag', 'ingestion-id');
      span.setAttribute('user.tier', 'anonymous');

      try {
        const response = await fetch('https://httpbin.org/status/200', { method: 'GET', mode: 'cors' });

        if (!response.ok) {
          span.setStatus({ code: SpanStatusCode.ERROR, message: `HTTP ${response.status}` });
        } else {
          span.setStatus({ code: SpanStatusCode.OK });
        }
      } catch (error) {
        span.recordException(error);
        span.setStatus({ code: SpanStatusCode.ERROR, message: String(error) });
      } finally {
        span.end();
      }
    }

    window.addEventListener('load', () => {
      document.getElementById('send-span').addEventListener('click', () => {
        void sendDemoSpan();
      });
    });
  </script>
</head>
<body>
  <button id="send-span">Enviar traza</button>
</body>
</html>
```

He endurecido un poco el ejemplo por una razón muy concreta: si la petición HTTP falla o devuelve un estado no satisfactorio, la traza lo refleja correctamente con `SpanStatusCode.ERROR`. Es una tontería pequeña, pero ayuda a que la demo se comporte más como una aplicación real y menos como una maqueta optimista.

La parte importante, en cualquier caso, sigue siendo el exportador `OTLPTraceExporter` apuntando al endpoint de la DCR. Ahí está el cambio de verdad. No hay adquisición de token, ni OAuth, ni *sidecar*, ni collector. Solo OTLP/HTTP.

Para servir la página desde un origen permitido:

```bash
python3 -m http.server 8080
```

Abre `http://localhost:8080`, pulsa el botón y mira la pestaña de red del navegador. La invariante correcta es esta: debe aparecer una petición `POST` al endpoint OTLP de Azure Monitor iniciada por el propio navegador.

Si eso ocurre, ya has validado la eliminación del salto intermedio.

{{< figure src="/images/2026-12-07-azure-monitor-ingestion-id-para-opentelemetry-ya-es-ga-menos-piezas-menos-creden/body-3.png" alt="Diagrama del flujo directo desde navegador a Azure Monitor sin collector" caption="En el escenario de navegador, el cambio importante es arquitectónico: la traza viaja por OTLP directamente al endpoint de Azure Monitor, sin token ni proxy intermedio." >}}{{< /figure >}}

### Paso 4: verificar el caso de éxito y el caso de fallo real

Aquí es donde merece la pena ser estricto. En este tipo de cambios, “parece que funciona” no basta. Yo quiero distinguir tres estados distintos:

1. El navegador puede emitir la petición.
2. El origen está permitido por CORS.
3. La telemetría llega al backend esperado.

El fallo más fácil de reproducir es cambiar el puerto local para salirte de `allowedOrigins`. Si sirves exactamente el mismo HTML desde `http://localhost:9090`, el navegador debería bloquear la exportación.

```bash
python3 -m http.server 9090
```

El comportamiento esperado sería algo así:

```text
Desde http://localhost:8080:
- El navegador envía POST al endpoint OTLP de Azure Monitor.
- No aparece error CORS en consola.
- La traza queda disponible para explorarla en Azure Monitor o Application Insights.

Desde http://localhost:9090:
- El navegador intenta resolver el preflight CORS y falla.
- Aparece un error CORS en consola o la petición queda bloqueada.
- La traza no se ingiere.
```

Esta comparación vale mucho porque te da una señal muy limpia:

- Si `8080` funciona y `9090` falla, el canal directo está bien configurado y el perímetro actúa como esperas.
- Si fallan ambos, revisa el endpoint, la ruta OTLP y la configuración de la DCR.
- Si funcionan ambos, has abierto más de la cuenta. Y eso no es una “comodidad”; es una mala configuración.

### Cómo comparo este diseño con un collector tradicional

Si me preguntas qué haría yo en una hoja de ruta sensata, lo resumiría así:

- **Usaría Ingestion ID directo** cuando el cliente ya habla OTLP y el collector no aporta lógica operativa importante.
- **Mantendría un collector** cuando necesito *buffering*, reintentos avanzados, enriquecimiento, *sampling* global, *fan-out* o una política de red más controlada.

La novedad no invalida el collector. Lo que invalida es el collector como simple «adaptador de credenciales». Y, sinceramente, me parece una limpieza arquitectónica muy sana.

Además, esta pieza encaja bastante bien con [las opciones de ingesta OpenTelemetry que resume Azure Monitor](https://learn.microsoft.com/en-us/azure/azure-monitor/containers/opentelemetry-summary). No hay un único camino correcto: hay varios patrones según el entorno y las necesidades operativas. AKS, máquinas virtuales o servidores híbridos siguen teniendo sentido con agentes o integraciones gestionadas. Pero navegador, móvil, edge ligero y agentes de IA juegan otra partida.

### Qué me llevo de esta GA

Lo importante de esta GA no es que Azure Monitor “también” soporte otra vía de entrada. Lo importante es que **reduce complejidad accidental** en una parte del stack donde antes era demasiado fácil terminar desplegando infraestructura auxiliar para resolver un problema de autenticación, no de observabilidad.

Si tu pipeline OTLP estaba condicionado por la imposibilidad de usar Entra ID en el emisor, esta capacidad te da una salida bastante más natural. Menos piezas, menos saltos, menos superficie de fallo. Y si estás construyendo experiencias en navegador, dispositivos edge o agentes asistidos por IA, esa reducción de fricción puede ser justo la diferencia entre instrumentar bien desde el principio o dejar la telemetría para “más adelante” (ya sabes, ese cajón donde tantas cosas van a morir).

Yo, desde luego, revisaría cualquier collector que hoy exista solo para adjuntar credenciales. Puede que siga teniendo sentido. Pero ahora, por fin, también puede desaparecer con criterio.
