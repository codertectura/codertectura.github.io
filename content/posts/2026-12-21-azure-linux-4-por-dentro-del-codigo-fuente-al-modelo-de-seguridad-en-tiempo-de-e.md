---
title: 'Azure Linux 4 por dentro: del código fuente al modelo de seguridad en tiempo
  de ejecución'
date: '2026-12-21T14:54:24+00:00'
draft: true
slug: azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e
description: 'Azure Linux 4 no me parece una simple actualización de distribución:
  cambia cómo pienso la seguridad desde la ingesta del código hasta la VM en producción.'
categories:
- Azure
- Arquitectura de Software
- Seguridad
tags:
- Azure Linux
- Seguridad
- Azure
- Infraestructura
- Linux
- DevSecOps
image: /images/2026-12-21-azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-21T14:54:24+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://techcommunity.microsoft.com/t5/linux-and-open-source-blog/inside-azure-linux-4-how-we-approach-security-from-source-to/ba-p/4562521
    title: 'Inside Azure Linux 4: how we approach security from source to runtime'
    published_date: '2026-12-21'
  - url: https://azure.microsoft.com/en-us/blog/strengthening-security-through-modernization/
    title: Strengthening security through modernization
    published_date: '2026-12-18'
  - url: https://learn.microsoft.com/en-us/azure/azure-local/security-update/security-update?view=azloc-2611
    title: Security updates for Azure Local - Azure Local | Microsoft Learn
    published_date: null
---

Cuando leo sobre un sistema operativo nuevo para infraestructura, suelo desconfiar de las etiquetas fáciles. “Nueva versión”, “más segura”, “más moderna”. En el caso de Azure Linux 4, lo interesante no es solo que esté en disponibilidad general o que cambien algunos componentes base. Lo que de verdad me llama la atención es que Microsoft lo presenta como una **cadena de seguridad completa**, desde la entrada del código fuente hasta lo que acaba corriendo dentro de una VM, un nodo de AKS o una imagen de contenedor. Y ese matiz, si trabajas con plataformas, cambia bastante la conversación.

