# AMV Converter

Aplicación de escritorio (Windows) para convertir videos **MP4, AVI, MKV, MOV, WMV, FLV, WEBM, 3GP…** al formato **AMV**, el que usan los reproductores MP4 económicos chinos. Similar a la app móvil *AMV Converter ZY*.

## 📥 Cómo descargar el .exe

1. Ve a la pestaña **[Releases](https://github.com/KnightofTheDream/AMV-Converter/releases)** del repositorio.
2. Descarga **AMV-Converter.exe** de la release *Latest* (o de la versión etiquetada más reciente).
3. Ejecútalo directamente: **no necesita instalación** porque lleva FFmpeg incluido.

> También puedes descargarlo de **Actions → Build Windows EXE → Artifacts**, si prefieres la última compilación de desarrollo.

## 🖥️ Uso

1. Abre `AMV-Converter.exe`.
2. Pulsa **📂 Elegir videos...** y selecciona uno o varios archivos (conversión por lotes).
3. Ajusta las opciones si quieres:
   - **Resolución**: `160x120` (recomendada), `128x96`, `128x128`, `176x144`. Los videos se reescalan y se rellenan con bandas negras para no deformarse.
   - **FPS**: `10`, `14` o `15`. Menos FPS = archivos más pequeños.
   - **Calidad**: bitrate de video 128k / 256k / 384k.
   - **Incluir audio**: audio ADPCM mono 22050 Hz (formato AMV estándar). Desmárcalo para videos mudos.
4. Elige la **carpeta de salida** (por defecto, la misma de cada video).
5. Pulsa **▶ CONVERTIR**. Verás el progreso en la barra y el registro en la parte inferior. Puedes **Cancelar** en cualquier momento.

## ⚙️ Parámetros técnicos del formato AMV

| Parámetro      | Valor                                       |
|----------------|---------------------------------------------|
| Contenedor     | AMV (variante de AVI)                       |
| Video          | códec `amv` (MJPEG modificado), yuvj420p     |
| Audio          | `adpcm_ima_amv`, mono, 22050 Hz             |
| Bloque audio   | `22050 / fps` muestras por bloque (obligatorio por el muxer AMV) |

## 🛠️ Compilarlo tú mismo (opcional)

- **Windows**: ejecuta `build_windows.bat` (requiere Python 3.10+). Genera `dist\AMV-Converter.exe`.
- **Linux/macOS**: ejecuta `python amv_converter.py` con `ffmpeg` instalado en el sistema.

## ❓ Solución de problemas

- **"No se encontró ffmpeg"**: si compilas desde código, asegúrate de que `ffmpeg.exe` está junto al script o en el PATH. El `.exe` de las releases ya lo incluye.
- **El reproductor no reproduce el archivo**: prueba resolución `160x120` con FPS `10`, y calidad *Media*. Algunos reproductores muy antiguos solo aceptan esa combinación.
- **Solo acepta archivos `.amv`**: copia el `.amv` a la tarjeta microSD y ábrelo desde el explorador de archivos del reproductor.
