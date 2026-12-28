---
title: 'Azure Databricks serverless: cuándo usar un gateway para llegar a tu red privada'
date: '2026-12-28T18:39:26+00:00'
draft: true
slug: azure-databricks-serverless-cuando-usar-un-gateway-para-acceder-a-tu-red-privada
description: Pruebo el acceso a una API privada desde Azure Databricks serverless
  y te cuento cuándo elegir un gateway en lugar de Private Link.
categories:
- Azure
- Arquitectura de Software
- Tutorial
tags:
- Azure Databricks
- Gobernanza
- FinOps
image: /images/2026-12-28-azure-databricks-serverless-cuando-usar-un-gateway-para-acceder-a-tu-red-privada/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-6.2-sol
  prompt_version: 2026-12-28.2
  generated_at: '2026-12-28T18:39:26+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway
    title: Private network gateway - Azure Databricks | Microsoft Learn
    published_date: '2026-12-16'
  - url: https://learn.microsoft.com/en-us/azure/databricks/release-notes/product/2026/december
    title: December 2026 - Azure Databricks | Microsoft Learn
    published_date: null
---

Si un trabajo de Azure Databricks *serverless* solo tiene que leer unos ficheros de Azure Storage, yo no empezaría por montar un *gateway*. Ahora bien, ¿y si para calcular el importe diario de los pedidos tiene que consultar una API interna que no puede exponerse a Internet? Ahí me interesa el «private network gateway»: en vez de configurar una conexión privada por destino, puedo darle al cómputo *serverless* un camino gestionado hacia mi red. Te enseño a probarlo con dos fechas: una con pedidos y otra que devuelve un `404` a propósito (sí, ese error también me interesa).

### Antes de empezar

