# Tribuna · Subastas históricas

Tribuna permite organizar una subasta de antigüedades entre dos participantes y registrar quién hizo cada oferta, cuál ganó y cuánto se descontó de sus créditos. La sala usa créditos ficticios. Moderación administra los lotes, importa fichas de un catálogo público y registra artículos con una foto propia.

## Requisitos funcionales

| Perfil | Acciones |
| --- | --- |
| Visitante | Consultar lotes, precio líder e historial. |
| Postor | Iniciar sesión, consultar sus créditos y ofertar en el lote abierto. |
| Moderación | Iniciar sesión, importar una ficha, crear un lote con foto, abrir la subasta y adjudicarla. |

La sala admite un lote abierto a la vez. Cada oferta debe alcanzar el precio actual más el incremento y caber en el saldo del postor. Al cerrar, se cobra exactamente una vez al ganador y se conserva el historial.

## Levantar el proyecto

Abre PowerShell en esta carpeta y ejecuta:

```powershell
docker compose up -d --build --wait
docker compose ps
```

| Servicio | Dirección local |
| --- | --- |
| Tribuna | [127.0.0.1:8094](http://127.0.0.1:8094/) |
| Inicio de sesión | [127.0.0.1:8094/login](http://127.0.0.1:8094/login) |
| API en Swagger | [127.0.0.1:8094/docs](http://127.0.0.1:8094/docs) |
| Métricas | [127.0.0.1:8094/metrics](http://127.0.0.1:8094/metrics) |
| Grafana | [127.0.0.1:3194](http://127.0.0.1:3194/) |

En **Iniciar sesión**, selecciona una cuenta para rellenar el formulario. Para probar con dos postores, abre la dirección de acceso en dos pestañas independientes y elige una cuenta distinta en cada una.

| Usuario | Contraseña de demostración |
| --- | --- |
| `moderador` | `moderador-demo` |
| `postor1` | `postor1-demo` |
| `postor2` | `postor2-demo` |
| `admin` de Grafana | `admin` |

En el modo de demostración se crea una subasta abierta con base de 100 créditos, incremento de 10 y dos postores con 500 créditos cada uno. El volumen `subastas` conserva los datos aunque reinicies la API.

Si usas dos equipos de la misma red, define `SUBASTA_HOST` con la IP local del equipo anfitrión antes de ejecutar Docker. Ambos equipos deben abrir esa dirección en el puerto 8094. El acceso se limita a este equipo con la configuración predeterminada.

## Arquitectura

| Carpeta | Contenido |
| --- | --- |
| [frontend/](frontend/) | Sala y página de acceso en HTML, CSS y JavaScript. Nginx sirve la interfaz y reenvía las solicitudes a la API. |
| [backend/](backend/) | FastAPI, autenticación, reglas de puja, catálogo y persistencia en SQLite. |
| [infra/](infra/) | Configuración de Prometheus, Tempo y fuentes de datos de Grafana. |
| [pruebas/](pruebas/) | Colección de Postman y guía manual de la defensa. |

Frontend y backend tienen su propio Dockerfile. La interfaz consume la API con el mismo origen a través de Nginx. La sesión se guarda en la pestaña y la API valida la firma, expiración y rol del JWT en cada operación protegida.

Para ejecutar sin las cuentas de demostración, usa `SUBASTA_DEMO=0`, configura las tres contraseñas de [compose.yaml](compose.yaml) y una clave JWT de al menos 32 caracteres.

## Catálogo y fotos

En **Gestión**, el botón **Consultar la API** verifica tres fichas con el Museo de Arte de Cleveland. Cada pieza incluye una historia breve en español, una fotografía CC0 y un enlace a su ficha original. La copia local permite importarlas cuando el museo queda fuera de alcance. [Documentación de la API](https://openaccess-api.clevelandart.org/) · [Política de acceso abierto del museo](https://www.clevelandart.org/open-access)

La colección inicial incluye un [reloj Fabergé inspirado en el Kremlin](https://www.clevelandart.org/art/1966.477), un [reloj solar de bolsillo en plata](https://www.clevelandart.org/art/1942.490) y una [tabaquera suiza con una miniatura de autómata](https://www.clevelandart.org/art/1916.354). Los importes son créditos de demostración.

Con **Crear lote con foto** puedes subir JPG, PNG o WebP de hasta 4 MB. La API abre la imagen para verificar su contenido, la normaliza a JPEG y guarda la foto junto con el lote en SQLite en una sola transacción.

## Temas del examen

| Tema | Dónde verlo | Qué demostrar |
| --- | --- | --- |
| **SOLID** | `backend/dominio.py`, `backend/base_datos.py` | **S:** el repositorio administra persistencia. **O:** puedes incorporar reglas de puja manteniendo el flujo de escritura. **L:** las reglas comparten el contrato `ReglaPuja`. **I:** `OrigenCatalogo` y `RegistroLotes` exponen solo las operaciones de la importación. **D:** el caso de uso depende de esas interfaces y el repositorio recibe sus reglas. |
| **Atomicidad** | `Repositorio.pujar` | Insertar la puja y cambiar el precio y el líder forman una unidad. Con `X-Demo-Fallar: true` en modo demo se provoca un fallo entre esas escrituras y se comprueba el rollback. |
| **Consistencia** | `backend/esquema.sql` y `backend/dominio.py` | Solo hay un lote abierto. Una puja respeta el mínimo y el saldo. La liquidación registra un único cobro por lote. |
| **Aislamiento** | `Repositorio.transaccion` | `BEGIN IMMEDIATE` obtiene el bloqueo de escritura antes de leer el mínimo. Si dos personas ofrecen 110 a la vez, una obtiene `201` y la otra recibe `409` con el nuevo mínimo de 120. |
| **Durabilidad** | `compose.yaml` y `backend/base_datos.py` | SQLite usa WAL y confirmación síncrona. Reinicia la API y abre el historial para comprobar que las pujas y los saldos siguen guardados. |
| **Excepciones** | `backend/dominio.py`, `backend/imagenes.py`, `backend/main.py` | Demuestra los rechazos por saldo insuficiente, puja menor al mínimo, permisos, imagen inválida y lote cerrado. |
| **Autenticación** | `backend/autenticacion.py` | Inicio de sesión con contraseña verificada con Argon2, JWT con expiración y autorización separada para postor y moderador. |
| **Observabilidad** | `backend/telemetria.py` e `infra/` | Los logs JSON incluyen el identificador de traza, Prometheus registra las solicitudes y sus duraciones, y Tempo muestra la solicitud HTTP y el span de SQLite. |
| **Contenedores** | `compose.yaml` y Dockerfiles | Levanta y verifica en vivo el frontend, la API, Tempo, Prometheus y Grafana. |

## Postman y defensa de 15 minutos

La [colección de Postman](pruebas/Tribuna.postman_collection.json) prueba autenticación, roles, importación, subida de un JPG, rollback, pujas simultáneas, liquidación y métricas. Ejecútala contra una sala de demostración nueva para que el lote inicial esté disponible. Los pasos para aislarla y las pruebas en el navegador están en la [guía de defensa](pruebas/defensa.md).

1. **2 min.** Presenta Tribuna y muestra el arranque con Docker.
2. **3 min.** Inicia sesión como moderador. Importa una ficha y crea otro lote subiendo una foto. Enseña las fichas en estado borrador.
3. **5 min.** Ejecuta las pruebas de Postman en la instancia de prueba. Muestra el `500` controlado, el historial intacto, los resultados `201` y `409`, el ganador y el descuento de 110 créditos al cerrar.
4. **3 min.** En los logs localiza el `trace_id`. En Grafana, consulta `subasta_pujas_total` en Prometheus y abre la traza en Tempo. Reinicia la API de prueba y abre de nuevo el lote cerrado para demostrar persistencia.
5. **2 min.** Señala los comentarios SOLID y el punto de la transacción donde se simula el fallo.
