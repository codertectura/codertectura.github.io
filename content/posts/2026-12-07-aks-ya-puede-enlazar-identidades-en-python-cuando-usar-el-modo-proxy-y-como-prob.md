---
title: 'AKS ya puede enlazar identidades en Python: cuándo usar el modo proxy y cómo
  probarlo de verdad'
date: '2026-12-07T19:21:48+00:00'
draft: true
slug: aks-ya-puede-enlazar-identidades-en-python-cuando-usar-el-modo-proxy-y-como-prob
description: Te enseño qué cambia en azure-identity 1.27.0 para Python en AKS, por
  qué existe el modo proxy y cómo validarlo con un pod real y un caso de error.
categories:
- Azure
- Inteligencia Artificial
- .NET
tags:
- AKS
- Python
- Azure Identity
- Workload Identity
- Kubernetes
- Azure SDK
image: /images/2026-12-07-aks-ya-puede-enlazar-identidades-en-python-cuando-usar-el-modo-proxy-y-como-prob/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-07T19:21:48+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026
    title: Azure SDK Release (November 2026) - Azure SDK Blog
    published_date: '2026-12-01'
  - url: https://learn.microsoft.com/en-us/azure/developer/azure-developer-cli/get-started
    title: Get started using Azure Developer CLI | Microsoft Learn
    published_date: null
---

Si trabajas con Python sobre AKS, esta es una de esas novedades del SDK de Azure que sí me parecen relevantes de verdad en producción. En el [resumen de lanzamientos de Azure SDK de noviembre de 2026](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026) hay un cambio muy concreto: `azure-identity` 1.27.0 para Python permite activar el soporte de **AKS identity binding** construyendo `WorkloadIdentityCredential` con `enable_azure_proxy=True`. Y no, no es un detalle cosmético de API.

Lo interesante aquí es el problema que resuelve. Según explica el propio [anuncio del SDK](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026), el proxy de AKS se encarga del intercambio de la credencial federada en nombre del pod, lo que ayuda a aliviar el límite de credenciales federadas por identidad administrada. Dicho de otra forma: cuando el dolor ya no está en escribir el código, sino en operar muchas cargas y muchas identidades, aparece esta vía.

Mi tesis es simple: **si tienes varias cargas Python en AKS y el modelo de credenciales federadas empieza a tensarse, el modo proxy es una salida pragmática**. Pero también te exige ser explícito. Aquí no vale confiar en `DefaultAzureCredential` por inercia, porque este escenario no está soportado ahí según el propio anuncio del SDK. Así que voy a enseñarte el cambio, el criterio para elegirlo y una forma de probarlo con un pod real, un recurso real y un fallo real.

### Qué cambia exactamente en Python y por qué importa

La novedad es esta: en Python puedes habilitar AKS identity binding creando `WorkloadIdentityCredential(enable_azure_proxy=True)`, tal y como recoge el [release de noviembre de 2026 de Azure SDK](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026). La clave no es solo el parámetro, sino el modelo operativo que activa. **El pod deja de depender del camino genérico y pasa a una ruta de identidad específica para AKS**.

Eso explica también dos decisiones de diseño que, si las lees deprisa, pueden sonar raras. La primera es que sigue siendo *opt-in*: tienes que construir esa credencial de forma explícita. La segunda es que no está soportado por `DefaultAzureCredential`. A mí esto, sinceramente, me parece bastante coherente. `DefaultAzureCredential` sirve precisamente para abstraer varios orígenes de credencial; aquí, en cambio, estás eligiendo un flujo muy concreto y muy dependiente de AKS y de su proxy.

{{< figure src="/images/2026-12-07-aks-ya-puede-enlazar-identidades-en-python-cuando-usar-el-modo-proxy-y-como-prob/body-1.png" alt="Diagrama comparando DefaultAzureCredential con WorkloadIdentityCredential usando proxy en AKS" caption="Comparativa de flujo: la ruta genérica de DefaultAzureCredential frente al camino explícito con WorkloadIdentityCredential y proxy de AKS." >}}{{< /figure >}}

### Cuándo elegir el modo proxy y cuándo no

Voy a poner una restricción operativa clara para que el ejemplo tenga sentido: tienes un clúster AKS con varias cargas Python, necesitas que los pods accedan a recursos de Azure y quieres evitar que el crecimiento del sistema te obligue a gestionar credenciales federadas de una forma incómoda o directamente frágil.

