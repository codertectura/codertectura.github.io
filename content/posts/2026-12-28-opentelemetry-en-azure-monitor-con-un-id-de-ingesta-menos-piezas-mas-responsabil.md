---
title: 'OpenTelemetry en Azure Monitor con un ID de ingesta: menos piezas, más responsabilidad'
date: '2026-12-28T18:43:21+00:00'
draft: true
slug: opentelemetry-en-azure-monitor-con-un-id-de-ingesta-menos-piezas-mas-responsabil
description: Envía una traza OTLP a Azure Monitor con un ID de ingesta, comprueba
  que se rechaza sin él y decide si esta versión preliminar te encaja.
categories:
- Azure
- Tutorial
tags:
- Observabilidad
- Gobernanza
- OpenTelemetry
image: /images/2026-12-28-opentelemetry-en-azure-monitor-con-un-id-de-ingesta-menos-piezas-mas-responsabil/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-6.2-sol
  prompt_version: 2026-12-28.2
  generated_at: '2026-12-28T18:43:21+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id
    title: Configure anonymous OTLP ingestion with ingestion IDs - Azure Monitor |
      Microsoft Learn
    published_date: '2026-12-10'
  - url: https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/pipeline-open-telemetry
    title: Collect OpenTelemetry with Azure Monitor pipeline - Azure Monitor | Microsoft
      Learn
    published_date: '2026-12-01'
---

Tengo una tarea de conciliación de facturas que se ejecuta fuera de Azure. Su exportador sabe enviar OpenTelemetry y añadir cabeceras, pero no puede obtener un token de «Microsoft Entra ID». Podría poner un Collector entre la tarea y Azure Monitor solo para resolver la autenticación. Antes de añadir esa pieza, yo probaría la alternativa que Azure Monitor ofrece en *preview*: enviar un ID de ingesta en una cabecera OTLP.

Eso sí, ver aparecer la primera traza solo me resuelve la mitad de la prueba. **También quiero ver que el mismo destino rechaza el envío sin el ID.**

### Antes de empezar

- Una suscripción de Azure y un recurso de «Application Insights» de pruebas que gestiones tú, vinculado a un área de trabajo de Log Analytics. Ten a mano la plantilla ARM o Bicep con la que gestionas el recurso y su fichero JSON de parámetros.
- Azure CLI y una identidad con permisos para registrar la característica y el proveedor en la suscripción, ejecutar el `what-if`, desplegar en el grupo de recursos, leer la configuración de Application Insights y consultar la telemetría. Esa es tu identidad de administración; el exportador no la utiliza.
- Bash y Python 3 con `venv`, además de acceso para instalar `opentelemetry-proto`. Microsoft asocia el registro de la característica con la versión de API `2026-11-01-preview`; la guía no fija una versión de Azure CLI ni del paquete de Python.
- La [guía de configuración de la ingesta con ID](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id) para localizar el ID generado y confirmar el nombre exacto de la cabecera y la URL completa de trazas de tu destino. La sonda utiliza OTLP/HTTP con Protobuf: comprueba que tu destino admite ese transporte.

### Qué me ahorro y qué tengo que proteger

Con Entra, Azure autoriza a una identidad. Con el ID de ingesta, el exportador presenta un valor en una cabecera; si alguien lo copia, puede intentar enviar datos al destino sin ser el emisor original. Lo que me preocupa en este caso no es que esa cabecera sirva para consultar Log Analytics, sino que el equipo acabe tomando por buenas unas trazas que no ha emitido la tarea. **Me puedo ahorrar un Collector dedicado a autenticar, pero no el trabajo de custodiar la credencial.** Ahora ese trabajo recae en el exportador, en su almacén de secretos y en el procedimiento que aplicaría si el ID se filtra.

{{< figure src="/images/2026-12-28-opentelemetry-en-azure-monitor-con-un-id-de-ingesta-menos-piezas-mas-responsabil/body-1.png" alt="Dos rutas de un exportador OTLP a Azure Monitor: con Entra o con ID de ingesta." caption="El envío directo puede evitar un Collector dedicado a autenticarse; no reemplaza el filtrado, las colas ni el enrutado que este ya haga." >}}{{< /figure >}}

La [ingesta con ID de Azure Monitor admite registros y trazas, pero no métricas](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id). No es lo mismo que [Azure Monitor pipeline, que documenta un receptor OTLP/gRPC y rutas para las tres señales](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/pipeline-open-telemetry). Si mi Collector ya filtra datos sensibles, mantiene colas o encamina las métricas de las que dependen mis alertas, no lo quitaría solo porque ya no necesite la extensión de autenticación. Y si el exportador puede usar Entra, yo me quedo con Entra.

### 1. Registra la característica y habilita el recurso de pruebas

