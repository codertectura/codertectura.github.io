---
title: '11 módulos de Azure VM para IT Pro: mi mapa práctico para monitorizar, parchear,
  ajustar y recuperar'
date: '2026-12-15T01:21:35+00:00'
draft: true
slug: 11-modulos-de-azure-vm-para-it-pro-mi-mapa-practico-para-monitorizar-parchear-aj
description: 'Convierto 11 módulos de Azure VM en un árbol de decisión reproducible
  para operar VMs con criterio: monitorización, extensiones, rightsizing, parcheo
  y recuperación.'
categories:
- Azure
- Arquitectura de Software
tags:
- Azure VM
- Azure Monitor
- Operaciones IT
- Rightsizing
- Parches
- Recuperación ante desastres
image: /images/2026-12-15-11-modulos-de-azure-vm-para-it-pro-mi-mapa-practico-para-monitorizar-parchear-aj/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-15T01:21:35+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/t5/itops-talk-blog/11-azure-vm-modules-for-it-pros-monitoring-rightsizing-patching/ba-p/4582100
    title: '11 Azure VM modules for IT pros: monitoring, rightsizing, patching and
      recovery'
    published_date: '2026-12-14'
  - url: https://learn.microsoft.com/en-us/azure/azure-monitor/agents/azure-monitor-agent-extension-versions
    title: Azure Monitor Agent extension versions - Azure Monitor | Microsoft Learn
    published_date: null
  - url: https://learn.microsoft.com/sk-sk/azure/azure-monitor/agents/vmext-troubleshoot?view=vsts
    title: Troubleshoot the Azure Log Analytics VM extension - Azure Monitor | Microsoft
      Learn
    published_date: null
---