En ese contexto, yo compararía dos caminos:

1. **Alternativa plausible: `DefaultAzureCredential`**. Es cómoda, muy útil en desarrollo y perfectamente válida en muchos escenarios cloud. El problema es que **para este caso concreto no es el camino soportado**.
2. **Diseño elegido: `WorkloadIdentityCredential(enable_azure_proxy=True)`**. Es más explícito, sí, pero precisamente por eso representa mejor la intención y activa la ruta que el SDK documenta para identity binding en AKS con proxy.

¿Y cuándo dejaría de recomendarlo? Cuando tu carga no necesite ese modelo de binding ni la ventaja operativa que trae detrás, o cuando directamente no estés en un entorno que dependa de este proxy de AKS. Si tu caso es más simple, meter aquí esta especificidad solo complica el diseño. **No es la nueva forma universal de autenticarse en Azure desde Python; es la forma correcta para este escenario concreto**.

### Antes de empezar

Para reproducir lo que te voy a enseñar, doy por hecho esto:

- Un clúster **AKS** ya existente y preparado para el escenario de workload identity / identity binding que uses en tu entorno.
- Un **Azure Key Vault** existente. Lo uso porque validar el resultado leyendo un secreto es muy directo.
- Una **identidad administrada** con permisos sobre ese Key Vault, al menos para leer el secreto `app-message`.
- Un `ServiceAccount` de Kubernetes ya asociado al modelo de identidad que estés usando en AKS; en el ejemplo lo llamo `wi-proxy-sa`.
- `Kubectl` instalado y configurado contra el clúster correcto.
- Python 3.12 para construir la imagen del ejemplo.
- El paquete **`azure-identity` 1.27.0**, que es la versión que introduce esta capacidad según el [post oficial del SDK](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026).
- Un registro de contenedores accesible desde tu clúster; en el ejemplo uso `acrcodertectura.azurecr.io`.

Y hay dos invariantes que me interesa observar desde el principio:

- Con `WorkloadIdentityCredential(enable_azure_proxy=True)`, el pod debe leer el secreto correctamente.
- Con `DefaultAzureCredential`, ese mismo pod **no debe servir como prueba válida** de identity binding vía proxy. Lo esperable es un fallo de autenticación o, peor aún, que resuelva por una ruta lateral que no era la que querías verificar.

### La aplicación Python: pequeña, explícita y con salidas útiles

Voy a usar una aplicación mínima que consulta un secreto en Key Vault. Nada de relleno. Solo lo justo para demostrar el cambio de credencial y distinguir con claridad un éxito, un fallo de autenticación y un error funcional como pedir un secreto que no existe.

{{< figure src="/images/2026-12-07-aks-ya-puede-enlazar-identidades-en-python-cuando-usar-el-modo-proxy-y-como-prob/body-2.png" alt="Diagrama del pod de Python autenticándose contra Key Vault desde AKS" caption="Recorrido práctico del artículo: un pod Python en AKS obtiene identidad mediante el proxy y lee un secreto de Azure Key Vault." >}}{{< /figure >}}

#### `app.py`

```python
import os
import sys
from azure.core.exceptions import ClientAuthenticationError, ResourceNotFoundError
from azure.identity import DefaultAzureCredential, WorkloadIdentityCredential
from azure.keyvault.secrets import SecretClient

def build_credential(mode: str):
    if mode == "proxy":
        return WorkloadIdentityCredential(
            enable_azure_proxy=True  # Fuerza la ruta soportada para identity binding en AKS
        )
    if mode == "default":
        return DefaultAzureCredential(exclude_interactive_browser_credential=True)
    raise ValueError(f"Unsupported AUTH_MODE: {mode}")

def get_required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise ValueError(f"Missing required environment variable: {name}")
    return value

def main() -> int:
    try:
        vault_url = get_required_env("KEYVAULT_URL")
        secret_name = get_required_env("SECRET_NAME")
        auth_mode = os.environ.get("AUTH_MODE", "proxy").strip().lower()

        credential = build_credential(auth_mode)
        client = SecretClient(vault_url=vault_url, credential=credential)

        print(f"AUTH_MODE={auth_mode}")
        print(f"KEYVAULT_URL={vault_url}")
        print(f"SECRET_NAME={secret_name}")

        secret = client.get_secret(secret_name)
        print(f"SECRET_VALUE={secret.value}")
        return 0

    except ResourceNotFoundError:
        print("ERROR=SecretNotFound")
        return 3
    except ClientAuthenticationError as ex:
        print("ERROR=AuthenticationFailed")
        print(str(ex))
        return 2
    except Exception as ex:
        print("ERROR=UnexpectedFailure")
        print(str(ex))
        return 1

if __name__ == "__main__":
    sys.exit(main())
```

