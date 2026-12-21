---
title: 'Acceso JIT a VMs con Entra PIM: así lo llevaría a producción sin privilegios
  permanentes'
date: '2026-12-21T15:11:20+00:00'
draft: true
slug: acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm
description: Te enseño cómo aterrizar el acceso just-in-time de Microsoft Entra PIM
  para Azure y Azure Arc con un flujo reproducible y qué cambia de verdad en operaciones.
categories:
- Azure
- Arquitectura de Software
tags:
- Microsoft Entra
- PIM
- Azure
- Azure Arc
- Seguridad
- Gobierno de identidades
image: /images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-21T15:11:20+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060
    title: 'What''s new in Microsoft Entra PIM: just-in-time access for the teams
      around you | Microsoft Community Hub'
    published_date: '2026-12-15'
  - url: https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure
    title: What is Privileged Identity Management? - Microsoft Entra ID Governance
      | Microsoft Learn
    published_date: null
  - url: https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-december-2026/4556459
    title: 'What''s new in Microsoft Entra: December 2026 | Microsoft Community Hub'
    published_date: null
---

Cuando una incidencia cae sobre una VM de producción, el problema rara vez es solo técnico. El problema de verdad suele ser otro: **cómo doy acceso rápido sin regalar privilegios permanentes**. Y ahí es donde a mí me parece especialmente interesante la nueva *preview* de Microsoft Entra PIM para acceso *just-in-time* a máquinas virtuales de Azure y servidores Linux conectados con Azure Arc. Según el anuncio de [Microsoft Entra PIM para acceso JIT a Azure y Arc-connected VMs](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060), el usuario puede descubrir la máquina en My Access, activar lo necesario y conectar por Bastion, RDP o SSH dentro del mismo flujo.

Lo importante para mí no es solo la comodidad del portal. Lo importante es que este modelo reduce la necesidad de credenciales compartidas, evita cuentas locales de larga vida y permite que entren en juego las políticas de acceso condicional de Microsoft Entra. En operación diaria, eso cambia la conversación bastante: pasas del clásico “déjame acceso por si acaso” a “activa acceso cuando realmente lo necesites y solo durante el tiempo justo”. **Y eso, en seguridad operativa, no es un matiz.**

{{< figure src="/images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/body-1.png" alt="Diagrama del flujo de acceso JIT a una VM con Entra PIM" caption="Flujo operativo que yo buscaría: elegibilidad en PIM, activación en My Access, conexión temporal y expiración automática." >}}{{< /figure >}}

### Qué cambia de verdad con este anuncio

PIM ya servía para gestionar acceso privilegiado sobre recursos de Azure, Microsoft Entra y otros servicios, con activaciones temporales y, si quieres, con aprobación. La [descripción de Privileged Identity Management](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure) insiste precisamente en esa idea: activación basada en tiempo y, si procede, en aprobación, para reducir permisos excesivos, innecesarios o mal usados. La novedad aquí es que ese patrón aterriza en un caso muy poco teórico y muy cotidiano: entrar en un servidor.

Dicho sin rodeos, ahora yo puedo plantear un flujo donde un operador no conserva acceso permanente a una VM de Azure o a un servidor Linux conectado por Azure Arc, sino que lo activa cuando aparece una tarea real. Y además, si las asignaciones elegibles ya cubren dependencias relacionadas —por ejemplo el acceso al Bastion host— PIM puede incluirlas en la activación. **Ese detalle me parece clave** porque evita esa costumbre tan extendida de dejar permisos “auxiliares” permanentes que nadie recuerda revisar hasta el día en que toca auditar.

También me parece relevante que Microsoft coloque esta capacidad dentro de una estrategia más amplia de identidad y mínimo privilegio, tal y como resume el recopilatorio de [novedades de Microsoft Entra de diciembre de 2026](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-december-2026/4556459). No lo leo como una función aislada ni como un truco de portal. Lo leo como otra pieza más para mover operaciones hacia un modelo más gobernado y menos dependiente de excepciones manuales.

### El caso práctico que te propongo

Voy a ir a un caso sencillo, pero perfectamente reconocible. Un operador llamado `alex.romero@contoso.com` necesita entrar de forma puntual en una VM Linux de Azure llamada `ops-vm01` para revisar un servicio. Y quiero aplicar exactamente el mismo patrón a un servidor Linux *on-premises* conectado con Azure Arc llamado `arc-linux01`.

