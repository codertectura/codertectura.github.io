---
title: 'Microsoft Entra ID en Aspire 17: de localhost a Azure sin secretos'
date: '2026-12-28T18:47:52+00:00'
draft: true
slug: microsoft-entra-id-en-aspire-del-puerto-local-a-azure-sin-secretos
description: Protege una web de Aspire con Entra ID y comprueba que el inicio de sesión
  vuelve al origen correcto, tanto en local como en Azure.
categories:
- .NET
- Azure
- Tutorial
tags:
- Experiencia de desarrollo
- Gobernanza
- Microsoft Entra ID
image: /images/2026-12-28-microsoft-entra-id-en-aspire-del-puerto-local-a-azure-sin-secretos/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-6.2-sol
  prompt_version: 2026-12-28.2
  generated_at: '2026-12-28T18:47:52+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://devblogs.microsoft.com/aspire/aspire-entra-id-integration
    title: 'Microsoft Entra ID in Aspire 17: No secrets, no hard-coded redirect URIs
      | Aspire Blog'
    published_date: '2026-12-15'
---

Si cambiar el puerto de una web rompe el inicio de sesión, yo miraría antes el registro de aplicación que el código del formulario. Con [la integración de Microsoft Entra ID de Aspire 17](https://devblogs.microsoft.com/aspire/aspire-entra-id-integration), el «AppHost» puede declarar ese registro, configurar las URL de retorno y pasar a la web lo que necesita para autenticarse sin que tú tengas que copiar ni renovar un secreto de cliente. Voy a probarlo con una nota de relevo de un almacén. Me interesa comprobar dos cosas: que una petición anónima no pueda leerla y que, al desplegar la misma web en Azure, el navegador no acabe de vuelta en `localhost`.

### Antes de empezar

- Instala Aspire 17 con su CLI `aspire`, la CLI de Azure `az` y el SDK de .NET que pida la plantilla. La guía de la integración no fija una versión concreta del SDK: comprueba la que requiere el proyecto generado antes de arrancarlo.
- Usa un inquilino de pruebas de Microsoft Entra ID en la nube pública de Azure. Tu cuenta necesita permiso para crear el registro de aplicación y su entidad de servicio. Si el inquilino restringe esa operación, pide acceso al administrador: ser colaborador de la suscripción no te da por sí solo permisos en el directorio.
- Ten a mano una suscripción y una región para el aprovisionamiento local. Para desplegar necesitas permisos para crear los recursos de Azure Container Apps y su identidad administrada, y para crear asignaciones de roles si el despliegue las requiere. Para la última comprobación, tu cuenta de Azure CLI también debe poder leer el registro de aplicación.
- Prepara Bash, Python 3, un navegador y un entorno de contenedores compatible con el despliegue. Tanto el navegador como el entorno donde ejecutes Python deben confiar en el certificado HTTPS de desarrollo. Si Python no confía en él, corrige la confianza del certificado en ese entorno en vez de desactivar la validación TLS.

### 1. El registro forma parte del AppHost

Mi condición es que puedas arrancar la web con tu propio puerto sin pedirme un secreto ni tener que editar una URL de retorno en el portal. La alternativa es un registro compartido, gestionado fuera del repositorio. Yo elegiría esa opción si el equipo de identidad tiene que aprobar cada alta y conservar la titularidad del registro. Pero si puedo delegar el aprovisionamiento en desarrollo, prefiero **que el registro cambie con el *endpoint* que lo necesita**. Si la política del inquilino no permite que el AppHost cree o actualice registros, este recorrido no encaja: Aspire no sustituye esa aprobación.

{{< figure src="/images/2026-12-28-microsoft-entra-id-en-aspire-del-puerto-local-a-azure-sin-secretos/source-1.webp" alt="El AppHost configura el registro de Entra y pasa sus ajustes a la web" caption="El AppHost declara la relación; el registro sigue viviendo en Microsoft Entra ID. Fuente: [devblogs.microsoft.com](https://devblogs.microsoft.com/aspire/aspire-entra-id-integration)" >}}{{< /figure >}}

Parto de la [plantilla de inicio de Entra ID del equipo de Aspire](https://devblogs.microsoft.com/aspire/aspire-entra-id-integration) para no reconstruir a mano la configuración de OpenID Connect. Si partes de una solución existente, `aspire add azure-entraid` añade al AppHost el paquete de alojamiento «Aspire.Hosting.Azure.EntraId». El paquete por sí solo no conecta nada: aún tienes que declarar el registro y referenciarlo desde la web. La plantilla ya trae esas dos piezas.

```bash
az login &&
  az account show --query '{Suscripcion:name, Inquilino:tenantId}' --output table &&
  dotnet dev-certs https --trust &&
  mkdir ShiftNotes && cd ShiftNotes &&
  aspire new --template-repository https://github.com/Azure/aspire-templates --template-path templates/aspire-entra-starter
```

Antes de arrancar, comprueba que la suscripción activa pertenece al inquilino de pruebas. En el AppHost generado, busca `AddEntraIdApplication` y la referencia al registro en la declaración del recurso web. En el `Program.cs` de ASP.NET Core, localiza la configuración de OpenID Connect, cuyo esquema estándar, `OpenIdConnect`, uso en el siguiente paso. No copies el identificador de cliente ni la URL del portal a `appsettings.json`: es la referencia entre recursos la que entrega a la web su configuración.

### 2. Protege la nota y comprueba el primer salto

Añade este *endpoint* al `Program.cs` de la web, justo antes de `app.Run()`, y conserva la configuración de autenticación de la plantilla. Uso una política explícita porque no me basta con que una petición anónima reciba un error. Quiero que la web inicie el flujo de OpenID Connect y que el navegador pueda volver a la nota tras identificarse.

```csharp
app.MapGet("/shift-notes", () => Results.Json(new
{
    shift = "mañana",
    note = "Revisar la cola de expediciones antes del relevo."
}))
.RequireAuthorization(policy => policy
    // Pido el desafío a OpenID Connect para iniciar sesión en Entra, no en una pantalla local.
    .AddAuthenticationSchemes(Microsoft.AspNetCore.Authentication.OpenIdConnect
        .OpenIdConnectDefaults.AuthenticationScheme)
    .RequireAuthenticatedUser());
```

Ejecuta `aspire run` desde el directorio del AppHost y selecciona la suscripción y la región que vas a usar. El aprovisionamiento local de Azure crea el registro y su entidad de servicio en Entra: lo de «local» describe dónde corre tu web, no dónde vive el registro. Cuando termine el arranque, busca en el panel de Aspire el recurso de Entra y su enlace al registro. Si el aprovisionamiento falla, revisa primero la cuenta, el inquilino y los permisos. Todavía no hay motivo para tocar la política de `/shift-notes`.

{{< figure src="/images/2026-12-28-microsoft-entra-id-en-aspire-del-puerto-local-a-azure-sin-secretos/source-2.png" alt="Panel de Aspire con el enlace al registro y los identificadores de Entra" caption="El enlace del recurso en el panel permite inspeccionar el registro aprovisionado, sin copiar sus valores al proyecto. Fuente: [devblogs.microsoft.com](https://devblogs.microsoft.com/aspire/aspire-entra-id-integration)" >}}{{< /figure >}}

Guarda el siguiente verificador como `verify-shift-notes.py` en la raíz de `ShiftNotes`. Consulta la nota sin cookies y **se queda en la primera respuesta**: así puedes ver adónde te manda la web sin confundir ese salto con lo que ocurra después en Microsoft. Comprueba el origen de retorno sin imprimir `state` ni `nonce`. La opción `--azure` añade una consulta al registro usando el identificador de cliente que la propia web acaba de emitir.

```python
import argparse
import json
import subprocess
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from uuid import UUID

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Conservo la primera respuesta para comprobar qué devuelve la nota sin sesión.
        return None

def https_origin(url):
    if not url or any(char.isspace() for char in url):
        raise ValueError
    parts = urlsplit(url)
    if parts.scheme != "https" or not parts.hostname or parts.username is not None:
        raise ValueError
    return parts, (parts.hostname, parts.port if parts.port is not None else 443)

parser = argparse.ArgumentParser(description="Comprueba el inicio de sesión de la nota de relevo.")
parser.add_argument("url", help="URL HTTPS raíz de la web")
parser.add_argument("--azure", action="store_true", help="Comprueba también el registro desplegado")
args = parser.parse_args()

try:
    base, origin = https_origin(args.url)
    if base.path not in ("", "/") or base.query or base.fragment:
        raise ValueError
except ValueError:
    parser.error("Introduce la URL HTTPS raíz, sin credenciales, ruta ni parámetros.")

try:
    with build_opener(NoRedirect()).open(
        f"https://{base.netloc}/shift-notes", timeout=15
    ) as response:
        status, location = response.status, response.headers.get("Location", "")
except HTTPError as error:
    with error:
        status, location = error.code, error.headers.get("Location", "")
except (URLError, OSError) as error:
    raise SystemExit(f"No se pudo consultar la web por HTTPS: {error}") from None

try:
    challenge, identity_origin = https_origin(location)
except ValueError:
    raise SystemExit(f"Se esperaba un desafío HTTPS de Entra; se recibió HTTP {status}.") from None
if (status != 302 or identity_origin != ("login.microsoftonline.com", 443)
        or not challenge.path.endswith("/authorize")):
    raise SystemExit(f"Se esperaba un desafío de Entra; se recibió HTTP {status} con otro destino.")

params = parse_qs(challenge.query, keep_blank_values=True)
try:
    client_id, = params.get("client_id", [])
    redirect_uri, = params.get("redirect_uri", [])
    UUID(client_id)
    callback, callback_origin = https_origin(redirect_uri)
except ValueError:
    raise SystemExit("El desafío no contiene un cliente y una URL de retorno válidos.") from None
if callback_origin != origin or not callback.path or callback.fragment:
    raise SystemExit("El desafío no contiene una ruta de retorno válida en el origen de la web.")

print(f"HTTP {status} hacia Microsoft Entra ID")
print(f"Identificador de cliente: {client_id}")
print(f"URL de retorno: {redirect_uri}")

if args.azure:
    try:
        registration = json.loads(subprocess.check_output([
            "az", "ad", "app", "show", "--id", client_id,
            "--query", "{redirectUris:web.redirectUris,passwordCount:length(passwordCredentials)}",
            "--output", "json",
        ], text=True, timeout=30))
    except (OSError, subprocess.SubprocessError, ValueError):
        raise SystemExit("No se pudo leer el registro. Revisa Azure CLI, el inquilino y los permisos.") from None
    if not isinstance(registration, dict):
        raise SystemExit("Azure CLI no devolvió los datos esperados del registro.")
    if redirect_uri not in (registration.get("redirectUris") or []):
        raise SystemExit("La URL de retorno emitida no figura en el registro web de Entra.")
    if registration.get("passwordCount") != 0:
        raise SystemExit("No se pudo confirmar que el registro esté libre de secretos de cliente.")
    print("URL de retorno registrada; el registro no tiene secretos de cliente.")
```

Deja el AppHost en marcha. Desde otra terminal, en la raíz de `ShiftNotes`, pega la URL HTTPS del recurso web que aparece en el panel de Aspire (la de la web, no la del panel):

```bash
read -r -p 'URL HTTPS de la web local: ' local_url &&
  python3 verify-shift-notes.py "$local_url"
```

Espero ver `HTTP 302 hacia Microsoft Entra ID` y una URL de retorno con el mismo host y puerto que has introducido. Si recibes un `200` sin sesión, la nota no está protegida; si el `302` apunta a otro sitio, todavía no has demostrado que la web desafíe a Entra. Ahora abre `/shift-notes` en una ventana privada, inicia sesión y comprueba que vuelves a la web y lees «Revisar la cola de expediciones antes del relevo.». **El `302` demuestra que puedes salir; leer la nota demuestra que también puedes volver con una sesión.**

### 3. Cambia de entorno, no de URL a mano

Para publicar en Azure Container Apps, comprueba si el AppHost ya declara un entorno de ese tipo. Si no lo hace, ejecuta `aspire add azure-appcontainers` desde el AppHost y añade esta línea después de crear el `builder`:

```csharp
// Declaro el destino de despliegue sin fijar la URL pública en la web.
builder.AddAzureContainerAppEnvironment("shift-notes-azure");
```

Comprueba que la declaración del recurso web incluye `.WithExternalHttpEndpoints()` y añádelo si falta. No fijes un dominio ni un puerto en el código de autenticación. Ejecuta `aspire deploy` desde el AppHost y, cuando termine, copia la URL HTTPS del *ingress* público de la web. Que el contenedor esté en ejecución solo te dice que ha arrancado: aún falta saber si Entra acepta el retorno.

Con Azure CLI conectado al inquilino del despliegue, vuelve a la raíz de `ShiftNotes` y repite la prueba con el nuevo origen:

```bash
read -r -p 'URL HTTPS pública de la web en Azure: ' azure_url &&
  python3 verify-shift-notes.py "$azure_url" --azure
```

Esta vez espero una confirmación adicional: `URL de retorno registrada; el registro no tiene secretos de cliente.` El verificador compara **la URL exacta que emite la web con las del registro que realmente usa**, sin dar por hecho que el identificador de cliente coincide con el de desarrollo. Repite también el inicio de sesión en una ventana privada. Si el desafío es correcto pero la nota no aparece, aún te queda por comprobar el intercambio del código y el establecimiento de la sesión. Revisa además que la identidad administrada prevista esté asignada al recurso que ejecuta la web: que el registro no tenga secretos no te dice qué credencial usó el proceso.

Esa es la separación que me interesa: en el código declaro qué hay que proteger; cada entorno aporta su *endpoint*, su registro y su forma de autenticarse ante Entra. Aspire me ahorra el ajuste manual, pero no tengo que darlo por bueno a ciegas. Si mañana cambia el dominio público, en lugar de buscar `localhost` por el repositorio, puedo mirar adónde envía la web al navegador y comprobar si Entra le deja volver.