La idea central que quiero dejarte aquí es simple: **Azure Linux 4 no te empuja solo a endurecer una máquina; te obliga a pensar en el ciclo de vida entero**. Según [Inside Azure Linux 4: how we approach security from source to runtime](https://techcommunity.microsoft.com/t5/linux-and-open-source-blog/inside-azure-linux-4-how-we-approach-security-from-source-to/ba-p/4562521), Microsoft verifica la ingesta de fuentes *upstream*, documenta sus cambios respecto al *upstream*, construye en entornos aislados, promociona artefactos validados sin recompilar y firma los paquetes para que DNF compruebe esas firmas por defecto. Eso no elimina tus responsabilidades, claro. Pero sí redefine con bastante nitidez dónde termina la suya y dónde empieza la tuya.

{{< figure src="/images/2026-12-21-azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e/body-1.png" alt="Diagrama del ciclo de seguridad de Azure Linux 4" caption="De la ingesta del código fuente a la VM en ejecución: la seguridad de Azure Linux 4 se entiende mejor como una cadena continua." >}}{{< /figure >}}

### Lo que cambia de verdad: no es “otra distro”, es una historia de procedencia

La primera diferencia importante, para mí, es conceptual. Muchas veces evaluamos una distro por sus paquetes, su kernel o su ergonomía operativa. Aquí yo empezaría antes: por la procedencia. La información pública explica que Azure Linux 4 toma fuentes de Fedora y otros proyectos *upstream*, las refleja en repositorios gestionados por Microsoft, verifica *hashes* y firmas publicadas y las escanea antes de compilar. Además, cualquier cambio de empaquetado que introducen queda documentado en el repositorio de Azure Linux, precisamente para que esas diferencias respecto al *upstream* sean auditables.

Esto me parece clave por una razón muy práctica. Cuando ocurre un incidente de cadena de suministro, como el caso de `xz-utils` que el propio artículo usa como ejemplo, lo primero que necesitas no es correr a parchear a ciegas: necesitas trazar impacto. Si no sabes con precisión qué entró, cómo se modificó, dónde se construyó y qué binario exacto se promovió, estás reaccionando con muy poca visibilidad. En cambio, si el modelo es “*promote, don’t rebuild*”, el paquete que instalas es el mismo que se probó previamente. **Eso reduce incertidumbre operativa**, que en seguridad casi siempre vale tanto como una mitigación técnica.

También hay una consecuencia incómoda, pero bastante sana: la firma de paquetes del sistema no cubre lo que tú instales desde PyPI o npm. El propio artículo lo dice con claridad. Es decir, Azure Linux 4 puede darte una base con buena procedencia, pero si encima despliegas dependencias de aplicación sin controles, vuelves a abrir la puerta por otro sitio. Yo aquí haría una separación mental muy clara entre “confianza del sistema base” y “confianza de la carga de trabajo”. Mezclarlas es uno de esos errores que parecen pequeños… hasta que dejan de serlo.

### Cinco formas de ejecución, una base compartida, posturas distintas

Otro punto interesante es que el mismo conjunto de paquetes de Microsoft sirve para varios escenarios: VMs y conjuntos de escalado, Azure Linux Container Host para AKS, Azure Container Linux para AKS, WSL e imágenes de contenedor en variantes estándar y *distroless*, tal como recoge [la explicación oficial de Azure Linux 4](https://techcommunity.microsoft.com/t5/linux-and-open-source-blog/inside-azure-linux-4-how-we-approach-security-from-source-to/ba-p/4562521). A mí esto me parece valioso porque evita pensar cada entorno como un universo aislado, pero al mismo tiempo obliga a no asumir que todos heredan la misma postura de seguridad por defecto.

Una VM generalista y un host inmutable para contenedores no se gobiernan igual. En la VM decides qué servicios son alcanzables, qué actividad auditas y cuándo aplicas actualizaciones. En una imagen *distroless*, la superficie es otra. En un nodo de AKS, la operativa también cambia porque la plataforma absorbe parte del ciclo de vida. **Compartir paquetes no significa compartir el mismo riesgo operativo**.

{{< figure src="/images/2026-12-21-azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e/body-2.png" alt="Comparativa de modos de ejecución de Azure Linux 4" caption="Una misma base de paquetes soporta varios destinos, pero cada uno hereda una postura operativa distinta." >}}{{< /figure >}}

Si me preguntas por la lectura arquitectónica, yo lo resumiría así: Azure Linux 4 te da una base coherente, pero la seguridad real emerge de la combinación entre esa base, el modo de despliegue y tus controles de operación. Es una forma bastante más madura de verlo que limitarse a decir “la distro ya viene segura”.

### Antes de empezar

Voy a montar un caso reproducible sobre una VM generalista de Azure Linux 4 para inspeccionar tres cosas: procedencia observable de paquetes, superficie inicial de servicios y comportamiento de auditoría local. No voy a intentar “demostrar” toda la cadena de compilación de Microsoft, porque eso no sería verificable desde fuera. Lo que sí voy a hacer es comprobar las señales observables que realmente afectan a tu operación diaria.

Necesitas esto:

- Una suscripción de Azure en la que puedas crear grupo de recursos, red, IP pública y máquina virtual.
- [Azure CLI](https://learn.microsoft.com/en-us/azure/azure-local/security-update/security-update?view=azloc-2611) instalado y sesión iniciada con `az login`. La fuente disponible no documenta una versión mínima concreta, así que no voy a inventármela.
- Un par de claves SSH existente en tu equipo local. Usaré autenticación por clave para no habilitar contraseñas.
- Permisos suficientes en la suscripción para crear y consultar recursos.
- Una región de Azure donde puedas desplegar la imagen de Azure Linux 4.

La restricción operativa de este laboratorio es deliberada: quiero una VM de propósito general, accesible por SSH, pero con una superficie mínima y verificable. La alternativa plausible sería empezar desde una imagen de contenedor o directamente desde AKS. No la elijo porque aquí quiero inspeccionar el sistema operativo en sí, no solo la carga de trabajo. Esta elección deja de ser la correcta cuando tu objetivo ya no es administrar una VM, sino reducir al máximo la mutabilidad del host; en ese punto, un host inmutable o un entorno gestionado tendría bastante más sentido.

### Paso 1: desplegar la VM con una postura mínima razonable

Primero creo la VM y dejo expuesto únicamente SSH. Reutilizo los mismos nombres en todos los pasos para que el flujo sea fácil de seguir y, sobre todo, fácil de destruir después (que esto también cuenta).

```bash
set -euo pipefail

RG=rg-azlinux4-lab
LOCATION=westeurope
VM=vm-azlinux4-sec01
ADMIN=azureuser
IMAGE="MicrosoftCBLMariner:azurelinux:azure-linux-4:latest"
SIZE="Standard_B2s"

az group create \
  --name "$RG" \
  --location "$LOCATION"

az vm create \
  --resource-group "$RG" \
  --name "$VM" \
  --image "$IMAGE" \
  --admin-username "$ADMIN" \
  --generate-ssh-keys \
  --public-ip-sku Standard \
  --size "$SIZE" \
  --output jsonc

# Publico solo SSH para la inspección inicial; evito abrir más superficie de la necesaria
az vm open-port \
  --resource-group "$RG" \
  --name "$VM" \
  --port 22

az vm show \
  --resource-group "$RG" \
  --name "$VM" \
  --show-details \
  --query '{name:name,powerState:powerState,publicIps:publicIps}' \
  --output json
```

La salida esperada del último comando debería devolverte el nombre de la VM, el estado `VM running` y una IP pública. Un ejemplo del invariante observable sería este:

```text
{
  "name": "vm-azlinux4-sec01",
  "powerState": "VM running",
  "publicIps": "20.x.x.x"
}
```

Si no aparece IP pública o el estado no es `VM running`, todavía no estás en el punto correcto para seguir. Y si la creación falla por imagen no encontrada, toca revisar si esa referencia está disponible en tu suscripción y en tu región. **No lo fuerces**: que una imagen exista en un artículo no significa que esté publicada en todos los sitios igual.

### Paso 2: inspeccionar firma de paquetes, repositorios y servicios activos

Ahora me conecto por SSH y ejecuto una comprobación compacta del sistema. Aquí está el cambio relevante del artículo llevado al terreno práctico: no me limito a mirar “qué versión tengo”, sino que verifico si el sistema está preparado para validar paquetes firmados, qué repositorios tiene y qué servicios están realmente activos en el arranque.

```bash
set -euo pipefail

RG=rg-azlinux4-lab
VM=vm-azlinux4-sec01
ADMIN=azureuser

PUBLIC_IP=$(az vm show \
  --resource-group "$RG" \
  --name "$VM" \
  --show-details \
  --query publicIps \
  --output tsv)

ssh -o StrictHostKeyChecking=no "$ADMIN@$PUBLIC_IP" 'bash -s' <<'EOF'
set -euo pipefail

echo "== release =="
cat /etc/os-release

echo "== dnf gpgcheck =="
sudo dnf config-manager --dump | grep -E '(^gpgcheck|^repo_gpgcheck)'

echo "== repos =="
sudo dnf repolist

echo "== ssh reachability =="
sudo systemctl is-enabled sshd
sudo systemctl is-active sshd

echo "== running services =="
sudo systemctl list-units --type=service --state=running --no-pager

echo "== audit tooling =="
if rpm -q audit >/dev/null 2>&1; then
  echo "audit package installed"
else
  echo "audit package not installed"
fi
EOF
```

Aquí no te voy a prometer una lista exacta de servicios porque eso depende de la imagen concreta y de futuras revisiones, y no quiero inventarme salidas. Lo que sí deberías observar es lo siguiente:

- `/Etc/os-release` identifica Azure Linux 4.
- `Gpgcheck=1` aparece en la configuración efectiva de DNF, algo que encaja con [la entrega firmada y verificada por defecto que describe Microsoft](https://techcommunity.microsoft.com/t5/linux-and-open-source-blog/inside-azure-linux-4-how-we-approach-security-from-source-to/ba-p/4562521).
- `Sshd` está habilitado y activo, porque es la vía de administración inicial de esta VM.
- La lista de servicios en ejecución es relativamente contenida para una imagen de propósito general recién creada.

{{< figure src="/images/2026-12-21-azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e/body-3.png" alt="Flujo de verificación de una VM de Azure Linux 4" caption="En una VM generalista, la evidencia útil está en lo observable: firma de paquetes, servicios activos y capacidad de auditoría." >}}{{< /figure >}}

Ese conjunto de señales ya te deja una lectura útil. La VM no “demuestra” la cadena de compilación, pero sí expone las consecuencias operativas de ese modelo: paquetes gestionados por repositorios del sistema, comprobación de firmas y una base inicial que puedes inspeccionar sin demasiado ruido. Para mí, esto es lo correcto: la confianza se apoya en evidencia observable, no en marketing.

### Paso 3: endurecer la auditoría de forma mínima y comprobar un caso correcto y uno fallido

Voy a llevarlo un poco más allá. En una VM generalista, el artículo deja claro que tú decides qué actividad auditar. Así que habilitaré una regla sencilla y fácil de verificar: auditar lecturas y escrituras sobre `/etc/shadow`. Es una decisión útil porque toca un activo sensible y me permite demostrar tanto el caso exitoso como el caso de frontera.

```bash
set -euo pipefail

RG=rg-azlinux4-lab
VM=vm-azlinux4-sec01
ADMIN=azureuser

PUBLIC_IP=$(az vm show \
  --resource-group "$RG" \
  --name "$VM" \
  --show-details \
  --query publicIps \
  --output tsv)

ssh -o StrictHostKeyChecking=no "$ADMIN@$PUBLIC_IP" 'bash -s' <<'EOF'
set -euo pipefail

# Instalo y habilito auditoría si la imagen no la traía preparada
sudo dnf install -y audit
sudo systemctl enable --now auditd

# Registro accesos de lectura y escritura sobre un archivo especialmente sensible
printf '%s\n' '-w /etc/shadow -p rw -k shadow-watch' | sudo tee /etc/audit/rules.d/shadow-watch.rules >/dev/null
sudo augenrules --load

# Verifico que la regla quedó realmente cargada en el kernel
sudo auditctl -l | grep -F 'shadow-watch'
EOF
```

La condición de éxito aquí es muy concreta: `auditctl -l` debe mostrar una regla que vigila `/etc/shadow` con la clave `shadow-watch`. Si `auditd` no arranca o `augenrules --load` falla, el endurecimiento no ha quedado aplicado. Y si la regla no aparece, no hay magia (nunca la hay): simplemente no estás auditando lo que creías estar auditando.

Ahora fuerzo dos pruebas conectadas. La primera debe generar un evento auditado: una lectura con privilegios. La segunda es el borde interesante: una lectura sin permisos suficientes, que debe fallar funcionalmente, pero sigue siendo útil para validar tu postura.

```bash
set -euo pipefail

RG=rg-azlinux4-lab
VM=vm-azlinux4-sec01
ADMIN=azureuser

PUBLIC_IP=$(az vm show \
  --resource-group "$RG" \
  --name "$VM" \
  --show-details \
  --query publicIps \
  --output tsv)

ssh -o StrictHostKeyChecking=no "$ADMIN@$PUBLIC_IP" 'bash -s' <<'EOF'
set -euo pipefail

echo "== acceso correcto con sudo =="
sudo head -n 1 /etc/shadow >/dev/null
sleep 1
sudo ausearch -k shadow-watch -i | tail -n 20

echo "== acceso fallido sin sudo =="
if head -n 1 /etc/shadow >/dev/null 2>&1; then
  echo "lectura inesperadamente permitida"
  exit 1
else
  echo "permiso denegado como se esperaba"
fi
EOF
```

En esta fase hay dos invariantes observables muy claros:

- `Ausearch -k shadow-watch -i` debe devolver eventos asociados a la lectura privilegiada; esa es la evidencia de que la regla funciona.
- La lectura sin `sudo` debe terminar con “permiso denegado como se esperaba”.

Un ejemplo parcial de la segunda comprobación podría verse así:

```text
== acceso correcto con sudo ==
....
type=SYSCALL msg=audit(...): ... key=shadow-watch
...
== acceso fallido sin sudo ==
permiso denegado como se esperaba
```

Si la lectura sin `sudo` no falla, tienes un problema serio de permisos o de contexto en la máquina. Y si la lectura privilegiada no deja rastro en `ausearch`, la auditoría no está aportando el control que creías haber activado. **Esa diferencia entre “creo que está endurecido” y “puedo probar que lo está” es exactamente la diferencia que me interesa aquí**.

### Qué me enseña este laboratorio sobre el modelo de Azure Linux 4

Lo que acabo de hacer es sencillo, pero creo que ilustra bastante bien el mensaje de fondo. Azure Linux 4 separa con claridad varias capas de confianza. Microsoft se responsabiliza de una parte importante del camino: ingesta verificada, cambios declarados, compilaciones aisladas, promoción de artefactos ya validados y firma de paquetes. Tú, en cambio, sigues siendo responsable de la exposición de servicios, del alcance de la auditoría y del momento de aplicar actualizaciones en una VM generalista, tal como explica [el artículo oficial sobre el enfoque de seguridad de Azure Linux 4](https://techcommunity.microsoft.com/t5/linux-and-open-source-blog/inside-azure-linux-4-how-we-approach-security-from-source-to/ba-p/4562521).

{{< figure src="/images/2026-12-21-azure-linux-4-por-dentro-del-codigo-fuente-al-modelo-de-seguridad-en-tiempo-de-e/body-4.png" alt="Mapa de responsabilidad compartida en Azure Linux 4" caption="La base del sistema puede venir bien protegida, pero la exposición, la auditoría y el parcheo de una VM siguen siendo decisiones tuyas." >}}{{< /figure >}}

Además, el componente de endurecimiento del kernel no es menor. Microsoft menciona protecciones como *stack protection* fuerte y borrado por defecto de memoria de kernel recién asignada. Yo no intentaría vender eso como una bala de plata, porque no lo es, pero sí como parte de una postura moderna donde el sistema base ya nace con mitigaciones relevantes. En paralelo, [la apuesta más amplia de Microsoft por la modernización de la seguridad](https://azure.microsoft.com/en-us/blog/strengthening-security-through-modernization/) encaja bastante bien con esta lectura: menos confianza implícita, más verificaciones explícitas, más trazabilidad.

### Cuándo este enfoque te ayuda y cuándo se queda corto

Este modelo te ayuda mucho si tu problema principal es gobernar infraestructura con una línea clara entre procedencia del sistema y responsabilidades de operación. También te ayuda si necesitas una base consistente entre VMs, hosts para AKS, WSL e imágenes de contenedor. En esos casos, la coherencia de paquetes y del proceso de construcción reduce dispersión mental y operativa.

Pero se queda corto si esperas que el sistema operativo resuelva la cadena de suministro completa de tu aplicación. No la resuelve. Tus dependencias de lenguaje, tus imágenes derivadas, tus secretos y tu postura de red siguen siendo tuyos. Y también se queda corto si gestionas VMs como si fueran inmutables cuando en realidad acumulan cambios manuales durante meses. **La procedencia segura del paquete inicial no compensa una operación desordenada**.

Si yo tuviera que resumírtelo en una frase, diría esto: Azure Linux 4 me interesa porque convierte la seguridad del sistema operativo en una historia verificable de extremo a extremo, no en una colección de promesas sueltas. Y eso, para quien diseña plataformas, vale bastante más que un simple refresco de distribución.
