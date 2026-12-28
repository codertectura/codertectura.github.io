---
title: 'Microsoft Entra ID: quién puede entrar en tu aplicación de IA'
date: '2026-12-28T18:51:05+00:00'
draft: true
slug: microsoft-entra-suite-quien-puede-entrar-en-tu-aplicacion-de-ia
description: Prueba el acceso con dos cuentas, atribuye el bloqueo a una política
  de Microsoft Entra y distingue quién entra de qué datos pueden salir.
categories:
- Inteligencia Artificial
- Arquitectura de Software
- Tutorial
tags:
- Microsoft Entra
- Gobernanza
- Agentes de IA
image: /images/2026-12-28-microsoft-entra-suite-quien-puede-entrar-en-tu-aplicacion-de-ia/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-6.2-sol
  prompt_version: 2026-12-28.2
  generated_at: '2026-12-28T18:51:05+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/t5/microsoft-entra-blog/holiday-how-to-part-3-secure-access-to-ai-apps-and-agents-in/ba-p/4583090
    title: 'Holiday how-to, Part 3: Secure access to AI apps and agents in 2027 with
      Microsoft Entra Suite'
    published_date: '2026-12-28'
  - url: https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-december-2026/4556459
    title: 'What''s new in Microsoft Entra: December 2026 | Microsoft Community Hub'
    published_date: '2026-12-03'
---

