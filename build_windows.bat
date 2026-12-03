@echo off
setlocal
python -m pip install --upgrade pyinstaller

if not exist ffmpeg\ffmpeg.exe (
  echo Descargando ffmpeg...
  powershell -NoProfile -Command "Invoke-WebRequest https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip -OutFile ffmpeg.zip; Expand-Archive ffmpeg.zip -DestinationPath ffmpegtmp; Copy-Item (Get-ChildItem -Recurse -Filter ffmpeg.exe ffmpegtmp | Select-Object -First 1).FullName ffmpeg\ffmpeg.exe"
)

python -m PyInstaller --onefile --windowed --name AMV-Converter --add-binary "ffmpeg\ffmpeg.exe;." amv_converter.py
echo.
echo Listo: dist\AMV-Converter.exe
pause