Primero selecciono la suscripción de pruebas y solicito el registro. Que `az feature register` termine sin error significa que Azure ha aceptado la solicitud, no que la característica esté disponible. Mantén seleccionada esa suscripción para los bloques siguientes.

```bash
(
  set -euo pipefail
  az login --output none
  read -r -p 'Nombre o ID de la suscripción de pruebas: ' subscription
  az account set --subscription "$subscription"
  az feature register --namespace Microsoft.Insights \
    --name OtlpEnableUnauthenticatedIngestion --output none
)
```

El siguiente bloque vuelve a registrar `Microsoft.Insights` solo cuando la característica devuelve `Registered`. Si aún no lo está, espera y repite el bloque. Si lo que queda pendiente es el proveedor, consulta su estado con `az provider show --namespace Microsoft.Insights --query registrationState -o tsv` hasta que también devuelva `Registered`.

```bash
(
  set -euo pipefail
  state=$(az feature show --namespace Microsoft.Insights \
    --name OtlpEnableUnauthenticatedIngestion --query properties.state -o tsv)
  printf 'Estado de la característica: %s\n' "$state"
  if [[ "$state" != Registered ]]; then
    printf 'Espera a que la característica esté en Registered y repite el bloque.\n' >&2
    exit 1
  fi
  az provider register --namespace Microsoft.Insights --output none  # Aplica el registro de la característica al proveedor de la suscripción.
  az provider show --namespace Microsoft.Insights --query registrationState -o tsv
)
```

En tu definición de `Microsoft.Insights/components`, cambia `DisableLocalAuth` a `false` y `EnableUnauthenticatedOtlpIngestion` a `true`. Conserva el resto de las propiedades y usa la versión de API compatible que indique la guía para el recurso. La [configuración de Application Insights documentada por Microsoft](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id) vincula este cambio con la regla de recopilación de datos (DCR): su propiedad `enableUnauthenticatedIngestion` queda sincronizada con el ajuste de autenticación local. **Si tu política exige `DisableLocalAuth: true`, yo pararía aquí.** No estás cambiando solo lo que manda el cliente.

{{< figure src="/images/2026-12-28-opentelemetry-en-azure-monitor-con-un-id-de-ingesta-menos-piezas-mas-responsabil/body-2.png" alt="Registro de la preview en la suscripción, configuración de Application Insights y sincronización con la DCR." caption="La activación tiene dos ámbitos: primero la suscripción; después el recurso de Application Insights y su configuración de ingesta." >}}{{< /figure >}}

Revisa el `what-if` antes de confirmar el despliegue. Yo cancelaría si cambia el destino de los datos o si aparece cualquier otro cambio que no esperaba. El bloque exige que el despliegue devuelva `Succeeded` y luego lee el recurso para comprobar los dos valores efectivos: `localAuthDisabled` debe ser `false` y `otlpIdEnabled`, `true`. Solo entonces recupero el ID siguiendo la guía, sin copiarlo a la plantilla ni al fichero de parámetros.

```bash
(
  set -euo pipefail
  subscription_id=$(az account show --query id -o tsv)
  printf 'Suscripción seleccionada: %s\n' "$subscription_id"
  provider_state=$(az provider show --subscription "$subscription_id" \
    --namespace Microsoft.Insights --query registrationState -o tsv)
  if [[ "$provider_state" != Registered ]]; then
    printf 'El proveedor todavía no está en Registered: %s\n' "$provider_state" >&2
    exit 1
  fi

  read -r -p 'Grupo de recursos de pruebas: ' resource_group
  read -r -p 'Nombre del recurso de Application Insights: ' app_name
  read -r -p 'Ruta de la plantilla ARM o Bicep actualizada: ' template_path
  read -r -p 'Ruta del fichero JSON de parámetros de pruebas: ' parameters_path
  read -r -p 'Versión de API de components usada en la plantilla: ' app_api_version
  if [[ ! -f "$template_path" || ! -f "$parameters_path" ]]; then
    printf 'No encuentro la plantilla o el fichero de parámetros.\n' >&2
    exit 1
  fi

  deployment_args=(--subscription "$subscription_id" --resource-group "$resource_group"
    --template-file "$template_path" --parameters "@$parameters_path" --mode Incremental)
  az deployment group what-if "${deployment_args[@]}"
  read -r -p 'Si el cambio es el esperado, escribe aplicar: ' decision
  [[ "$decision" == aplicar ]] || { printf 'Despliegue cancelado.\n'; exit 1; }

  deployment_state=$(az deployment group create "${deployment_args[@]}" \
    --query properties.provisioningState -o tsv)
  printf 'Estado del despliegue: %s\n' "$deployment_state"
  [[ "$deployment_state" == Succeeded ]] || exit 1

  settings=$(az resource show --subscription "$subscription_id" \
    --resource-group "$resource_group" --name "$app_name" \
    --resource-type Microsoft.Insights/components --api-version "$app_api_version" \
    --query 'properties.{localAuthDisabled:DisableLocalAuth,otlpIdEnabled:EnableUnauthenticatedOtlpIngestion}' -o json)
  printf '%s\n' "$settings"
  # La lectura del recurso evita dar por válido un despliegue que no dejó activos ambos ajustes.
  python3 -c '
import json
import sys

settings = json.load(sys.stdin)
if settings.get("localAuthDisabled") is not False or settings.get("otlpIdEnabled") is not True:
    sys.exit("El recurso no tiene la configuración de ingesta esperada.")
' <<< "$settings"
)
```

