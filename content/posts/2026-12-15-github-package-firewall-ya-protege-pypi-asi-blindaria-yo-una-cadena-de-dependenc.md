---
title: 'GitHub Package Firewall ya protege PyPI: así blindaría yo una cadena de dependencias
  Python'
date: '2026-12-15T01:26:18+00:00'
draft: true
slug: github-package-firewall-ya-protege-pypi-asi-blindaria-yo-una-cadena-de-dependenc
description: GitHub extiende Package Firewall a PyPI y eso cambia de verdad cómo blindaría
  yo un pipeline Python. Te enseño qué aporta, cómo probarlo y dónde están sus límites.
categories:
- Arquitectura de Software
- Seguridad
- GitHub
tags:
- GitHub
- PyPI
- Seguridad de la cadena de suministro
- GitHub Actions
- Python
- DevSecOps
image: /images/2026-12-15-github-package-firewall-ya-protege-pypi-asi-blindaria-yo-una-cadena-de-dependenc/cover.png
comments: true
ai:
  assisted: true
  article_type: technical
  model: gpt-5.4
  prompt_version: 2026-12-04.1
  generated_at: '2026-12-15T01:26:18+00:00'
  reviewed_by: ''
  review_status: pending
  disclosure: Borrador asistido por IA; revisado por una persona antes de su publicación.
  sources:
  - url: https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages
    title: Package firewall now supports Python packages - GitHub Changelog
    published_date: '2026-12-14'
  - url: https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshooting-github-package-firewall
    title: Troubleshooting GitHub package firewall - GitHub Docs
    published_date: null
  - url: https://github.com/github/roadmap/issues/1430
    title: 'Package firewall supports Python [Public Preview] #1430 - GitHub'
    published_date: null
---

Si trabajas con Python en CI y ya habías puesto cierto orden en npm, esta novedad de GitHub me parece de las que sí mueven la aguja. Según el [changelog de GitHub sobre el soporte de Package Firewall para paquetes Python desde PyPI](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages), una organización ya puede aplicar a las instalaciones Python el mismo modelo de control que antes tenía en npm. Dicho de forma menos marketiniana y más útil: **ya no dependes solo de confiar en PyPI y en tus lockfiles**; ahora también puedes condicionar la instalación a una política central.

A mí esto me interesa por un motivo muy concreto. En muchos equipos, el punto más frágil de la cadena de suministro no está en el código propio, sino en la dependencia pública que entra en un pipeline con demasiada facilidad. Y cuando ese pipeline vive en GitHub Actions, tener un control corporativo en el propio origen de descarga me parece bastante más serio que repartir recomendaciones repo a repo (que luego, sorpresa, no siempre se cumplen).

### Qué cambia exactamente y por qué me parece importante

Hasta ahora, como explica el [anuncio oficial de GitHub](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages), Package Firewall comprobaba paquetes npm contra la política de empresa, pero no cubría instalaciones Python desde PyPI. Esa asimetría era incómoda: podías endurecer una parte de la cadena de suministro y dejar otra bastante expuesta, aunque en la práctica ambas fueran igual de críticas.

Con este soporte para Python, GitHub indica que puedes apuntar tu gestor de paquetes Python al endpoint corporativo de Package Firewall y hacer que cada paquete que pase por ahí se evalúe antes de instalarse. Y aquí está la clave de verdad: **el valor no está solo en filtrar, sino en dónde colocas el control**. Si el control vive en el endpoint por el que pasan las descargas, reduces la dependencia de que cada repositorio recuerde su propia colección de comprobaciones, scripts y excepciones creativas.

Además, según el propio changelog, la política puede bloquear paquetes con malware conocido, vulnerabilidades a partir de la severidad que definas, una edad mínima del paquete y también *attestation downgrades*. Y sí, esto sigue sin sustituir buenas prácticas como fijar versiones, revisar dependencias o usar entornos reproducibles. Pero **sí añade una puerta corporativa común** que antes faltaba en GitHub para PyPI.

{{< figure src="/images/2026-12-15-github-package-firewall-ya-protege-pypi-asi-blindaria-yo-una-cadena-de-dependenc/source-1.jpg" alt="Captura de la configuración de package firewall en GitHub" caption="La configuración de package firewall deja claro que el control vive en un punto central y no solo en cada repositorio. Fuente: [blog.github.com](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages)" >}}{{< /figure >}}