Violet necesita resumir una tabla de precios con IA. En el portátil de empresa abre el asistente interno y, desde el personal, quiere consultar la misma documentación. Ahora bien, ¿que pueda abrir el asistente significa que también puede pegar la tabla en un *chatbot* público? ¿Y que un agente pueda leer el fichero significa que puede borrarlo? Lo que me gusta de la [demo de Microsoft Entra Suite con la empresa ficticia Zava](https://techcommunity.microsoft.com/t5/microsoft-entra-blog/holiday-how-to-part-3-secure-access-to-ai-apps-and-agents-in/ba-p/4583090) es que separa esas decisiones en vez de meterlas todas en el saco de «IA segura».

{{< figure src="/images/2026-12-28-microsoft-entra-suite-quien-puede-entrar-en-tu-aplicacion-de-ia/source-1.png" alt="Cartel de la guía de Microsoft Entra Suite sobre acceso a aplicaciones y agentes de IA" caption="La serie de Microsoft Entra Suite usa la empresa ficticia Zava para mostrar decisiones distintas de acceso a la IA. Fuente: [techcommunity.microsoft.com](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-december-2026/4556459)" >}}{{< /figure >}}

Yo empezaría por la puerta de entrada. Quiero que dos cuentas puedan abrir «Zava Assistant» antes del cambio y que, después, solo una de ellas pierda el acceso. La otra será mi control: misma aplicación, misma prueba, distinta identidad. **Lo que quiero demostrar no es que aparezca un error, sino que lo provoca la política que acabo de aplicar.**

### Antes de empezar

- Un *tenant* de pruebas con Acceso Condicional y licencias Microsoft Entra ID P1 o P2 para las cuentas del piloto. Para esta parte no hace falta activar la puerta de enlace de Microsoft Entra Suite.
- Una aplicación interna de IA que ya funcione, autentique con Microsoft Entra ID y tenga un recurso propio al que dirigir la política. Ten a mano su URL de entrada y el **id. de aplicación (cliente)** del recurso, no el id. de objeto de la aplicación empresarial.
- Dos cuentas de prueba sin privilegios que ya puedan entrar y sus respectivos id. de objeto. Usa una tercera cuenta para administrar el piloto, con los roles «Administrador de acceso condicional» y «Lector de informes», y con el consentimiento necesario para los permisos delegados que solicita el script.
- PowerShell con `Install-Module`, acceso a PowerShell Gallery y los módulos del SDK de Microsoft Graph que instala el primer bloque. El ejemplo usa la API estable de Graph (`v1.0`) y no fija una versión del SDK. Ejecuta los bloques en la misma sesión de PowerShell y mantén separadas las sesiones de navegador de las tres cuentas.

### Preparar una comparación que sirva

Mi restricción es no tocar el acceso del resto del equipo: voy a cambiar una cuenta y un recurso. Si el encargo fuese reservar la aplicación al equipo de precios, preferiría exigir asignación en la aplicación empresarial y asignar el grupo autorizado. Aquí elijo Acceso Condicional porque quiero observar y atribuir un bloqueo selectivo sin cambiar esas asignaciones. **Este piloto no crea una lista de permitidos**: quien quede fuera de la política conserva el acceso que ya tenía. Si necesitas denegar el acceso por defecto, este diseño se te queda corto.

{{< figure src="/images/2026-12-28-microsoft-entra-suite-quien-puede-entrar-en-tu-aplicacion-de-ia/body-2.png" alt="Dos cuentas de pruebas apuntan a Zava Assistant, pero la política solo afecta a una" caption="El alcance combina un recurso de destino con una sola cuenta. La otra sirve como control." >}}{{< /figure >}}

El primer bloque conecta con el *tenant* y anota desde cuándo buscar en el registro. Cuando aparezca el mensaje, entra con cada cuenta de prueba desde una sesión de navegador separada y comprueba que ambas llegan al asistente. En el registro me interesa el recurso al que se pidió acceso, no solo el nombre que ves en pantalla. Si la aplicación solo genera un evento para un recurso compartido, como Microsoft Graph, elige otra aplicación para el piloto: apuntar la política al recurso compartido rompería justo el aislamiento que quiero comprobar.

```powershell
. {
    $pilotModules = @(
        'Microsoft.Graph.Authentication'
        'Microsoft.Graph.Reports'
        'Microsoft.Graph.Identity.SignIns'
    )
    foreach ($moduleName in $pilotModules) {
        if (-not (Get-Module -ListAvailable -Name $moduleName)) {
            Install-Module -Name $moduleName -Scope CurrentUser -Repository PSGallery -ErrorAction Stop
        }
        Import-Module -Name $moduleName -ErrorAction Stop
    }

    $tenantId = [guid](Read-Host 'Id. del tenant de pruebas')
    $resourceAppId = [guid](Read-Host 'Id. de aplicación (cliente) del recurso de Zava Assistant')
    $allowedUserId = [guid](Read-Host 'Id. de objeto de la cuenta de control')
    $blockedUserId = [guid](Read-Host 'Id. de objeto de la cuenta que vas a bloquear')
    if ((@($tenantId, $resourceAppId, $allowedUserId, $blockedUserId) -contains [guid]::Empty) -or
        ($allowedUserId -eq $blockedUserId)) {
        throw 'Introduce identificadores válidos y dos cuentas de prueba distintas.'
    }

    Connect-MgGraph -TenantId ($tenantId.ToString()) -ContextScope Process -NoWelcome -ErrorAction Stop -Scopes @(
        'Policy.Read.All', 'Policy.ReadWrite.ConditionalAccess', 'AuditLog.Read.All'
    )

    function Assert-PilotTenant {
        if ((Get-MgContext).TenantId -ne $tenantId.ToString()) {
            throw 'La sesión de Microsoft Graph no está conectada al tenant de pruebas.'
        }
    }

    function Get-PilotSignIn {
        param([guid]$UserId, [datetimeoffset]$Since)
        Assert-PilotTenant
        $from = $Since.UtcDateTime.ToString('yyyy-MM-ddTHH:mm:ssZ', [Globalization.CultureInfo]::InvariantCulture)
        Get-MgAuditLogSignIn -Filter "createdDateTime ge $from and userId eq '$UserId'" -All -ErrorAction Stop |
            Where-Object {
                $_.IsInteractive -and $_.ResourceId -eq $resourceAppId.ToString() -and
                $_.CreatedDateTime -ge $Since
            } |
            Sort-Object CreatedDateTime -Descending |
            Select-Object -First 1
    }

    $pilotPolicyId = $null
    $baselineStart = [datetimeoffset]::UtcNow
    Write-Host 'Abre Zava Assistant con las dos cuentas y comprueba que ambas pueden entrar.'
}
```

### Aplicar el bloqueo a una sola cuenta

Este bloque no crea la política hasta encontrar un inicio correcto para cada identidad en el recurso elegido. Si falta un evento, espera a que llegue al registro y vuelve a ejecutar este bloque, no el de preparación. Si los eventos ya están en el centro de administración pero apuntan a otro recurso, revisa el alcance antes de seguir. Si todo cuadra, verás dos líneas de «Acceso inicial confirmado» y el id. de la política activa. Guarda ese id.: es el que usarás para retirar el cambio sin tocar otras reglas.

```powershell
. {
    foreach ($userId in @($allowedUserId, $blockedUserId)) {
        $signIn = Get-PilotSignIn -UserId $userId -Since $baselineStart
        if (-not $signIn -or $signIn.Status.ErrorCode -ne 0) {
            throw "No consta un inicio correcto para $userId en el recurso elegido. No se ha creado la política."
        }
        Write-Host "Acceso inicial confirmado: $($signIn.UserPrincipalName)."
    }

    $policyName = 'Zava Assistant - Bloqueo piloto'
    if (Get-MgIdentityConditionalAccessPolicy -All -ErrorAction Stop | Where-Object DisplayName -EQ $policyName) {
        throw 'Ya existe una política con ese nombre. Revísala antes de repetir el piloto.'
    }

    $policy = New-MgIdentityConditionalAccessPolicy -ErrorAction Stop -BodyParameter @{
        displayName = $policyName
        state = 'enabled'
        conditions = @{
            applications = @{ includeApplications = @($resourceAppId.ToString()) }
            users = @{ includeUsers = @($blockedUserId.ToString()) } # La cuenta de control debe conservar su acceso anterior.
            clientAppTypes = @('all')
        }
        grantControls = @{ operator = 'OR'; builtInControls = @('block') }
    }
    $pilotPolicyId = $policy.Id
    $validationStart = [datetimeoffset]::UtcNow
    Write-Host "Política activa: $pilotPolicyId. Inicia una sesión nueva con cada cuenta tras la propagación."
}
```

### Verificar quién entra y por qué

Cuando la política se haya propagado, vuelve a entrar con las mismas cuentas en sesiones nuevas. Recargar una pestaña que ya tiene sesión no me sirve: quiero provocar dos inicios nuevos que pueda localizar en el registro. Con la cuenta de control, envía «Resume este dato de prueba: el plan Zava Norte se renueva el 1 de marzo» y comprueba que el asistente responde. Con la otra cuenta, Entra debería pararte antes de que puedas enviar el mensaje. La respuesta del asistente confirma que el flujo sigue operativo; el motivo del bloqueo lo busco en el registro, no en la pantalla de error.

```powershell
. {
    if (-not $pilotPolicyId) {
        throw 'Crea primero la política del piloto en esta sesión.'
    }

    $allowedSignIn = Get-PilotSignIn -UserId $allowedUserId -Since $validationStart
    $blockedSignIn = Get-PilotSignIn -UserId $blockedUserId -Since $validationStart
    if (-not $allowedSignIn -or -not $blockedSignIn) {
        throw 'Faltan inicios nuevos en el registro. Comprueba las sesiones y espera a que lleguen los eventos.'
    }

    $allowedPolicy = $allowedSignIn.AppliedConditionalAccessPolicies | Where-Object Id -EQ $pilotPolicyId
    $blockedPolicy = $blockedSignIn.AppliedConditionalAccessPolicies | Where-Object Id -EQ $pilotPolicyId

    if ($allowedSignIn.Status.ErrorCode -ne 0 -or ($allowedPolicy -and $allowedPolicy.Result -ne 'notApplied')) {
        throw "Acceso de control no confirmado. Id. de correlación: $($allowedSignIn.CorrelationId)."
    }
    if ($blockedSignIn.Status.ErrorCode -ne 53003 -or -not $blockedPolicy -or $blockedPolicy.Result -ne 'failure') {
        throw "Bloqueo no atribuido a la política piloto. Id. de correlación: $($blockedSignIn.CorrelationId)."
    }

    Write-Host "Acceso permitido: $($allowedSignIn.UserPrincipalName). Correlación: $($allowedSignIn.CorrelationId)."
    Write-Host "Acceso bloqueado por la política piloto (53003): $($blockedSignIn.UserPrincipalName). Correlación: $($blockedSignIn.CorrelationId)."
}
```

El resultado que busco son las dos líneas: «Acceso permitido» y «Acceso bloqueado por la política piloto (53003)». **El `53003` indica un bloqueo de Acceso Condicional, pero no identifica por sí solo la regla.** Si la comprobación falla, usa el id. de correlación para localizar el evento, revisa su pestaña «Acceso condicional» y comprueba que la cuenta administradora puede leer ese detalle. Al terminar, confirma la retirada de la política, espera a que se propague el cambio y abre otra sesión nueva con la cuenta bloqueada. Yo no daría la reversión por comprobada hasta que esa cuenta vuelva a abrir el asistente.

```powershell
. {
    Assert-PilotTenant
    if (-not $pilotPolicyId) {
        throw 'No hay un id. de política del piloto guardado en esta sesión.'
    }
    Remove-MgIdentityConditionalAccessPolicy -ConditionalAccessPolicyId $pilotPolicyId -Confirm -ErrorAction Stop
}
```

### Qué probaría después con Entra Suite

**Autorizar la entrada no autoriza la salida de datos.** La [demo del Secure Web and AI Gateway de Microsoft Entra Internet Access](https://techcommunity.microsoft.com/t5/microsoft-entra-blog/holiday-how-to-part-3-secure-access-to-ai-apps-and-agents-in/ba-p/4583090) amplía el ejercicio con el descubrimiento de aplicaciones y agentes, la protección del perfil de trabajo de Microsoft Edge en un equipo personal y los controles sobre el tráfico. Para esa parte necesitas activar el perfil de reenvío de Internet Access, contar también con el rol «Administrador de acceso seguro global» y tener acceso a Intune y Purview donde corresponda. Si pruebas DLP de red o inspección de instrucciones sobre HTTPS, comprueba antes que el tráfico pasa por la puerta de enlace y que la inspección TLS puede examinarlo. Si un envío pasa, quiero saber si la regla lo permitió o si ni siquiera llegó a verlo.

{{< figure src="/images/2026-12-28-microsoft-entra-suite-quien-puede-entrar-en-tu-aplicacion-de-ia/body-4.png" alt="Tres controles independientes: entrada a la aplicación, salida de datos y operaciones del agente" caption="Una sesión válida no da permiso para sacar datos ni para ejecutar cualquier operación con un agente." >}}{{< /figure >}}

Yo prepararía dos tablas ficticias, una sin clasificar y otra etiquetada como confidencial, y compararía qué ocurre al intentar pegarlas en el mismo *chatbot* público. En el portátil personal, anotaría si el documento se abre en el perfil de trabajo de Edge, sin confundir eso con gestionar el dispositivo entero. Y al agente le pediría que leyera y luego intentara borrar un fichero prescindible de una carpeta de prueba: en la demo puede leer Dropbox, pero no borrar. Ese contraste le pone un ejemplo concreto a [la distinción que hace Microsoft entre dar identidad a un agente y gobernar las operaciones que puede ejecutar](https://techcommunity.microsoft.com/blog/microsoft-entra-blog/whats-new-in-microsoft-entra-december-2026/4556459). Si me preguntas cuándo ampliaría el piloto, sería cuando pudiera enseñarte tres evidencias distintas: quién entró, qué dato no salió y qué operación se denegó.
