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
3. Ajusta las opciones si quieres (los valores por defecto replican los archivos del conversor original de estos reproductores):
   - **Resolución**: `160x128` (recomendada, es la nativa del reproductor), `160x120`, `128x96`, `128x128`, `176x144`. Los videos se reescalan y se rellenan con bandas negras para no deformarse.
   - **FPS**: fijo en `16`. El reproductor solo acepta ese valor; cualquier otro da "formato erróneo".
   - **Calidad**: bitrate de video 192k / 384k / 576k.
   - **Incluir audio**: audio ADPCM mono 22050 Hz (formato AMV estándar). Desmárcalo para videos mudos.
4. Elige la **carpeta de salida** (por defecto, la misma de cada video).
5. Pulsa **▶ CONVERTIR**. Verás el progreso en la barra y el registro en la parte inferior. Puedes **Cancelar** en cualquier momento.

## ⚙️ Parámetros técnicos del formato AMV

| Parámetro      | Valor                                        |
|----------------|----------------------------------------------|
| Contenedor     | AMV (variante de AVI), replicado byte a byte del conversor original |
| Video          | códec `amv` (MJPEG modificado), 160x128, 16 fps, yuvj420p |
| Audio          | `adpcm_ima_amv`, mono, 22050 Hz              |
| Bloque audio   | 1378 muestras (697 bytes), un bloque por cada fotograma de video, intercalado estricto V-A |

El muxer `amv` de FFmpeg no admite la combinación 16 fps / 22050 Hz que usan
estos reproductores, por lo que la app empaqueta el contenedor por su cuenta
(`amv_muxer.py`), incluyendo el codificador ADPCM IMA AMV en Python. El
resultado se validó contra un archivo `.amv` real generado por el conversor
del reproductor: cabecera idéntica byte a byte y misma estructura de chunks.

## 🛠️ Compilarlo tú mismo (opcional)

- **Windows**: ejecuta `build_windows.bat` (requiere Python 3.10+). Genera `dist\AMV-Converter.exe`.
- **Linux/macOS**: ejecuta `python amv_converter.py` con `ffmpeg` instalado en el sistema.

## ❓ Solución de problemas

- **"No se encontró ffmpeg"**: si compilas desde código, asegúrate de que `ffmpeg.exe` está junto al script o en el PATH. El `.exe` de las releases ya lo incluye.
- **El reproductor no reproduce el archivo**: mantén la resolución `160x128` (los FPS van fijos en 16); son los valores que usa el propio reproductor. Si cambiaste la resolución, vuelve a la recomendada.
- **Solo acepta archivos `.amv`**: copia el `.amv` a la tarjeta microSD y ábrelo desde el explorador de archivos del reproductor.
