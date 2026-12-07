---
title: 'Azure Virtual Desktop: decisiones de diseño que separan un piloto bonito de
  un despliegue que aguanta'
date: '2026-12-07T19:12:52+00:00'
draft: true
slug: azure-virtual-desktop-decisiones-de-diseno-que-separan-un-piloto-bonito-de-un-de
description: AVD no suele romperse por el servicio, sino por decisiones de arquitectura
  que parecen menores. Te cuento cuáles importan de verdad y cómo validarlas en un
  piloto reproducible.
categories:
- Azure
- Arquitectura de Software
- Infraestructura
tags:
- Azure Virtual Desktop
- Arquitectura de Software
- Azure
- FSLogix
- Redes
- Microsoft Entra ID
image: /images/2026-12-07-azure-virtual-desktop-decisiones-de-diseno-que-separan-un-piloto-bonito-de-un-de/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-07T19:12:52+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/blog/azureinfrastructureblog/azure-virtual-desktop-in-the-real-world-design-decisions-that-make-or-break-your/4579775
    title: 'Azure Virtual Desktop in the Real World: Design Decisions That Make or
      Break Your Deployment | Microsoft Community Hub'
    published_date: '2026-12-07'
  - url: https://learn.microsoft.com/en-us/azure/architecture/landing-zones/azure-virtual-desktop/design-guide
    title: Azure Virtual Desktop Landing Zone Design Guide - Azure Architecture Center
      | Microsoft Learn
    published_date: null
  - url: https://learn.microsoft.com/en-us/azure/virtual-desktop/rdp-multipath
    title: Use RDP Multipath to improve Azure Virtual Desktop connections - Azure
      Virtual Desktop | Microsoft Learn
    published_date: null
---

Montar Azure Virtual Desktop puede ser rápido. Diseñarlo bien para que siga funcionando cuando pasas de unas decenas a miles de usuarios ya es otra cosa. Yo me encuentro una y otra vez con el mismo patrón: el problema casi nunca es “AVD” como servicio, sino decisiones tempranas que parecían pequeñas y luego salen carísimas. El tipo de host pool, dónde viven los perfiles, cómo resuelves la conectividad con on-premises o cuánto dependes de una única imagen base. Y ahí está la trampa: **un piloto que funciona no demuestra una arquitectura sólida**.

