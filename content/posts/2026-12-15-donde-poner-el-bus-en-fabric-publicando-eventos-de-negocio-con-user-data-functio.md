---
title: 'Dónde poner el bus en Fabric: publicar eventos de negocio con User Data Functions
  en Real-Time hub'
date: '2026-12-15T01:33:58+00:00'
draft: true
slug: donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio
description: Te enseño a crear una User Data Function en Fabric Real-Time hub para
  publicar eventos de negocio con contrato, validación y una regla real de aprobación.
categories:
- Azure
- Arquitectura de Software
- Inteligencia Artificial
tags:
- Microsoft Fabric
- Real-Time hub
- User Data Functions
- Eventos de negocio
- Integración
image: /images/2026-12-15-donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-15T01:33:58+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769
    title: Create a User Data Function to publish Business Events from Real-Time hub
      (Generally Available)
    published_date: '2026-12-14'
  - url: https://community.fabric.microsoft.com/blog/fbc_fabricupdatesblogs/fabric-november-2026-feature-summary/5414311
    title: Fabric November 2026 Feature Summary | Microsoft Fabric Community
    published_date: null
  - url: https://learn.microsoft.com/da-dk/fabric/fundamentals/microsoft-fabric-overview
    title: Hvad er Microsoft Fabric - Microsoft Fabric | Microsoft Learn
    published_date: null
---

Cuando diseño integraciones orientadas a eventos, casi siempre acabo en la misma discusión: **¿dónde debería vivir la decisión de publicar en el bus?** A veces se empuja a la aplicación transaccional, otras se manda a un flujo de integración aguas abajo y, en no pocos equipos, termina en un territorio gris donde nadie sabe muy bien quién manda. La novedad de crear una [User Data Function para publicar Business Events desde Real-Time hub](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769) me parece interesante precisamente porque mueve esa decisión cerca del dato y del procesamiento en tiempo real, con un contrato ya definido y conectado al Event Schema Set. Y eso, en arquitectura, no es un detalle menor.

Mi tesis aquí es bastante simple: si la condición que dispara el evento nace de datos que ya estás observando o procesando en Fabric, **tiene mucho sentido publicar el evento ahí mismo**. No en un servicio posterior que “descubre” tarde lo que ya era evidente antes. En este artículo voy a aterrizar esa idea con un caso reproducible: una regla de aprobación de descuentos donde una User Data Function valida la entrada, decide si procede y publica el evento solo cuando de verdad hay un hecho de negocio que comunicar.

### Por qué esta opción encaja tan bien

La propia [publicación oficial de disponibilidad general](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769) insiste en algo que a mí me parece la clave: un *Business Event* no debería representar cualquier cambio de datos, sino una condición significativa del negocio. Una propuesta que necesita aprobación, un pedido que ha pasado una validación o un pago que requiere seguimiento. Dicho de otra forma: el bus no está para convertirse en el espejo nervioso de cada `insert` y cada `update`.

