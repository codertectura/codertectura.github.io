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
| `MAX_ARTICLES_PER_RUN` | Límite semanal de artículos; el valor predeterminado es `3` |

Configura estos secretos en **Settings → Secrets and variables → Actions → Secrets**:

- `APP_PRIVATE_KEY`: clave privada de GitHub App, necesaria para crear pull requests y refrescar portadas
- `TAVILY_API_KEY`: necesaria para el descubrimiento semanal de temas

Los workflows disponibles son:

- `ai-article-generate`: crea manualmente un borrador de artículo
- `ai-article-weekly`: descubre temas y abre pull requests para revisión
- `ai-article-auth-check`: valida OIDC, RBAC e inferencia de Foundry sin generar contenido
- `ai-cover-refresh`: regenera únicamente la portada de un pull request
- `auto-publish-after-codeowner-approval`: publica tras una revisión autorizada de CODEOWNER

## Comentarios

Los comentarios usan Giscus sobre GitHub Discussions. El repositorio público de discusiones, el ID del repositorio y el ID de la categoría están configurados en [`layouts/partials/comments.html`](../layouts/partials/comments.html). El repositorio seleccionado debe ser público, tener Discussions habilitado y tener instalada la aplicación Giscus.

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

`notice`, `callout` y `republished` comparten estilos en [`assets/css/main.css`](../assets/css/main.css); `type` cambia el color de acento. Evita los estilos en línea en los artículos. Los enlaces externos usan actualmente etiquetas `<a>` con `target="_blank"` y `rel="noopener noreferrer"`.
