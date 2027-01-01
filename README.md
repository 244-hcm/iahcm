# HCM-1 v1.7.0

HCM-1 es la primera IA propia de **HCM por Hèctor**. HCM es la empresa de
Hèctor Castillón y HCM-1 es su proyecto de inteligencia artificial.
Usa modelos abiertos de Qwen mediante un servidor local compatible con la API
OpenAI, como llama.cpp. La web no depende de Ollama ni de servicios con créditos.
El servidor de modelos debe ejecutarse por separado y puede trabajar sin internet.

## Aplicación PWA

HCM-1 puede instalarse en Android, iPhone, iPad, Windows, macOS y Linux
mediante el navegador. Usa el botón **Instalar HCM-1** o el menú del navegador.
La interfaz, el logo y el manifiesto se guardan offline; para conversar, seguir
usando memoria o descargar respuestas necesita conexión al servidor de HCM-1.

## GitHub Pages

El frontend estático está preparado para publicarse en
`https://244-hcm.github.io/iahcm/` desde GitHub Actions cada vez que se actualice
`main`. Para activarlo, abre **Settings → Pages** en el repositorio y selecciona
**GitHub Actions** como origen de publicación. El repositorio actual es privado:
GitHub Pages puede requerir un plan de pago para publicar desde repos privados.
No hagas público el repositorio sin revisar primero que quieras exponer su código.
Pages solo aloja la interfaz: no ejecuta el backend Python ni Qwen.
Para conversar desde Pages, introduce una URL HTTPS de un backend HCM-1 y una
API key personal. La clave se conserva solo en la sesión del navegador. El
backend debe permitir el origen `https://244-hcm.github.io`; la variable
`HCM1_CORS_ORIGINS` permite configurar los orígenes autorizados separados por
comas. Sin un backend accesible y una clave válida, el chat muestra el error de
conexión en vez de fingir una respuesta.

HCM-1 v1.7.0 usa Qwen3 14B por defecto y añade instrucciones de calidad,
contraste de alternativas, revisión de errores y razonamiento configurable.
También activa automáticamente modo de programación para tareas con código,
depuración, pruebas, SQL, APIs y casos límite.

## Generación segura de imágenes

HCM-1 puede generar imágenes mediante un servidor compatible con
`/v1/images/generations`, como Stable Diffusion detrás de una API OpenAI-compatible.
Bloquea contenido explícito, sexual, gore y contenido dirigido a menores.
El resultado puede mostrarse en base64 o mediante URL segura.

## API Key propia de HCM-1

Cada cuenta puede crear una clave con el botón **Clave API** después de iniciar
sesión. El Owner conserva su reconocimiento especial, pero no es el único con
API key. La clave se presenta una sola vez y debe guardarse como secreto. Las
claves se almacenan como hash SHA-256 y pueden revocarse desde la API.

```bash
curl https://tu-web/v1/chat/completions \
  -H "Authorization: Bearer hcm1_..." \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"Hola"}]}'
```

En modo Código usa `qwen3-coder:30b`, una ventana de contexto de 131.072 tokens
cuando el servidor llama.cpp admite ese tamaño y generación sin límite artificial. Puede planificar
y generar proyectos grandes como un juego voxel estilo Minecraft, pero el resultado
real depende de hardware, contexto disponible, iteraciones y pruebas ejecutadas.

## Inicio seguro

HCM-1 incluye registro e inicio de sesión locales. Las contraseñas se cifran con
PBKDF2-SHA256 y 600.000 iteraciones. Las sesiones usan tokens aleatorios opacos,
cookies HttpOnly/SameSite=Strict y expiración configurable. Las conversaciones
persistentes quedan asociadas al usuario propietario.

El correo `hcm24pro@outlook.com` queda reconocido como el Owner de HCM.
Al iniciar sesión, HCM-1 podrá llamarte «papá» de forma especial y afectuosa.
Los nombres admin, owner, root y administrador están reservados. Ningún usuario
puede convertirse en administrador: solo `hcm24pro@outlook.com` obtiene Owner.

Los límites máximos de salida son: Min 1.000 tokens, Med 10.000, Big 100.000
y Max 1.000.000. Son límites configurables del generador; el hardware disponible,
la ventana de contexto del modelo y el tiempo real pueden limitar una ejecución.
En la caracterización Código se usa generación sin límite artificial, 131.072
tokens de contexto y el modelo especializado. El servidor local sigue sujeto a
memoria, contexto físico y capacidad del equipo.
Un modelo abierto no garantiza superar a cualquier modelo propietario en todas
las tareas; conviene medir HCM-1 con pruebas reales de programación, análisis,
escritura y conocimiento.

## Objetivo competitivo

HCM-1 está diseñado para convertirse en tu IA principal mediante mejoras
medibles: modelos base más capaces, memoria, archivos, razonamiento configurable,
pruebas locales y especialización futura. Compara con Claude Sonnet usando
resultados reproducibles, no afirmaciones de marketing.

## Identidad visual