#### `requirements.txt`

```text
azure-identity==1.27.0
azure-keyvault-secrets==4.9.0
```

#### `Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py ./

CMD ["python", "app.py"]
```

Aquí busco una cosa muy concreta: que el resultado sea inequívoco. Si todo está bien conectado, verás `SECRET_VALUE=...`. Si la autenticación falla, verás `ERROR=AuthenticationFailed` y el proceso terminará con código `2`. Si la identidad funciona pero el secreto no existe, verás `ERROR=SecretNotFound` y saldrá con código `3`. **Separar esos tres estados ahorra muchísimo tiempo cuando empiezas a depurar de verdad**.

### Despliegue en AKS: misma imagen, dos modos de autenticación

Ahora viene la parte que me gusta de la prueba. Voy a desplegar la misma imagen en dos pods distintos y solo voy a cambiar `AUTH_MODE`. Esa simetría es deliberada: mismo clúster, mismo `ServiceAccount`, mismo Key Vault, mismo secreto. Si cambia el resultado, sé que la diferencia está en la credencial elegida y no en una variable lateral escondida.

#### Pod con el modo proxy

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: kv-proxy-check
  namespace: default
  labels:
    app: kv-proxy-check
spec:
  restartPolicy: Never
  serviceAccountName: wi-proxy-sa
  containers:
    - name: app
      image: acrcodertectura.azurecr.io/aks-python-proxy:1
      imagePullPolicy: Always
      env:
        - name: AUTH_MODE
          value: proxy
        - name: KEYVAULT_URL
          value: https://codertectura-kv.vault.azure.net/
        - name: SECRET_NAME
          value: app-message
```

#### Pod con `DefaultAzureCredential`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: kv-default-check
  namespace: default
  labels:
    app: kv-default-check
spec:
  restartPolicy: Never
  serviceAccountName: wi-proxy-sa
  containers:
    - name: app
      image: acrcodertectura.azurecr.io/aks-python-proxy:1
      imagePullPolicy: Always
      env:
        - name: AUTH_MODE
          value: default
        - name: KEYVAULT_URL
          value: https://codertectura-kv.vault.azure.net/
        - name: SECRET_NAME
          value: app-message
