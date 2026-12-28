# Manual técnico de CODERTECTURA

Este manual reúne las instrucciones para desarrollar, publicar y configurar el blog. La presentación editorial está en el [README](../README.md).

## Desarrollo local

En Windows, el repositorio incluye Hugo en `.tools/hugo/hugo.exe`. Ejecuta el servidor local con:

```powershell
./.tools/hugo/hugo.exe server
```

Para generar una vista previa optimizada en un directorio separado:

```powershell
./.tools/hugo/hugo.exe --gc --minify --destination public-hugo-preview
```

Git ignora los artefactos generados `public/`, `public-hugo-preview/`, `resources/` y `.hugo_build.lock`.

## Publicar en GitHub Pages

El `baseURL` de Hugo es `https://codertectura.github.io/`. El workflow de [GitHub Pages](../.github/workflows/github-pages.yml) valida los pull requests dirigidos a `main`. Los pushes a `main` y las ejecuciones manuales desde esa rama compilan el sitio, validan las URLs raíz, comprueban `public/.nojekyll` y despliegan el artefacto `public/` mediante GitHub Pages Actions.

Configura la fuente de GitHub Pages como **GitHub Actions**. La publicación no usa una rama `gh-pages`, una aplicación publicadora de Pages, hosting en Azure, un dominio personalizado ni un archivo `CNAME`.

Hugo genera páginas de redirección con meta refresh para los alias. GitHub Pages no ofrece redirecciones arbitrarias del lado del servidor ni encabezados personalizados. `404.html` en la raíz es la página de error personalizada; las redirecciones desde un dominio anterior requieren configuración independiente de hosting o DNS.

Después de publicar, comprueba la página principal, la búsqueda, los artículos, los alias, el feed RSS y el sitemap.

## Automatización de artículos

Los workflows de artículos se autentican en Azure mediante OIDC y una identidad administrada asignada por el usuario; no se guarda una clave de Azure en GitHub. Configura la credencial federada para el sujeto `repo:codertectura/codertectura.github.io:ref:refs/heads/main` y asigna a la identidad el rol de inferencia requerido por Foundry.

Configura las siguientes variables en **Settings → Secrets and variables → Actions → Variables** del repositorio:

| Variable | Propósito |
| --- | --- |
| `APP_ID` | GitHub App que crea ramas y pull requests |
| `AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID` | Identidad de Azure para OIDC |
| `AZURE_OPENAI_ENDPOINT` | Endpoint de Azure AI Foundry |
| `AZURE_OPENAI_DEPLOYMENT_TEXT` | Deployment de texto y descubrimiento |
| `AZURE_OPENAI_DEPLOYMENT_TEXT_GENERATE` | Deployment opcional para redactar artículos; si falta, se usa el deployment de texto |
| `AZURE_OPENAI_DEPLOYMENT_IMAGE` | Deployment de generación de imágenes |
| `AZURE_OPENAI_DEPLOYMENT_EMBEDDINGS` | Deployment de embeddings requerido para el descubrimiento semanal |
| `MAX_CANDIDATES` | Máximo de propuestas semanales validadas. Sin configurar: `10`, o el límite de borradores si es mayor. |
| `MAX_ARTICLES_PER_RUN` | Máximo de propuestas que pasan a borrador y PR; por defecto `3`. Usa `0` para recibir solo propuestas. |

Configura estos secretos en **Settings → Secrets and variables → Actions → Secrets**:

- `APP_PRIVATE_KEY`: clave privada de GitHub App, necesaria para crear pull requests y refrescar portadas
- `TAVILY_API_KEY`: necesaria para el descubrimiento semanal de temas

Los workflows disponibles son:

- `ai-article-generate`: crea manualmente un borrador de artículo
- `ai-article-weekly`: descubre temas y abre pull requests para revisión
- `ai-article-auth-check`: valida OIDC, RBAC e inferencia de Foundry sin generar contenido
- `ai-cover-refresh`: regenera únicamente la portada de un pull request
- `auto-publish-after-codeowner-approval`: publica tras una revisión autorizada de CODEOWNER

Para elegir un tema, abre el resumen de la ejecución semanal. **A redacción** indica que la propuesta entró en la matriz; **Sugerencia**, que no se ha encargado un borrador. El artefacto `discovery-trace` conserva la ficha de cada propuesta en `processed_candidates`, con las fuentes, el enfoque y, para los temas técnicos, el plan práctico. Una ejecución manual con `dry_run: true` muestra las propuestas sin escribir en el ledger ni abrir PR.

La línea **Tavily** distingue entre «sin consultar», «sin resultados», «con resultados», «respuesta parcial» y «fallo total». Cuenta las peticiones de noticias y documentación por separado. Las fuentes primarias nuevas son URL únicas y recientes que RSS aún no aportaba como primarias; no son propuestas aceptadas. Si falla Tavily, el resumen puede contener propuestas respaldadas por RSS. Consulta `searches[].strategies` en la traza para identificar la rama que falló y su código HTTP, si lo hubo. El modo `dry_run` también puede consumir créditos de búsqueda.

