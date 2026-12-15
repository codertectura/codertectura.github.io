---
title: 'GitHub Copilot ya no solo conversa: ahora puedo incrustar herramientas en
  CLI, VS Code, app y SDK'
date: '2026-12-15T01:23:32+00:00'
draft: true
slug: github-copilot-ya-no-solo-conversa-ahora-puedo-incrustar-herramientas-en-cli-vs
description: Programmatic tool calling cambia Copilot de asistente interactivo a motor
  reutilizable. Te enseño un flujo reproducible con CLI y SDK y dónde encaja de verdad.
categories:
- Inteligencia Artificial
- Arquitectura de Software
- .NET
tags:
- GitHub Copilot
- Developer Tooling
- CLI
- VS Code
- SDK
- Automatización
image: /images/2026-12-15-github-copilot-ya-no-solo-conversa-ahora-puedo-incrustar-herramientas-en-cli-vs/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-15T01:23:32+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot
    title: Programmatic tool calling in GitHub Copilot - GitHub Changelog
    published_date: '2026-12-10'
  - url: https://blog.github.com/changelog/2026-12-12-decision-models-in-github-copilot-cli-and-sdk
    title: Decision models in GitHub Copilot - GitHub Changelog
    published_date: null
  - url: https://github.github.com/copilot-sdk-java/1.0.17
    title: 'GitHub Copilot SDK for Java – GitHub Copilot SDK :: Java'
    published_date: null
---

Si llevas tiempo usando GitHub Copilot, seguramente lo has vivido como yo lo había vivido hasta ahora: un copiloto conversacional. Le pides algo, te responde, quizá llama a una herramienta, vuelve al modelo y repite. Lo interesante de [programmatic tool calling en GitHub Copilot](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot) es que ese patrón cambia bastante. **Ya no hablo solo de “usar Copilot”, sino de incrustarlo dentro de un flujo reproducible** que puedo activar desde la CLI, desde una app, desde VS Code o desde un SDK.

Mi lectura aquí es bastante clara. Sí, es una mejora de producto. Pero sobre todo me parece una mejora de arquitectura para *tooling*. Si el mismo contrato de herramientas sirve en varios clientes, yo puedo diseñar una vez el flujo y ejecutarlo donde más sentido tenga: terminal, editor o automatización programática. Y eso, para tareas encadenadas y predecibles, vale bastante más que una respuesta bonita en una ventana de chat.

### Qué cambia exactamente

Según [el anuncio oficial de GitHub](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot), Copilot puede escribir un pequeño programa JavaScript y ejecutarlo mediante `run_program` para encadenar llamadas dependientes, iterar, filtrar salidas grandes y devolver solo el resultado final. La diferencia práctica es importante: el modelo **no necesita volver tras cada llamada individual** a una herramienta. Hay menos idas y vueltas, menos ruido en contexto y menos gasto de tokens en pasos mecánicos.

También me parece relevante el detalle del aislamiento, porque aquí es donde mucha gente levanta la ceja (con razón). Ese programa se ejecuta localmente en un entorno JavaScript restringido, sin acceso directo al sistema de ficheros, a la red o a la shell fuera de las herramientas ya expuestas por Copilot. Además, [siguen aplicando los prompts de permisos, hooks y sandbox habituales](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot). Es decir: **no es una puerta trasera**. Es una forma más eficiente de orquestar lo que ya podías permitir de forma explícita.

{{< figure src="/images/2026-12-15-github-copilot-ya-no-solo-conversa-ahora-puedo-incrustar-herramientas-en-cli-vs/body-1.png" alt="Diagrama del flujo unificado de herramientas de GitHub Copilot" caption="Un mismo contrato de herramientas puede atravesar CLI, app, VS Code y SDK sin rediseñar el flujo." >}}{{< /figure >}}

### Por qué esto me parece más importante que otra feature de chat

Aquí está mi tesis: el valor no está en que Copilot “haga más cosas”, sino en que **el contrato de herramientas pasa a ser portable entre superficies**. Si diseño una herramienta o un flujo para resolver una tarea concreta, puedo imaginar la misma capacidad:

- En la CLI, para scripts o uso *headless*;
- En VS Code, para tareas desde el editor;
- En la app, para un flujo más guiado;
- En un SDK, para integrarlo en una aplicación o en un agente propio.

Eso acerca Copilot a una pieza de plataforma. Y cuando una capacidad deja de ser exclusivamente interactiva y se vuelve programable, cambia el tipo de decisiones que tomo como arquitecto o como desarrollador. Ya no estoy pensando solo en prompts “que suenen bien”; empiezo a pensar en contratos, invariantes, observabilidad y reutilización.

### Antes de empezar

Si quieres reproducir el ejemplo de este artículo de principio a fin, yo partiría de estos prerrequisitos reales:

- Tener **GitHub Copilot CLI 1.0.123 o superior** para activar programmatic tool calling en CLI, tal y como indica [el changelog oficial](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot).
- Tener **Visual Studio Code 1.150.0 o superior** si luego quieres comprobar el mismo comportamiento desde el editor, también según [el mismo anuncio](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot).
- Tener instalado **Java 17 o superior** para usar el SDK de Java; la [documentación del SDK de GitHub Copilot para Java 1.0.17](https://github.github.com/copilot-sdk-java/1.0.17) recomienda JDK 25, pero exige como mínimo Java 17.
- Tener disponible en el `PATH` **GitHub Copilot CLI 1.0.55 o superior** para que el [SDK de Java](https://github.github.com/copilot-sdk-java/1.0.17) pueda apoyarse en la CLI. En este artículo, como ya necesito 1.0.123+ para programmatic tool calling, esa condición queda cubierta.
- Haber iniciado sesión y contar con un plan de GitHub Copilot habilitado. Las novedades descritas están en **public preview**.
- Estar dispuesto a aprobar prompts de permisos durante la sesión, porque las llamadas a herramientas siguen pasando por el circuito normal de autorización.

El caso práctico que voy a montar es una triage local de incidencias. La restricción operativa es sencilla pero muy útil: quiero clasificar varias incidencias en un formato final estable, y quiero que ese flujo sea consistente en varios clientes. La alternativa plausible sería dejar que el modelo responda en modo chat clásico, con una llamada de herramienta cada vez y reinyectando cada resultado en contexto. Para una demo vale. Para una rutina repetible, empieza a sobrar latencia, contexto y ruido.

### El caso práctico: una triage local de incidencias reproducible

Voy a usar una carga de trabajo sencilla pero realista: recibir una lista de incidencias en texto, clasificarlas por severidad y devolver únicamente un resumen final en JSON, listo para actuar sobre él. La idea no es “hacer magia” (que ya sabes que yo desconfío bastante de esa palabra), sino fijar un contrato muy cerrado para poder repetirlo desde código y desde terminal.

¿Por qué elijo este diseño? Porque me permite comprobar algo muy concreto: que el valor de la feature no está en una respuesta más vistosa, sino en que **puedo sostener el mismo patrón de trabajo en varias superficies**. ¿Y cuándo deja de funcionar bien este enfoque? Cuando el proceso necesita integración empresarial profunda, persistencia de estado larga o acceso a sistemas externos que no estén modelados como herramientas disponibles en Copilot. Ahí yo ya pensaría en una capa de orquestación propia y en Copilot como componente, no como *runtime* principal.

### Paso 1: activar programmatic tool calling en la CLI

Primero activo la característica en la CLI. El propio anuncio deja claro que está **desactivada por defecto** durante la vista previa pública.

```bash
copilot /settings programmaticToolCalling on
```

Después reinicio la CLI, porque [el changelog de GitHub](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot) indica explícitamente ese paso.

El invariante observable aquí es simple: la configuración debe quedar activada para las nuevas sesiones. Si no reinicias, es muy fácil pensar que la feature no funciona cuando en realidad sigues dentro de una sesión anterior. Y sí, es el típico detalle tonto que te hace perder veinte minutos (pregúntame cómo lo sé).

### Paso 2: implementar el flujo con el SDK de Java

Voy a usar el SDK oficial de Java porque la fuente sí me da versión, dependencia y ejemplo base reales. La carga de trabajo será la misma durante todo el recorrido: una lista de incidencias, unas reglas de severidad y una salida JSON estricta. No voy a inventarme herramientas externas porque aquí el foco está en la orquestación programática y en cómo fijar un contrato reproducible desde código.

Primero, la dependencia en Gradle:

```groovy
dependencies {
    implementation 'com.github:copilot-sdk-java:1.0.17'
}
```

Y ahora sí, el programa. Reutilizo una única sesión, acumulo la respuesta completa y valido que el resultado tenga forma de JSON antes de darlo por bueno. La parte importante no es “imprimir texto”, sino **fallar pronto cuando el contrato se rompe**.

```java
import com.github.copilot.CopilotClient;
import com.github.copilot.generated.AssistantMessageEvent;
import com.github.copilot.generated.SessionIdleEvent;
import com.github.copilot.rpc.MessageOptions;
import com.github.copilot.rpc.PermissionHandler;
import com.github.copilot.rpc.SessionConfig;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

public final class IncidentTriageWorkflow {
    public static void main(String[] args) throws Exception {
        String incidents = """
            INCIDENT-1042 | checkout-api | 27 errores 500 en 10 minutos | clientes bloqueados al pagar
            INCIDENT-1043 | docs-site | enlace roto en preguntas frecuentes | sin impacto operativo
            INCIDENT-1044 | auth-service | aumento de latencia p95 a 4.2s | inicios de sesión intermitentes
            INCIDENT-1045 | billing-worker | reintentos duplicados | riesgo de doble cargo
            """;

        String prompt = """
            Analiza la lista de incidencias y devuelve exclusivamente JSON válido.
            Quiero este esquema exacto:
            {
              "summary": "texto corto",
              "critical": ["id"],
              "high": ["id"],
              "normal": ["id"],
              "recommendedAction": "texto corto"
            }

            Reglas:
            - Marca como critical si hay bloqueo de pagos, riesgo económico directo o autenticación intermitente.
            - Marca como high si hay degradación clara del servicio sin bloqueo total.
            - Marca como normal si el impacto es bajo o documental.
            - No expliques el razonamiento.
            - No incluyas bloques Markdown.
            - Si falta contexto, clasifica de forma conservadora.

            Incidencias:
            %s
            """.formatted(incidents);

        try (var client = new CopilotClient()) {
            client.start().get(30, TimeUnit.SECONDS);

            var session = client.createSession(
                new SessionConfig()
                    .setOnPermissionRequest(PermissionHandler.APPROVE_ALL)
                    .setModel("claude-sonnet-4.5") // Uso un modelo citado por la documentación del SDK
            ).get(30, TimeUnit.SECONDS);

            var done = new CompletableFuture<Void>();
            var response = new StringBuilder();

            session.on(AssistantMessageEvent.class, msg -> {
                var chunk = msg.getData().content();
                if (chunk != null && !chunk.isBlank()) {
                    response.append(chunk);
                }
            });

            session.on(SessionIdleEvent.class, idle -> done.complete(null));

            session.send(new MessageOptions().setPrompt(prompt)).get(30, TimeUnit.SECONDS);
            done.get(60, TimeUnit.SECONDS);

            String finalResponse = response.toString().trim();

            if (!looksLikeJsonObject(finalResponse)) {
                throw new IllegalStateException(
                    "La respuesta final no cumple el contrato JSON esperado: " + finalResponse
                );
            }

            System.out.println(finalResponse);
        }
    }

    private static boolean looksLikeJsonObject(String value) {
        return value.startsWith("{")
            && value.endsWith("}")
            && value.contains("\"summary\"")
            && value.contains("\"critical\"")
            && value.contains("\"high\"")
            && value.contains("\"normal\"")
            && value.contains("\"recommendedAction\""); // Verifico el contrato mínimo antes de automatizar nada
    }
}
```

¿Qué debería ocurrir si todo va bien? Que la salida no sea conversacional, ni una explicación, ni un bloque Markdown, sino **un único JSON final** con las cinco propiedades pactadas. Ese es precisamente uno de los beneficios del nuevo enfoque: menos pasos intermedios y menos basura de contexto.

Una salida válida tendría esta forma:

```text
{
  "summary": "Hay dos incidencias críticas con impacto directo en pagos y autenticación, una incidencia normal de documentación y un riesgo económico que exige atención inmediata.",
  "critical": ["INCIDENT-1042", "INCIDENT-1044", "INCIDENT-1045"],
  "high": [],
  "normal": ["INCIDENT-1043"],
  "recommendedAction": "Prioriza checkout-api, auth-service y billing-worker, congela cambios no urgentes y valida posibles dobles cargos antes de comunicar el incidente."
}
```

Si obtienes texto libre, explicaciones o razonamiento intermedio, yo lo interpretaría como una señal bastante clara de una de estas dos cosas: o el contrato del prompt no está lo bastante cerrado, o estás probando en una sesión donde el comportamiento experimental no está activado como esperabas.

### Paso 3: ejercer el mismo flujo desde la CLI

Ahora quiero comprobar la misma carga desde CLI. No se trata de “ejecutar mi clase Java” desde terminal, sino de verificar que el **mismo tipo de contrato** se sostiene en otro cliente de Copilot. Y aquí está, para mí, la gracia real de esta feature.

```bash
cat <<'EOF' | copilot
Analiza la lista de incidencias y devuelve exclusivamente JSON válido.
Quiero este esquema exacto:
{
  "summary": "texto corto",
  "critical": ["id"],
  "high": ["id"],
  "normal": ["id"],
  "recommendedAction": "texto corto"
}

Reglas:
- Marca como critical si hay bloqueo de pagos, riesgo económico directo o autenticación intermitente.
- Marca como high si hay degradación clara del servicio sin bloqueo total.
- Marca como normal si el impacto es bajo o documental.
- No expliques el razonamiento.
- No incluyas bloques Markdown.
- Si falta contexto, clasifica de forma conservadora.

Incidencias:
INCIDENT-1042 | checkout-api | 27 errores 500 en 10 minutos | clientes bloqueados al pagar
INCIDENT-1043 | docs-site | enlace roto en preguntas frecuentes | sin impacto operativo
INCIDENT-1044 | auth-service | aumento de latencia p95 a 4.2s | inicios de sesión intermitentes
INCIDENT-1045 | billing-worker | reintentos duplicados | riesgo de doble cargo
EOF
```

El criterio de éxito vuelve a ser el mismo: salida final compacta y estructurada, sin narración intermedia. La diferencia con el uso tradicional es que, con [programmatic tool calling](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot), Copilot puede encadenar internamente los pasos necesarios sin obligarte a ver cada ida y vuelta. **Eso es justo lo que quiero cuando una tarea ya ha dejado de ser exploratoria** y ha pasado a ser operativa.

### Paso 4: forzar un caso límite y comprobar el fallo útil

Un tutorial técnico serio necesita una frontera clara. Si todo sale bien siempre, normalmente no has hecho un tutorial: has hecho una demo. Así que voy a forzar un caso donde falte contexto para comprobar si el comportamiento sigue siendo estable. Reutilizo el mismo contrato, pero con una incidencia ambigua.

```bash
cat <<'EOF' | copilot
Analiza la lista de incidencias y devuelve exclusivamente JSON válido.
Quiero este esquema exacto:
{
  "summary": "texto corto",
  "critical": ["id"],
  "high": ["id"],
  "normal": ["id"],
  "recommendedAction": "texto corto"
}

Reglas:
- Marca como critical si hay bloqueo de pagos, riesgo económico directo o autenticación intermitente.
- Marca como high si hay degradación clara del servicio sin bloqueo total.
- Marca como normal si el impacto es bajo o documental.
- No expliques el razonamiento.
- No incluyas bloques Markdown.
- Si falta contexto, clasifica de forma conservadora.

Incidencias:
INCIDENT-1050 | reports-api | comportamiento extraño | impacto no confirmado
EOF
```

La salida que yo consideraría correcta sería algo parecido a esto:

```text
{
  "summary": "Hay una incidencia con contexto insuficiente y clasificación conservadora.",
  "critical": [],
  "high": [],
  "normal": ["INCIDENT-1050"],
  "recommendedAction": "Solicita contexto adicional antes de escalar y confirma impacto real en usuarios o negocio."
}
```

¿Qué distingue aquí el éxito del fracaso? Muy simple: si, con información ambigua, el flujo clasifica de forma prudente y mantiene el contrato JSON, puedo seguir tratándolo como automatización asistida con supervisión. Si devuelve una clasificación agresiva, inconsistente o adornada con explicación libre, ya tengo una señal práctica de que el flujo **no es suficientemente robusto para automatizar decisiones sin control humano**.

Y esto enlaza bastante bien con otra novedad cercana: los [decision models de GitHub Copilot en CLI y SDK](https://blog.github.com/changelog/2026-12-12-decision-models-in-github-copilot-cli-and-sdk), pensados precisamente para clasificación, *routing* y *scoring* estructurados sin gastar un turno completo de chat. No es lo mismo, pero sí apunta a la misma dirección: menos conversación decorativa, más contratos útiles.

### Dónde encaja VS Code en esta historia

No necesito escribir mucho más código para entender la implicación en VS Code. Si activas la opción correspondiente en [Visual Studio Code 1.150.0 o superior](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot), la misma idea de flujo encadenado ya no vive solo en terminal o en una app ad hoc. Vive también en el editor, que es donde tú y yo pasamos buena parte del día.

Para mí, la clave no es “puedo hacer lo mismo en cuatro sitios”, sino otra bastante más práctica: **puedo diseñar una sola manera de trabajar con herramientas y llevármela conmigo según el contexto**. Si estoy refinando el prompt o explorando una tarea, quizá prefiera VS Code. Si la convierto en rutina o la meto en automatización local, la CLI o el SDK me encajan mejor. Y esa continuidad, sinceramente, es lo que hace que me lo tome en serio.

### Mi lectura arquitectónica

Esto sigue estando en public preview, así que yo no montaría encima un proceso crítico sin observabilidad, límites claros y *fallback*. No voy a vender humo porque bastante tenemos ya en el sector con convertir cualquier novedad en “el futuro definitivo” durante 48 horas. Pero sí me parece un cambio de nivel.

Antes, Copilot era sobre todo una interfaz inteligente. Ahora empieza a parecerse más a un *runtime* de automatización asistida con varias superficies de entrada. Y ahí está, para mí, el argumento importante para desarrolladores: no es solo una feature “más lista”, sino una capacidad que **reduce la fricción entre prototipado interactivo y uso programático**.

Eso cambia cómo diseño mis flujos. Si sé que una misma capacidad vive en CLI, app, VS Code y SDK, ya no estoy construyendo una ocurrencia puntual para una demo; estoy diseñando una pieza reutilizable de *tooling*. Y ese cambio de mentalidad, aunque suene menos vistoso que una captura de pantalla, es el que de verdad importa.

### Conclusión

Si me preguntas qué me llevo de esta novedad, te lo resumo así: GitHub Copilot gana mucho valor cuando deja de ser únicamente conversación y pasa a ser **componente reutilizable de workflow**. El [programmatic tool calling](https://blog.github.com/changelog/2026-12-10-programmatic-tool-calling-in-github-copilot) va justo en esa dirección.

Para tareas encadenadas, repetibles y con contrato claro, el modelo ya no tiene por qué actuar como un interlocutor paso a paso. Puede convertirse en una pieza operativa dentro de tu *tooling*. Y cuando además veo que esto conecta con [decision models en CLI y SDK](https://blog.github.com/changelog/2026-12-12-decision-models-in-github-copilot-cli-and-sdk), lo que percibo no es una demo puntual, sino el principio de una plataforma bastante más seria de lo que podía parecer hace un año.
