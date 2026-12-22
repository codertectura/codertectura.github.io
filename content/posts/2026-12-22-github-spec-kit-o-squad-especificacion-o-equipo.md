---
title: 'GitHub Spec Kit o Squad: ¿la especificación o el equipo?'
date: '2026-12-22T10:00:00+01:00'
draft: false
slug: github-spec-kit-o-squad-especificacion-o-equipo
description: 'Comparo GitHub Spec Kit y Squad, dos proyectos de GitHub que se suelen meter en el mismo saco del Spec-Driven Development. Qué resuelve cada uno, en qué se diferencian, cómo los combino y cuándo elegiría uno u otro.'
categories:
  - Inteligencia Artificial
  - Arquitectura de Software
tags:
  - GitHub Spec Kit
  - GitHub Squad
  - Spec-Driven Development
  - GitHub Copilot
  - Agentes
  - Multi-agente
image: /images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/cover.png
images: []
comments: true
ai:
  assisted: true
  article_type: technical
  model: 'Claude Opus 5.5'
  generated_at: '2026-12-22T10:00:00+01:00'
  reviewed_by: ''
  review_status: pending
  disclosure: 'Borrador asistido por IA; pendiente de revisión humana.'
  sources:
    - url: https://github.com/github/spec-kit
      title: 'github/spec-kit: Toolkit to help you get started with Spec-Driven Development'
    - url: https://github.com/github/spec-kit/blob/main/spec-driven.md
      title: 'Specification-Driven Development (SDD)'
    - url: https://github.com/github/spec-kit/releases
      title: 'Releases · github/spec-kit'
    - url: https://github.com/github/spec-kit/blob/main/newsletters/2026-September.md
      title: 'Spec Kit newsletter, September 2026'
    - url: https://github.github.io/spec-kit/quickstart.html
      title: 'Spec Kit Quickstart'
    - url: https://github.com/github/squad
      title: 'github/squad: AI agent teams for any project'
    - url: https://github.github.com/squad/docs/features/prd-mode/
      title: 'Squad Docs: PRD Mode'
    - url: https://github.github.com/squad/docs/features/ralph/
      title: 'Squad Docs: Ralph'
    - url: https://github.github.com/squad/docs/features/human-team-members/
      title: 'Squad Docs: Human Team Members'
    - url: https://github.github.com/squad/docs/features/model-selection/
      title: 'Squad Docs: Model Selection'
    - url: https://commandline.microsoft.com/squad-github-copilot-agent-teams-architecture-durable-memory/
      title: 'Squad: Human-led agentic teams that help you move faster with your code'
      published_date: '2026-05-28'
    - url: https://wesleybackelant.wordpress.com/2026/03/20/using-squad-with-github-copilot/
      title: 'Using Squad with GitHub Copilot'
      published_date: '2026-03-20'
    - url: https://github.com/guptaaryan02/squad-sdd-workshop
      title: 'Squad + Spec Kit SDD workshop'
    - url: https://github.github.io/spec-kit/presets/overview.html
      title: 'Spec Kit: Presets overview'
    - url: https://github.github.io/spec-kit/extensions/overview.html
      title: 'Spec Kit: Extensions overview'
    - url: https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html
      title: 'Understanding Spec-Driven-Development: Kiro, spec-kit, and Tessl'
      published_date: '2025-10-15'
    - url: https://azanello.com/blog/github-spec-kit-review
      title: 'GitHub Spec Kit: A Hands-On Review for 2026'
      published_date: '2026-03-30'
    - url: https://www.stephanmiller.com/bmad-spec-kit-superpowers-openspec-which-agent-skill-framework-fits-your-project-size/
      title: 'BMAD vs Spec Kit vs OpenSpec: Which Fits Your Project Size'
    - url: https://reenbit.com/bmad-vs-spec-kit-vs-openspec-choosing-your-spec-driven-ai-framework/
      title: 'BMAD vs Spec Kit vs OpenSpec: Choosing Your Spec-Driven AI Framework'
    - url: https://github.com/github/spec-kit/discussions/1784
      title: 'SpecKit creates the illusion of work, generating a bunch of text'
---