```

Si te fijas, reutilizo exactamente el mismo `serviceAccountName` y el mismo destino. Quiero que la comparación sea lo más limpia posible. Porque sí, en identidad uno puede engañarse con facilidad: a veces “funciona”, pero por el motivo equivocado.

### Ejecutar la prueba y verificar el resultado

Primero lanzo el pod que usa el modo proxy:

```bash
kubectl apply -f pod-proxy.yaml
kubectl wait --for=condition=Ready pod/kv-proxy-check --timeout=120s
kubectl logs pod/kv-proxy-check
```

La salida esperada, si el binding con proxy está funcionando, debería ser parecida a esta:

```text
AUTH_MODE=proxy
KEYVAULT_URL=https://codertectura-kv.vault.azure.net/
SECRET_NAME=app-message
SECRET_VALUE=hola-desde-keyvault
```

Ese `SECRET_VALUE=...` es la evidencia buena. No solo arrancó el contenedor: **el pod obtuvo una credencial válida y llegó a leer el secreto real desde Key Vault**.

Ahora repito la prueba con `DefaultAzureCredential`:

```bash
kubectl apply -f pod-default.yaml
kubectl wait --for=condition=Ready pod/kv-default-check --timeout=120s
kubectl logs pod/kv-default-check
```

La expectativa razonable, basándome en lo que indica el [anuncio del SDK sobre la falta de soporte en `DefaultAzureCredential`](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026), es una salida de este estilo:

```text
AUTH_MODE=default
KEYVAULT_URL=https://codertectura-kv.vault.azure.net/
SECRET_NAME=app-message
ERROR=AuthenticationFailed
DefaultAzureCredential failed to retrieve a token from the included credentials.
```

No te voy a vender humo con el mensaje exacto porque puede variar según cómo falle internamente la cadena de `DefaultAzureCredential`. Lo importante aquí no es la redacción del error, sino la conclusión de arquitectura: **no debes usar este camino como prueba de identity binding por proxy en AKS**. Y si en tu entorno pareciera funcionar por otra credencial que estaba disponible, eso no valida el escenario; lo contamina.

{{< figure src="/images/2026-12-07-aks-ya-puede-enlazar-identidades-en-python-cuando-usar-el-modo-proxy-y-como-prob/body-3.png" alt="Diagrama de resultados esperados en los casos de éxito, error de autenticación y secreto inexistente" caption="Tres resultados observables para depurar el escenario: éxito real, error de autenticación y error funcional por secreto inexistente." >}}{{< /figure >}}

### Caso frontera: la identidad funciona, pero el recurso no existe

A mí me gusta añadir siempre un caso de borde para no quedarme en el clásico “funciona / no funciona”, que a veces dice menos de lo que parece. Mantengo `AUTH_MODE=proxy`, dejo intacta la ruta de identidad y cambio solo el nombre del secreto para pedir uno inexistente.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: kv-proxy-missing-secret
  namespace: default
spec:
  restartPolicy: Never
  serviceAccountName: wi-proxy-sa
  containers:
    - name: app
      image: acrcodertectura.azurecr.io/aks-python-proxy:1
      imagePullPolicy: Always
      env:
        - name: AUTH_MODE
          value: proxy
        - name: KEYVAULT_URL
          value: https://codertectura-kv.vault.azure.net/
        - name: SECRET_NAME
          value: app-message-missing
```

Y lo ejecuto igual:

```bash
kubectl apply -f pod-proxy-missing-secret.yaml
kubectl wait --for=condition=Ready pod/kv-proxy-missing-secret --timeout=120s
kubectl logs pod/kv-proxy-missing-secret
```

La salida esperada sería esta:

```text
AUTH_MODE=proxy
KEYVAULT_URL=https://codertectura-kv.vault.azure.net/
SECRET_NAME=app-message-missing
ERROR=SecretNotFound
```

Este matiz vale oro cuando estás depurando incidencias reales. **Autenticar bien no significa apuntar al recurso correcto**, y tampoco significa que el recurso exista. Si separas pronto autenticación, autorización y existencia del recurso, te evitas muchas horas de dar palos de ciego.

### Qué me llevo de esta actualización

Lo más útil de esta novedad no es solo el parámetro `enable_azure_proxy=True`, sino el mensaje arquitectónico que lleva detrás. En el [release de noviembre de 2026 de Azure SDK](https://devblogs.microsoft.com/azure-sdk/azure-sdk-release-november-2026) hay una idea bastante clara: existe un escenario AKS-específico donde la abstracción genérica no es la mejor opción y donde la credencial dedicada expresa mejor la intención del sistema.

A mí esto me encaja especialmente bien en plataformas donde varios equipos despliegan cargas Python sobre el mismo AKS y la gestión de identidades empieza a convertirse en un problema de escala operativa. Ahí el modo proxy no solo simplifica el acceso desde el pod; **simplifica sobre todo el gobierno de identidad alrededor del clúster**. En cambio, si tu escenario no sufre esa tensión, yo no lo forzaría porque sí.

Si tuviera que resumírtelo en una sola recomendación, sería esta: para workloads Python en AKS que dependan de identity binding y necesiten salir airosos del límite de credenciales federadas, usa `WorkloadIdentityCredential` de forma explícita, valida el flujo con un recurso real como Key Vault y **no des por hecho que `DefaultAzureCredential` cubre este caso**.

Y sí, precisamente porque aquí hablamos de identidad, yo no me quedaría en leer la nota de lanzamiento y asentir con cara seria. Lo probaría exactamente así: mismo pod, mismo destino, dos credenciales y una verificación observable. Es ahí donde se separa la documentación correcta de la arquitectura que de verdad puedes operar con tranquilidad.
