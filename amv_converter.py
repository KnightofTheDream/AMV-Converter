#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AMV Converter: convierte videos (MP4, AVI, MKV, MOV, WMV, FLV, WEBM, 3GP)
al formato AMV usado por reproductores MP4 económicos."""

import os
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_TITLE = "AMV Converter"
AUDIO_RATE = 22050
SUPPORTED_INPUTS = (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".webm", ".3gp", ".mpg", ".mpeg", ".m4v", ".ts")
RESOLUTIONS = ["160x120 (recomendado)", "128x96", "128x128", "176x144"]
FPS_VALUES = ["10", "14", "15"]
QUALITIES = [("Baja (archivo pequeño)", "128k"), ("Media (recomendada)", "256k"), ("Alta (mejor imagen)", "384k")]


def resource_dir():
    """Carpeta donde buscar binarios empaquetados por PyInstaller."""
    return getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))


def find_ffmpeg():
    """Localiza ffmpeg: empaquetado junto a la app o instalado en el sistema."""
    for name in os.listdir(resource_dir()):
        if name.lower().startswith("ffmpeg"):
            path = os.path.join(resource_dir(), name)
            if os.path.isfile(path):
                return path
    found = shutil.which("ffmpeg")
    return found


def ffprobe_duration(ffmpeg, input_path):
    """Obtiene la duración (segundos) del video de entrada."""
    cmd = [ffmpeg, "-hide_banner", "-i", input_path]
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    match = re.search(r"Duration:\s*(\d+):(\d+):(\d+)", proc.stderr)
    if not match:
        return None
    hours, minutes, seconds = (int(part) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def build_command(ffmpeg, input_path, output_path, width, height, fps, bitrate, no_audio):
    """Construye el comando ffmpeg con los parámetros que exige el formato AMV."""
    audio_args = []
    if not no_audio:
        # El muxer AMV exige un bloque de audio por fotograma: block_size = tasa/fps
        block_size = AUDIO_RATE // fps
        audio_args = [
            "-c:a", "adpcm_ima_amv",
            "-ar", str(AUDIO_RATE),
            "-ac", "1",
            "-block_size", str(block_size),
        ]
    return [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-loglevel", "error",
        "-progress", "pipe:1",
        "-nostats",
        "-y",
        "-i", input_path,
        "-vf",
        "scale={0}:{1}:force_original_aspect_ratio=decrease,"
        "pad={0}:{1}:(ow-iw)/2:(oh-ih)/2:color=black,format=yuvj420p".format(width, height),
        "-r", str(fps),
        "-c:v", "amv",
        "-strict", "experimental",
        "-b:v", bitrate,
    ] + audio_args + [
        "-f", "amv",
        output_path,
    ]


def convert_file(ffmpeg, input_path, output_path, width, height, fps, bitrate, no_audio,
                 progress_cb=None, should_cancel=None):
    """Convierte un archivo a AMV. Lanza RuntimeError si falla."""
    duration = ffprobe_duration(ffmpeg, input_path)
    cmd = build_command(ffmpeg, input_path, output_path, width, height, fps, bitrate, no_audio)
    process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                               encoding="utf-8", errors="replace")
    try:
        for line in process.stdout:
            line = line.strip()
            if not line or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key in ("out_time_us", "out_time_ms") and duration and progress_cb:
                micros = int(value)
                progress_cb(min(99, max(0, int(micros / duration / 10))))
            elif should_cancel and should_cancel():
                process.terminate()
                raise RuntimeError("Conversión cancelada por el usuario.")
        _, stderr = process.communicate()
        if should_cancel and should_cancel():
            raise RuntimeError("Conversión cancelada por el usuario.")
        if process.returncode != 0:
            raise RuntimeError(stderr.strip() or "ffmpeg terminó con código {0}".format(process.returncode))
        if not os.path.isfile(output_path):
            raise RuntimeError("No se generó el archivo de salida.")
    finally:
        if process.poll() is None:
            process.terminate()
    if progress_cb:
        progress_cb(100)


def unique_output_path(directory, stem):
    """Devuelve una ruta .amv que no sobreescriba archivos existentes."""
    candidate = os.path.join(directory, stem + ".amv")
    index = 1
    while os.path.exists(candidate):
        candidate = os.path.join(directory, "{0} ({1}).amv".format(stem, index))
        index += 1
    return candidate


class ConverterApp:
    def __init__(self, root):
        self.root = root
        self.ffmpeg = find_ffmpeg()
        self.files = []
        self.cancel_event = threading.Event()
        self.worker = None

        root.title(APP_TITLE)
        root.geometry("640x520")
        root.minsize(560, 460)
        root.configure(bg="#1e1f26")

        header = tk.Label(root, text=APP_TITLE, font=("Segoe UI", 18, "bold"),
                          bg="#1e1f26", fg="#ffffff")
        header.pack(pady=(14, 2))
        tk.Label(root, text="Convierte tus videos a AMV para tu reproductor MP4",
                 font=("Segoe UI", 10), bg="#1e1f26", fg="#9aa0b0").pack(pady=(0, 10))

        if not self.ffmpeg:
            tk.Label(root, text="⚠ No se encontró ffmpeg. Instálalo o coloca ffmpeg.exe junto a esta app.",
                     font=("Segoe UI", 9, "bold"), bg="#1e1f26", fg="#ffb84d").pack()

        frame_files = tk.Frame(root, bg="#2a2b34", bd=1, relief="solid")
        frame_files.pack(fill="x", padx=16, pady=6)
        self.btn_files = tk.Button(frame_files, text="📂  Elegir videos...", font=("Segoe UI", 11),
                                   bg="#3d82f6", fg="white", activebackground="#2f6fd0",
                                   activeforeground="white", bd=0, padx=12, pady=6,
                                   command=self.choose_files)
        self.btn_files.pack(side="left", padx=8, pady=8)
        self.label_files = tk.Label(frame_files, text="Ningún archivo seleccionado",
                                    font=("Segoe UI", 10), bg="#2a2b34", fg="#9aa0b0",
                                    anchor="w", wraplength=380, justify="left")
        self.label_files.pack(side="left", fill="x", expand=True, padx=(0, 8))

        frame_out = tk.Frame(root, bg="#2a2b34", bd=1, relief="solid")
        frame_out.pack(fill="x", padx=16, pady=6)
        self.btn_out = tk.Button(frame_out, text="📁  Carpeta de salida...", font=("Segoe UI", 11),
                                 bg="#3a3c48", fg="white", activebackground="#4a4c58",
                                 activeforeground="white", bd=0, padx=12, pady=6,
                                 command=self.choose_output_dir)
        self.btn_out.pack(side="left", padx=8, pady=8)
        self.output_dir = None
        self.label_out = tk.Label(frame_out, text="La misma carpeta de cada video",
                                  font=("Segoe UI", 10), bg="#2a2b34", fg="#9aa0b0",
                                  anchor="w", wraplength=380, justify="left")
        self.label_out.pack(side="left", fill="x", expand=True, padx=(0, 8))

        frame_opts = tk.Frame(root, bg="#1e1f26")
        frame_opts.pack(fill="x", padx=16, pady=8)

        def add_option(label, values, row, column, default=None):
            tk.Label(frame_opts, text=label, font=("Segoe UI", 10, "bold"),
                     bg="#1e1f26", fg="#ffffff").grid(row=row, column=column, padx=10, sticky="w")
            combo = ttk.Combobox(frame_opts, values=values, state="readonly", width=24)
            if default is not None:
                combo.set(default)
            else:
                combo.current(0)
            combo.grid(row=row + 1, column=column, padx=10, pady=(0, 6), sticky="w")
            return combo

        self.combo_res = add_option("Resolución", RESOLUTIONS, 0, 0, RESOLUTIONS[0])
        self.combo_fps = add_option("FPS", FPS_VALUES, 0, 1, "10")
        self.combo_quality = add_option("Calidad", [name for name, _ in QUALITIES], 2, 0,
                                        QUALITIES[1][0])
        self.audio_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(frame_opts, text="Incluir audio", variable=self.audio_var).grid(
            row=3, column=1, padx=10, sticky="w")

        self.progress = ttk.Progressbar(root, length=400, mode="determinate", maximum=100)
        self.progress.pack(fill="x", padx=16, pady=(10, 2))
        self.label_status = tk.Label(root, text="Listo.", font=("Segoe UI", 10),
                                     bg="#1e1f26", fg="#9aa0b0", anchor="w")
        self.label_status.pack(fill="x", padx=20)

        frame_btns = tk.Frame(root, bg="#1e1f26")
        frame_btns.pack(pady=10)
        self.btn_convert = tk.Button(frame_btns, text="▶  CONVERTIR", font=("Segoe UI", 12, "bold"),
                                     bg="#22b573", fg="white", activebackground="#1a9a5f",
                                     activeforeground="white", bd=0, padx=26, pady=8,
                                     command=self.start_conversion)
        self.btn_convert.pack(side="left", padx=6)
        self.btn_cancel = tk.Button(frame_btns, text="✖  Cancelar", font=("Segoe UI", 11),
                                    bg="#3a3c48", fg="white", activebackground="#c0392b",
                                    activeforeground="white", bd=0, padx=16, pady=8,
                                    state="disabled", command=self.cancel_conversion)
        self.btn_cancel.pack(side="left", padx=6)

        self.log = tk.Text(root, height=8, bg="#14151a", fg="#c5c9d6", font=("Consolas", 9),
                           bd=0, state="disabled")
        self.log.pack(fill="both", expand=True, padx=16, pady=(4, 14))

    def log_line(self, text):
        self.log.configure(state="normal")
        self.log.insert("end", text + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def set_status(self, text):
        self.label_status.configure(text=text)

    def choose_files(self):
        paths = filedialog.askopenfilenames(
            title="Elegir videos a convertir",
            filetypes=[("Videos", " ".join("*" + ext for ext in SUPPORTED_INPUTS)),
                       ("Todos los archivos", "*.*")])
        if paths:
            self.files = list(paths)
            summary = ", ".join(os.path.basename(p) for p in self.files[:3])
            if len(self.files) > 3:
                summary += " y {0} más".format(len(self.files) - 3)
            self.label_files.configure(text="{0} archivo(s): {1}".format(len(self.files), summary),
                                       fg="#ffffff")

    def choose_output_dir(self):
        directory = filedialog.askdirectory(title="Carpeta donde guardar los .amv")
        if directory:
            self.output_dir = directory
            self.label_out.configure(text=directory, fg="#ffffff")

    def start_conversion(self):
        if not self.ffmpeg:
            messagebox.showerror(APP_TITLE,
                                 "No se encontró ffmpeg.\n\nInstala ffmpeg y agrégalo al PATH, "
                                 "o coloca ffmpeg.exe en la misma carpeta que esta aplicación.")
            return
        if not self.files:
            messagebox.showwarning(APP_TITLE, "Primero elige uno o más videos.")
            return
        width, height = self.combo_res.get().split(" ")[0].split("x")
        fps = int(self.combo_fps.get())
        quality_name = self.combo_quality.get()
        bitrate = next(bit for name, bit in QUALITIES if name == quality_name)
        no_audio = not self.audio_var.get()

        self.btn_convert.configure(state="disabled")
        self.btn_files.configure(state="disabled")
        self.btn_out.configure(state="disabled")
        self.btn_cancel.configure(state="normal")
        self.cancel_event.clear()
        self.progress["value"] = 0
        self.worker = threading.Thread(target=self.convert_all, daemon=True, args=(
            width, int(height), fps, bitrate, no_audio))
        self.worker.start()

    def cancel_conversion(self):
        self.cancel_event.set()
        self.set_status("Cancelando...")

    def convert_all(self, width, height, fps, bitrate, no_audio):
        total = len(self.files)
        try:
            for index, input_path in enumerate(self.files, 1):
                if self.cancel_event.is_set():
                    self.set_status("Cancelado.")
                    break
                base = os.path.splitext(os.path.basename(input_path))[0]
                out_dir = self.output_dir or os.path.dirname(input_path)
                output_path = unique_output_path(out_dir, base)
                self.set_status("[{0}/{1}] {2}".format(index, total, os.path.basename(input_path)))
                self.log_line("➜ {0}".format(os.path.basename(input_path)))

                def progress_cb(percent, index=index):
                    self.progress["value"] = percent

                try:
                    convert_file(self.ffmpeg, input_path, output_path, width, height, fps,
                                 bitrate, no_audio, progress_cb, self.cancel_event.is_set)
                    self.log_line("   ✔ Guardado: {0}".format(output_path))
                except RuntimeError as error:
                    self.log_line("   ✘ Error: {0}".format(error))
                    if "cancelada" in str(error):
                        self.set_status("Cancelado.")
                        break
                self.progress["value"] = 0
            else:
                self.set_status("✔ Conversión terminada.")
                self.log_line("✔ Conversión terminada.")
        finally:
            self.root.after(0, self.finish_conversion)

    def finish_conversion(self):
        self.btn_convert.configure(state="normal")
        self.btn_files.configure(state="normal")
        self.btn_out.configure(state="normal")
        self.btn_cancel.configure(state="disabled")
        self.progress["value"] = 0


def main():
    root = tk.Tk()
    try:
        ttk.Style().theme_use("clam")
    except tk.TclError:
        pass
    ConverterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