Además, en la [visión general de Microsoft Fabric](https://learn.microsoft.com/da-dk/fabric/fundamentals/microsoft-fabric-overview) se ve bastante bien la apuesta de plataforma unificada: ingesta, procesamiento en tiempo real, analítica y almacenamiento sobre un modelo compartido. Si ya estás ahí, separar artificialmente la detección de la condición y la publicación del evento suele añadir más fricción que valor. Menos cambio de contexto, menos cableado manual y menos “pegamento” entre servicios. A mí, sinceramente, eso me gusta bastante.

{{< figure src="/images/2026-12-15-donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio/source-1.png" alt="Diagrama general de componentes de Microsoft Fabric para datos y tiempo real" caption="Fabric unifica ingesta, procesamiento, almacenamiento y consumo, que es justo el contexto en el que tiene sentido acercar la publicación del evento al dato. Fuente: [learn.microsoft.com](https://learn.microsoft.com/da-dk/fabric/fundamentals/microsoft-fabric-overview)" >}}{{< /figure >}}

Lo más potente de este flujo es que puedes arrancar desde el propio contrato del evento en Real-Time hub. Según [el anuncio de GA](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769), Fabric crea y despliega la función, la conecta al Event Schema Set y genera una función de publicación con un payload de ejemplo basado en el esquema seleccionado. **Aquí el contrato deja de ser documentación decorativa y pasa a mandar de verdad.** Ese cambio, aunque parezca pequeño, ordena muchísimo la implementación.

### Cuándo pondría esta lógica en Fabric y cuándo no

Yo elegiría este enfoque cuando se cumplan tres condiciones. La primera, que la regla dependa de datos que ya entran o se procesan dentro de Fabric. La segunda, que el resultado deseado sea una señal estable para consumidores desacoplados. La tercera, que te interese gobernar explícitamente el contrato mediante esquema y versión.

La alternativa razonable es dejar que un servicio externo lea cambios y decida después si publica o no en un bus, webhook o sistema de mensajería. Eso sigue teniendo sentido cuando la lógica necesita combinar varios sistemas fuera de Fabric, cuando ya existe una plataforma de integración consolidada o cuando la publicación forma parte de una política de orquestación bastante más grande. Pero si la regla es, básicamente, “cuando este dato procesado cruza esta condición, emite este evento”, sacarlo de Fabric me parece un rodeo.

Eso sí, tampoco conviene pedirle a una User Data Function que resuelva el universo entero (ojalá, pero no). Este enfoque deja de brillar cuando la función se convierte en un mini motor de procesos con demasiadas dependencias, demasiadas reglas cambiantes o una coordinación larga con personas, reintentos y compensaciones. En ese punto, yo separaría responsabilidades: Fabric detecta y publica; otro componente coordina el proceso.

### Antes de empezar

Para reproducir el ejemplo, yo daría por hecho exactamente esto:

- Acceso a Microsoft Fabric y a un workspace que **soporte User Data Functions**, tal como indica la [publicación de GA](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769).
- Permisos para entrar en **Real-Time hub**, ver **Business events** y crear o reutilizar una **User Data Function** dentro de ese workspace.
- Un **Business Event** ya definido en Real-Time hub con su **Event Schema Set** asociado.
- Un consumidor aguas abajo para comprobar la entrega. Yo usaría un webhook o un flujo conectado al evento, porque es la forma más directa de verificar que el mensaje salió de verdad.
- El editor de User Data Functions dentro de Fabric. Aquí no necesito un SDK externo, y justamente esa es una de las ventajas: Fabric expone soporte nativo de publicación mediante la conexión al Event Schema Set.

Restricción operativa del ejemplo: voy a asumir que la decisión de aprobación puede tomarse **solo con los datos disponibles en la llamada a la función**. No voy a consultar sistemas externos ni a enriquecer desde otros dominios, porque entonces ya estaríamos comparando otra arquitectura distinta.

Resultado esperado de la preparación:

```text
En Real-Time hub puedes abrir un Business Event existente, revisar su contrato y encontrar la opción Publish > Publish from UDF.
```

Si no ves esa opción o no puedes seleccionar un workspace compatible, el problema no suele estar en el código. Normalmente será una cuestión de permisos o de capacidad del workspace.

### El caso práctico: un pedido comercial que requiere aprobación

Voy a trabajar con el evento `Sales.Deals.DiscountApprovalRequired`. La regla será simple, pero suficientemente realista: si el descuento propuesto es mayor o igual al 20%, la función publica el evento; si no, no publica nada. Además, voy a endurecer la validación para no emitir eventos técnicamente válidos pero absurdos desde el punto de vista de negocio (que de esos también he visto unos cuantos).

La ventaja de empezar desde el evento en Real-Time hub es que el contrato ya te obliga a pensar en lo que esperan los consumidores: nombre del evento, payload y versión. La [documentación del anuncio](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769) explica que Fabric genera una función de publicación y un payload de ejemplo alineados con ese esquema. A partir de ahí, yo no “rellenaría huecos” sin más: sustituiría los datos de ejemplo por datos reales y añadiría la lógica que separa un dato cualquiera de una señal de negocio útil.

{{< figure src="/images/2026-12-15-donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio/source-2.png" alt="Pantalla de Business Events en Real-Time hub de Microsoft Fabric" caption="Desde Real-Time hub puedo seleccionar el Business Event y arrancar la creación del publisher directamente desde su contrato. Fuente: [community.fabric.microsoft.com](https://community.fabric.microsoft.com/blog/fbc_fabricupdatesblogs/fabric-november-2026-feature-summary/5414311)" >}}{{< /figure >}}

### Paso 1: crear el publisher desde el contrato del evento

En Real-Time hub, yo haría este recorrido:

1. Abrir **Business events**.
2. Seleccionar el evento `Sales.Deals.DiscountApprovalRequired`.
3. Ir a **Publish > Publish from UDF**.
4. Elegir **Create new**.
5. Asignar un nombre como `sales-discount-review-publisher`.
6. Seleccionar un workspace con soporte para User Data Functions.
7. Crear la función.

Resultado esperado:

```text
Fabric crea y despliega la User Data Function, añade la conexión al Event Schema Set y abre el editor con una función de publicación ya preparada para el evento seleccionado.
```

La diferencia importante entre éxito y fallo está justo ahí. Si todo ha ido bien, no empiezas desde una función vacía. Empiezas desde el contrato. Si no ves la conexión al Event Schema Set o el payload de ejemplo generado, probablemente no has arrancado realmente desde el flujo correcto.

### Paso 2: implementar la regla de negocio y endurecer la validación

Aquí está el cambio que de verdad importa. La [publicación oficial](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769) explica que la API integrada de publicación acepta el nombre del *business event*, un payload compatible con el esquema y la versión del esquema. Sobre esa base, yo reemplazaría el ejemplo generado por una función con validación explícita, normalización básica y decisión de publicación.

```javascript
const REVIEW_THRESHOLD = 20;
const EVENT_NAME = "Sales.Deals.DiscountApprovalRequired";
const SCHEMA_VERSION = "1.0";

function requireNonEmptyString(value, fieldName) {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new Error(`${fieldName} es obligatorio y debe ser texto no vacío`);
  }

  return value.trim();
}

function requirePercentage(value, fieldName) {
  if (typeof value !== "number" || !Number.isFinite(value)) {
    throw new Error(`${fieldName} debe ser numérico`);
  }

  if (value < 0 || value > 100) {
    throw new Error(`${fieldName} debe estar entre 0 y 100`);
  }

  return Number(value);
}

export async function publishDiscountReview(input, context) {
  if (input === null || typeof input !== "object") {
    throw new Error("input debe ser un objeto JSON válido");
  }

  const dealId = requireNonEmptyString(input.dealId, "dealId");
  const customerId = requireNonEmptyString(input.customerId, "customerId");
  const requestedBy = requireNonEmptyString(input.requestedBy, "requestedBy");
  const proposedDiscountPercent = requirePercentage(
    input.proposedDiscountPercent,
    "proposedDiscountPercent"
  );

  if (proposedDiscountPercent < REVIEW_THRESHOLD) {
    return {
      published: false,
      reason: "Discount below approval threshold",
      threshold: REVIEW_THRESHOLD,
      dealId
    };
  }

  const payload = {
    dealId,
    customerId,
    proposedDiscountPercent,
    requestedBy,
    reviewThresholdPercent: REVIEW_THRESHOLD,
    requestedAtUtc: new Date().toISOString()
  };

  await context.publisher.publishBusinessEvent(
    EVENT_NAME,
    payload,
    SCHEMA_VERSION // Debe coincidir exactamente con la versión definida en el Event Schema Set
  );

  return {
    published: true,
    eventName: EVENT_NAME,
    schemaVersion: SCHEMA_VERSION,
    dealId
  };
}
```

Lo importante aquí no es solo que “publique”. Lo importante es el orden: primero valida, luego decide y solo entonces emite el evento. **Y como puedes apreciar, no hay magia.** Hay una regla clara, un contrato claro y una frontera bastante sana entre dato y evento.

### Paso 3: probar el caso que sí debe publicar

Con la función desplegada, ejecútala desde el editor de Fabric o desde el mecanismo de prueba disponible allí mismo. Yo usaría esta entrada:

```json
{
  "dealId": "DEAL-2026-00421",
  "customerId": "CUST-0187",
  "proposedDiscountPercent": 25,
  "requestedBy": "marta.sanz"
}
```

Respuesta esperada de la función:

```text
{
  "published": true,
  "eventName": "Sales.Deals.DiscountApprovalRequired",
  "schemaVersion": "1.0",
  "dealId": "DEAL-2026-00421"
}
```

Y aquí viene la comprobación que realmente cuenta: en tu consumidor aguas abajo debería aparecer un mensaje con ese `dealId` y el resto del payload. Si has conectado un webhook o un flujo al *Business Event*, el criterio de éxito no es solo que la función devuelva `published: true`; el criterio de éxito es que el evento haya salido de la función y exista fuera de ella. Si no hay entrega, no tienes integración end-to-end, solo una respuesta bonita en pantalla.

{{< figure src="/images/2026-12-15-donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio/body-3.png" alt="Diagrama del flujo entre entrada, User Data Function, validación y publicación del evento" caption="La secuencia clave es simple: entra el dato, la función valida, decide según la regla y solo entonces publica el Business Event." >}}{{< /figure >}}

### Paso 4: probar el límite y el fallo explícito

Ahora quiero comprobar dos comportamientos distintos. Primero, que un descuento por debajo del umbral **no** publique nada. Segundo, que una entrada inválida falle de forma clara y no termine ensuciando el bus con datos incoherentes.

Caso por debajo del umbral:

```json
{
  "dealId": "DEAL-2026-00422",
  "customerId": "CUST-0187",
  "proposedDiscountPercent": 19.5,
  "requestedBy": "marta.sanz"
}
```

Salida esperada:

```text
{
  "published": false,
  "reason": "Discount below approval threshold",
  "threshold": 20,
  "dealId": "DEAL-2026-00422"
}
```

El indicador de éxito aquí es doble: la función responde correctamente y, además, **no** aparece ninguna entrega en el consumidor aguas abajo. Si ves un webhook disparado con este caso, algo está mal: o la regla no se aplicó o estás observando otro publisher.

Caso inválido, con porcentaje imposible:

```json
{
  "dealId": "DEAL-2026-00423",
  "customerId": "CUST-0187",
  "proposedDiscountPercent": 140,
  "requestedBy": "marta.sanz"
}
```

Salida esperada:

```text
Error: proposedDiscountPercent debe estar entre 0 y 100
```

Este error importa mucho más de lo que parece. Si no endureces esta validación en el punto de publicación, el contrato puede seguir siendo correcto en lo técnico y, aun así, estarás emitiendo eventos ridículos en lo funcional. Y cuando los consumidores dejan de confiar en el significado del evento, has perdido justo lo más valioso del patrón.

### Qué gano poniendo aquí la publicación, y qué no debería pedirle

Lo que más valoro de este enfoque es la cercanía entre contrato, dato y decisión. No necesito levantar una aplicación adicional ni integrar un SDK externo para llegar a un evento gobernado por esquema; según la [disponibilidad general anunciada por Microsoft Fabric](https://community.fabric.microsoft.com/t5/Fabric-Updates-Blog/Create-a-User-Data-Function-to-publish-Business-Events-from-Real/ba-p/5410769), puedo partir del *Business Event*, conectarlo a la función y publicar con la API integrada. En términos de arquitectura, eso reduce puntos de fallo y, sobre todo, hace que la intención del sistema se vea mucho mejor.

{{< figure src="/images/2026-12-15-donde-poner-el-bus-en-fabric-publicando-eventos-de-negocio-con-user-data-functio/source-4.png" alt="Interfaz de Microsoft Fabric relacionada con User Data Functions y publicación de eventos" caption="La experiencia visual de Fabric ayuda a ver que no estoy montando un publisher aislado, sino una pieza conectada al contrato y al hub de eventos. Fuente: [community.fabric.microsoft.com](https://community.fabric.microsoft.com/blog/fbc_fabricupdatesblogs/fabric-november-2026-feature-summary/5414311)" >}}{{< /figure >}}

Pero no le pediría milagros a esta pieza. Una User Data Function es un sitio muy razonable para validación, umbrales, enriquecimiento ligero y emisión de señales de negocio. No es, en mi opinión, el lugar adecuado para procesos humanos largos, compensaciones complejas, fan-out con políticas muy distintas o integración profunda con media docena de SaaS. **Cuando el problema deja de ser “decidir y publicar” y pasa a ser “coordinar un proceso”, toca separar.**

### Mi criterio práctico para decidir “dónde poner el bus”

Si me preguntas por una regla sencilla para decidir, yo la formularía así: si el evento nace de una condición que observas o calculas dentro de Fabric, publícalo cerca del dato con una User Data Function. Si lo importante es que el contrato discipline a consumidores independientes, arranca desde Real-Time hub y deja que el Event Schema Set marque la interfaz compartida. Y si lo que de verdad tienes entre manos es orquestación empresarial, usa Fabric para producir la señal, no para cargar con todo el proceso.

Dicho de forma más directa: **el mejor sitio para poner el bus es aquel donde el hecho de negocio ya es inequívoco**. Ni antes, porque publicarías ruido. Ni mucho después, porque llegarías tarde y con más complejidad de la necesaria. En este escenario concreto, Fabric encaja sorprendentemente bien justo en ese punto.