### Categorías y etiquetas

- **Categorías:** son ocho, amplias y fijas. Cada artículo lleva entre una y tres; algunos antiguos tienen cuatro.
- **Etiquetas:** concretan el producto o el tema. Reutiliza las que ya existen, no repitas una categoría y crea una nueva solo si va a servir para más artículos.

Las dos listas están en `BLOG_CATEGORIES` y `BLOG_TAGS`, dentro de [generate_article.py](../automation/scripts/generate_article.py). El generador descarta las categorías que no estén en la lista y admite una sola etiqueta nueva por artículo. Si la conservas, añádela a `BLOG_TAGS`.

Antes de crear una categoría, comprueba que vaya a reunir varios artículos; para un producto o un tema concreto, usa una etiqueta. Para añadirla:

1. Escríbela en `categories`, en la cabecera del artículo. Hugo crea su página y la incluye en el listado de categorías.
2. Añádela a `BLOG_CATEGORIES` con la misma grafía y sube `PROMPT_VERSION`, en el mismo archivo. Si no lo haces, el generador no la usará y fallará `python -m pytest tests/`, aunque la publicación en GitHub Pages no se bloquea.
3. Si el nombre tiene varias palabras, crea `content/categories/<nombre-con-guiones>/_index.md` con el título exacto. Sin ese archivo, Hugo pone en mayúscula la inicial de cada palabra.

Este es el `_index.md` de una categoría llamada «Bases de datos», en `content/categories/bases-de-datos/`:

```yaml
---
title: "Bases de datos"
---
```

Si el nombre empieza por punto, como `.NET`, asígnale otra dirección en [_content.gotmpl](../content/categories/_content.gotmpl), porque GitHub Pages no publica las carpetas que empiezan así. Las etiquetas se añaden igual, con `tags`, `BLOG_TAGS` y `content/tags/`, pero ningún test avisa si falta una en la lista.

Si renombras o eliminas una, añade su dirección antigua a `aliases` en el `_index.md` de la que la sustituye, por ejemplo [este](../content/tags/openai/_index.md), para que los enlaces sigan funcionando.

### Mantener las fuentes RSS

Edita el [catálogo de feeds](../automation/rss-feeds.yaml). Es la única lista que carga el descubrimiento semanal: no necesitas modificar Python, el workflow ni Tavily. Cada bloque tiene un `area` editorial y una lista `feeds`. Por ejemplo, este es el bloque de ingeniería de Windows:

```yaml
- area: windows-engineering
  feeds:
    - https://devblogs.microsoft.com/oldnewthing/feed/
    - https://devblogs.microsoft.com/insidemsix/feed/
```

- **Añadir:** elige un feed RSS/Atom HTTPS del equipo de producto o de un especialista y añade su URL bajo el área correspondiente. Si cubre un ámbito nuevo, crea un bloque con un identificador en minúsculas separado por guiones.
- **Modificar o mover:** sustituye la URL si cambia el endpoint, o muévela al área que mejor describa sus artículos. No la copies a dos áreas. Comprueba que no sea un alias de un canal que ya lees.
- **Quitar:** elimina la línea del feed. Si el área queda vacía, elimina también el bloque. Retira canales con errores persistentes, redirecciones a otro producto, duplicados o sin publicaciones de los últimos 90 días, tras comprobar si existe un sustituto activo. Los nombres de área y las URL no se pueden repetir.

Los canales de Microsoft y GitHub se validan con la [política de fuentes oficiales](../automation/scripts/_sources.py). Los independientes necesitan una aprobación explícita en `RSS_DISCOVERY_HOSTS`, dentro de [discover_topics.py](../automation/scripts/discover_topics.py): esta lista permite leer sus feeds, pero **no autoriza citarlos**. Sus entradas llegan al modelo como ideas no citables; Tavily debe encontrar respaldo oficial reciente antes de que una propuesta pueda aceptarse. No añadas un blog independiente a `ALLOWLIST_DOMAINS` para que pase el cargador.

En la revisión del 4 de diciembre de 2026 quedaron 53 feeds operativos: 47 oficiales y seis independientes, todos con publicaciones de los últimos 90 días. Se retiraron ISE (404), Developer Support e Identity (obsoletos), el alias de Microsoft 365 que llevaba a Copilot y el supuesto feed especializado de GitHub Copilot que duplicaba el general. Agent Framework, Fabric y GitHub usan sus endpoints actuales. El límite por descarga es de 4 MB para admitir Azure Architecture sin permitir respuestas ilimitadas.

La selección independiente complementa los anuncios de producto con problemas prácticos:

