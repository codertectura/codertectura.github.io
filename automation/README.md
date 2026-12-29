# Ledger de temas (`automation/topics/`)

El *ledger de temas* es la memoria persistente del pipeline de artículos asistido por IA de este blog. Es git-nativo: un fichero YAML pequeño por tema bajo `automation/topics/`, versionado junto al resto del repositorio.

## Shared comment counts

The existing [Pages workflow](../.github/workflows/github-pages.yml) captures public Discussions before each build. It has no schedule of its own: it runs on pushes and pull requests to `main`, on manual dispatch, and when [the `news-update` workflow](../.github/workflows/news-update.yml) starts it after committing new news. Pull request runs do not deploy. It uses only the built-in `GITHUB_TOKEN`, with `contents: read` and `discussions: read`. Access to the existing comments repository with the **Actions token remains unverified until the first Actions run**; local authentication does not prove that access.

[The generator](scripts/generate_comment_counts.js) paginates all discussions in Announcements, all top-level comments and every comment's replies. It rejects HTTP/GraphQL errors, inaccessible repositories/categories, missing nodes, duplicate IDs/titles, stalled cursors, changing totals and incomplete pagination. Only successful capture atomically replaces `static/comment-counts.json`. Generation failure stops build, artifact upload and deployment, leaving the previously published site intact. There is no empty-data or stale-snapshot fallback in CI.

[The JSON schema](comment-counts.schema.json) defines every field: version, repository, category, mapping, completeness, actual UTC capture timestamp and discussion IDs/titles with comment, reply and combined counts. Titles match the rendered `og:title` exactly (`article title | CODERTECTURA`), without trimming or substring searches. Only absence from a complete snapshot means zero. Counts are a snapshot taken at publication, not live, and can be out of date: a new comment does not trigger a publication, and no scheduled refresh exists. This staleness is accepted. The daily news update normally publishes a fresh snapshot, except on days without new news; run the Pages workflow by hand to refresh the counts sooner. Giscus on article pages remains unchanged.

Local previews work without credentials: a missing or invalid JSON response displays `-` (unavailable), never an invented zero. To optionally capture real data using an **already authenticated** GitHub CLI account, run this from the repository root in PowerShell:

```powershell
$previousToken = $env:GITHUB_TOKEN
try {
  $env:GITHUB_TOKEN = gh auth token --hostname github.com
  if ($LASTEXITCODE -ne 0) { throw 'Existing GitHub CLI authentication is unavailable' }
  node automation/scripts/generate_comment_counts.js
  if ($LASTEXITCODE -ne 0) { throw 'Comment capture failed; do not publish this build' }
} finally {
  $env:GITHUB_TOKEN = $previousToken
}
```

The token is captured in memory, never printed, embedded in JavaScript or saved in JSON. The generated snapshot is ignored by Git and Hugo serves it from the site root. Alternatively, once a successful deployment actually exposes the public snapshot, use that real file locally, retaining its capture timestamp; do not fabricate one. If Actions proves access is denied, keep publication blocked and investigate the returned permissions error. A separately authorized credential mechanism or moving the discussions would require a new scope decision; neither is configured here.

Run the focused checks from the repository root:

```powershell
node --test tests/test_comment_counts.js tests/test_generate_comment_counts.js
python -m unittest discover -s tests -p test_hugo_pages.py
```

The checks cover complete empty/nonempty captures, pagination, failure without partial output, exact title mapping, one JSON request per listing, unavailable states and preserved article comment anchors.

## News page

The [news page](../layouts/_default/news.html) (`/noticias/`) lists what the feeds in [rss-feeds.yaml](rss-feeds.yaml) published during the last 90 days. [fetch_news.py](scripts/fetch_news.py) builds `static/news.json`, and [the `news-update` workflow](../.github/workflows/news-update.yml) runs it daily, commits the file to `main` without a pull request and starts the Pages deployment. It needs no secrets besides the built-in `GITHUB_TOKEN`.

- **History**: most feeds expose only their latest entries, so each run adds to the stored file and drops entries older than 90 days. Do not delete the file: that history cannot be fetched again.
- **Duplicates**: entries with the same address (ignoring tracking parameters), or with the same title published within three days, become one article.
- **Excluded**: forum messages and replies, entries without a date and entries dated in the future.
- **Images**: taken from the feed, or else from the social preview tag of the article page. They are linked, never copied. Sites that refuse the request get the generic cover.
- **Tags**: the categories in the feed, or else the area names from the catalog. Add a label to `AREA_LABELS` in the script when you add an area.
- **Log**: the `Fetch feeds` step shows the result of each feed, the new articles and the image lookups per site, each in a collapsible group.

Run it from the repository root. It needs network access and no credentials:

```powershell
python automation/scripts/fetch_news.py
python automation/scripts/fetch_news.py --dry-run
python -m pytest -q tests/test_fetch_news.py
```

## Events page

