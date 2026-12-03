#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Empaquetador AMV propio.

Los reproductores MP4 con chip Actions exigen la estructura exacta del
conversor original: 160x128, 16 fps, un bloque de audio ADPCM IMA AMV por
fotograma, alternancia estricta V-A y tamaños de LIST/RIFF a cero. El muxer
"amv" de FFmpeg rechaza la combinación 16 fps / 22050 Hz, así que aquí se
ensambla el contenedor a mano, replicando el formato byte a byte.

FFmpeg se usa solo como codificador: vuelca los fotogramas AMV y el audio
PCM s16le en un AVI intermedio, y este módulo lo reempaqueta.
"""

import struct

AUDIO_RATE = 22050

STEP_TABLE = (
    7, 8, 9, 10, 11, 12, 13, 14, 16, 17, 19, 21, 23, 25, 28, 31, 34, 37, 41,
    45, 50, 55, 60, 66, 73, 80, 88, 97, 107, 118, 130, 143, 157, 173, 190,
    209, 230, 253, 279, 307, 337, 371, 408, 449, 494, 544, 598, 658, 724,
    796, 876, 963, 1060, 1166, 1282, 1411, 1552, 1707, 1878, 2066, 2272,
    2499, 2749, 3024, 3327, 3660, 4026, 4428, 4871, 5358, 5894, 6484, 7132,
    7845, 8630, 9493, 10442, 11487, 12635, 13899, 15289, 16818, 18500,
    20350, 22385, 24623, 27086, 29794, 32767,
)
INDEX_TABLE = (-1, -1, -1, -1, 2, 4, 6, 8, -1, -1, -1, -1, 2, 4, 6, 8)
DIFF_LOOKUP = (1, 3, 5, 7, 9, 11, 13, 15, -1, -3, -5, -7, -9, -11, -13, -15)


def us_per_frame(fps):
    return round(1_000_000 / fps)


def audio_frame_size(fps):
    """Muestras de audio por fotograma (redondeo igual que av_rescale)."""
    return round(AUDIO_RATE * us_per_frame(fps) / 1_000_000)


def audio_block_align(frame_size):
    return 8 + (frame_size + 1) // 2


def encode_adpcm_block(samples, step_index):
    """Codifica un bloque ADPCM IMA AMV (frame_size muestras mono s16).

    Devuelve (bloque, step_index) dejando el step_index para el bloque
    siguiente; el predictor se reinicia al primer sample del bloque, igual
    que hace el codificador de FFmpeg.
    """
    frame_size = len(samples)
    block = bytearray(audio_block_align(frame_size))
    struct.pack_into("<hBBI", block, 0, samples[0], step_index, 0, frame_size)
    steps = STEP_TABLE
    index_adj = INDEX_TABLE
    lookup = DIFF_LOOKUP
    prev = samples[0]
    out_pos = 8
    for i in range(0, frame_size - 1, 2):
        nibbles = 0
        for sample in (samples[i], samples[i + 1]):
            delta = sample - prev
            step = steps[step_index]
            nib = abs(delta) * 4 // step
            if nib > 7:
                nib = 7
            if delta < 0:
                nib |= 8
            prev += step * lookup[nib] // 8
            if prev > 32767:
                prev = 32767
            elif prev < -32768:
                prev = -32768
            step_index += index_adj[nib]
            if step_index < 0:
                step_index = 0
            elif step_index > 88:
                step_index = 88
            nibbles = (nibbles << 4) | nib
        block[out_pos] = nibbles
        out_pos += 1
    return bytes(block), step_index


def silence_block(frame_size):
    block = bytearray(audio_block_align(frame_size))
    struct.pack_into("<I", block, 4, frame_size)
    return bytes(block)


def build_amv_header(width, height, fps, n_frames):
    width, height, fps = int(width), int(height), int(fps)
    upf = us_per_frame(fps)
    total_us = n_frames * upf
    ss = total_us // 1_000_000
    mm, hh = ss // 60, ss // 3600
    ss, mm = ss % 60, mm % 60
    amvh = struct.pack("<I", upf) + b"\x00" * 28
    amvh += struct.pack("<IIIIII", width, height, fps, 1, 0, 0)
    amvh = amvh[:52] + bytes((ss, mm)) + struct.pack("<H", hh)
    wave = struct.pack("<HHIIHHHH", 1, 1, AUDIO_RATE, AUDIO_RATE * 2, 2, 16, 0, 0)
    header = b"RIFF" + struct.pack("<I", 0) + b"AMV "
    header += b"LIST" + struct.pack("<I", 0) + b"hdrl"
    header += b"amvh" + struct.pack("<I", 56) + amvh
    header += b"LIST" + struct.pack("<I", 0) + b"strl"
    header += b"strh" + struct.pack("<I", 56) + b"\x00" * 56
    header += b"strf" + struct.pack("<I", 36) + b"\x00" * 36
    header += b"LIST" + struct.pack("<I", 0) + b"strl"
    header += b"strh" + struct.pack("<I", 48) + b"\x00" * 48
    header += b"strf" + struct.pack("<I", 20) + wave
    header += b"LIST" + struct.pack("<I", 0) + b"movi"
    return header


def write_chunk(out, chunk_id, payload):
    out.write(chunk_id)
    out.write(struct.pack("<I", len(payload)))
    out.write(payload)


def _find_movi(f):
    f.seek(0)
    head = f.read(12)
    if head[:4] != b"RIFF" or head[8:12] != b"AVI ":
        raise RuntimeError("El archivo intermedio de video no es AVI válido.")
    pos = 12
    while True:
        f.seek(pos)
        tag = f.read(8)
        if len(tag) < 8:
            return None
        cid, size = tag[:4], struct.unpack("<I", tag[4:8])[0]
        if cid == b"LIST":
            list_type = f.read(4)
            if list_type == b"movi":
                return pos + 12, pos + 8 + size
            pos += 8 + size + (size & 1)
        else:
            pos += 8 + size + (size & 1)


def _iter_movi(f, start, end, read_cids):
    f.seek(start)
    inner = start
    while inner + 8 <= end:
        f.seek(inner)
        tag = f.read(8)
        if len(tag) < 8:
            break
        cid, size = tag[:4], struct.unpack("<I", tag[4:8])[0]
        payload = f.read(size) if cid in read_cids else None
        yield cid, payload
        inner += 8 + size + (size & 1)


def scan_avi(avi_path, pcm_path):
    """Cuenta fotogramas de video y vuelca el audio PCM del AVI intermedio."""
    with open(avi_path, "rb") as f:
        movi = _find_movi(f)
    if movi is None:
        raise RuntimeError("AVI intermedio sin sección de datos (movi).")
    n_frames = 0
    with open(avi_path, "rb") as f, open(pcm_path, "wb") as pcm:
        for cid, payload in _iter_movi(f, movi[0], movi[1], (b"01wb",)):
            if cid == b"00dc":
                n_frames += 1
            elif cid == b"01wb" and payload:
                pcm.write(payload)
    return n_frames


def iter_video_frames(avi_path):
    with open(avi_path, "rb") as f:
        movi = _find_movi(f)
        if movi is None:
            raise RuntimeError("AVI intermedio sin sección de datos (movi).")
        for cid, payload in _iter_movi(f, movi[0], movi[1], (b"00dc",)):
            if cid == b"00dc" and payload:
                yield payload


class _NullReader:
    def read(self, size):
        return b""


def assemble_amv(output_path, avi_path, pcm_path, width, height, fps,
                 frame_size, has_audio, should_cancel=None):
    """Ensambla el .amv final: cabecera + intercalado V-A + AMV_END_.

    Generador que informa el porcentaje de progreso (0-100).
    """
    n_frames = scan_avi(avi_path, pcm_path)
    if n_frames == 0:
        raise RuntimeError("El video de entrada no produjo fotogramas.")
    pcm = open(pcm_path, "rb") if has_audio else _NullReader()
    try:
        with open(output_path, "wb") as out:
            out.write(build_amv_header(width, height, fps, n_frames))
            samples_per_read = frame_size * 2
            step_index = 0
            for index, payload in enumerate(iter_video_frames(avi_path), 1):
                if should_cancel and should_cancel():
                    raise RuntimeError("Conversión cancelada por el usuario.")
                write_chunk(out, b"00dc", payload)
                raw = pcm.read(samples_per_read)
                if raw:
                    if len(raw) < samples_per_read:
                        raw += b"\x00" * (samples_per_read - len(raw))
                    samples = struct.unpack("<{0}h".format(frame_size), raw)
                    block, step_index = encode_adpcm_block(samples, step_index)
                else:
                    block = silence_block(frame_size)
                write_chunk(out, b"01wb", block)
                if index % 32 == 0:
                    yield index * 100 // n_frames
        yield 100
    finally:
        if has_audio:
            pcm.close()