### Antes de empezar

Para reproducir el flujo de este artículo, yo partiría de estos prerrequisitos reales, sin inventarme versiones ni condiciones que las fuentes no publican:

- Una organización con **GitHub Enterprise Cloud**, porque el soporte para Python está en [public preview de GitHub Package Firewall](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages).
- Permisos de **administrador de empresa** para definir o revisar la política y gestionar excepciones, tal y como indica GitHub en ese mismo anuncio.
- Un endpoint corporativo de **GitHub Package Firewall** ya configurado. GitHub enlaza su guía de configuración desde [Protecting endpoints with GitHub package firewall](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages).
- Un entorno con **Python y `pip` instalados**. Las fuentes no fijan una versión concreta de Python ni de `pip`, así que no voy a fingir precisión donde no la hay; solo necesito que `python -m pip` funcione tanto en tu máquina como en el runner.
- Opcionalmente, un repositorio que use **GitHub Actions** si quieres validar el mismo comportamiento dentro del pipeline.

Mi restricción operativa aquí es muy concreta: quiero que **toda instalación Python del pipeline pase por el endpoint corporativo**, no por `https://pypi.org/simple` directamente. La alternativa plausible sería dejar que cada job instale desde PyPI público y confiar después en escáneres, revisiones o disciplina humana. Yo no elegiría esa opción si ya estoy en Enterprise Cloud, porque desplaza el control al sitio equivocado y lo vuelve inconsistente.

### El diseño que yo elegiría: forzar el tránsito por el endpoint corporativo

La idea práctica es sencilla: tanto en local como en GitHub Actions, configuro `pip` para resolver paquetes a través del endpoint de Package Firewall de mi empresa. Así, la política se evalúa en el momento de la instalación. El [anuncio de GitHub](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages) lo resume justo así: apuntas tu gestor de paquetes Python al endpoint y cada paquete que pase por ahí se comprueba antes de instalarse.

No te estoy proponiendo una receta mágica en `requirements.txt`. Te estoy proponiendo un **cambio deliberado de ruta de red** para las dependencias. Eso trae dos consecuencias útiles: la política se aplica de forma centralizada y el resultado es observable en cualquier cliente que use ese endpoint, incluido un runner de Actions.

### Paso 1: comprobar que `pip` sale por Package Firewall

Voy a empezar con una instalación trivial, no porque instalar `pip` sea emocionante precisamente, sino porque me permite validar que el cliente está usando el índice correcto. La URL exacta del endpoint te la da tu organización al configurar Package Firewall; como las fuentes no publican un formato concreto, no me lo invento. En tu entorno debes usar el endpoint real.

```bash
python -m pip install \
  --index-url "$GITHUB_PACKAGE_FIREWALL_PYPI_URL" \
  --disable-pip-version-check \
  --no-deps \
  pip
```

Aquí no busco instalar nada “interesante”. Busco una señal operativa muy concreta: que `pip` **esté hablando con el endpoint que controla la empresa**. Si el endpoint y la autenticación están bien, la instalación se resolverá a través de ese origen. Si no lo están, fallará antes siquiera de entrar en un caso de política.

La evidencia que yo miraría es esta:

```text
Looking in indexes: https://...endpoint-corporativo...
Requirement already satisfied: pip in ...
```

Si ves que `pip` sigue apuntando a PyPI público, no tienes el flujo bajo control. Y si el endpoint no es accesible o no estás autenticado, el fallo se parecerá más a un problema de resolución o autorización que a un bloqueo de política.

```text
Looking in indexes: https://...endpoint-corporativo...
ERROR: Could not find a version that satisfies the requirement pip
ERROR: No matching distribution found for pip
```

Esa diferencia importa. Una cosa es “la política ha bloqueado el paquete” y otra muy distinta es “ni siquiera estás pasando por el sitio donde esa política podría evaluarse”. Parece obvio, pero en seguridad de cadena de suministro estas confusiones salen bastante caras.

### Paso 2: probar la política con un paquete bloqueado de forma explícita