Últimamente me preguntan bastante por los *frameworks* de GitHub para Spec-Driven Development, y casi siempre en la misma frase aparecen dos nombres: [GitHub Spec Kit](https://github.com/github/spec-kit) y [Squad](https://github.com/github/squad). Los dos viven bajo la organización de GitHub, Spec Kit funciona con decenas de agentes y Squad nace pensado para GitHub Copilot, los dos dejan su rastro en archivos Markdown dentro del repositorio y los dos prometen que la IA deje de improvisar. Así que es normal pensar que compiten entre sí.

Pero cuando los miras de cerca, la comparación directa se cae. **Spec Kit responde a la pregunta *«qué hay que construir y cómo lo verifico»*; Squad responde a *«quién hace cada parte y cómo se coordinan»***. Uno pone en el centro la especificación; el otro, el equipo. Y, de hecho, la documentación de Squad ni siquiera menciona Spec-Driven Development: lo más parecido que tiene es un modo de lectura de PRD que, como veremos, es bastante más modesto de lo que algunos artículos cuentan.

En este artículo te cuento primero cuándo uso cada uno, con la experiencia de este mismo blog como ejemplo, y después qué hace cada uno según su documentación actual (Spec Kit 1.5.1, de diciembre, y Squad 2.0.0, de noviembre), cómo se comparan punto por punto y cómo los combino.

<!-- more -->

{{< toc title="En este artículo" >}}

## Dos respuestas a dos preguntas distintas

Antes que nada, merece la pena fijar la diferencia conceptual entre estos dos frameworks, porque de ella sale todo lo demás.

[Spec Kit](https://github.com/github/spec-kit) es un *toolkit* para hacer Spec-Driven Development. Su [documento fundacional](https://github.com/github/spec-kit/blob/main/spec-driven.md) es muy explícito: la especificación es el artefacto principal y el código es su expresión generada. Mantener el software significa hacer evolucionar la especificación; depurar significa corregir la especificación o el plan que produjo el código equivocado. Es una tesis fuerte (y bastante militante, todo sea dicho), pero tiene una consecuencia práctica muy clara: **el valor está en los artefactos que se quedan, no en la conversación con el agente**.

[Squad](https://github.com/github/squad), en cambio, se presenta como *«equipos de agentes de IA dirigidos por humanos»*. Te da un coordinador y un conjunto de especialistas que tu mismo puedes definir y establecer a modo de "contratación de roles" (arquitectura, *backend*, *frontend*, pruebas, documentación…) cuya identidad, memoria y decisiones viven como archivos dentro del directorio especial `.squad/`. Como explican Brady Gaster y Tamir Dresher en [el artículo de arquitectura de Squad](https://commandline.microsoft.com/squad-github-copilot-agent-teams-architecture-durable-memory/), los agentes son desechables y la memoria vive en Git. **El valor está en que el equipo recuerde, se reparta el trabajo y respete las puertas de revisión**.

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-1.png" alt="Comparativa conceptual entre Spec Kit, centrado en la especificación, y Squad, centrado en el equipo de agentes" caption="Spec Kit organiza el qué y el cómo verificarlo; Squad organiza el quién y el cómo coordinarse." >}}{{< /figure >}}

Dicho de otra forma: Spec Kit es un **proceso**; Squad es una **organización**. Y un proceso sin nadie que lo ejecute se queda en papel, igual que una organización sin proceso acaba haciendo lo primero que se le ocurre al que más habla.

## Cuándo uso uno u otro

Es la pregunta que más me hacen, así que la adelanto antes de entrar en detalles. Mi criterio es, sobre todo, una cuestión de tallas, como las de las camisetas (y como esas estimaciones que todos hemos hecho alguna vez en un *planning*):

| Talla | Qué tipo de proyecto | Lo que uso |
| --- | --- | --- |
| XS | Un *script*, una utilidad, una corrección puntual o una prueba de concepto | Squad, si el repositorio ya lo tiene; si es para tirar, ni eso |
| S | Una herramienta interna, una web personal o un blog como este | Squad |
| M | Un producto pequeño con varias piezas y un equipo reducido | Squad, con alguna especificación suelta cuando una *feature* lo merece |
| L | Un producto con varios equipos, contratos entre servicios y hoja de ruta | Spec Kit, y Squad para repartir la ejecución si encaja |
| XL | Un sistema corporativo o *enterprise*: regulación, auditoría, varios equipos y proveedores | Spec Kit, con constitución, *presets* y catálogos propios |

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-5.png" alt="Escala de tallas de proyecto de XS a XL con Squad cubriendo de XS a M y Spec Kit cubriendo L y XL" caption="Mi regla de bolsillo: Squad para lo pequeño y lo mediano, Spec Kit cuando el proyecto gana peso corporativo." >}}{{< /figure >}}

### Por qué Squad en lo pequeño y lo mediano

En un proyecto pequeño, lo que más me cuesta no es saber qué construir, sino no perder el hilo entre sesiones. Ahí Squad encaja muy bien: `squad init`, una conversación para formar el equipo y, a partir de ahí, la memoria vive en `decisions.md` y en el historial de cada agente. No necesito una especificación formal por *feature*, porque las decisiones ya quedan escritas, y las puertas de revisión (el *tester*, el revisor) me dan un control que en los proyectos pequeños suele brillar por su ausencia.

Y no soy el único que piensa que Spec Kit no compensa en lo pequeño. Birgitta Böckeler, de Thoughtworks, lo [probó con una historia de entre 3 y 5 puntos](https://martinfowler.com/articles/exploring-gen-ai/sdd-3-tools.html) y le pareció excesivo para el tamaño del problema. Ale Zanello es todavía más directo en [su análisis](https://azanello.com/blog/github-spec-kit-review): para un arreglo, un cambio de texto o una línea de configuración, Spec Kit es la herramienta equivocada. Y Stephan Miller [recoge un *benchmark* de Uvik](https://www.stephanmiller.com/bmad-spec-kit-superpowers-openspec-which-agent-skill-framework-fits-your-project-size/) según el cual las especificaciones ayudan en los *tickets* que tocan tres o más archivos y apenas aportan nada en los de uno o dos. Incluso en las [discusiones del propio repositorio](https://github.com/github/spec-kit/discussions/1784) hay quien reconoce que, para cambios pequeños, Spec Kit es excesivo.

### Por qué Spec Kit en lo grande y en lo corporativo

Cuando el proyecto crece, lo que duele es otra cosa: que diez personas (y sus agentes) construyan lo mismo de diez formas distintas. Ahí la especificación deja de ser burocracia y se convierte en el contrato que todos firman. La constitución recoge las reglas de la organización, negocio revisa el `spec.md` antes de que nadie escriba código, arquitectura defiende el `plan.md` y cada decisión queda auditada en un PR. Los *presets*, los *bundles* y los catálogos privados permiten que una empresa imponga su forma de trabajar a todos sus equipos, y sus 41 integraciones evitan casarse con un único agente, algo que en una organización grande suele importar bastante. Zanello coincide: lo recomienda para *features* grandes y de alto riesgo, gobierno compartido, especificaciones que revisan los responsables de producto y entornos regulados en los que una especificación auditable vale oro.

No todo el mundo lo ve igual, y conviene decirlo. Wesley Backelant [sitúa a Squad justo en el otro extremo](https://wesleybackelant.wordpress.com/2026/03/20/using-squad-with-github-copilot/): para él tiene sentido en las tareas grandes, donde la ejecución en paralelo y la memoria persistente aportan valor de verdad. Y para el *enterprise* complejo o regulado, la [matriz de decisión de Reenbit](https://reenbit.com/bmad-vs-spec-kit-vs-openspec-choosing-your-spec-driven-ai-framework/) prefiere marcos todavía más pesados, como BMAD. Mi lectura es que **Squad escala en volumen de trabajo, pero no en gobierno**: reparte muy bien, pero no impone un contrato entre equipos. Por eso, en lo grande, yo lo pondría al servicio de Spec Kit y no al revés. Y para un *script* de una tarde, ni uno ni otro: el ceremonial no compensa (y lo digo yo, que me gusta una buena especificación más que a un tonto un lápiz).

### Este blog está hecho con Squad

No te lo cuento de oídas. CODERTECTURA, el blog que estás leyendo, se ha reconstruido y se mantiene con un Squad desde junio de 2026, y es un buen ejemplo de proyecto de talla S. El equipo, que me tocó con nombres del universo Marvel, es este:

| Miembro | Rol |
| --- | --- |
| Tony | Lead y arquitecto |
| Wanda | Diseño visual |
| Peter | *Frontend* |
| Bruce | *Backend* y automatización |
| Shuri | Contenido y migración |
| Natasha | Pruebas y revisión |
| Rai | Revisión de IA responsable |
| Scribe | Registro de sesiones |
| Ralph | Monitor de trabajo |

Con ellos migré los 36 artículos que tenía en Jekyll a Hugo, rediseñé el estilo visual del sitio y monté las *pipelines* de automatización, entre ellas la que genera las imágenes. También me ayudaron a migrar de una Azure Static Web App a una GitHub Page.

Un ejemplo que me gusta: cuando el *build* de Hugo empezó a fallar por una cadena sin cerrar en un *shortcode*, Natasha rechazó la validación y ningún agente pudo dar el trabajo por bueno hasta que se corrigió; la decisión que lo resolvía quedó enlazada con la que lo había bloqueado. Y Rai revisó los cambios del *pipeline* de artículos con su semáforo de riesgo (un cambio salió en amarillo y otro en verde) y dejó su rastro en un registro de auditoría. Eso es exactamente lo que le pido a Squad en un proyecto de este tamaño: memoria, reparto y alguien que diga *«no»* cuando toca y corresponde.

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-6.png" alt="Diagrama del Squad de CODERTECTURA con sus especialistas, la memoria en decisions.md, las revisiones de Natasha y Rai y la aprobación final de Rodrigo" caption="El Squad que mantiene CODERTECTURA: cada especialista hace su parte, Natasha y Rai revisan y la publicación siempre pasa por mi aprobación." >}}{{< /figure >}}

Lo que no he necesitado en este proyecto es Spec Kit. Para un blog, las decisiones de Squad y la revisión del PR me bastan; una constitución y un `spec.md` por cada mejora habrían sido más ceremonia que valor.

## GitHub Spec Kit: la especificación como contrato

Spec Kit llegó a su versión 1.0.0 el 21 de agosto de 2026 y, en el momento de escribir (y actualizar) este artículo, va por la [v1.5.1, publicada el 15 de diciembre](https://github.com/github/spec-kit/releases). Tiene licencia MIT, se distribuye como el paquete de Python `specify-cli` y su repositorio supera ya las 150.000 estrellas, una cifra que dice mucho de las ganas que había de poner orden en el *vibe coding*.

### Instalar Spec Kit

Necesitas Python 3.11 o superior, [uv](https://docs.astral.sh/uv/) y un agente compatible. En Windows, ojo con esto: los *scripts* de PowerShell son los predeterminados y, desde la v1.5.0, **PowerShell 5.1 está obsoleto**; la siguiente versión menor exigirá PowerShell 7 o superior.

```powershell
uv tool install specify-cli
specify init mi-proyecto --integration copilot --script ps
cd mi-proyecto
```

Si ya lo tenías instalado, no repitas `uv tool install`, porque no actualiza; usa `specify self upgrade`. Para comprobar qué versión tienes:

```powershell
specify version
```

```text
CLI Version    1.5.1
```

Un detalle que conviene saber de antemano: la inicialización de Git y la creación de ramas por *feature* ya no vienen de serie, sino en una extensión. Si las quieres, añádela con `specify extension add git`.

### Extensiones y presets

Extensiones y presets se confunden con facilidad, así que conviene separarlos bien. La documentación lo resume en una frase que me quedo: **las extensiones añaden capacidades; los presets cambian cómo funcionan las capacidades que ya existen**. Una extensión trae comandos, plantillas, *scripts*, *hooks* y eventos de ejecución. Un preset es una personalización apilable, ordenada por prioridad, sobre plantillas, comandos y *scripts*. Por eso la extensión `git` que acabo de mencionar añade la creación de ramas que el núcleo no trae, mientras que `lean` no añade nada nuevo: cambia cómo funciona el flujo que ya existe, y en una medición citada en la *newsletter* consumió muchísimos menos *tokens*.

Se instalan con un comando cada una:

```powershell
specify extension add git
specify preset add lean
```

Cuando varias capas definen el mismo archivo, gana el de mayor precedencia. El orden, de más a menos prioritario, es:

1. Las plantillas locales de tu proyecto, en `.specify/templates/overrides/`.
2. Los presets activos, por prioridad: gana el número más bajo.
3. Las extensiones instaladas.
4. Los valores por defecto del núcleo.

Con `specify preset resolve spec-template` puedes comprobar qué plantilla gana. Ojo con el primer nivel: un override local oculta todas las capas de presets para ese nombre. Sirve para un ajuste puntual; para algo que quieras reutilizar en otros proyectos, la documentación recomienda un preset revisado.

Un preset tampoco tiene por qué sustituir la plantilla entera. Por defecto usa `replace`, que reemplaza el archivo; `prepend` y `append` añaden su contenido antes o después del original; y `wrap` inserta el original donde aparezca el marcador `{CORE_TEMPLATE}`. Los *scripts* solo admiten `replace` y `wrap`.

Los presets también pueden declarar las extensiones que dan por supuestas, con el campo `requires.extensions`, una novedad de septiembre. Es orientativo: Spec Kit avisa si falta una dependencia requerida, pero no la instala.

### El flujo

El flujo central es una secuencia de comandos que se ejecutan como *skills* dentro del agente, de uno en uno y revisando lo que produce cada paso. En GitHub Copilot, que pasó a usar *skills* por defecto en agosto, se invocan con guion (`/speckit-specify`); en otros agentes verás la notación con punto (`/speckit.specify`) o variantes como `$speckit-specify` en Codex. Usa la que te muestre tu instalación.

| Comando | Qué produce |
| --- | --- |
| `/speckit-constitution` | Los principios no negociables del proyecto, en `.specify/memory/constitution.md` |
| `/speckit-specify` | El `spec.md` de la *feature*: el qué y el porqué, sin tecnología |
| `/speckit-clarify` | Hasta cinco preguntas dirigidas cuyas respuestas se incorporan al `spec.md` (opcional) |
| `/speckit-plan` | `plan.md`, `research.md`, `data-model.md`, `contracts/` y `quickstart.md` |
| `/speckit-checklist` | Listas de comprobación de la calidad de los requisitos, como *«tests unitarios del spec»* (opcional) |
| `/speckit-tasks` | `tasks.md`, por fases y por historia de usuario, marcando lo paralelizable |
| `/speckit-analyze` | Un análisis de consistencia entre `spec.md`, `plan.md` y `tasks.md`, de solo lectura |
| `/speckit-implement` | La ejecución de `tasks.md` en orden de dependencias, con las *checklists* como puerta |
| `/speckit-converge` | Las tareas que faltan, añadidas a `tasks.md`, hasta que el resultado converge |

Cada *feature* vive en su propia carpeta numerada, del estilo `specs/001-pedidos/`, con todos sus artefactos. Y aquí está lo que a mí más me gusta de Spec Kit: **cada paso deja un documento revisable en un *pull request***. La discusión técnica deja de estar en un chat que nadie volverá a leer.

El último comando, `/speckit-converge`, llegó en junio y cierra un hueco que tenía el flujo original: después de implementar, compara lo construido con el `spec.md` y añade a `tasks.md` lo que falte, sin reescribir nada. Repites `implement` y `converge` hasta que te diga que ha convergido. Es una forma muy honesta de aceptar que el agente no lo clava a la primera.

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-2.png" alt="Diagrama del flujo de Spec Kit desde la constitución hasta la convergencia con los artefactos que produce cada paso" caption="El flujo de Spec Kit: cada paso deja un artefacto en el repositorio y el ciclo implement–converge cierra el bucle." >}}{{< /figure >}}

### Mucho más que cinco comandos

Lo que empezó como un puñado de plantillas se ha convertido en una plataforma componible. Según [la documentación](https://github.github.io/spec-kit/) y [la *newsletter* de septiembre](https://github.com/github/spec-kit/blob/main/newsletters/2026-September.md), hoy tienes:

- **Integraciones** con 41 agentes: GitHub Copilot, Claude Code, Codex CLI, Gemini CLI, Cursor, Kiro, Junie, Zed, opencode y un largo etcétera, además de un modo `generic` y otro `none` para equipos que mezclan agentes.
- **Extensiones**, como ya hemos visto. Las oficiales `bug` y `assess` traen flujos para corregir errores y para evaluar ideas antes de comprometerte con ellas. Microsoft publicó en septiembre la primera de base de datos, para Azure Cosmos DB.
- **Presets**, como `lean`, para quien encuentra el flujo completo demasiado pesado.
- **Workflows** reanudables, **bundles** que empaquetan todo lo anterior por rol o por equipo y **catálogos** públicos, comunitarios o privados (incluso desconectados de Internet).

El catálogo comunitario ronda ya las 186 extensiones y 42 *presets*. Eso sí, la propia documentación avisa de que estar en el catálogo **no es una auditoría ni un aval**: revisa el código antes de instalar nada, igual que harías con cualquier dependencia.

## Squad: un equipo de agentes que vive en tu repositorio

Squad es un proyecto más joven y bastante más pequeño en adopción (unas 3.500 estrellas), pero se mueve rápido: la [v2.0.0](https://github.com/github/squad/releases) salió el 19 de noviembre tras cuatro *previews*. También es MIT, está escrito en TypeScript y se distribuye por npm bajo el *scope* de su autor, `@bradygaster`.

### Instalar Squad

Necesitas Node.js 22.5 o superior, Git y tu cliente de IA. En Windows puedes tirar de WinGet, que ya incluye Node.js:

```powershell
winget install --id bradygaster.Squad --exact
# o bien:
npm install -g @bradygaster/squad-cli

squad --version
```

```text
2.0.0
```

Después, dentro de un repositorio Git, inicializas el equipo para tu cliente. Squad soporta GitHub Copilot (CLI y VS Code), Claude Code, Cursor, Codex, Kiro, OpenCode y Antigravity:

```powershell
squad init --client copilot
copilot --agent squad
```

En VS Code basta con abrir Copilot Chat y elegir el agente *Squad*. A partir de ahí no hay más comandos mágicos: le describes al coordinador qué estás construyendo, te propone un *roster* de especialistas, lo revisas y lo confirmas. Los nombres salen de un *universo* temático (en el equipo de este mismo blog me tocó Marvel: Tony es el arquitecto, Bruce lleva la automatización, Natasha prueba y revisa y Wanda se ocupa del diseño visual).

{{< notice type="warning" title="Una salvedad importante" >}}
Squad no es agnóstico como Spec Kit. Hoy está pensado para GitHub Copilot: es su cliente de referencia, la documentación gira en torno a él y algunas capacidades solo aparecen documentadas para Copilot, como el despacho en modo *fleet* o la selección de modelo por agente (en VS Code, todos los agentes usan el modelo de la sesión). La lista de clientes de arriba existe, pero no hay paridad de funciones documentada entre ellos. Spec Kit, en cambio, funciona con 41 integraciones de agentes y con un modo genérico para cualquier otro.
{{< /notice >}}

### Lo que hay dentro de `.squad/`

Todo el estado del equipo es texto versionado, y eso es justo lo que hace a Squad interesante:

| Archivo o carpeta | Para qué sirve |
| --- | --- |
| `team.md` | El *roster*: roles, miembros humanos y contexto del proyecto |
| `routing.md` | Las reglas para decidir qué especialista recibe cada tipo de trabajo |
| `decisions.md` | Las decisiones del equipo, de solo añadir, que todos los agentes leen antes de trabajar |
| `decisions/inbox/` | El buzón donde cada agente deja sus decisiones nuevas para no pisarse al escribir en paralelo |
| `agents/<nombre>/charter.md` | La identidad del agente: qué hace, qué no hace y con quién colabora |
| `agents/<nombre>/history.md` | Lo que ese agente ha aprendido de este proyecto |
| `ceremonies.md` | Las ceremonias, como la revisión de diseño o la retrospectiva |
| `config.json` | Las preferencias persistentes, como el modelo por agente |

El coordinador no hace el trabajo: lo reparte. Lanza a un especialista con su *charter*, que lee su historial, las decisiones y las *skills* relevantes, hace su parte, deja lo aprendido en archivos y desaparece. El siguiente agente reconstruye el contexto desde esos mismos archivos. En [el artículo de arquitectura](https://commandline.microsoft.com/squad-github-copilot-agent-teams-architecture-durable-memory/) cuentan algo que me parece muy revelador: cuando el *prompt* del coordinador creció por encima de las 2.000 líneas, empezó a hacer el trabajo él mismo en vez de delegarlo, y tuvieron que recordarle que es un *dispatcher*, no un *doer*. Los agentes, como las personas, tienden a saltarse el proceso cuando se saturan (y el que esté libre de pecado, que tire la primera *daily*).

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-3.png" alt="Arquitectura de Squad con el coordinador, los especialistas, la memoria en archivos, Ralph y los miembros humanos" caption="En Squad el coordinador reparte, los especialistas son efímeros y la memoria del equipo vive en .squad/, versionada en Git." >}}{{< /figure >}}

### Las piezas que lo diferencian

Hay cuatro cosas que no tiene Spec Kit y que, para mí, justifican a Squad:

- **Ralph**, el monitor de trabajo. Es un miembro fijo del equipo que vigila *issues*, *pull requests* y CI: clasifica lo nuevo, lanza agentes para lo asignado, devuelve las revisiones a su autor y avisa de los fallos. Funciona en tres capas, según [su documentación](https://github.github.com/squad/docs/features/ralph/): dentro de la sesión (*«Ralph, go»*), como vigilante local (`squad watch`) y en la nube, mediante el *workflow* `squad-heartbeat.yml` de GitHub Actions.
- **Miembros humanos**. Puedes añadir a personas al *roster* (*«Add Jordan as security reviewer»*) y enrutar trabajo hacia ellas. Squad no les escribe directamente: se detiene, te avisa y espera. Me parece un diseño honesto.
- **Ceremonias**. La revisión de diseño se dispara sola antes de que dos o más agentes toquen un sistema compartido y la retrospectiva se dispara después de un fallo de *build*, de pruebas o de una revisión rechazada. Además, el autor de un trabajo rechazado no puede corregirlo: lo hace otro agente.
- **Modelo por agente**. Puedes dar a cada rol su modelo (un modelo premium para la arquitectura y uno rápido para el registro de sesiones) mediante `config.json`, el *charter* o en lenguaje natural. Con un matiz importante que recoge la [página de selección de modelos](https://github.github.com/squad/docs/features/model-selection/): **en VS Code todos los agentes usan el modelo de la sesión**; la selección por agente solo funciona en Copilot CLI y en la aplicación de GitHub Copilot.

## ¿Y Squad hace Spec-Driven Development?

Aquí está la confusión que motiva este artículo. Squad tiene un **PRD Mode** y hay artículos que lo describen como una descomposición automática del documento de producto en elementos de trabajo priorizados (`WI-1`, `WI-2`…, con P0, P1 y P2) y con dependencias. La [documentación oficial actual](https://github.github.com/squad/docs/features/prd-mode/) es bastante más prudente: no existe un comando específico, se lo pides en el chat, y Squad **no persiste** un *backlog* con identificadores ni un grafo de dependencias. Te devuelve un resumen, una lista de ambigüedades y una propuesta de desglose, y eres tú quien la convierte en *issues*.

```text
Read the PRD at docs/product-spec.md and list open questions, risks, and assumptions
```

Es útil, pero no es Spec-Driven Development. No hay constitución, no hay plan técnico derivado, no hay análisis de consistencia entre artefactos ni ciclo de convergencia. **Squad lee especificaciones; Spec Kit las produce, las valida y las convierte en tareas.** Si alguien te vende Squad como alternativa a Spec Kit, te está vendiendo otra cosa.

## Comparativa lado a lado

| Dimensión | GitHub Spec Kit | Squad |
| --- | --- | --- |
| Pregunta que responde | Qué construir y cómo verificarlo | Quién lo hace y cómo se coordina |
| Unidad central | La especificación de una *feature* | El equipo y su memoria |
| Versión actual | 1.5.1 (15 de diciembre de 2026) | 2.0.0 (19 de noviembre de 2026) |
| Distribución | Python: `uv tool install specify-cli` | Node.js: `npm`, WinGet o Homebrew |
| Agentes o clientes | 41 integraciones | 7 clientes, con Copilot como referencia |
| Artefactos | `.specify/` y `specs/NNN-feature/` | `.squad/` y `.github/agents/squad.agent.md` |
| Multi-agente | No es un *runtime*; varias integraciones pueden convivir | Sí: coordinador, especialistas y trabajo en paralelo |
| Memoria entre sesiones | Los propios artefactos | `history.md`, `decisions.md` y *skills* |
| Humanos en el bucle | Revisión de cada artefacto | Miembros en el *roster*, puertas de revisión y ceremonias |
| Integración con GitHub | Indirecta, mediante extensiones | Directa: *issues*, etiquetas, PR, CI y *heartbeat* |
| Extensibilidad | Extensiones, *presets*, *workflows*, *bundles* y catálogos | *Skills*, SDK en TypeScript, *hooks* y servidor MCP |
| Mejor encaje | Proyectos L y XL, con peso corporativo y necesidad de auditoría | Proyectos XS, S y M, vivos y con mucho trabajo concurrente |

## Cómo los combino

Si los dos son complementarios, la pregunta interesante es cómo hacerlos trabajar juntos. No hay una integración oficial: ninguno de los dos documenta que lea los artefactos del otro. Wesley Backelant lo resumía en marzo diciendo que [Squad no sabe nada de los artefactos de Spec Kit](https://wesleybackelant.wordpress.com/2026/03/20/using-squad-with-github-copilot/), y a día de hoy sigue siendo cierto. Lo que sí funciona, y es lo que propone [este taller de la comunidad](https://github.com/guptaaryan02/squad-sdd-workshop), es pegarlos mediante convención: el equipo de Squad incluye a un especialista que es dueño del flujo de Spec Kit y una decisión de equipo que lo hace obligatorio.

Empiezo instalando los dos en el mismo repositorio:

```powershell
squad init --client copilot
specify init . --integration copilot --script ps
```

Después, al pedirle el equipo al coordinador, dejo claro quién manda:

```text
I'm starting a new project: a REST API in .NET 10 for order management.
Set up the team. Include a Spec Kit specialist who owns the Spec Kit workflow
(constitution, specify, clarify, plan, tasks, analyze, implement, converge).
No other agent writes production code before tasks.md is approved by me.
```

Y fijo esa regla en `.squad/decisions.md`, que es lo que todos los agentes leen antes de empezar:

```markdown
- **2026-12-22 — Spec Kit es la fuente de verdad:** Toda feature nace en
  `specs/NNN-feature/`. Ningún agente implementa sin un `tasks.md` aprobado por
  Rodrigo. Si el código y el `spec.md` discrepan, gana el `spec.md` y se
  corrige mediante `/speckit-converge`, nunca a mano.
```

Con eso, el reparto queda así: **Spec Kit decide qué se construye y cómo se comprueba; Squad decide quién lo construye, en paralelo cuando se puede, y quién lo revisa**. El especialista de Spec Kit genera los artefactos, yo los reviso en un PR, los implementadores trabajan sobre `tasks.md`, el *tester* y el revisor se apoyan en el `spec.md` para validar, y Ralph vigila que nada se quede atascado.

{{< figure src="/images/2026-12-22-github-spec-kit-o-squad-especificacion-o-equipo/body-4.png" alt="Flujo combinado en el que Spec Kit produce los artefactos y Squad reparte la implementación y la revisión entre sus agentes" caption="Combinados, Spec Kit pone el contrato y Squad pone el equipo; la persona aprueba en los puntos que importan." >}}{{< /figure >}}

Hay una frase del taller que me apunto: cuando el equipo se desvía, recuérdale que **el contrato es la especificación, no la conversación**.

Y, siendo sincero, el sueño todavía no es del todo posible. Lo que me gustaría es que Squad leyera `tasks.md` como su cola de trabajo, que Ralph diera por cerrada una tarea cuando su PR se fusiona y que el coordinador no diera nada por terminado mientras `/speckit-converge` siga encontrando huecos. Hoy eso no existe: la documentación de Squad que he revisado no menciona Spec Kit y no hay una integración oficial entre ambos. Lo que te he contado funciona, pero es una convención pegada con prompts, una regla en `decisions.md` y la confianza en que los agentes leen lo que toca. Es un puente de madera, no de hormigón, y conviene tratarlo así.

## Riesgos que no conviene ignorar

Ninguna de las dos herramientas es gratis, y no hablo solo de dinero.

- **Coste en *tokens***. Es la queja más repetida sobre Spec Kit. La *newsletter* de septiembre recoge una medición en la que el flujo por defecto consumió 18.799 *tokens* frente a 863 con el *preset* `lean`. Squad, por su parte, hace muchísimas llamadas a herramientas por sesión. Juntos, multiplican.
- **Especificaciones que envejecen**. Los `spec.md` terminados se acumulan y se alejan de la realidad si nadie los mantiene. Lo mismo pasa con `decisions.md`: una decisión obsoleta sigue guiando a los agentes hasta que alguien la retira.
- **Dos sistemas de seguimiento**. Spec Kit marca casillas en `tasks.md`; Squad usa etiquetas, *issues* y sus propios registros. Sin una regla clara, vas a tener dos verdades.
- **Permisos**. Squad recomienda autenticar `gh` con un PAT clásico con los *scopes* `repo` y `project` para que Ralph funcione, porque el `GITHUB_TOKEN` por defecto no basta. Además, en modo `squad watch --execute` lanza Copilot con `--yolo` y, con el *preset* de Claude Code, usa `--permission-mode bypassPermissions` por defecto. **Eso es dar a un agente vía libre en tu máquina**: hazlo en un entorno aislado o no lo hagas.
- **Madurez**. Spec Kit 1.x no hace promesas de estabilidad y Squad acaba de estrenar una versión mayor. Hay contradicciones entre la documentación y los artículos de terceros (el propio PRD Mode es un ejemplo). Fíjate en la versión antes de copiar comandos de un blog… incluido este.
- **El juicio crítico sigue siendo tuyo**. Ni una especificación impecable ni un equipo de agentes bien organizado sustituyen a la persona que revisa, decide y asume el resultado. Como dice Backelant, Squad no es un piloto automático: **cada *merge* sigue siendo tuyo**.

## Conclusión

GitHub Spec Kit y Squad no son dos alternativas para lo mismo, sino dos piezas que encajan. Spec Kit convierte la intención en un contrato revisable y verificable; Squad convierte un único agente en un equipo con memoria, reparto y revisiones. Compararlos como rivales lleva a elegir mal: o a especificar mucho sin nadie que ejecute con disciplina o a orquestar a muchos agentes sin saber muy bien hacia dónde.

Si tuviera que quedarme con una idea, sería esta: **primero decide qué hay que construir, después decide quién lo construye y nunca dejes de decidir tú quién lo aprueba**. Spec Kit te ayuda con lo primero, Squad con lo segundo y lo tercero, por suerte, sigue siendo cosa nuestra.