### 2. Envía una traza con el ID y otra sin él

La sonda simula el consumo de un mensaje de conciliación sin enviar números de factura ni otros datos de negocio. Hace dos peticiones al mismo destino, con el mismo nombre de *span* y los mismos atributos, pero con identificadores de traza distintos para que puedas buscarlas por separado. La primera lleva la cabecera de ingesta; la segunda no lleva esa cabecera ni un token de Entra. Así, si falla la primera, no confundo un problema de configuración con el rechazo que espero de la segunda.

```bash
python3 -m venv .venv && .venv/bin/python -m pip install opentelemetry-proto
```

Guarda la sonda como `send_otlp.py` en el mismo directorio:

```python
import re
import secrets
import sys
import time
import warnings
from getpass import GetPassWarning, getpass
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from uuid import uuid4

from google.protobuf.message import DecodeError
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import (
    ExportTraceServiceRequest,
    ExportTraceServiceResponse,
)
from opentelemetry.proto.trace.v1.trace_pb2 import Span

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Evita reenviar el ID y mantiene la prueba en la URL que has confirmado.

def export_trace(opener, endpoint, trace_id, extra_headers):
    payload = ExportTraceServiceRequest()
    resource = payload.resource_spans.add()
    resource.resource.attributes.add(key='service.name').value.string_value = (
        'billing-reconciliation'
    )
    scope = resource.scope_spans.add()
    scope.scope.name = 'billing.reconciliation.smoke'
    finished = time.time_ns()
    scope.spans.add(
        trace_id=trace_id.bytes,
        span_id=(secrets.randbelow((1 << 64) - 1) + 1).to_bytes(8, 'big'),
        name='invoice.reconciliation.preview',
        kind=Span.SPAN_KIND_CONSUMER,
        start_time_unix_nano=finished - 1_000_000,
        end_time_unix_nano=finished,
    )
    request = Request(
        endpoint,
        data=payload.SerializeToString(),
        headers={'Content-Type': 'application/x-protobuf', **extra_headers},
        method='POST',
    )
    try:
        with opener.open(request, timeout=20) as response:
            return response.status, response.read()
    except HTTPError as error:
        error.close()
        return error.code, b''
    except (OSError, HTTPException) as error:
        raise SystemExit(f'No se completó la petición: {type(error).__name__}.') from None

def main():
    if not sys.stdin.isatty() or not sys.stderr.isatty():
        raise SystemExit('Ejecuta la sonda en un terminal interactivo.')

    endpoint = input('URL HTTPS completa de ingesta de trazas: ').strip()
    try:
        url = urlsplit(endpoint)
        port = url.port
    except ValueError:
        raise SystemExit('La URL de ingesta no es válida.') from None
    if (
        url.scheme != 'https' or not url.hostname or port == 0
        or url.username is not None or url.password is not None
        or '#' in endpoint or re.search(r'[^!-~]', endpoint)
    ):
        raise SystemExit('Usa la URL HTTPS de ingesta sin credenciales, espacios ni fragmento.')

    header_name = input('Nombre de la cabecera de ingesta según la guía: ').strip()
    if not re.fullmatch(r'[A-Za-z0-9-]+', header_name) or header_name.lower() in {
        'host', 'content-type', 'content-length', 'transfer-encoding',
    }:
        raise SystemExit('El nombre de la cabecera no es válido para esta sonda.')

    with warnings.catch_warnings():
        warnings.simplefilter('error', GetPassWarning)
        try:
            ingestion_id = getpass('ID de ingesta (entrada oculta): ').strip()
        except (GetPassWarning, EOFError):
            raise SystemExit('No se pudo leer el ID con la entrada oculta.') from None
    if not re.fullmatch(r'[!-~]+', ingestion_id):
        raise SystemExit('El ID debe contener caracteres ASCII visibles y no estar vacío.')

    opener = build_opener(NoRedirect())
    accepted_id, control_id = uuid4(), uuid4()
    status, body = export_trace(opener, endpoint, accepted_id, {header_name: ingestion_id})
    print(f'Con ID: HTTP {status}; OperationId={accepted_id.hex}')
    if status != 200:
        raise SystemExit('No se aceptó la traza con ID; revisa el destino y la configuración.')

    result = ExportTraceServiceResponse()
    try:
        result.ParseFromString(body)
    except DecodeError:
        raise SystemExit('HTTP 200, pero la respuesta no es OTLP/Protobuf válida.') from None
    if result.partial_success.rejected_spans or result.partial_success.error_message:
        raise SystemExit('El destino notificó un rechazo parcial o una advertencia.')

    status, _ = export_trace(opener, endpoint, control_id, {})
    print(f'Sin ID: HTTP {status}; OperationId={control_id.hex}')
    print('\nConsulta KQL para el área de trabajo vinculada:')
    print('union isfuzzy=true AppRequests, AppDependencies')
    print('| where TimeGenerated > ago(1h)')
    print(f"| where OperationId in ('{accepted_id.hex}', '{control_id.hex}')")
    print('| project TimeGenerated, AppRoleName, Name, OperationId, _ResourceId')
    if status not in (401, 403):
        raise SystemExit('El control sin ID no demostró un rechazo de autenticación.')

if __name__ == '__main__':
    main()
```