Aquí está la parte realmente útil. Según el [changelog de GitHub](https://blog.github.com/changelog/2026-12-14-package-firewall-now-supports-pypi-packages), un administrador puede bloquear malware conocido, vulnerabilidades por severidad, una edad mínima del paquete, *attestation downgrades* y también permitir o bloquear paquetes concretos desde la configuración de empresa. Para una demo reproducible, yo haría lo más controlable: **bloquear explícitamente un paquete concreto** y luego intentar instalar exactamente ese paquete a través del endpoint.

Para mantener el ejemplo conectado de principio a fin, voy a usar `urllib3==2.2.3` como paquete de prueba. Ojo: eso no significa que GitHub o PyPI lo consideren problemático por sí mismo; significa simplemente que, en este escenario, tú lo has marcado como bloqueado en la política de empresa para verificar que el control funciona.

```bash
python -m pip install \
  --index-url "$GITHUB_PACKAGE_FIREWALL_PYPI_URL" \
  --disable-pip-version-check \
  --no-cache-dir \
  urllib3==2.2.3
```

He añadido `--no-cache-dir` por una razón muy importante. La [guía de *troubleshooting* de GitHub Package Firewall](https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshooting-github-package-firewall) recuerda que gestores y proxies pueden reutilizar artefactos ya descargados. Y si no hay una nueva petición al firewall, **el firewall no puede reevaluar el paquete**. En otras palabras: una prueba con caché puede darte la impresión de que la política no funciona, cuando en realidad ni siquiera se ha consultado.

El resultado esperado aquí no es una cadena literal exacta, porque la documentación que tengo no publica el mensaje concreto de `pip`. Pero el invariante sí está claro: la instalación debe fallar si el paquete, la versión o la condición incumplen la política.

```text
Looking in indexes: https://...endpoint-corporativo...
Collecting urllib3==2.2.3
ERROR: la instalación ha sido bloqueada por la política de GitHub Package Firewall de la empresa
```

Si este paso **instala correctamente** el paquete que acabas de bloquear de forma explícita, yo revisaría tres cosas antes de sacar conclusiones dramáticas:

1. Si la petición realmente pasó por el endpoint corporativo;
2. Si estás reutilizando caché local o intermedia;
3. Si existe una excepción vigente en la política de empresa.

{{< figure src="/images/2026-12-15-github-package-firewall-ya-protege-pypi-asi-blindaria-yo-una-cadena-de-dependenc/body-2.png" alt="Diagrama del flujo de instalación de paquetes Python a través de package firewall" caption="El valor real está en desviar la instalación de pip hacia un endpoint corporativo que decide si el paquete puede pasar o no." >}}{{< /figure >}}

### Paso 3: llevar exactamente el mismo control a GitHub Actions

Donde esto gana mucho valor es en CI. Si tu equipo ya vive en GitHub Actions, el endpoint corporativo puede convertirse en el origen obligado de las instalaciones del pipeline. No hace falta inventarse un sistema paralelo ni un festival de scripts; basta con que el job de Python use `pip` contra el mismo endpoint que has validado en local.

Este workflow hace justo eso. Reutiliza el mismo recurso (`GITHUB_PACKAGE_FIREWALL_PYPI_URL`) y el mismo paquete de prueba (`urllib3==2.2.3`) para que el comportamiento sea comparable entre tu máquina y Actions.

```yaml
name: verify-package-firewall-python

on:
  workflow_dispatch:

jobs:
  firewall-check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: actions/setup-python@v5
        with:
          python-version: '3.x'

      - name: Comprobar que pip usa el endpoint corporativo
        env:
          GITHUB_PACKAGE_FIREWALL_PYPI_URL: ${{ secrets.GITHUB_PACKAGE_FIREWALL_PYPI_URL }}
        run: |
          python -m pip install \
            --index-url "$GITHUB_PACKAGE_FIREWALL_PYPI_URL" \
            --disable-pip-version-check \
            --no-deps \
            pip

      - name: Verificar el bloqueo de un paquete marcado por política
        env:
          GITHUB_PACKAGE_FIREWALL_PYPI_URL: ${{ secrets.GITHUB_PACKAGE_FIREWALL_PYPI_URL }}
        run: |
          python -m pip install \
            --index-url "$GITHUB_PACKAGE_FIREWALL_PYPI_URL" \
            --disable-pip-version-check \
            --no-cache-dir \
            urllib3==2.2.3  # Fuerzo una petición nueva para que el firewall pueda reevaluar el paquete
```

¿Qué espero observar? Muy sencillo, y precisamente por eso me gusta esta prueba:

- Si `urllib3==2.2.3` está bloqueado por la política, el job debe fallar en el segundo paso;
- Si el job pasa, entonces o bien el paquete no está bloqueado, o bien el tráfico no está pasando por el endpoint esperado, o bien una caché o intermediario está evitando la reevaluación.

Eso convierte el workflow en una comprobación operativa, no en una diapositiva de PowerPoint con pretensiones técnicas.

El tipo de salida que yo esperaría ver en Actions sería algo así:

```text
Run python -m pip install --index-url "$GITHUB_PACKAGE_FIREWALL_PYPI_URL" --disable-pip-version-check --no-cache-dir urllib3==2.2.3
Looking in indexes: https://...endpoint-corporativo...
Collecting urllib3==2.2.3
ERROR: la instalación ha sido bloqueada por la política de GitHub Package Firewall de la empresa
Error: Process completed with exit code 1.
```

La señal de éxito del experimento es, curiosamente, el fallo controlado del job. Si el paquete está bloqueado y el workflow cae justo ahí, has demostrado que el pipeline **sí depende del endpoint corporativo** y que la política está viva.

### El borde importante: la caché puede engañarte

Este es el matiz que más me interesa dejar claro, porque es el que más fácilmente se pasa por alto. La [documentación de *troubleshooting* de GitHub](https://docs.github.com/en/code-security/reference/supply-chain-security/troubleshooting-github-package-firewall) insiste en que un paquete puede seguir instalándose después de cambiar una política si el cliente o un proxy reutiliza contenido ya descargado. Aunque el ejemplo del documento entra en detalle con npm, el principio es exactamente el mismo para el razonamiento que tienes que hacer con Python: si no hay una petición nueva al firewall, no hay evaluación nueva.

Por eso, cuando quiero validar un control de este tipo, yo haría dos cosas. Primero, probar en un entorno limpio o con caché desactivada. Segundo, comparar el resultado entre local y CI usando el mismo endpoint. Ese contraste ayuda mucho a separar un fallo real de política de un falso negativo causado por la caché.

**Cuando un control de supply chain depende del paso por un endpoint, la ruta forma parte de la seguridad.** No basta con “tener la política activada” en una consola y cruzar los dedos.

{{< figure src="/images/2026-12-15-github-package-firewall-ya-protege-pypi-asi-blindaria-yo-una-cadena-de-dependenc/body-3.png" alt="Diagrama del efecto de la caché sobre la evaluación del firewall" caption="Si el paquete sale de caché y no hay petición nueva al endpoint, la política no puede reevaluarlo." >}}{{< /figure >}}

### Cuándo esta elección deja de ser suficiente

A mí este diseño me gusta, pero no lo vendería como solución total (porque no lo es). Deja de ser suficiente en cuanto una parte relevante de tus dependencias no entra por ese endpoint o cuando metes capas intermedias capaces de servir contenido sin volver a consultar. También se queda corto si tu problema no es solo qué paquete entra, sino cómo garantizas procedencia, *builds* reproducibles, firma, revisión de lockfiles y control de entornos.

Dicho de otra forma: Package Firewall para PyPI es una **capa preventiva muy útil**, pero no reemplaza una estrategia completa de cadena de suministro. Lo que sí hace muy bien es cerrar un hueco práctico para organizaciones que ya habían asumido este modelo en npm y necesitaban coherencia en Python. Y, de hecho, el [roadmap público de GitHub](https://github.com/github/roadmap/issues/1430) deja bastante clara esa dirección: proteger Python “igual que npm” aplicando políticas directamente sobre PyPI.

### Mi conclusión

Yo adoptaría esta novedad sin demasiada duda si ya estoy en GitHub Enterprise Cloud y tengo workloads Python en GitHub Actions. Me parece una mejora pequeña en apariencia, pero con bastante efecto operativo: centraliza un control que antes estaba fragmentado y te permite convertir el origen de dependencias en un punto de decisión real.

La clave, eso sí, está en desplegarlo con disciplina. Apunta `pip` al endpoint corporativo, valida el bloqueo con un paquete marcado por política, comprueba el mismo caso en Actions y no te fíes de una prueba con caché. Si haces eso, pasarás de “tenemos una feature nueva” a **tenemos una barrera verificable en la cadena de suministro Python**.

Y eso, en seguridad, ya es mucho más de lo que parece.