Cuando veo listados de formación sobre Azure VM, casi siempre me pasa lo mismo: **sé que el contenido puede ser bueno, pero no me resuelve qué decisión tomar el lunes a las 9:13** cuando una VM deja de reportar, el parcheo falla o el coste se ha ido de excursión. Por eso me ha parecido especialmente útil el enfoque de estos [11 módulos de Azure VM para IT pros](https://techcommunity.microsoft.com/t5/itops-talk-blog/11-azure-vm-modules-for-it-pros-monitoring-rightsizing-patching/ba-p/4582100). Yo no los leo como un catálogo de temas, sino como un mapa operativo. Y si tú administras VMs en Azure, creo que ahí está el valor de verdad: pasar de “sé cosas” a “sé qué comprobar primero”.

En este artículo te propongo mi versión práctica de ese mapa. Me voy a centrar en una confusión muy habitual —y bastante cara cuando te equivocas—: distinguir el papel del **Azure VM Agent** frente al **Azure Monitor Agent (AMA)**. A partir de ahí, conecto monitorización, diagnóstico, *rightsizing*, parcheo y recuperación como un flujo de operación real, no como una checklist montada con prisas.

### Antes de empezar

Para reproducir la parte práctica, yo partiría de estos prerrequisitos:

- Una suscripción de Azure activa.
- Permisos para crear y modificar recursos en un grupo de recursos, como mínimo sobre:
  - Máquina virtual,
  - Log Analytics workspace,
  - Data Collection Rule (DCR),
  - Asociaciones entre recursos.
- [Azure CLI](https://learn.microsoft.com/en-us/azure/azure-monitor/agents/azure-monitor-agent-extension-versions) instalada y sesión iniciada con `az login`.
- Una VM de Azure ya creada, Windows o Linux. En mi ejemplo voy a usar una Linux VM porque simplifica bastante la generación de eventos Syslog.
- Un Log Analytics workspace existente o capacidad para crearlo.

Qué voy a demostrar exactamente:

1. Instalar o verificar **Azure Monitor Agent** en una VM.
2. Configurar una **Data Collection Rule** para recopilar Syslog.
3. Generar eventos reales dentro de la VM.
4. Verificar por qué un heartbeat del agente **no prueba** que la regla de colección funcione.
5. Mostrar un caso límite: el agente está vivo, pero el evento no aparece donde tú esperas.

Ese matiz está completamente alineado con la idea central del itinerario de Microsoft: según el resumen de [estos módulos de Azure VM](https://techcommunity.microsoft.com/t5/itops-talk-blog/11-azure-vm-modules-for-it-pros-monitoring-rightsizing-patching/ba-p/4582100), un heartbeat confirma que el agente está reportando, pero no demuestra que una extensión haya aplicado su configuración ni que una regla esté recogiendo el evento correcto.

### Mi árbol de decisión para operar una Azure VM

Si me preguntas por una hoja de ruta sensata, yo iría por aquí:

1. **¿La VM existe y está accesible como recurso?**  
   Primero separo estado de energía, aprovisionamiento y salud del invitado.
2. **¿El problema es de configuración o de observabilidad?**  
   Aquí distingo VM Agent y AMA.
3. **¿Tengo datos suficientes para diagnosticar?**  
   Si no, activo o reviso colección de eventos.
4. **¿El cuello de botella es CPU, memoria, disco o límite de la propia VM?**  
   Solo entonces entro en *rightsizing*.
5. **¿La corrección pasa por actualizar, parchear o redeployar?**  
   Entonces pienso en *fleet operations* y mantenimiento.
6. **¿El riesgo operativo exige backup o recuperación regional?**  
   Si sí, cierro el ciclo con continuidad de negocio.

Lo importante es que este árbol evita el error más común: atacar un síntoma con la herramienta equivocada. Si una extensión no se aplica, el heartbeat de AMA no te rescata. Y si no estás recogiendo eventos del sistema operativo, tampoco vas a entender por qué algo aparentemente “está instalado” pero en realidad no “está funcionando”.

### VM Agent y Azure Monitor Agent no compiten: resuelven problemas distintos

Aquí yo uso una regla mental muy simple:

- **Azure VM Agent**: gestiona extensiones de la VM.
- **Azure Monitor Agent**: recoge telemetría del sistema invitado y la envía a Azure Monitor según una DCR.

Microsoft lo deja bastante claro tanto en el resumen del itinerario como en la página de [Azure Monitor Agent extension versions](https://learn.microsoft.com/en-us/azure/azure-monitor/agents/azure-monitor-agent-extension-versions), donde se describe AMA como la extensión que despliega el agente en VMs, scale sets y servidores Arc. Además, en esa misma documentación se recomienda [habilitar actualizaciones automáticas de extensiones](https://learn.microsoft.com/en-us/azure/azure-monitor/agents/azure-monitor-agent-extension-versions) para mantenerse dentro de versiones soportadas.

**Mi criterio práctico es este**: si quiero saber si una VM puede ejecutar una tarea de extensión, sigo la cadena VM Agent → handler → script → estado de extensión. Si quiero saber qué está ocurriendo dentro del sistema operativo, miro AMA + DCR + Log Analytics.

Parece una distinción obvia, pero no lo es tanto cuando estás con una incidencia encima. Ahí es cuando aparecen frases peligrosas del tipo “pero el agente está bien”. ¿Cuál? ¿El que ejecuta extensiones o el que envía telemetría? Porque no significan lo mismo. **Y mezclar ambas cosas te hace perder tiempo justo cuando menos te sobra.**

### El caso práctico: recoger Syslog de una VM Linux y demostrar la diferencia entre “agente vivo” y “datos correctos”

#### Restricción operativa

Imagina una VM Linux que forma parte de un servicio interno. Yo necesito una comprobación reproducible para decidir si el problema está en el pipeline de monitorización o en el propio invitado. Elijo **AMA + DCR + Syslog** porque es la forma correcta de validar la observabilidad del sistema operativo. La alternativa plausible sería limitarme a mirar el heartbeat del agente o el estado de la extensión en el portal, pero eso **deja un hueco crítico**: puedo ver el agente saludable y seguir sin recibir el evento que necesito.

Esta elección deja de funcionar cuando el problema no es de telemetría sino de ejecución de extensiones o de salud base del guest. En ese caso vuelvo al VM Agent y a sus logs. De hecho, en la guía de troubleshooting del agente/extensión clásico se insiste en revisar rutas como [`/var/log/waagent.log`](https://learn.microsoft.com/sk-sk/azure/azure-monitor/agents/vmext-troubleshoot?view=vsts) en Linux para comprobar si el agente de VM recibió la orden, lanzó el handler y completó la tarea.

#### Paso 1: preparar recursos y asociar la DCR

Voy a usar una VM Linux llamada `ops-vm-01`, un workspace llamado `law-ops-prod` y una DCR llamada `dcr-ops-syslog`. Primero creo el grupo de recursos y el workspace si no existen; después instalo AMA sobre la VM y asocio la regla.

```bash
set -euo pipefail

RG="rg-ops-monitoring"
LOCATION="westeurope"
VM_NAME="ops-vm-01"
WORKSPACE_NAME="law-ops-prod"
DCR_NAME="dcr-ops-syslog"
ASSOCIATION_NAME="assoc-ops-vm-01-syslog"
SUBSCRIPTION_ID="$(az account show --query id -o tsv)"

az group create \
  --name "$RG" \
  --location "$LOCATION"

WORKSPACE_ID="$(az monitor log-analytics workspace create \
  --resource-group "$RG" \
  --workspace-name "$WORKSPACE_NAME" \
  --location "$LOCATION" \
  --query id -o tsv)"

VM_ID="$(az vm show \
  --resource-group "$RG" \
  --name "$VM_NAME" \
  --query id -o tsv)"

az vm extension set \
  --resource-group "$RG" \
  --vm-name "$VM_NAME" \
  --name AzureMonitorLinuxAgent \
  --publisher Microsoft.Azure.Monitor \
  --enable-auto-upgrade true # Importa: mantiene AMA dentro de versiones soportadas

cat > dcr-syslog.json <<'JSON'
{
  "location": "westeurope",
  "properties": {
    "dataSources": {
      "syslog": [
        {
          "name": "syslog-auth-and-daemon",
          "facilityNames": [
            "authpriv",
            "daemon"
          ],
          "logLevels": [
            "Error",
            "Critical",
            "Alert",
            "Emergency",
            "Notice",
            "Info",
            "Debug",
            "Warning"
          ]
        }
      ]
    },
    "destinations": {
      "logAnalytics": [
        {
          "name": "la-destination",
          "workspaceResourceId": "/subscriptions/REPLACED_AT_RUNTIME/resourceGroups/rg-ops-monitoring/providers/Microsoft.OperationalInsights/workspaces/law-ops-prod"
        }
      ]
    },
    "dataFlows": [
      {
        "streams": [
          "Microsoft-Syslog"
        ],
        "destinations": [
          "la-destination"
        ]
      }
    ]
  }
}
JSON

python3 - <<'PY'
from pathlib import Path
import json
import os

path = Path("dcr-syslog.json")
data = json.loads(path.read_text())
subscription_id = os.popen("az account show --query id -o tsv").read().strip()
data["properties"]["destinations"]["logAnalytics"][0]["workspaceResourceId"] = (
    f"/subscriptions/{subscription_id}/resourceGroups/rg-ops-monitoring/"
    f"providers/Microsoft.OperationalInsights/workspaces/law-ops-prod"
)
path.write_text(json.dumps(data, indent=2))
PY

DCR_ID="$(az monitor data-collection rule create \
  --resource-group "$RG" \
  --name "$DCR_NAME" \
  --location "$LOCATION" \
  --rule-file dcr-syslog.json \
  --query id -o tsv)"

az monitor data-collection rule association create \
  --name "$ASSOCIATION_NAME" \
  --resource "$VM_ID" \
  --rule-id "$DCR_ID"
```

El invariante que yo esperaría aquí es doble:

- La extensión `AzureMonitorLinuxAgent` aparece instalada en la VM.
- La asociación entre la DCR y la VM existe y apunta a `dcr-ops-syslog`.

Si falla lo primero, no tienes AMA. Si falla lo segundo, tienes agente pero no un camino configurado para enviar ese tipo de dato. Y sí, ambas cosas pasan más de lo que deberían.

Puedes comprobarlo así:

```bash
az vm extension show \
  --resource-group "$RG" \
  --vm-name "$VM_NAME" \
  --name AzureMonitorLinuxAgent \
  --query '{name:name, provisioningState:provisioningState, publisher:publisher}' \
  -o json

az monitor data-collection rule association list \
  --resource "$VM_ID" \
  -o json
```

La salida esperable debería parecerse a esto:

```text
{
  "name": "AzureMonitorLinuxAgent",
  "provisioningState": "Succeeded",
  "publisher": "Microsoft.Azure.Monitor"
}
```

Y en la lista de asociaciones deberías ver una entrada con `assoc-ops-vm-01-syslog` y la referencia a `dcr-ops-syslog`. Si la extensión está en `Succeeded` pero la asociación no existe, ya tienes un primer ejemplo de “agente vivo” sin colección útil.

#### Paso 2: generar eventos reales dentro de la VM

Ahora viene la parte importante: producir una señal que podamos seguir de extremo a extremo. Yo no quiero inferencias; quiero un evento concreto. Para eso uso `logger` dentro de la VM Linux y envío dos entradas: una que **sí** debería entrar por la DCR y otra que me sirve como caso límite.

```bash
az vm run-command invoke \
  --resource-group "$RG" \
  --name "$VM_NAME" \
  --command-id RunShellScript \
  --scripts '
set -euo pipefail

logger -p authpriv.notice "CODERTECTURA authpriv notice from ops-vm-01"
logger -p user.notice "CODERTECTURA user notice from ops-vm-01"

echo "Eventos enviados a syslog"
'
```

La restricción aquí es deliberada: en la DCR he incluido `authpriv` y `daemon`, pero no `user`. Por tanto, **he diseñado una prueba con éxito y frontera en el mismo movimiento**. La primera entrada debería acabar en Log Analytics; la segunda no tiene por qué aparecer si la regla está funcionando exactamente como la he definido.

La salida local esperable del comando remoto sería algo así:

```text
Enable succeeded:
[stdout]
Eventos enviados a syslog

[stderr]
```

Ojo: esto solo demuestra que el sistema operativo aceptó los mensajes para syslog. No demuestra todavía que AMA los haya enviado ni que la DCR los haya filtrado como tú esperas.

#### Paso 3: verificar en Log Analytics y separar éxito real de falsa sensación de seguridad

Aquí es donde se separa la operación seria de la superstición tecnológica (que todos practicamos un poco cuando hay prisa). Primero consulto heartbeats para confirmar que AMA está reportando. Después busco el evento exacto en `Syslog`.

```bash
WORKSPACE_CUSTOMER_ID="$(az monitor log-analytics workspace show \
  --resource-group "$RG" \
  --workspace-name "$WORKSPACE_NAME" \
  --query customerId -o tsv)"

az monitor log-analytics query \
  --workspace "$WORKSPACE_CUSTOMER_ID" \
  --analytics-query "Heartbeat | where Computer == '$VM_NAME' | top 5 by TimeGenerated desc | project TimeGenerated, Computer, Category" \
  -o table

az monitor log-analytics query \
  --workspace "$WORKSPACE_CUSTOMER_ID" \
  --analytics-query "Syslog | where Computer == '$VM_NAME' | where SyslogMessage has 'CODERTECTURA' | project TimeGenerated, Facility, SeverityLevel, SyslogMessage | order by TimeGenerated desc" \
  -o table
```

Si todo va bien, el primer comando debería devolver heartbeats recientes para `ops-vm-01`. Eso confirma que AMA está vivo. Pero lo decisivo es el segundo: ahí deberías ver la entrada `CODERTECTURA authpriv notice from ops-vm-01` con `Facility` asociada a `authpriv`.

Una salida válida podría tener esta forma:

```text
TimeGenerated                Facility  SeverityLevel  SyslogMessage
---------------------------  --------  -------------  ----------------------------------------------
2026-12-15T10:42:31.000000Z  authpriv  Notice         CODERTECTURA authpriv notice from ops-vm-01
```

Y aquí está la lección importante: aunque el heartbeat exista, **la ausencia del evento esperado sigue siendo una señal de fallo funcional**. Puede indicar que la DCR no incluye esa facility, que la consulta tiene un filtro demasiado estrecho o, sencillamente, que estás buscando en la tabla equivocada o en una ventana temporal insuficiente. Eso encaja exactamente con lo que resume [el itinerario de Microsoft sobre monitorización y diagnóstico en Azure VM](https://techcommunity.microsoft.com/t5/itops-talk-blog/11-azure-vm-modules-for-it-pros-monitoring-rightsizing-patching/ba-p/4582100): el heartbeat confirma reporte del agente, pero para validar una regla hay que buscar el evento concreto tanto en el origen local como en el destino.

#### Paso 4: demostrar el caso límite

Ahora voy a comprobar justo eso: el evento `user.notice` no debería aparecer, porque mi DCR no lo recoge. Si aparece, algo no cuadra con el filtro que creo haber desplegado; si no aparece, la ausencia está explicada por diseño y no por una avería del agente.

```bash
az monitor log-analytics query \
  --workspace "$WORKSPACE_CUSTOMER_ID" \
  --analytics-query "Syslog | where Computer == '$VM_NAME' | where SyslogMessage has 'CODERTECTURA user notice from ops-vm-01' | project TimeGenerated, Facility, SeverityLevel, SyslogMessage" \
  -o table
```

La salida esperable aquí sería vacía:

```text
No results found from the specified time range
```

Y esto, aunque parezca contraintuitivo, **es una buena noticia**. Significa que has reproducido una frontera funcional real: el agente está vivo, la regla existe, un evento entra y otro no, y la diferencia se explica por la configuración. Justo eso es lo que yo necesito cuando intento distinguir entre “no monitorizo esto” y “esto debería monitorizarse pero está roto”.

### Qué hago cuando esto deja de ser un problema de AMA

Si no ves el evento esperado y además sospechas que la extensión o el agente base del guest están fallando, yo cambio de carril. Ahí ya no estoy diagnosticando observabilidad, sino ejecución de extensiones. Vuelvo entonces al VM Agent, al estado de aprovisionamiento y a los logs del invitado. En Linux, una de las primeras rutas que revisaría es [`/var/log/waagent.log`](https://learn.microsoft.com/sk-sk/azure/azure-monitor/agents/vmext-troubleshoot?view=vsts), porque me ayuda a confirmar si la VM recibió la instrucción y si el handler llegó a ejecutarse.

Ese cambio de carril importa también para el resto del mapa operativo. Si el problema no es que falten datos, sino que la VM está saturada, entonces entro en rendimiento y *rightsizing*. Y ahí, como recuerda [el itinerario de módulos para IT pros](https://techcommunity.microsoft.com/t5/itops-talk-blog/11-azure-vm-modules-for-it-pros-monitoring-rightsizing-patching/ba-p/4582100), no basta con mirar IOPS; hay que relacionarlos con el tamaño medio de operación y con los límites del disco y de la propia VM. Si la corrección pasa por cambios coordinados, actualizaciones o mantenimiento por lotes, ya estoy en otro módulo mental: fleet operations. Y si el riesgo es regional, cierro con recuperación.

### Mi conclusión práctica

Lo que más me gusta de estos 11 módulos no es la lista, sino la secuencia implícita. Me ayudan a ordenar preguntas. Y en operaciones eso vale oro, porque muchas incidencias no se alargan por falta de herramientas, sino por empezar por la herramienta equivocada.

Si tuviera que dejarte una sola idea, sería esta: **no uses el heartbeat de AMA como sustituto de una validación funcional de tu telemetría**. Comprueba el evento concreto, en el origen y en el destino. Y cuando el problema ya no sea de datos sino de ejecución, cambia sin miedo al carril del VM Agent y de las extensiones.

No hay magia. Hay modelo mental, evidencias y una secuencia razonable de comprobaciones. Que, dicho sea de paso, suele ser bastante más útil que cualquier dashboard tranquilizador en verde.