The [events page](../layouts/_default/events.html) (`/comunidad/`, shown as "Comunidad") lists the upcoming speaking engagements and those of the last six months. [fetch_events.py](scripts/fetch_events.py) builds `data/events.json` from the Sessionize speaker JSON API, and [the `events-update` workflow](../.github/workflows/events-update.yml) runs it daily, commits the file to `main` without a pull request and starts the Pages deployment.

The workflow needs the `SESSIONIZE_API_URL` Actions secret. Its value is the address shown under **Simple JSON API** in the **Embed** page of the Sessionize speaker account. Sessionize treats that address as secret, so do not commit it. The following command asks for the value and stores it:

```powershell
gh secret set SESSIONIZE_API_URL
```

If you reset the address in Sessionize, run the command again.

- **Talks**: the speaker API does not link talks to events. The script reads the public schedule that Sessionize hosts for each event (`https://<event>.sessionize.com`) and selects the talks by speaker name. That source is undocumented, and its address is derived from the event name. If the organizer has not published it, the card shows no talk.
- **Images**: each run takes the event banner from Sessionize, or else the social preview tag of the event website. They are linked, never copied. A favicon or a missing image gets the generic cover.
- **Stored values**: if a site stops providing the talks or does not answer, the event keeps the stored ones.
- **Links**: each card and talk title opens the Sessionize page of the talk, found by title among the sessions of the speaker API. To use another address, such as the recording, change the `url` of the talk in `data/events.json`: the daily run keeps it. Without a talk page, the card opens the event website.
- **Manual talks**: when an event has no public schedule, add its `talks` to `data/events.json` by hand. Each talk needs `title` and `summary`, and accepts its own `date` and `image`. The daily run keeps them until a schedule with your talks appears. The page shows one card per talk.
- **Source of truth**: each run overwrites everything except those manual talks and the talk links, so fix a wrong name, date, place or link in Sessionize, not in the file.
- **Failures**: if Sessionize does not answer or returns no events, the run fails and the stored file stays.

To run it locally, set the same variable first. Then run these commands from the repository root:

```powershell
python automation/scripts/fetch_events.py
python -m pytest -q tests/test_fetch_events.py
```

## Propósito

El ledger cumple tres funciones:

- **Memoria**: recuerda qué temas se han descubierto, propuesto o descartado entre ejecuciones, para no empezar de cero cada vez.
- **Deduplicación**: evita proponer temas repetidos o demasiado parecidos a lo ya publicado, encolado o en revisión.
- **Auditoría**: cada cambio queda registrado en el historial de git (quién, cuándo y por qué cambió un estado), sin necesidad de una base de datos externa.

## Estructura de archivos

