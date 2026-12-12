# Eylan

Prototipo inicial de **Eylan**, un asistente de escritorio inspirado en la estética HUD/JARVIS (diseño propio), para Kali Linux y Windows.

## Qué incluye

- **Interfaz HUD** con PySide6 (tema algo basado en jarvis el asistente de tonystark).
- **Interacción por voz y texto**: entrada por micrófono (faster-whisper/sounddevice) y respuesta por voz (edge-tts, fallback pyttsx3/miniaudio).
- **IA local** mediante Ollama.
- **Noticias** medinte la api de gnews quje me permite consultar noticias sobre colombia
- **Generador de actividades** para alumnos en este caso sovbre ingles.
- **Búsqueda en internet**.
- **Gmail por IMAP** con confirmación obligatoria antes de agregar cuenta o consultar correo.
- Correos mostrados/ordenables por **Fecha** y **Título/Asunto**.

## Regla obligatoria de correo

Eylan **siempre** pregunta antes de:
- agregar/conectar una cuenta de Gmail;
- consultar la bandeja.

Sin confirmación explícita del usuario (“sí”), no accede al correo.

## Requisitos
los requisditos para esta aplicación de ia local son:
- Python 3.10+ recomendado.
- Linux (Kali) o Windows.
- Para IA local: [Ollama](https://ollama.com/) instalado y un modelo descargado, por ejemplo:

```bash
ollama pull llama3.2
```

- Para Gmail: cuenta con verificación en 2 pasos y **contraseña de aplicación** de Google.  
  No se usan credenciales de Google Cloud/OAuth en este prototipo; se usa IMAP.

## Instalación y ejecución automática

### Linux / Kali (recomendado)

```bash
cd "/home/ronaltaskhit/Escritorio/prtoyecto final/eylan"
chmod +x install.sh run.sh
./install.sh
```

El script crea el entorno virtual, instala dependencias, crea `.env` si falta, comprueba Ollama y dependencias de audio, y arranca Eylan.

Opciones útiles:

```bash
./install.sh --autostart   # inicio automático al iniciar sesión
./install.sh --ollama      # instala Ollama y descarga llama3.2 (puede tardar)
./install.sh --system      # instala dependencias opcionales con sudo (apt)
./install.sh --no-run      # solo instala, no arranca
```

Después puedes iniciarlo con:

```bash
./run.sh
```

### Windows

```bat
install.bat
```

El script crea el entorno virtual, instala dependencias, crea `.env` y arranca Eylan. Para ejecutarlo de nuevo:

```bat
run.bat
```

Inicio automático en Windows:

```bat
.venv\Scripts\python.exe tools\autostart.py enable
```

Desactivarlo:

```bat
.venv\Scripts\python.exe tools\autostart.py disable
```
#desactivación#
puede desactivarsze al decirle al agente hasta luego eylan
### Instalación manual (alternativa)

```bash
cd eylan
python -m venv .venv
# Linux
source .venv/bin/activate
# Windows
# .venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
python main.py
```

## Configurar noticias (GNews)

En tu `.env` define la API key:

```env
EYLAN_NEWS_API_KEY=tu_api_key_aqui
EYLAN_NEWS_REGION=es-ES
```

- `EYLAN_NEWS_API_KEY`: clave de [GNews](https://gnews.io/). Se carga como variable en `config/settings.py` y la usa el módulo de noticias (`modules/education_news.py`) vía el endpoint `https://gnews.io/api/v4/search`.
- `EYLAN_NEWS_REGION` se mapea a `lang` y `country` de GNews (ej. `es-ES` -> `lang=es`, `country=es`).
- Si la API no devuelve resultados o no hay key, Eylan usa búsqueda web como respaldo.

## Uso rápido

- Escribe o habla comandos como:
  - `noticias de educación`
  - `dame noticias de tecnología`
  - `crea una actividad de matemáticas sobre fracciones para primaria de 30 minutos`
  - `busca en internet metodologías activas de aprendizaje`
  - `revisa mi correo`
- Para correo, Eylan preguntará: “Señor, ¿desea...?” y solo actuará con confirmación.
- En el panel de correo puedes ordenar por **Fecha** o **Título**.

## Voz: Leonor (Loquendo TTS 7) y alternativa en Linux

La carpeta `LEONOR ESPAÑA By SamyChanTutos`bajada dede internet contiene un **instalador de la voz Leonor para Loquendo TTS 7** (Windows), no archivos de audio sueltos. Ese instalador necesita el **motor Loquendo TTS 7** y, según la copia, una licencia. No es una voz SAPI por sí sola y no funciona de forma nativa en Kali Linux.

Eylan incluye un selector de motor de voz (`EYLAN_TTS_ENGINE`):

- `auto` (por defecto): en Windows intenta SAPI buscando una voz que contenga `Leonor` (configurable con `EYLAN_TTS_SAPI_MATCH`); si no la encuentra, usa Edge TTS. En Linux/macOS usa Edge TTS.
- `edge`: usa Edge TTS con la voz española configurada. Por defecto `es-ES-ElviraNeural` (femenina, España). Requiere internet.
- `sapi`: fuerza SAPI5 en Windows (pyttsx3). Útil si instalaste una voz SAPI, incluida una variante de Loquendo que exponga SAPI.
- `command`: ejecuta un programa externo de TTS que genere un WAV. Plantilla con `{text}` y `{out}`:
  ```env
  EYLAN_TTS_COMMAND=mi_tts --text "{text}" --out "{out}"
  ```

### Opciones para usar la voz Leonor

1. **En Windows (voz real de Loquendo)**: instala primero el **motor Loquendo TTS 7** y luego este paquete de voz Leonor. Si el motor registra una voz SAPI que contenga “Leonor”, Eylan la detectará automáticamente con `EYLAN_TTS_ENGINE=auto` o `sapi`. Si no expone SAPI, necesitarás un adaptador/CLI de Loquendo y usar `EYLAN_TTS_ENGINE=command`.
2. **En Kali Linux (recomendado)**: usa la voz española de Edge TTS (`es-ES-ElviraNeural`), ya integrada. Es la alternativa práctica más cercana sin depender del motor propietario.
3. **Clonación de voz (avanzado)**: si consigues muestras de audio de Leonor y quieres una voz clonada local, se puede integrar un motor como XTTS/Coqui. Requiere más recursos y configuración.

Para probar la voz, usa el botón **“Probar voz”** en la interfaz.

## Solución de problemas de voz

- **No se oye nada**: pulsa “Probar voz”. Si usas Edge TTS, necesita internet. También puedes instalar un reproductor del sistema:
  ```bash
  sudo apt install -y ffmpeg
  ```
- **Falta el micrófono**: Eylan usa `miniaudio` (ALSA/PulseAudio). Verifica que el sistema tenga un dispositivo de entrada y que el volumen no esté silenciado.
- **Falta espeak (respaldo offline, opcional)**:
  ```bash
  sudo apt install -y espeak-ng
  ```
- **Ollama no responde**: inicia el servicio y verifica el modelo:
  ```bash
  ollama serve
  ollama pull llama3.2
  ```
- **Windows**: usa “Listar voces del sistema” para comprobar si Leonor aparece como voz SAPI. Si no aparece, el motor Loquendo no está exponiendo SAPI y habría que usar el modo `command` o el SDK de Loquendo.

## Notas de seguridad

- La contraseña de aplicación da acceso al correo. Úsala con cuidado.
- El prototipo puede guardar la cuenta en `keyring` del sistema solo si el usuario lo confirma.
- No incluyas `.env` ni credenciales en repositorios públicos.

## Limitaciones del prototipo

- La voz depende de micrófono/audio del sistema y paquetes opcionales.
- La búsqueda de noticias usa DuckDuckGo para cuidar la proivacidad de sus usduaerios; la calidad depende de la disponibilidad de resultados.
- IMAP de Gmail requiere configuración correcta de contraseña de aplicación.
- No es un producto de Marvel; es una interfaz inspirada en.