| Fuente | Aportación editorial |
| --- | --- |
| [Andrew Lock](https://andrewlock.net/) | ASP.NET Core, runtime y rendimiento de .NET |
| [Damien Bowden](https://damienbod.com/) | Identidad, Entra y autenticación en ASP.NET Core |
| [Maarten Balliauw](https://blog.maartenballiauw.be/) | .NET, observabilidad, seguridad y herramientas |
| [Steve Smith](https://ardalis.com/) | Arquitectura, diseño de dominio y pruebas |
| [Thomas Maurer](https://www.thomasmaurer.ch/) | Azure, infraestructura híbrida y operaciones |
| [Azure Weekly](https://azureweekly.info/) | Selección semanal transversal de novedades de Azure |

Desde la raíz del repositorio, con las dependencias de automatización y pytest instalados, valida el catálogo sin acceder a Internet:

```powershell
python -m pytest -q tests/test_discover_topics.py -k curated_feeds
```

Antes de dar de alta una fuente, prueba también el endpoint público. Este comando usa el mismo lector que el semanal y muestra la fecha y el enlace del último artículo. Cambia la URL final por la que quieras probar; su dominio debe estar aprobado:

```powershell
python -c "import sys; from datetime import datetime, timezone; sys.path.insert(0, 'automation/scripts'); import discover_topics as rss; url = sys.argv[1]; assert url.startswith('https://') and (rss.host_is_allowed(url) or rss.extract_host(url) in rss.RSS_DISCOVERY_HOSTS), 'Expected an approved HTTPS URL'; data = rss.fetch_rss_feed(url, timeout=20); items = rss.parse_rss_feed(data, feed_url=url, now=datetime.now(timezone.utc), lookback_hours=24*90); assert items, 'No dated articles in the last 90 days'; print(items[0]['published_date'], items[0]['url'])" https://devblogs.microsoft.com/aspire/feed/
```

Los 90 días son solo para comprobar que el canal está activo; el semanal selecciona entradas de las últimas **72 horas**, con un máximo de tres por feed. Que un canal no publique esta semana no significa que esté roto. La prueba pública no llama a Tavily ni a Foundry.

## Comentarios

Los comentarios usan Giscus sobre GitHub Discussions. El repositorio público de discusiones, el ID del repositorio y el ID de la categoría están configurados en [`layouts/partials/comments.html`](../layouts/partials/comments.html). El repositorio seleccionado debe ser público, tener Discussions habilitado y tener instalada la aplicación Giscus.

## Cookies y contenido externo

El aviso de cookies permite aceptar o rechazar, y la elección se guarda 24 meses en el navegador. Los vídeos y presentaciones externos no se cargan hasta que el lector acepta. Insértalos con `video` o `responsive-embed`, nunca con un `<iframe>` directo: el parcial [`consent-embed.html`](../layouts/partials/consent-embed.html) retiene la URL hasta entonces. Si añades otro servicio externo, actualiza también el aviso y la [política de cookies](../content/privacy.md).

## Shortcodes de Hugo

Usa los shortcodes reutilizables de [`layouts/shortcodes/`](../layouts/shortcodes) en lugar de repetir HTML en los artículos.

| Shortcode | Función y parámetros |
| --- | --- |
| `notice` | Aviso accesible en Markdown. `type` acepta `info` (predeterminado), `warning`, `success`, `danger`, `note` y `primary`; admite `title`, `caption` y `class`. |
| `callout` | Como `notice`, con un estilo visual más destacado. |
| `republished` | Atribución de una republicación. Requiere `url` y `blog`; admite `publisher` (predeterminado `ENCAMINA`), `publisherURL` (predeterminado `https://www.encamina.com/`) y `type` (predeterminado `info`). |
| `figure` | Imagen individual con caption y lightbox opcionales. Admite `src` (también `imagePath`, `path` o `image`), `alt` (por defecto usa el caption o el título de la página), `class`, `imageClass`, `imageStyle`, `imageBorder` y `lightbox` (predeterminado `true`). |
| `gallery` | Cuadrícula de imágenes adaptable. Admite `images` o `src` separado por comas, `id` de front matter, `caption`, `alt`, `class` y `lightbox` (predeterminado `true`). |
| `video` | Video adaptable: usa el reproductor nativo para `.mp4`, `.webm` y `.ogg`; otras fuentes usan un iframe. Admite `src` o `url`, `poster`, `title` o `caption`, `class`, `ratio` (predeterminado `16 / 9`) y `referrerpolicy`. |
| `responsive-embed` | Iframe adaptable. Admite `src` o `url`, `title` o `caption`, `ratio` (predeterminado `16 / 9`), `allow`, `referrerpolicy`, `style` y `class`; sin `src`, envuelve el contenido interior. |
| `toc` | Tabla de contenidos del artículo, generada a partir de sus encabezados `##` y `###`. Admite `title` (predeterminado `Contenido`). Colócala justo después de `<!-- more -->` para que no aparezca en el resumen. |

`notice`, `callout` y `republished` comparten estilos en [`assets/css/main.css`](../assets/css/main.css); `type` cambia el color de acento. Evita los estilos en línea en los artículos. Los enlaces externos usan actualmente etiquetas `<a>` con `target="_blank"` y `rel="noopener noreferrer"`.