Yo comprobaría primero el plan y la disponibilidad. La [guía del *private network gateway*](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway) exige el plan Premium, pero tener cómputo *serverless* no confirma que el *gateway* esté habilitado para tu cuenta y región. Las [notas de versión de diciembre de 2026](https://learn.microsoft.com/en-us/azure/databricks/release-notes/product/2026/december) advierten de que los despliegues son escalonados y pueden tardar una semana o más en llegar a una cuenta. Si no puedes confirmar la disponibilidad, yo dejaría las rutas como están.

- Herramientas: Azure CLI con sesión iniciada en la suscripción del laboratorio, Bash en el terminal de administración, Python 3 en la VM y un *notebook* Python sobre cómputo *serverless*. Los ejemplos usan comandos base de Azure CLI y la biblioteca estándar de Python. Las referencias no fijan una versión mínima de Azure CLI ni de Bash, ni una versión menor concreta de Python 3.
- Permisos: lectura del *workspace* y permisos para crear y delegar subredes en la VNet (por ejemplo, el rol Colaborador de red en ese ámbito). Para completar la prueba también necesitas un administrador de la cuenta de Databricks que configure el *gateway*, autorización para ejecutar el *notebook* en *serverless* y acceso privado de administración a la VM.
- Infraestructura: el grupo `rg-orders-lab`, el *workspace* `dbw-orders-lab` y la VNet `vnet-orders-lab`, con el *workspace* y la VNet en la misma región y un prefijo libre reservado para una subred nueva. En esa VNet, prepara la VM Linux `vm-orders-api` con la IP privada `10.42.8.4` y sin IP pública. Acuerda con quien opera la red que el tráfico TCP 8080 pueda llegar desde el origen previsto del *gateway*, tanto en los controles de Azure como en el cortafuegos de la VM, si lo hay. Uso HTTP y datos sintéticos para aislar la prueba de red; no trasladaría ese diseño a una API real.

### Qué camino elijo para el trabajo de pedidos

Tengo dos condiciones: el trabajo debe seguir siendo *serverless* y la API debe seguir siendo privada. La [arquitectura del *gateway* de Azure Databricks](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway) permite delegar una subred para que el cómputo *serverless* llegue a los destinos accesibles desde ella. En el laboratorio solo me interesa la API de pedidos. Si mañana el cálculo incorpora una API de devoluciones en el CPD, puedo reutilizar el mismo *gateway* siempre que la subred tenga conectividad hasta allí por VPN o ExpressRoute. **Comparto el camino, no los permisos**: cada servicio conserva sus reglas de acceso y su autenticación.

{{< figure src="/images/2026-12-28-azure-databricks-serverless-cuando-usar-un-gateway-para-acceder-a-tu-red-privada/source-1.png" alt="Arquitectura del gateway de red privada en Azure Databricks" caption="La subred delegada une el cómputo serverless con los destinos alcanzables desde tu VNet. Fuente: [learn.microsoft.com](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway)" >}}{{< /figure >}}

Si el equipo ya deja los pedidos en Azure Storage y el trabajo solo tiene que leerlos, yo elegiría una [regla de punto de conexión privado de Private Link](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway) para acceder directamente al recurso. El *gateway* me encaja si necesito llegar a servicios que viven en mi red o hacer pasar la salida de *serverless* por mi cortafuegos. ¿Cuándo deja de compensarme? Cuando los destinos deben permanecer aislados entre sí o compartir el camino me obliga a abrir rutas que no quiero permitir. Ahí no forzaría una topología común por ahorrarme conexiones.

{{< figure src="/images/2026-12-28-azure-databricks-serverless-cuando-usar-un-gateway-para-acceder-a-tu-red-privada/body-2.png" alt="Comparación entre un endpoint de Private Link y un gateway hacia varios destinos" caption="Un punto de conexión privado da acceso directo a un recurso; el gateway da acceso a una red con sus propias rutas y controles." >}}{{< /figure >}}

### Preparar la API y activar el gateway

Ejecuta este bloque en `vm-orders-api` y deja el proceso en primer plano. Verás `API de pedidos escuchando en 10.42.8.4:8080` solo si Python ha podido enlazar esa dirección y ese puerto. El día 15 tiene dos pedidos; cualquier otra ruta, incluida la del día 16, devuelve el error previsto. Así puedo probar tanto el cálculo como la respuesta de la aplicación cuando no hay corte.

```bash
python3 -u - <<'PY'
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class OrdersHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/daily-orders/2026-12-15':
            status = 200
            payload = {'orders': [{'amount_cents': 2490}, {'amount_cents': 1500}]}
        else:
            status = 404
            payload = {'error': 'corte_no_disponible'}

        body = json.dumps(payload).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

# Limito la escucha a la IP privada para no servir la API en otras interfaces.
with ThreadingHTTPServer(('10.42.8.4', 8080), OrdersHandler) as server:
    print('API de pedidos escuchando en 10.42.8.4:8080')
    server.serve_forever()
PY
```

Antes de activar el *gateway*, ejecuta la celda de la sección siguiente desde el *workspace* de prueba para tener una referencia. Si no hay un camino previo hasta la VM, no deberías obtener una respuesta HTTP. Si la API ya responde, identifica el camino existente o utiliza un *workspace* aislado: un `200` después del cambio no te diría qué ruta has probado. No cambies la API ni sus reglas entre las dos ejecuciones.

Guarda este bloque como `create-orders-gateway-subnet.sh` y lánzalo con `bash create-orders-gateway-subnet.sh`. Cuando te lo pida, introduce el CIDR reservado y el identificador de delegación que indica el procedimiento de configuración enlazado desde la [guía de Microsoft Learn](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway). El script fija la suscripción confirmada, comprueba el plan y la región y se detiene si encuentra una subred con el mismo nombre. Si la crea, devuelve el identificador, el prefijo y la delegación para que puedas contrastarlos antes de seguir.

```bash
set -euo pipefail
resource_group='rg-orders-lab'
workspace_name='dbw-orders-lab'
vnet_name='vnet-orders-lab'
subnet_name='snet-dbx-serverless-orders'

account=$(az account show --query "join('|', [id, name])" --output tsv)
IFS='|' read -r subscription_id subscription_name <<< "$account"
printf 'Suscripción: %s (%s)\n' "$subscription_name" "$subscription_id"
read -r -p 'Confirma la suscripción escribiendo sí: ' confirmation
[[ "$confirmation" == 'sí' ]] || exit 1

workspace=$(az resource show --subscription "$subscription_id" \
  --resource-group "$resource_group" --resource-type Microsoft.Databricks/workspaces \
  --name "$workspace_name" --query "join('|', [location, sku.name])" --output tsv)
IFS='|' read -r workspace_region workspace_sku <<< "$workspace"
vnet_region=$(az network vnet show --subscription "$subscription_id" \
  --resource-group "$resource_group" --name "$vnet_name" --query location --output tsv)

if [[ "$workspace_sku" != 'premium' && "$workspace_sku" != 'Premium' ]] ||
   [[ "$workspace_region" != "$vnet_region" ]]; then
  printf 'El workspace debe ser Premium y estar en la misma región que la VNet.\n' >&2
  exit 1
fi
printf 'Workspace Premium en %s.\n' "$workspace_region"
read -r -p '¿Has confirmado la disponibilidad en tu cuenta y región? Escribe sí: ' confirmation
[[ "$confirmation" == 'sí' ]] || exit 1

read -r -p 'CIDR reservado para la subred del gateway: ' gateway_prefix
read -r -p 'Identificador de delegación indicado en la guía del gateway: ' delegation_service
if [[ -z "$gateway_prefix" || -z "$delegation_service" ]]; then
  printf 'El prefijo y la delegación son obligatorios.\n' >&2
  exit 1
fi

existing=$(az network vnet subnet list --subscription "$subscription_id" \
  --resource-group "$resource_group" --vnet-name "$vnet_name" \
  --query "[?name=='${subnet_name}'].id" --output tsv)
if [[ -n "$existing" ]]; then
  printf 'La subred ya existe; no la voy a modificar: %s\n' "$existing" >&2
  exit 1
fi

# Uso una subred dedicada para no cambiar la delegación de una que ya aloje cargas.
az network vnet subnet create --subscription "$subscription_id" \
  --resource-group "$resource_group" --vnet-name "$vnet_name" --name "$subnet_name" \
  --address-prefixes "$gateway_prefix" --delegations "$delegation_service" \
  --query '{id:id,prefijos:addressPrefixes || [addressPrefix],delegacion:delegations[].serviceName}' \
  --output json
```

**Delegar la subred no conecta el *workspace*.** Como administrador de la cuenta de Databricks, sigue el procedimiento de configuración de la guía para crear el *private network gateway* con `snet-dbx-serverless-orders` y habilitar su uso para `dbw-orders-lab`. Selecciona la subred que acabas de crear, no una segunda. Antes de repetir la prueba, comprueba que el *gateway* figura como aprovisionado y que la configuración se aplica al *workspace* correcto. Yo abriría una sesión *serverless* nueva para la verificación final.

### Verificar el acceso desde serverless

Ejecuta esta celda en un *notebook* Python sobre cómputo *serverless* de `dbw-orders-lab`, no desde tu equipo ni desde un clúster clásico. Uso la IP privada directamente, desactivo los *proxies* HTTP del entorno y rechazo las redirecciones. Así, un resultado correcto tiene que venir de la API que quiero probar y no de otro destino al que me haya llevado el cliente. La primera petición valida el cálculo; la segunda distingue un día sin datos de un problema de conectividad.

```python
import json
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, ProxyHandler, build_opener

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

# Un proxy o una redirección impedirían atribuir el resultado a esta IP privada.
http = build_opener(ProxyHandler({}), NoRedirect())

def read_cut(day):
    url = f'http://10.42.8.4:8080/daily-orders/{day}'
    try:
        response = http.open(url, timeout=5)
    except HTTPError as exc:
        if exc.code != 404:
            exc.close()
            raise RuntimeError(f'Respuesta HTTP inesperada para {day}: {exc.code}') from exc
        response = exc
    except (OSError, HTTPException) as exc:
        raise RuntimeError(f'No he obtenido una respuesta HTTP válida para {day}: {exc}') from exc

    with response:
        status = response.getcode()
        try:
            payload = json.load(response)
        except (ValueError, OSError, HTTPException) as exc:
            raise RuntimeError(f'HTTP {status} para {day}, pero no he podido leer el JSON') from exc

    if not isinstance(payload, dict):
        raise RuntimeError(f'HTTP {status} para {day}, pero el cuerpo no es un objeto JSON')
    return status, payload

status, payload = read_cut('2026-12-15')
if status != 200:
    raise RuntimeError(f'Esperaba el corte del día 15, pero la API devolvió HTTP {status}')
orders = payload.get('orders')
if not isinstance(orders, list) or any(
    not isinstance(order, dict) or type(order.get('amount_cents')) is not int
    for order in orders
):
    raise RuntimeError('El corte del día 15 no contiene una lista de pedidos con importes enteros')
total_cents = sum(order['amount_cents'] for order in orders)
if len(orders) != 2 or total_cents != 3990:
    raise RuntimeError(f'Corte incorrecto: {len(orders)} pedidos, {total_cents} céntimos')
print(f'2026-12-15: HTTP {status}, {len(orders)} pedidos, {total_cents} céntimos')

status, payload = read_cut('2026-12-16')
if status != 404 or payload != {'error': 'corte_no_disponible'}:
    raise RuntimeError(f'El día 16 debía devolver corte_no_disponible; llegó HTTP {status}: {payload}')
print(f'2026-12-16: HTTP {status}, corte no disponible; la API privada responde')
```

Espero un `HTTP 200` con dos pedidos y `3990 céntimos`, seguido del `HTTP 404` con `corte_no_disponible`. Contrasta ambas peticiones con el registro del servidor en la VM. Si no llega ninguna, yo revisaría la asociación al *workspace*, la escucha de la API, las reglas y las rutas de ida y vuelta antes de tocar el cálculo. En cambio, si el día 16 devuelve el `404` con el cuerpo previsto, **la red funciona: es la aplicación la que dice que no hay corte**. Antes de llevar el trabajo a producción todavía probaría el nombre DNS real, TLS y la identidad con la que se ejecutará.

### Qué reviso antes de llevarlo a producción

Premium es un requisito, no un presupuesto. La [documentación del *gateway*](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway) sitúa el inicio de su facturación el 1 de diciembre de 2026. Yo confirmaría las tarifas y las unidades aplicables a mi cuenta sin dar por hecho que el servicio está incluido en Premium ni que el cargo termina al cerrar el *notebook*. En la comparación metería el cortafuegos y los enlaces híbridos si forman parte del recorrido, además del trabajo de mantener puntos de conexión por destino.

{{< figure src="/images/2026-12-28-azure-databricks-serverless-cuando-usar-un-gateway-para-acceder-a-tu-red-privada/source-4.png" alt="Topología hub-and-spoke con redes emparejadas y aisladas" caption="En una topología hub-and-spoke, comprueba qué redes tienen un camino real desde la subred delegada; un spoke aislado no se vuelve accesible por crear el gateway. Fuente: [learn.microsoft.com](https://learn.microsoft.com/en-us/azure/databricks/security/network/serverless-network-security/private-network-gateway)" >}}{{< /figure >}}

Si el siguiente destino está en el CPD, repetiría la prueba desde *serverless* contra ese servicio: el `200` de la VM no demuestra que funcione el tramo por VPN o ExpressRoute. Si solo querías hacer el laboratorio, detén la API, retira la configuración del *gateway* y elimina después la subred dedicada cuando ya no tenga dependencias. Mi criterio final: **elijo el *gateway* si varios destinos o una política de salida justifican un camino que sé operar y presupuestar**. Si solo necesito un recurso gestionado compatible, me quedo con Private Link.