La idea encaja bastante bien con el enfoque práctico que plantea Microsoft en [Azure Virtual Desktop in the Real World: Design Decisions That Make or Break Your Deployment](https://techcommunity.microsoft.com/blog/azureinfrastructureblog/azure-virtual-desktop-in-the-real-world-design-decisions-that-make-or-break-your/4579775): lo difícil no es publicar un escritorio en una tarde, sino sostener buenos tiempos de inicio de sesión, costes predecibles y una postura de seguridad limpia cuando el entorno crece de verdad. Si tú estás diseñando AVD para una organización seria, yo no lo enfocaría como “elegir un servicio”, sino como encadenar *trade-offs* con bastante mala leche (porque todos parecen razonables al principio).

### La decisión que condiciona casi todo: pooled o personal

La primera decisión fuerte es el modelo de host pool. En AVD, Microsoft separa host pools, session hosts, application groups y workspaces, y además deja bastante claro qué gestiona la plataforma y qué sigues gestionando tú: red, identidad, perfiles, imágenes, parcheado y escalado, tal como resume el artículo de [Microsoft Community Hub sobre AVD en entornos reales](https://techcommunity.microsoft.com/blog/azureinfrastructureblog/azure-virtual-desktop-in-the-real-world-design-decisions-that-make-or-break-your/4579775).

Para un escenario tipo de 3.000 usuarios con turnos, zonas horarias distintas, aplicaciones corporativas heredadas y presión real sobre costes, yo empezaría casi siempre por **pooled host pools con perfiles desacoplados**. La alternativa razonable es personal host pools, donde cada usuario “posee” su máquina. Suena cómodo, y en algunos casos lo es, pero pagas esa comodidad en elasticidad, parcheado y coste. En cuanto la concurrencia es variable, el modelo personal deja de escalar bien bastante antes de lo que muchos esperan.

¿Cuándo sí me plantearía personal? Cuando tienes software que se porta mal en multi-sesión, dependencias fuertes de personalización por máquina, requisitos de aislamiento operativo muy estrictos o perfiles de uso donde el estado local importa de verdad. Pero si estás hablando de puestos de conocimiento general, atención al cliente, backoffice o acceso seguro a aplicaciones internas, pooled suele darte una mejor relación entre densidad, operación y coste.

{{< figure src="/images/2026-12-07-azure-virtual-desktop-decisiones-de-diseno-que-separan-un-piloto-bonito-de-un-de/source-1.png" alt="Esquema conceptual de Azure Virtual Desktop con usuarios, seguridad y componentes principales" caption="Una vista general útil para recordar que AVD no es solo el escritorio: identidad, seguridad, red y operación pesan tanto como la VM. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/azureinfrastructureblog/azure-virtual-desktop-in-the-real-world-design-decisions-that-make-or-break-your/4579775)" >}}{{< /figure >}}

### No empieces por la VM: empieza por la landing zone

Aquí veo un error muy repetido. Mucha gente diseña AVD como si fuera “un puñado de máquinas virtuales con escritorios”, y no. Si vas en serio, conviene apoyarse en una [landing zone de Azure Virtual Desktop](https://learn.microsoft.com/en-us/azure/architecture/landing-zones/azure-virtual-desktop/design-guide) alineada con gobierno, identidad, red, operaciones y seguridad. Esa guía encaja AVD dentro del modelo de Azure landing zones y distingue entre una *platform landing zone* para servicios compartidos y una *workload landing zone* para la carga concreta.

Yo lo traduzco a una regla muy simple: no mezcles la plataforma base con el escritorio virtual. La conectividad compartida, el DNS, la salida controlada, las políticas, la identidad y la monitorización deben tener vida propia. Los session hosts son una carga más, no el centro del universo. En cuanto metes todo junto en una suscripción improvisada “para avanzar rápido”, el día que te toque segmentar, delegar o auditar, empiezan los dolores de verdad.

En un diseño sensato, los session hosts viven en una red *spoke*, consumen servicios compartidos de identidad y conectividad, y resuelven sus dependencias corporativas a través de la plataforma. No es una decisión vistosa. Pero **es la que evita que AVD termine convertido en deuda de infraestructura con fondo de pantalla bonito**.

### Perfiles: si fallan, el usuario siente que “todo AVD va mal”

Si me preguntas qué decisión percibe antes el usuario, yo te diría que la de perfiles. En muchos despliegues, el cuello de botella real no está en CPU o RAM, sino en cómo gestionas el estado del usuario. El artículo de referencia de Microsoft señala precisamente los perfiles como una de las decisiones tempranas con más impacto, normalmente con FSLogix sobre Azure Files o Azure NetApp Files, según el caso de uso y el rendimiento que necesitas.

Aquí intento no ponerme poético: FSLogix no es un detalle, ni un extra, ni “algo que ya afinaremos luego”. Es una pieza central cuando eliges pooled. Tu objetivo no es solo que el perfil cargue, sino que cargue de forma consistente, sin corrupción, con bloqueos predecibles y sin convertir el almacenamiento en el nuevo cuello de botella. Si el backend de perfiles no acompaña, da igual que hayas afinado la imagen o elegido bien la VM. El usuario seguirá viendo inicios lentos, aplicaciones que se quedan pensando y sesiones que “van raras” (que es la forma educada de decir que van mal).

La elección entre Azure Files y Azure NetApp Files depende de requisitos de latencia, operaciones, rendimiento y coste. No hay una respuesta universal. Lo importante es entender que la persistencia debe vivir en el perfil y en servicios externos, no en el disco local del session host. **En cuanto atas el estado del usuario a la VM, empiezas a matar la elasticidad que te hizo elegir pooled**.

### Red: menos drama de exposición, pero la fiabilidad sigue siendo tu problema

AVD tiene una ventaja arquitectónica muy clara: Microsoft gestiona el plano de control y la conectividad de sesión usa *reverse connect*, así que no necesitas abrir puertos entrantes a Internet, como resume [AVD in the Real World](https://techcommunity.microsoft.com/blog/azureinfrastructureblog/azure-virtual-desktop-in-the-real-world-design-decisions-that-make-or-break-your/4579775). Eso simplifica bastante la exposición, sí, pero no elimina las decisiones de red que siguen siendo tuyas: DNS, salida, acceso a perfiles, dependencias con on-premises, inspección y calidad real del camino de red.

Además, aquí hay una mejora de experiencia que merece atención: [RDP Multipath](https://learn.microsoft.com/en-us/azure/virtual-desktop/rdp-multipath) mejora la fiabilidad manteniendo varias rutas y cambiando dinámicamente a la más fiable. Lo importante no es venderlo como “más rendimiento” sin más, sino entender su valor real: más resiliencia cuando la red se degrada. Si tienes usuarios distribuidos, Wi‑Fi inestable o cambios de conectividad durante la jornada, esta capacidad puede ser la diferencia entre una sesión estable y una sucesión de desconexiones que el usuario resumirá con un glorioso “el escritorio se cae”.

{{< figure src="/images/2026-12-07-azure-virtual-desktop-decisiones-de-diseno-que-separan-un-piloto-bonito-de-un-de/body-2.png" alt="Diagrama de rutas de conexión en Azure Virtual Desktop con redundancia de transporte" caption="RDP Multipath añade resiliencia manteniendo varias rutas disponibles y cambiando de camino cuando la conectividad se degrada." >}}{{< /figure >}}

### Caso práctico: validar un diseño pooled para un piloto de 3.000 usuarios

Voy a bajarlo a tierra con un caso reproducible. Supón esta restricción operativa: quieres dar servicio a 3.000 usuarios, esperas concurrencia variable por turnos y te preocupa más el coste y la densidad que la persistencia por máquina. En ese contexto, yo elijo pooled host pool y fuerzo la persistencia al perfil, no a la VM. La alternativa plausible sería personal host pool. Deja de ser buena opción en cuanto la ocupación es irregular y pagar capacidad dedicada por usuario empieza a doler de verdad.

Y aquí viene el matiz importante: no voy a fingir un despliegue de producción completo desde cero, porque eso depende de demasiadas piezas previas. Pero sí te voy a enseñar un flujo práctico para **cambiar una decisión material del host pool, comprobarla y validar un caso límite** con Azure CLI. La idea no es decorar un PowerPoint. La idea es que el piloto te ayude a confirmar o descartar hipótesis de arquitectura.

### Antes de empezar

Necesitas esto antes de tocar nada:

- Una suscripción de Azure activa.
- Permisos suficientes sobre el grupo de recursos objetivo para leer y actualizar recursos de Azure Virtual Desktop. Como mínimo, capacidad para consultar y modificar el host pool y los session hosts implicados.
- [Azure CLI con el grupo de comandos `az desktopvirtualization`](https://learn.microsoft.com/en-us/azure/virtual-desktop/) disponible en tu entorno.
- Un host pool de AVD ya creado. En el ejemplo uso el grupo de recursos `rg-avd-prod` y el host pool `hp-pooled-euw-01`.
- Session hosts ya registrados en el host pool, para que la validación tenga sentido operativo.

El cambio que voy a hacer es este: configurar el host pool pooled para usar el algoritmo de balanceo `BreadthFirst` y después poner un session host en modo drenaje controlado. Es una combinación razonable cuando quieres repartir usuarios entre hosts y sacar uno de la admisión de nuevas sesiones durante mantenimiento sin cortar las que ya existen.

### Paso 1: inspeccionar el estado actual del host pool

Primero leo la configuración actual. Esto me da una línea base y un invariante observable: el host pool existe y devuelve sus propiedades relevantes. Si aquí falla, todavía no estoy validando arquitectura; estoy validando que tengo el recurso correcto y acceso a él.

```bash
az desktopvirtualization hostpool show \
  --resource-group rg-avd-prod \
  --name hp-pooled-euw-01 \
  --query "{name:name, hostPoolType:hostPoolType, loadBalancerType:loadBalancerType, preferredAppGroupType:preferredAppGroupType, maxSessionLimit:maxSessionLimit}" \
  --output json
```

Salida esperada si todo va bien:

```text
{
  "hostPoolType": "Pooled",
  "loadBalancerType": "DepthFirst",
  "maxSessionLimit": 16,
  "name": "hp-pooled-euw-01",
  "preferredAppGroupType": "Desktop"
}
```

Aquí hay dos comprobaciones importantes. La primera: `hostPoolType` debe ser `Pooled`, porque toda la validación gira en torno a esa decisión. La segunda: `loadBalancerType` te dice cómo está repartiendo sesiones ahora mismo. Si ya aparece `BreadthFirst`, no pasa nada; simplemente tu cambio posterior será idempotente.

### Paso 2: aplicar el cambio de balanceo que acompaña al diseño pooled

Ahora actualizo el host pool para usar `BreadthFirst`. No es una verdad universal (en arquitectura casi nada lo es), pero encaja bien cuando quieres repartir carga de forma más homogénea entre session hosts y observar el comportamiento del piloto sin concentrar sesiones demasiado pronto. Si tu objetivo fuera concentrar usuarios para apagar antes hosts sobrantes, `DepthFirst` podría ser mejor. Ahí está exactamente el *trade-off*.

```bash
az desktopvirtualization hostpool update \
  --resource-group rg-avd-prod \
  --name hp-pooled-euw-01 \
  --load-balancer-type BreadthFirst \
  --query "{name:name, hostPoolType:hostPoolType, loadBalancerType:loadBalancerType}" \
  --output json
```

Salida esperada abreviada:

```text
{
  "hostPoolType": "Pooled",
  "loadBalancerType": "BreadthFirst",
  "name": "hp-pooled-euw-01"
}
```

El criterio de éxito es muy simple: el valor persistido de `loadBalancerType` cambia a `BreadthFirst`. Si el comando falla porque no encuentra el recurso o porque no tienes permisos, no estás ante un fallo de AVD ni ante una señal sobre pooled frente a personal. Estás ante un problema de operación o de gobierno.

### Paso 3: poner un session host en modo drenaje sin expulsar sesiones activas

Este paso me gusta especialmente porque conecta diseño y operación real. Un pooled host pool bien pensado no solo debe escalar; también debe permitir mantenimiento sin generar caos. Voy a deshabilitar nuevas sesiones en un host concreto, manteniendo vivas las que ya existen.

Primero, listo los session hosts para elegir uno real:

```bash
az desktopvirtualization session-host list \
  --resource-group rg-avd-prod \
  --host-pool-name hp-pooled-euw-01 \
  --query "[].{name:name, allowNewSession:allowNewSession, status:status}" \
  --output table
```

Salida esperada de ejemplo:

```text
Name                                                               AllowNewSession    Status
-----------------------------------------------------------------  -----------------  ---------
hp-pooled-euw-01/avd-sh-01.corp.contoso.com                        true               Available
hp-pooled-euw-01/avd-sh-02.corp.contoso.com                        true               Available
```

Ahora pongo en drenaje `avd-sh-02.corp.contoso.com`:

```bash
az desktopvirtualization session-host update \
  --resource-group rg-avd-prod \
  --host-pool-name hp-pooled-euw-01 \
  --name avd-sh-02.corp.contoso.com \
  --allow-new-session false \
  --query "{name:name, allowNewSession:allowNewSession, status:status}" \
  --output json
```

Y verifico el cambio leyendo de nuevo ese mismo host:

```bash
az desktopvirtualization session-host show \
  --resource-group rg-avd-prod \
  --host-pool-name hp-pooled-euw-01 \
  --name avd-sh-02.corp.contoso.com \
  --query "{name:name, allowNewSession:allowNewSession, status:status}" \
  --output json
```

Salida esperada:

```text
{
  "allowNewSession": false,
  "name": "hp-pooled-euw-01/avd-sh-02.corp.contoso.com",
  "status": "Available"
}
```

Aquí hay un matiz que suele confundir mucho en pilotos. Que `status` siga siendo `Available` **no significa que el drenaje haya fallado**. Significa que la máquina sigue sana y disponible, pero ya no admite nuevas sesiones porque `allowNewSession` está a `false`. Ese detalle operativo importa bastante cuando alguien espera ver un estado “especial” y concluye demasiado rápido que “Azure no lo ha aplicado”.

{{< figure src="/images/2026-12-07-azure-virtual-desktop-decisiones-de-diseno-que-separan-un-piloto-bonito-de-un-de/body-3.png" alt="Diagrama de host pool pooled con balanceo BreadthFirst y un session host en drenaje" caption="En operación real, balancear y drenar hosts sin cortar sesiones forma parte del diseño, no solo de la administración diaria." >}}{{< /figure >}}

### Paso 4: validar el caso límite con un host pool inexistente

Un walkthrough serio no debería enseñar solo el camino feliz. Aquí fuerzo un error usando un host pool que no existe. El objetivo es que tengas una referencia clara del fallo esperado y no confundas una mala entrada con una avería del servicio.

```bash
az desktopvirtualization hostpool show \
  --resource-group rg-avd-prod \
  --name hp-pooled-euw-99 \
  --output json
```

Salida esperada de fallo:

```text
(ResourceNotFound) The Resource 'Microsoft.DesktopVirtualization/hostPools/hp-pooled-euw-99' under resource group 'rg-avd-prod' was not found.
```

Esta comprobación distingue bastante bien dos clases de problema. Si el recurso real responde y el ficticio falla así, tu CLI, el ámbito y los permisos básicos parecen razonables. Si ambos fallan, yo miraría primero nomenclatura, suscripción activa, permisos y grupo de recursos antes de culpar a AVD.

### Cómo sé que mi decisión va bien… y cuándo deja de funcionar

En un piloto, yo observaría tres cosas. La primera, tiempos de inicio de sesión y comportamiento del perfil: si el usuario tarda demasiado en entrar o ve inconsistencias entre sesiones, tu estrategia de perfiles no está acompañando. La segunda, utilización de session hosts: si el reparto no refleja el algoritmo esperado o te quedas corto de capacidad demasiado pronto, toca revisar balanceo, tamaño de VM y concurrencia real. La tercera, estabilidad de red: si ves cortes intermitentes o degradación variable, merece la pena revisar el soporte de [RDP Multipath](https://learn.microsoft.com/en-us/azure/virtual-desktop/rdp-multipath) y su relación con el camino de red disponible en tu entorno.

La elección pooled deja de funcionar bien cuando una parte importante del software necesita persistencia por máquina, cuando la personalización local importa más que la elasticidad o cuando la densidad multi-sesión empieza a degradar demasiado la experiencia. En ese punto, yo no defendería pooled por dogma. Simplemente aceptaría que el *trade-off* ha cambiado.

### Mi criterio final

Si me pides una regla simple, sería esta: diseña AVD como una arquitectura de plataforma, no como una colección de escritorios. Apóyate en una [landing zone de Azure Virtual Desktop](https://learn.microsoft.com/en-us/azure/architecture/landing-zones/azure-virtual-desktop/design-guide), separa persistencia de cómputo, valida la red como parte de la experiencia y usa el piloto para comprobar hipótesis, no para confirmar sesgos.

Lo que marca la diferencia no es “tener AVD”. Es tomar bien esas decisiones pequeñas al principio. Porque luego dejan de ser pequeñas sorprendentemente deprisa.