- Un fichero por tema: `automation/topics/<id>.yaml`.
- El nombre del fichero (`<id>`) coincide con el campo `id` y actúa como clave primaria.
- Los ficheros cuyo nombre empieza por `_` (guion bajo) son plantillas o ejemplos y el escáner los ignora (ver [Convención de plantillas](#convención-de-plantillas)).

## Esquema de un tema

Cada fichero YAML describe un único tema con los campos siguientes.

| Campo | Tipo | Obligatorio | Descripción |
| ------- | ------ | :-----------: | ------------- |
| `id` | string | Sí | Identificador único y estable (kebab-case). Coincide con el nombre del fichero y es la clave primaria. |
| `title` | string | Sí | Título de trabajo del tema, en inglés (metadato interno de descubrimiento; el título final en español se genera al redactar el artículo). Parte de la clave de deduplicación exacta. |
| `slug` | string | Sí | Slug del artículo (kebab-case, ASCII). Al entrar en revisión se actualiza con el slug final generado. Parte de la deduplicación exacta. |
| `article_type` | enum | No | Clasificación editorial: `technical` (el lector puede reproducir el tema con código, configuración o comandos reales; la generación exige ≥2 ejemplos de código reales y ejecutables) o `business` (anuncio, estrategia, opinión o análisis; exento de código). Si falta o no es válido se trata como `business` (*fail-closed*). |
| `area` | string | No | Área de cobertura editorial detectada en el descubrimiento (metadato interno, en inglés). |
| `code_example_ideas` | lista | No | Solo temas `technical`: de 1 a 3 ideas concretas de ejemplos prácticos fundamentadas en las fuentes; la generación las desarrolla como código real. |
| `status` | enum | Sí | Estado en el ciclo de vida (ver tabla de estados). |
| `status_history` | lista | Sí | Secuencia cronológica append-only de objetos `{status, at}`. Conserva transiciones ocurridas antes del primer commit. |
| `discovered_at` | datetime | Sí | Fecha y hora de descubrimiento en ISO 8601 con zona horaria. |
| `sources` | lista | Sí | Fuentes validadas para redacción e imágenes, con la primaria en primer lugar. |
| `similarity` | objeto | Sí | Resultado de la deduplicación semántica (ver subcampos). |
| `similarity.max_score` | número | Sí | Máxima similitud (coseno, `0..1`) frente a temas publicados, encolados o en revisión. |
| `similarity.closest_match` | string | Sí | `id` o `slug` del tema más parecido encontrado. |
| `similarity.threshold` | número | Sí | Umbral de novedad. Por defecto `0.82`. |
| `notes` | string | No | Notas libres para personas (contexto, ángulo editorial, recordatorios). |
| `article_path` | string \| null | Sí | Ruta exacta del post generado, incluido el prefijo de fecha. `null` hasta entrar en revisión. |
| `pr_url` | url \| null | Sí | URL del Pull Request asociado. Se persiste al publicar; antes permanece `null`. |

## Ciclo de vida (estados)

Un tema avanza por estos estados:

```text
candidate ─────────> in_review -> published
  │                    ├──────> rejected
  ├──> queued ─────────┘
  ├──> rejected
  └──> parked -> queued
```

| Estado | Significado |
| ------ | ----------- |
| `candidate` | Descubierto, todavía sin validar. |
| `queued` | Aprobado manualmente y en cola para generación. El semanal no se detiene aquí. |
| `in_review` | Hay un PR abierto, pendiente de revisión humana. |
| `published` | Publicado; existe el `.md` correspondiente en `content/posts/`. |
| `rejected` | Descartado por falta de valor editorial o estar fuera de alcance. |
| `parked` | Aparcado temporalmente; se podrá retomar más adelante. |

El pipeline valida las transiciones y rechaza saltos no permitidos. El flujo semanal mueve directamente cada candidato seleccionado a `in_review`; `queued` queda disponible para colas editoriales manuales. La aprobación del CODEOWNER registra `published`. Repetir cualquiera de esos pasos es idempotente y no duplica el historial.

## Deduplicación

Antes de aceptar un tema nuevo se aplican dos claves complementarias:

- **Clave exacta (a)**: coincidencia exacta de `slug` o `title` frente a temas existentes. Si coincide, es un duplicado y se omite.
- **Clave semántica (b)**: comparación por *embeddings* (similitud coseno) contra todo lo publicado, encolado o en revisión. Se calcula `similarity.max_score`.

El **umbral de novedad** (`threshold`, por defecto `0.82`) decide la novedad: si `max_score` es **estrictamente mayor** que el umbral, el tema se considera *demasiado parecido* a algo existente y se omite. Si es igual o menor, el tema se considera suficientemente nuevo.

## Índice de publicados (derivado en vivo)

El índice de artículos publicados **no se almacena** en el ledger. Se deriva en cada ejecución escaneando `content/posts/*.md`.

- `content/posts/` es la **única fuente de verdad** de lo que está publicado.
- Si el ledger y la realidad del repositorio discrepan, **gana el escaneo** del directorio de posts.
- Esto hace el sistema **autorreparable**: borrar o renombrar un post se refleja automáticamente, sin mantener un índice paralelo que pueda quedar obsoleto.

## Convención de plantillas

Los ficheros cuyo nombre empieza por `_` (guion bajo) son plantillas o ejemplos y **el escáner de temas los ignora**.

- Ejemplo: `automation/topics/_example.yaml` documenta el esquema completo pero nunca se procesa.
- Para crear un tema real, copia la plantilla a `automation/topics/<id>.yaml` (sin guion bajo) y rellena los campos con valores reales.

## Persistencia en GitHub Actions

El descubrimiento conserva las propuestas validadas en el resumen y en el artefacto `discovery-trace` de la ejecución semanal. Solo las primeras `MAX_ARTICLES_PER_RUN` pasan a redacción. Cada entrada de la matriz transporta su YAML completo en base64. El PR guarda juntos el artículo, sus imágenes y `automation/topics/<id>.yaml`; las alternativas permanecen en el artefacto, no en `main`. La rama estable `bot/ai-article-<id>` permite reutilizar el historial en un *rerun*.

Antes de una nueva búsqueda, el workflow superpone temporalmente solo las entradas de ledger modificadas por cada PR de IA abierto. Si dos PR abiertos reclaman el mismo fichero de tema, aborta en vez de elegir uno de forma ambigua. De este modo la deduplicación ve tanto lo fusionado en `main` como los temas todavía `in_review`. Cuando un CODEOWNER aprueba el artículo, el workflow de publicación cambia la entrada a `published` y conserva la ruta exacta en `article_path`.

## Modelos y configuración de Microsoft Foundry

Los workflows leen los modelos de las variables de Actions del repositorio y los pasan a los scripts como variables de entorno. Estos son los valores a 28 de diciembre de 2026; `gh variable list` muestra los actuales.

| Variable de Actions | Valor | Variable del script | Uso |
| --- | --- | --- | --- |
| `AZURE_OPENAI_ENDPOINT` | `https://asi-relv-blog.services.ai.azure.com` | `AOAI_ENDPOINT` | Recurso de Foundry. |
| `AZURE_OPENAI_DEPLOYMENT_TEXT` | `gpt-6-luna` | `AOAI_TEXT_DEPLOYMENT` | Descubrimiento de temas y comprobación de acceso. |
| `AZURE_OPENAI_DEPLOYMENT_TEXT_GENERATE` | `gpt-6.2-sol` | `AOAI_GENERATE_DEPLOYMENT` | Redacción, pulido y descripción de la portada. |
| `AZURE_OPENAI_DEPLOYMENT_IMAGE` | `gpt-image-2.6-sunburst` | `AOAI_IMAGE_DEPLOYMENT` | Portada e imágenes de cuerpo. |
| `AZURE_OPENAI_DEPLOYMENT_EMBEDDINGS` | `text-embedding-3-large` | `AZURE_OPENAI_DEPLOYMENT_EMBEDDINGS` | Deduplicación semántica. |
| `MAX_ARTICLES_PER_RUN` | `5` | `MAX_ARTICLES_PER_RUN` | Máximo de borradores por ejecución semanal. |

Todas las llamadas de texto usan la [Responses API](https://learn.microsoft.com/azure/foundry/openai/how-to/responses) (`POST {endpoint}/openai/v1/responses`) a través de `FoundryChatClient`, en `automation/scripts/_foundry.py`:

- **Razonamiento**: siempre activo. Las dos pasadas de redacción usan `high` (`ARTICLE_REASONING_EFFORT`, en `generate_article.py`) para dar prioridad a la calidad del artículo. El descubrimiento y el refresco de portada usan `medium` (`REASONING_EFFORT`, en `_foundry.py`).
- **Por qué no Chat Completions**: los modelos GPT-6 [no admiten razonamiento y herramientas a la vez](https://learn.microsoft.com/azure/foundry/openai/how-to/reasoning#tool-calling-with-reasoning-models) en esa API y devuelven HTTP 400.
- **Sin estado en el servidor**: se envía `store: false`. El script reenvía en cada turno los elementos de razonamiento cifrados para que el modelo conserve su razonamiento entre búsquedas.
- **Límite de salida**: los tokens de razonamiento cuentan dentro del límite y se facturan como salida. Si una respuesta llega incompleta con `max_output_tokens`, sube la variable correspondiente de la tabla siguiente.

| Variable | Por defecto | Descripción |
| --- | --- | --- |
| `AOAI_MAX_COMPLETION_TOKENS` | `32000` en descubrimiento; `64000` en redacción | Límite de salida por llamada, razonamiento incluido. |
| `AOAI_TIMEOUT` | `600` | Timeout HTTP por llamada en descubrimiento y redacción (segundos). |
| `COVER_REVIEW_MAX_COMPLETION_TOKENS` | `32000` | Límite de salida al refrescar la descripción de la portada, razonamiento incluido. |
| `COVER_REVIEW_TIMEOUT` | `600` | Timeout HTTP al refrescar la descripción de la portada (segundos). |

Al cambiar de modelo de texto, comprueba que el nuevo admite la Responses API y el nivel de razonamiento que le corresponde (`medium` o `high`); el de descubrimiento necesita además herramientas de función. El workflow `ai-article-auth-check` confirma el acceso al despliegue de `AZURE_OPENAI_DEPLOYMENT_TEXT`, pero no prueba las herramientas.

## Agente de descubrimiento de temas (Tavily)

El script `automation/scripts/discover_topics.py` (apoyado en el módulo compartido `automation/scripts/_foundry.py`) descubre artículos técnicos recientes en los dominios oficiales de Microsoft y GitHub, valida sus fechas, deduplica y escribe los que pasan como ficheros `candidate` en este ledger. Es la **Fase 1** del pipeline; las fases de redacción e imágenes consumirán estos candidatos más adelante.

### Cómo funciona

- **Bucle agéntico (ReAct)** sobre la superficie sin claves `POST {endpoint}/openai/v1/responses` con una única herramienta, `tavily_search`. El modelo decide *qué* buscar; el **orquestador** (este script) ejecuta cada búsqueda HTTP en Tavily.
- La **lista blanca de dominios es una constante del servidor** y nunca procede de la salida del modelo: `learn.microsoft.com`, `devblogs.microsoft.com`, `code.visualstudio.com`, `techcommunity.microsoft.com`, `azure.microsoft.com`, `microsoft.com`, `github.blog`, `github.com`, `githubnext.com`.
- Todo el contenido web se trata como **datos no fiables** (mitigación de inyección de prompts): se sanea, se delimita en un bloque "UNTRUSTED" y el orquestador es quien aplica la lista blanca, los topes y la escritura de ficheros con `yaml.safe_dump`.

### Fuentes RSS y áreas editoriales

El bucle arranca leyendo el [catálogo RSS/Atom](rss-feeds.yaml), agrupado por área editorial para equilibrar la cobertura del blog. Consulta el [procedimiento para añadir, modificar o quitar fuentes](../docs/manual.md#mantener-las-fuentes-rss).

Los blogs independientes aprobados en `RSS_DISCOVERY_HOSTS` aportan ideas, nunca fuentes citables. Una propuesta sigue necesitando al menos una fuente primaria oficial reciente. El límite de descarga RSS es de 4 MB por feed; los canales inactivos durante más de 90 días se revisan para retirarlos o sustituirlos.

| Área | Qué cubre |
| ------ | ----------- |
| `microsoft-news` | Anuncios corporativos y el agregado de Microsoft Developer Blogs. |
| `azure-platform` | Novedades de Azure y el flujo oficial de actualizaciones de servicio. |
| `azure-infrastructure` | Infraestructura, cómputo, redes, almacenamiento, Azure Arc, migración y operación. |
| `azure-applications` | Plataforma de aplicaciones, integración, Aspire, arquitectura, observabilidad, gobierno y FinOps. |
| `azure-data` | Azure SQL, SQL Server, Cosmos DB, PostgreSQL y Microsoft Fabric. |
| `dotnet-and-tooling` | .NET, Visual Studio, VS Code, SDKs de Azure, C++, Java, TypeScript, PowerShell y terminal. |
| `devops-and-github` | Azure DevOps, prácticas de ingeniería y GitHub. |
| `identity-and-security` | Microsoft Entra ID y seguridad. |
| `windows-engineering` | Internos de Windows y empaquetado y despliegue con MSIX. |
| `business-applications` | Desarrollo para Microsoft 365, Power Platform y Dynamics 365. |
| `ai-platform` | Foundry y Agent Framework, con cobertura limitada a propósito. |
| `community-dotnet` | Arquitectura, rendimiento y desarrollo práctico en .NET. |
| `community-azure` | Operaciones de Azure y selección semanal de novedades. |

Dos detalles operativos:

- **Selección *round-robin***: cada *feed* aporta primero su entrada más reciente, luego la segunda, y así hasta `RSS_MAX_ITEMS`. Con un ordenado global por fecha, un blog que publica varias veces al día llenaría la ventana del *prompt* y ocultaría al agente el resto de la plataforma. El tope por *feed* es de 3 entradas (`RSS_MAX_ITEMS_PER_FEED`).
- **Presupuesto de tiempo**: `RSS_TOTAL_BUDGET` (240 s por defecto) acota el barrido completo. Al agotarse se omiten los *feeds* restantes con un aviso y el descubrimiento continúa con lo ya recogido; un *feed* caído nunca detiene la ejecución.

### Equilibrio editorial (temas saturados)

El blog está **sobrerrepresentado en Microsoft Foundry**, así que el descubrimiento se sesga hacia el resto de la plataforma por tres vías independientes:

1. **Fuentes**: la lista de *feeds* está dominada por blogs de producto e ingeniería ajenos a la plataforma de IA (ver la tabla anterior).
2. **Búsqueda**: el modelo recibe los títulos recientes del ledger y del blog antes de buscar. Se le piden hasta cuatro alternativas adicionales al objetivo de selección, siempre con fuentes frescas. El selector prioriza los temas con un plan técnico y alterna áreas dentro de cada tipo antes de repetir una; no descarta una propuesta válida solo porque su área ya esté representada.
3. **Orquestador (la que manda)**: `SATURATED_THEMES` aplica el tope del lado del servidor. El patrón se evalúa contra los metadatos del candidato **y contra las URLs y títulos de sus fuentes ya resueltas**, de modo que un tema fundado íntegramente en el blog de Foundry se detecta aunque evite la palabra en su título. Los candidatos que exceden el tope se descartan **antes** de la llamada a *embeddings*, y el descarte queda registrado en la traza (`editorial_balance`) y en los avisos del *log*.

El tope es configurable con `MAX_PER_SATURATED_THEME` (por defecto `1`). Para ampliar el mecanismo a otro tema saturado, basta con añadir una entrada a `SATURATED_THEMES`.

### Validación de fechas (fail-closed)

- La fecha de publicación se resuelve en este orden: `published_date` de Tavily → fecha estructural de la URL → si no hay ninguna fiable, se considera **sin fecha**. Las fechas encontradas en texto libre se ignoran.
- *Fresco* = dentro de `TAVILY_FRESHNESS_DAYS` (por defecto 30). Cualquier cosa más antigua que el tope duro (`TAVILY_HARD_CAP_DAYS`, por defecto 90) se descarta.
- Un candidato necesita **al menos una fuente primaria fresca y con fecha**. Las fuentes sin fecha solo se adjuntan como secundarias.

### Deduplicación en el descubrimiento

- **Exacta**: `slug`/`title` del candidato frente a los temas del ledger y a los posts publicados en `content/posts/*.md`.
- **Semántica**: similitud coseno de *embeddings* frente a temas publicados, encolados o en revisión; se registra en `similarity` y se omite el candidato si `max_score` supera el umbral (`SIMILARITY_THRESHOLD`, por defecto 0.82). Si el pase estricto dejaría la semana sin ningún artículo, el orquestador reintenta una sola vez con un umbral más laxo (`0.90`) para rescatar temas suficientemente distintos sin relajar ni la frescura ni la deduplicación exacta.

### Fuentes de *grounding*

`sources` contiene como máximo cinco artículos de respaldo, con la fuente primaria primero. Cada entrada tiene `url`, `title`, `published_date`, `host` y `kind` (`primary` o `secondary`). Los campos opcionales `excerpt` e `images` aportan contexto de redacción e imágenes a la Fase 2. No se mantiene una copia singular de la primera URL.

### Refrescar solo la portada de un PR

Si el borrador ya está en revisión y solo quieres sustituir `cover.png`, usa el workflow manual `ai-cover-refresh`.

- **Entrada**: número del PR y una descripción corta del cambio visual deseado
- **Qué hace**: lee el artículo actual del PR, genera un nuevo brief de portada y reemplaza únicamente `cover.png` en la carpeta que lleva el nombre del Markdown sin la extensión, incluida la fecha
- **Qué no toca**: ni el Markdown del artículo, ni las imágenes del cuerpo, ni el ledger

Esto permite iterar la portada varias veces sin volver a generar el artículo completo.

### Variables de entorno

La autenticación de Azure no cambia: el workflow adquiere el token con OIDC/UAMI y lo pasa por `AOAI_TOKEN` (scope `https://cognitiveservices.azure.com`, válido para chat y embeddings). El script nunca llama a la CLI de Azure.

| Variable | Tipo | Por defecto | Descripción |
| ---------- | ------ | ------------- | ------------- |
| `TAVILY_API_KEY` | Secret | — | Clave de Tavily. Solo en GitHub Secrets; nunca se imprime ni se registra. |
| `AOAI_TOKEN` | Token efímero | — | Bearer pre-adquirido (env únicamente). |
| `AOAI_ENDPOINT` | Variable | — | Endpoint de Foundry (ya existe en el pipeline). |
| `AOAI_TEXT_DEPLOYMENT` | Variable | — | Despliegue de texto usado como planificador (hoy `gpt-6-luna`). |
| `AZURE_OPENAI_DEPLOYMENT_EMBEDDINGS` | Variable | `text-embedding-3-large` | Despliegue de embeddings para la dedup semántica. |
| `REQUIRE_EMBEDDINGS` | Variable | `false` | Falla si no hay deployment de embeddings. El workflow semanal establece `true`. |
| `TAVILY_FRESHNESS_DAYS` | Variable | `30` | Ventana de frescura en días. |
| `TAVILY_HARD_CAP_DAYS` | Variable | `90` | Edad máxima absoluta en días. |
| `TAVILY_MAX_RESULTS` | Variable | `8` | Resultados por llamada a Tavily. |
| `TAVILY_TIMEOUT` | Variable | `60` | Timeout HTTP de Tavily (segundos). |
| `SIMILARITY_THRESHOLD` | Variable | `0.82` | Umbral de novedad semántica. |
| `MAX_CANDIDATES` | Variable | `10` en el workflow semanal; `20` en local sin límite de borradores | Máximo de propuestas. Si no se configura y el límite de borradores es mayor, se usa ese límite. |
| `MAX_ARTICLES_PER_RUN` | Variable | `3` en el workflow semanal | Máximo de borradores. Con `0` se conserva la lista de propuestas sin abrir PR. |
| `MAX_PER_SATURATED_THEME` | Variable | `1` | Máximo de candidatos aceptados por tema sobrerrepresentado (`SATURATED_THEMES`, hoy Microsoft Foundry). |
| `RSS_MAX_ITEMS` | Variable | `60` | Máximo de entradas RSS recientes en el *prompt* inicial. |
| `RSS_TIMEOUT` | Variable | `20` | Timeout HTTP por *feed* (segundos). |
| `RSS_TOTAL_BUDGET` | Variable | `240` | Presupuesto de reloj para el barrido completo de *feeds* (segundos). Al agotarse se omiten los restantes. |
| `DISCOVERY_MAX_ITERATIONS` | Variable | `6` | Máximo de turnos modelo↔herramienta. |
| `DISCOVERY_MAX_SEARCHES` | Variable | `12` | Máximo de rondas de búsqueda (cada una son 2 llamadas HTTP). |
| `DISCOVERY_FOCUS` | Variable | (vacío) | Tema opcional para sesgar el descubrimiento. |

### Cómo ejecutarlo

Prepara las credenciales (el token cubre chat y embeddings) y lanza primero una vista previa:

```bash
export AOAI_TOKEN="$(az account get-access-token --resource https://cognitiveservices.azure.com --query accessToken -o tsv)"
export TAVILY_API_KEY="<tu-clave>"   # env únicamente; nunca se imprime
export AOAI_ENDPOINT="https://asi-relv-blog.services.ai.azure.com/"
export AOAI_TEXT_DEPLOYMENT="gpt-6-luna"
export AZURE_OPENAI_DEPLOYMENT_EMBEDDINGS="text-embedding-3-large"

# Vista previa: imprime los candidatos que escribiría, sin tocar ficheros.
python automation/scripts/discover_topics.py --dry-run

# Ejecución real: escribe automation/topics/<id>.yaml por cada candidato válido.
python automation/scripts/discover_topics.py
```

Las dependencias siguen siendo solo la biblioteca estándar más PyYAML (la misma de `requirements.txt`).

### Pruebas

Las pruebas offline no usan red (respuestas de Tavily simuladas y cliente de embeddings *mock*):

```bash
python -m pytest tests/
```

## Redacción con fundamento e imágenes de cuerpo (Fase 2)

La **Fase 2** consume el campo `sources` de los candidatos para fundar el artículo en fuentes reales y enriquecerlo con imágenes en el cuerpo. Reutiliza el módulo compartido `automation/scripts/_sources.py` (lista blanca de dominios y saneado de texto no fiable) y `automation/scripts/_foundry.py` (`FoundryImageClient`, la llamada al modelo de imagen que también usa `generate_image.py`). No añade dependencias: sigue siendo biblioteca estándar más PyYAML.

### Redacción con fundamento (`generate_article.py`)

En un artículo técnico, ambas pasadas desarrollan un mismo caso: la restricción operativa, una decisión de diseño frente a una alternativa y una comprobación con un caso límite o de fallo. Los bloques de salida etiquetados como `text` no cuentan para el mínimo de dos ejemplos. Si el pulido elimina un ejemplo necesario, se recupera el borrador y se valida antes de escribir. Los artículos de negocio no necesitan código.

- **Doble pasada (C.1)**: la pasada 1 redacta un borrador fundado en las fuentes con código real; la pasada 2 reescribe la prosa para la **voz del blog**, endurece los ejemplos de código y sustituye `image_prompt` por una dirección de portada basada en el artículo final. El `slug`, los marcadores `{{img:<id>}}` y las `body_images` permanecen intactos. Ambas pasadas usan el despliegue de generación (`AOAI_GENERATE_DEPLOYMENT`, hoy `gpt-6.2-sol`, con *fallback* a `AOAI_TEXT_DEPLOYMENT`). La pasada 2 es *fail-open*: si falla, se conserva el borrador. El presupuesto de *grounding* por fuente sube a 3000 caracteres para ejemplos de código más fieles.
- Las fuentes llegan por **fichero** (`SOURCES_FILE`, JSON UTF-8), nunca por argumentos, igual que `IMAGE_PROMPT_FILE`. Se aceptan tanto una lista como un objeto con clave `sources`; cada entrada es `{url, title, published_date, host, kind}` y, opcionalmente, un extracto (`raw_content`/`text`/`snippet`) y candidatos de imagen (`images`).
- Todo el contenido se trata como **DATOS EXTERNOS NO FIABLES**: el host se revalida contra la lista blanca, el texto se sanea y se inyecta en el prompt dentro de un bloque delimitado con la instrucción de no seguir órdenes que aparezcan dentro y de citar **solo** las URLs proporcionadas (enlaces Markdown).
- La portada (`image_prompt`) se concibe como un **visual publicitario de campaña** derivado de la tesis final, el beneficio concreto para quien lee y la tensión o transformación central del artículo. La dirección de arte elige para cada tema una familia compositiva pertinente —objeto protagonista, bodegón editorial, acción o transformación, metáfora escultórica, entorno arquitectónico o campaña con personaje— y define una metáfora y una paleta con significado propio. No usa por defecto neón azul/cian, personas de espaldas, centros de mando, muros de paneles, orbes luminosos, salas futuristas simétricas, interfaces flotantes ni circuitos decorativos. El motivo esencial permanece en el 70 % central para resistir recortes 2:1 de LinkedIn y tarjetas del blog, y la franja inferior queda calmada para el título superpuesto. Nunca incorpora texto; puede usar logotipos relevantes. Las imágenes de cuerpo de IA divergen a propósito: son **diagramas esquemáticos o infografías** (arquitecturas, flujos, *pipelines*, modelos por capas o comparativas) en la **familia visual de CODERTECTURA**, con nodos, flechas y conectores; pueden llevar **etiquetas cortas** cuando aclaran el concepto (el modelo lo decide por imagen) o quedarse puramente visuales.
- El front matter incorpora `ai.sources` (lista de `{url, title, published_date}` usadas) para que la revisión pueda auditar el origen.
- Si `BODY_IMAGES_FILE` está definido, el modelo puede proponer un array opcional `body_images`. El orquestador lo valida y escribe la especificación resuelta a ese fichero para el paso siguiente. Si **no** está definido (flujo manual actual), se eliminan todos los marcadores `{{img:<id>}}` y el comportamiento es idéntico al anterior (compatibilidad hacia atrás).

Esquema de cada elemento de `body_images` (lo que devuelve el modelo):

```json
{
  "placeholder": "{{img:<id>}}",
  "type": "ai | source",
  "alt": "texto alternativo",
  "caption": "pie de figura",
  "prompt_en": "(solo type=ai) descripción en inglés de la ilustración/diagrama",
  "source_url": "(solo type=source) una de las URLs de las fuentes proporcionadas"
}
```

Para `type: "source"`, el modelo indica `source_url` (el artículo, para la atribución) y **puede** nombrar un `image_url` concreto, que solo se acepta si coincide **exactamente** con uno de los candidatos `images` permitidos de esa fuente; si no lo nombra, el orquestador elige el primer candidato **no usado** de esa fuente. Así una URL de imagen **nunca** procede libremente del modelo (defensa SSRF) y se pueden extraer **varias imágenes distintas de la misma fuente** (cada una con su marcador y su `image_url`).

### Resolución de imágenes de cuerpo (`resolve_body_images.py`)

Sustituye cada marcador por una llamada al shortcode `figure` apuntando al fichero guardado. Es **tolerante por imagen** (si una falla, se avisa y se elimina su marcador) y **seguro en conjunto** (una especificación ausente o vacía es un no-op correcto). La portada (`generate_image.py`) sigue siendo la única imagen obligatoria.

La portada y las imágenes interiores comparten `static/images/<nombre-del-artículo>/`. Por ejemplo, a `2012-04-09-aop-parte-0.md` le corresponde `static/images/2012-04-09-aop-parte-0/`. El `slug` público puede ser distinto y no decide la carpeta.

- `type: "ai"`: genera un **diagrama esquemático o infografía** (arquitecturas, flujos, *pipelines*, modelos por capas o comparativas) con el modelo de imagen configurado (hoy `gpt-image-2.6-sunburst`) y lo guarda como `body-<n>.png`. Puede llevar **etiquetas cortas** cuando aclaran el concepto (el modelo lo decide por imagen).
- `type: "source"` (extracción real, sensible a derechos de autor): el host de la imagen debe estar en la lista blanca; **no** se siguen redirecciones a hosts fuera de ella y se revalida la URL **final**; se validan los **números mágicos** (PNG, JPEG, WebP, GIF) y un **tope de tamaño** (8 MB por defecto) **antes** de escribir; se guarda como `source-<n>.<ext>`. El pie incluye atribución visible: `Fuente: [<host>](<source_url>)`.

### Variables de entorno (Fase 2)

| Variable | Tipo | Por defecto | Descripción |
| ---------- | ------ | ------------- | ------------- |
| `SOURCES_FILE` | Variable | (vacío) | Ruta a un JSON con las fuentes de fundamento (`generate_article.py`). Ausente → flujo manual sin cambios. |
| `BODY_IMAGES_FILE` | Variable | (vacío) | Ruta donde `generate_article.py` escribe la especificación de imágenes y de donde `resolve_body_images.py` la lee. Ausente → sin imágenes de cuerpo. |
| `POST_PATH` | Variable | (de la especificación) | Markdown a reescribir. Su nombre sin `.md` determina la carpeta de imágenes. |
| `STATIC_IMAGES_DIR` | Variable | `static/images` | Raíz de imágenes. |
| `AOAI_GENERATE_DEPLOYMENT` | Variable | (`AOAI_TEXT_DEPLOYMENT`) | Despliegue de texto para **ambas pasadas** de redacción (hoy `gpt-6.2-sol`). Si no se define, usa `AOAI_TEXT_DEPLOYMENT`. |
| `AOAI_IMAGE_DEPLOYMENT` | Variable | — | Despliegue de imagen configurado (hoy `gpt-image-2.6-sunburst`) para imágenes `type:ai`. |
| `AOAI_BODY_IMAGE_SIZE` | Variable | `1024x1024` | Tamaño de las imágenes de cuerpo generadas por IA. |
| `AOAI_IMAGE_TIMEOUT` | Variable | `300` | Timeout HTTP de generación de imagen (segundos). |
| `BODY_IMAGE_DOWNLOAD_TIMEOUT` | Variable | `30` | Timeout de descarga de imágenes de fuente (segundos). |
| `BODY_IMAGE_MAX_BYTES` | Variable | `8388608` | Tamaño máximo aceptado de una imagen de fuente (bytes). |

Las pruebas offline cubren el parseo del fichero de fuentes, la validación del contrato `body_images`, la reescritura de marcadores a `figure`, los números mágicos (aceptar/rechazar), el rechazo de redirecciones fuera de la lista blanca y el no-op con especificación vacía (cliente de imagen y descarga HTTP simulados; sin red).