La restricción operativa es clara: **yo no quiero acceso permanente ni credenciales locales compartidas**. La alternativa plausible sería mantener cuentas locales en la VM, quizá con una contraseña rotada en un cofre o con una clave SSH compartida por el equipo. Poder, se puede. Pero a mí me parece un diseño que escala mal en auditoría, revocación, trazabilidad y aplicación coherente de políticas. El diseño con PIM y autenticación mediante Microsoft Entra encaja mucho mejor cuando el objetivo es gobierno y mínimo privilegio. Ahora bien, también te digo dónde deja de encajar tan bien: si dependes de herramientas heredadas que exigen cuentas locales, o si tus procedimientos de emergencia no toleran ninguna dependencia del plano de identidad externo.

### Antes de empezar

Para reproducir el flujo, yo dejaría preparado esto desde el principio:

- Una suscripción de Azure donde tengas permisos suficientes para administrar asignaciones sobre recursos. Según [la documentación general de PIM](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure), para recursos de Azure suelen intervenir perfiles como propietario del recurso o `User Access Administrator`.
- Microsoft Entra PIM disponible en el *tenant* y el licenciamiento correspondiente, porque [PIM requiere licencias](https://learn.microsoft.com/en-us/entra/id-governance/privileged-identity-management/pim-configure).
- Una VM Linux en Azure llamada `ops-vm01` dentro del grupo `rg-ops-prod`.
- Un servidor Linux conectado con Azure Arc llamado `arc-linux01` dentro del grupo `rg-arc-prod`.
- Azure Bastion si quieres usar ese camino de conexión, o conectividad directa SSH/RDP según el caso. El anuncio deja claro que el flujo puede usar [Azure Bastion o conexión directa por RDP o SSH](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060).
- Azure CLI instalada y sesión iniciada con `az login`.
- Acceso al portal My Access, porque en esta *preview* la activación JIT que se ha publicado se describe desde ahí.

Mi objetivo observable para el laboratorio será muy simple:

1. `Alex.romero@contoso.com` aparece como elegible para el acceso que necesita.
2. Activa el acceso desde My Access.
3. Puede conectarse mientras la activación está vigente.
4. Cuando la activación expira, el acceso deja de estar disponible.

### Paso 1: identificar los recursos y validar que existen

Antes de tocar PIM, yo siempre valido que los recursos que voy a gobernar existen y están donde creo que están. Parece obvio, sí, pero aquí es donde se cae más de una prueba “de seguridad” que en realidad era un problema de inventario. **No hay magia**: si la VM o el servidor Arc no aparecen bien en Azure, el flujo de acceso privilegiado no te va a rescatar.

```bash
# Requiere Azure CLI con sesión iniciada.
# Valido que la VM de Azure y el servidor Arc existen y recupero sus IDs.
set -euo pipefail

vmId=$(az vm show \
  --resource-group rg-ops-prod \
  --name ops-vm01 \
  --query id \
  --output tsv)

arcId=$(az connectedmachine show \
  --resource-group rg-arc-prod \
  --name arc-linux01 \
  --query id \
  --output tsv)

if [ -z "$vmId" ] || [ -z "$arcId" ]; then
  echo "No se han podido resolver los recursos esperados" >&2
  exit 1
fi

printf "VM ID: %s\n" "$vmId"
printf "Arc ID: %s\n" "$arcId"
```

Si todo va bien, espero una salida con dos identificadores completos de recurso de Azure:

```text
VM ID: /subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-ops-prod/providers/Microsoft.Compute/virtualMachines/ops-vm01
Arc ID: /subscriptions/11111111-2222-3333-4444-555555555555/resourceGroups/rg-arc-prod/providers/Microsoft.HybridCompute/machines/arc-linux01
```

La señal de éxito aquí es muy concreta: ambos comandos devuelven un `id`. Si uno falla con `ResourceNotFound`, yo no seguiría. Primero corrige inventario, nombre del recurso o grupo de recursos. Si no, te estarás peleando con el problema equivocado.

{{< figure src="/images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/source-2.png" alt="Captura de la interfaz de Entra PIM con acceso just-in-time a VMs y Azure Arc" caption="La experiencia publicada muestra cómo el operador puede localizar el recurso y empezar el flujo de activación JIT desde la interfaz de Entra PIM. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060)" >}}{{< /figure >}}

### Paso 2: preparar el sujeto de acceso y comprobar su estado en identidad

Ahora necesito verificar que el usuario de la prueba existe y es resoluble en Microsoft Entra. No estoy activando PIM por CLI en este artículo porque la novedad publicada se centra en la experiencia integrada de My Access y conexión, pero sí quiero dejar preparado todo lo reproducible alrededor del flujo.

```bash
# Verifico que el usuario existe en Microsoft Entra y recupero su objectId.
set -euo pipefail

userId=$(az ad user show \
  --id alex.romero@contoso.com \
  --query id \
  --output tsv)

if [ -z "$userId" ]; then
  echo "El usuario alex.romero@contoso.com no existe o no es resoluble en Microsoft Entra" >&2
  exit 1
fi

printf "User ID: %s\n" "$userId"
```

La salida esperada será un GUID del usuario:

```text
User ID: 66666666-7777-8888-9999-aaaaaaaaaaaa
```

Si este paso falla, yo ya sé que no estoy ante un problema de VM ni de Azure Arc. Estoy ante un problema de identidad. Y, curiosamente, esa es una de las ventajas de este enfoque: mueve el control y el diagnóstico al plano correcto.

### Paso 3: activar el acceso JIT desde My Access

Aquí está el corazón de la funcionalidad. Según [el anuncio de Microsoft Entra PIM](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060), el operador entra en My Access, localiza la VM de Azure o el servidor Linux conectado con Arc, solicita la activación y elige la vía de conexión. Si las asignaciones elegibles ya cubren dependencias como Bastion, PIM puede incluirlas en la misma solicitud.

Yo haría la prueba así:

1. Inicio sesión como `alex.romero@contoso.com`.
2. Abro My Access.
3. Busco `ops-vm01`.
4. Inicio la activación indicando un motivo operativo real, por ejemplo `Revisión de logs de nginx por incidencia INC-4821`.
5. Elijo la duración mínima que me permita resolver la tarea.
6. Si el flujo ofrece Bastion, lo selecciono para no abrir camino directo si no hace falta.

Lo que espero observar es que la activación se completa y que el portal me deja continuar hacia la conexión. Aquí, para mí, el criterio correcto de éxito no es “puedo entrar”. El criterio correcto es otro: **puedo entrar porque he activado una elegibilidad temporal, justificada y trazable**.

{{< figure src="/images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/source-3.png" alt="Ventana de activación de acceso just-in-time para una VM o servidor Arc" caption="En la activación se concentran los elementos clave: recurso, duración, motivo y ruta de conexión que necesito para la intervención. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060)" >}}{{< /figure >}}

### Paso 4: verificar conectividad mientras la activación está vigente

Una vez activado el acceso, toca validar la parte operativa de verdad. En una VM Linux, la comprobación más honesta es entrar y ejecutar algo que confirme dos cosas: que estás en el host correcto y que el motivo del acceso tenía sentido.

Si el camino elegido ha sido SSH directo, yo usaría una comprobación tan concreta como esta:

```bash
# Esta comprobación valida que la sesión entra en la máquina correcta
# y que el acceso está operativo durante la ventana JIT.
set -euo pipefail

ssh -o ConnectTimeout=10 \
  alex.romero@ops-vm01.contoso.internal \
  "hostnamectl --static && systemctl is-active nginx"
```

La salida esperada en el caso correcto sería algo así:

```text
ops-vm01
active
```

Aquí yo distingo dos escenarios muy claros:

- Si veo el nombre del host y `active`, la ventana JIT está funcionando y el usuario ha podido ejecutar la comprobación prevista.
- Si recibo un error de autenticación o autorización, reviso si la activación realmente quedó aprobada, si el método de conexión seleccionado era el correcto o si faltaba algún permiso relacionado, como los necesarios para Bastion.

### Paso 5: repetir el patrón con Azure Arc y comparar el flujo

El segundo ejercicio es el que más me interesa desde el punto de vista de arquitectura operativa: repetir exactamente el patrón sobre `arc-linux01`. El valor no está solo en que funcione, sino en que el mismo modelo de gobierno llegue a servidores que no viven como VM nativa de Azure.

En My Access, el patrón es prácticamente idéntico: localizas `arc-linux01`, activas el acceso y conectas. La diferencia conceptual es importante, eso sí. Ya no estás hablando de una VM IaaS pura, sino de un servidor gestionado a través de Azure Arc. Para equipos híbridos, esa unificación vale muchísimo porque reduce la fragmentación entre procedimientos de cloud y procedimientos *on-premises*.

{{< figure src="/images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/body-4.png" alt="Comparativa visual entre el acceso JIT a una VM de Azure y a un servidor Linux conectado con Azure Arc" caption="Azure VM y Azure Arc comparten el mismo principio de gobierno, aunque el contexto operativo del recurso no sea exactamente el mismo." >}}{{< /figure >}}

Si me preguntas cuál es la ventaja real frente a mantener dos recetas distintas, yo la resumiría así: un mismo modelo de activación, revisión y expiración simplifica tanto la operación como la auditoría. La alternativa de “cada entorno con su manera” casi siempre termina en excepciones, cuentas olvidadas y permisos que nadie sabe muy bien quién debía retirar.

### Paso 6: comprobar el límite importante, la expiración

Un sistema JIT no demuestra su valor cuando concede acceso. Lo demuestra cuando lo retira. Para cerrar la prueba, yo esperaría a que venza la activación o usaría deliberadamente una ventana muy corta en la solicitud.

Después repito exactamente la misma comprobación SSH sobre el mismo recurso:

```bash
# Repito la misma acción tras la expiración esperada.
# El comportamiento correcto ahora es fallar por falta de autorización.
set -euo pipefail

ssh -o BatchMode=yes -o ConnectTimeout=10 \
  alex.romero@ops-vm01.contoso.internal \
  "hostnamectl --static && systemctl is-active nginx"
```

En el caso límite que busco, la sesión ya no debería abrirse. La salida exacta dependerá del cliente y del método de autenticación, pero el invariante observable es este: **la conexión deja de estar autorizada cuando expira la activación**.

Un fallo esperable sería parecido a este:

```text
alex.romero@ops-vm01.contoso.internal: Permission denied (publickey,gssapi-with-mic,keyboard-interactive).
```

Y sí, aquí el fallo es una buena noticia. Es la forma más clara de distinguir un modelo JIT real de un acceso permanente disfrazado de control.

{{< figure src="/images/2026-12-21-acceso-jit-a-vms-con-entra-pim-asi-lo-llevaria-a-produccion-sin-privilegios-perm/source-5.png" alt="Captura de gestión o revisión de grabaciones de sesiones en Entra PIM" caption="Si además configuro Bastion Premium y grabación, el control no termina en la activación: también puedo revisar la sesión. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060)" >}}{{< /figure >}}

### Qué me convence y qué vigilaría antes de desplegarlo en serio

Lo que más me convence de esta *preview* es que la seguridad no vive separada de operaciones. El operador necesita entrar; identidad necesita gobernar; auditoría necesita trazabilidad. Este flujo junta las tres cosas en una sola experiencia. Además, el anuncio destaca que, cuando usas inicio de sesión con Microsoft Entra, puedes evitar cuentas locales compartidas y aplicar políticas de acceso condicional, y que con [Azure Bastion Premium y grabación configurada](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-pim-just-in-time-access-for-the-teams-around-you/4582060) los administradores pueden revisar grabaciones de sesiones compatibles.

Ahora bien, yo no vendería esto como una bala de plata (porque casi nada serio en infraestructura lo es). Hay al menos tres límites prácticos que vigilaría antes de llevarlo a producción en grande:

- Dependencia del plano de identidad: si tu *tenant* o tus políticas bloquean de más, puedes romper una operativa urgente.
- Madurez del inventario: si no sabes qué VMs y qué servidores Arc deben entrar en el modelo, PIM no corrige el caos previo.
- Procesos de emergencia: necesitas un procedimiento claro para situaciones donde My Access o el flujo estándar no sean viables.

### Mi lectura final

Mi impresión es que esta novedad de Microsoft Entra PIM tiene más calado del que parece a primera vista. No es solo “otro permiso temporal”. Es una forma muy práctica de llevar el mínimo privilegio al terreno donde más cuesta implantarlo: el acceso diario a servidores por parte de equipos de infraestructura y operaciones. Y precisamente ahí es donde suelen vivir más fricción, más excepciones y más cuentas permanentes que sobreviven años casi por inercia.

Si tú gestionas Azure y entorno híbrido con Arc, yo empezaría por un piloto pequeño: una VM crítica pero acotada, un servidor Arc representativo, duraciones cortas, motivo obligatorio y revisión de actividad. Si el flujo encaja con tu realidad, el beneficio es bastante inmediato: menos privilegio permanente, menos secretos compartidos y una historia de auditoría mucho más limpia. Para mí, **ese es el tipo de mejora de identidad que sí aterriza en la operación de todos los días**.