```bash
.venv/bin/python send_otlp.py
```

Introduce la URL, la cabecera y el ID del mismo recurso de pruebas. No le añadas rutas ni parámetros copiados de otro producto. La sonda espera un `HTTP 200` sin rechazo parcial con el ID y un `401` o un `403` sin él. **Si los dos envíos devuelven `200`, la prueba falla.** Tampoco daría por bueno un `404` o un error de red: ninguno demuestra que quitar la credencial sea lo que causa el rechazo. El ID se introduce sin eco y no aparece en el comando, en el fichero ni en la salida de la sonda.

### 3. Comprueba dónde acabó la traza

Ejecuta la consulta que imprime la sonda en «Registros» del área de trabajo vinculada. Busca el `OperationId` de la petición con ID, comprueba que `Name` sea `invoice.reconciliation.preview` y contrasta `_ResourceId` con tu Application Insights de pruebas. Del envío sin ID no debería aparecer ninguna fila. Dale margen a la ingesta antes de interpretar una consulta vacía: si no aparece ninguna de las dos trazas, todavía no has verificado la entrega. **El `200` me dice cómo respondió el receptor; la consulta me dice dónde acabó el dato.**

{{< figure src="/images/2026-12-28-opentelemetry-en-azure-monitor-con-un-id-de-ingesta-menos-piezas-mas-responsabil/source-4.png" alt="Vista de una traza de OpenTelemetry en Azure Monitor con el detalle de una transacción." caption="Ejemplo de una traza en Azure Monitor. La captura ilustra la vista de destino, no el mecanismo con el que se autenticó el envío. Fuente: [learn.microsoft.com](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id)" >}}{{< /figure >}}

### Qué exigiría antes de llevarlo a producción

La [documentación de Microsoft indica que esta versión preliminar no tiene SLA y no se recomienda para producción](https://learn.microsoft.com/en-us/azure/azure-monitor/data-collection/otel-ingestion-with-id). Yo no la pondría como única vía de observabilidad de un servicio crítico. Si tuviera que valorar una excepción, haría tres comprobaciones con el exportador real: la sonda sirve para probar el destino, pero no me dice qué hace mi cliente cuando algo se tuerce.

- **Contención del ID.** Separa los entornos y comprueba que la cabecera no termina en el diagnóstico del exportador ni en los proxies. Confirma qué opciones de revocación o rotación ofrece el recurso y ensaya la retirada del acceso. Yo probaría el ID anterior después del cambio, en lugar de dar por hecho que ha dejado de funcionar al instante.
- **Fallo de entrega.** Provoca una interrupción controlada y comprueba qué reintenta el cliente, qué conserva y qué pierde. Si las alertas de conciliación dependen de métricas, verifica también su ruta: esta *preview* no la sustituye.
- **Vuelta atrás.** Conserva la configuración anterior y una ruta alternativa que tu exportador pueda usar. Ensaya la restauración y comprueba las dos cosas: que la vía anterior vuelve a entregar datos y que la vía con ID ya no los acepta.

Para mí, esta opción encaja cuando el exportador no puede usar Entra, las trazas o los registros son prescindibles y no se justifica un Collector dedicado solo a autenticar. Si al quitarlo también pierdo controles que no he sustituido, no he ganado gran cosa. Yo tomaría la decisión después de comprobar qué pasa si falla el envío o si se filtra el ID, no después de contar cuántas piezas me he ahorrado.