La portada, la cabecera y el favicon usan `static/hcm-ia-logo.png`. El símbolo
gira en la interfaz y en el favicon mientras HCM-1 procesa una respuesta. En la
portada, puedes tocar o pulsar el logo para dispersarlo en partículas luminosas
que vuelven a formar la imagen. La iluminación ambiental sigue el puntero y las
luces festivas tienen brillo y parpadeo; se respeta la preferencia de reducir
movimiento del dispositivo.

## Memoria y respuestas

Las conversaciones se guardan en `hcm1.db`, pueden recuperarse por sesión y
pueden exportarse desde `/v1/sessions/<id>/export`. Las respuestas admiten
streaming mediante `"stream": true` en la API y restauran el historial al
recargar la interfaz.

## Requisitos

- Python 3.11 o superior
- llama.cpp o otro servidor compatible con `/v1/chat/completions`
- Un modelo Qwen abierto

## Desplegar en la nube

HCM-1 funciona como contenedor web y escucha en `0.0.0.0`.

```bash
docker build -t hcm1 .
docker run --rm -p 8000:8000 \
  -e HCM1_API_URL=https://tu-servidor-modelo/v1 \
  -e HCM1_API_KEY=tu_clave_opcional \
  -v hcm1-data:/data \
  hcm1
```

`HCM1_API_URL` puede terminar en `/v1` o ser solo la URL base del servidor.
HCM-1 construye la ruta de chat sin duplicar `/v1`. El servidor de inferencia
Qwen debe estar desplegado por separado y ser accesible desde la aplicación.

También puedes usar `docker compose up --build` o desplegar con Render usando
`render.yaml`. `/health` permite comprobar el estado y `/data/hcm1.db` se guarda
en el disco persistente de Render.

### Publicar y actualizar la web en Render

1. Sube el proyecto a GitHub y comprueba que los cambios estén en `main`.
2. En Render, elige **New + → Blueprint**, conecta `244-hcm/iahcm` y selecciona
   la rama `main`. Render leerá `render.yaml` y creará el servicio web.
3. En las variables que Render solicite, configura `HCM1_API_URL` con la URL
   pública de tu servidor Qwen compatible con OpenAI y añade `HCM1_API_KEY` solo
   si ese servidor requiere clave. No publiques claves en GitHub.
4. Cuando el primer despliegue termine, abre el dominio `onrender.com` que
   Render asigna al servicio.

El Blueprint está configurado para desplegar cada commit que llegue a `main`.
Así que después de cada cambio basta con subirlo al repositorio; Render compila
y publica una nueva versión. Si no aparece, abre el servicio en Render, revisa
**Events/Logs** y confirma que **Auto-Deploy** está habilitado y que la rama
conectada es `main`. En una PWA, cierra y vuelve a abrir la app si ya estaba abierta: ahora la página
intenta actualizarse desde el servidor y conserva una copia en caché solo para
cuando no haya conexión.

## Inicio rapido

```bash
llama-server -m qwen3.gguf --port 8080
python3 -m hcm1
```

Abre `http://127.0.0.1:8000` para usar la interfaz web. La API también escucha
en el mismo puerto.

```bash
curl http://127.0.0.1:8000/health

curl http://127.0.0.1:8000/v1/chat/completions \
  -H 'Content-Type: application/json' \
  -d '{"messages":[{"role":"user","content":"Presentate como HCM-1"}]}'
```

Variables disponibles:

- `OLLAMA_URL`: URL Ollama legacy, solo si se elige `HCM1_BACKEND=ollama`
- `HCM1_BACKEND`: backend activo (por defecto `llama.cpp`)
- `HCM1_API_URL`: servidor compatible, con o sin sufijo `/v1` (por defecto `http://127.0.0.1:8080`)
- `HCM1_API_KEY`: clave opcional
- `HCM1_MODEL`: modelo base (por defecto `qwen3:14b`)
- `HCM1_CODING_MODEL`: modelo especializado (por defecto `qwen3-coder:30b`)
- `HCM1_HOST`: interfaz HTTP (por defecto `0.0.0.0`)
- `HCM1_PORT`: puerto HTTP (por defecto `8000`)
- `HCM1_AUTH_REQUIRED`: exige inicio de sesión (por defecto `1`)
- `HCM1_AUTH_COOKIE_DAYS`: duración de la sesión (por defecto `7`)
- `HCM1_DATABASE`: archivo SQLite compartido (por defecto `hcm1.db`)
- `HCM1_REQUEST_TIMEOUT`: segundos máximos por petición al modelo (por defecto `180`)
- `HCM1_RATE_LIMIT_PER_MINUTE`: solicitudes por minuto e IP (por defecto `120`)
- `HCM1_MAX_REQUEST_BYTES`: tamaño máximo JSON (por defecto `2000000`)

## Estructura

- `src/hcm1/config.py`: configuracion y nombre del modelo
- `src/hcm1/provider.py`: adaptadores llama.cpp/OpenAI y Ollama legado
- `src/hcm1/app.py`: API HTTP compatible con el formato de chat
- `tests/`: pruebas del contrato HTTP