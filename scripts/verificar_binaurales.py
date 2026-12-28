#!/usr/bin/env python3
"""Verifica duración, formato, pico, metadatos y espectro de la tanda binaural."""

from __future__ import annotations

import argparse
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
DURATION_S = 1800
FRAMES = SR * DURATION_S
FREQ_TOL_HZ = 0.05
SIZE_LIMIT_BYTES = 50_000_000  # 50 MB decimales, umbral pedido para evitar avisos de GitHub
ANALYSIS_START_S = 900.0
ANALYSIS_DURATION_S = 60.0

TRACKS = (
    {
        "path": ROOT / "audios/theta/4Hz_theta_portadora200_30min.flac",
        "beat": 4.0,
        "carrier": 200.0,
        "f_l": 198.0,
        "f_r": 202.0,
    },
    {
        "path": ROOT / "audios/theta/7.8Hz_theta_portadora250_30min.flac",
        "beat": 7.8,
        "carrier": 250.0,
        "f_l": 246.1,
        "f_r": 253.9,
    },
    {
        "path": ROOT / "audios/alpha/10Hz_alpha_portadora250_30min.flac",
        "beat": 10.0,
        "carrier": 250.0,
        "f_l": 245.0,
        "f_r": 255.0,
    },
    {
        "path": ROOT / "audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac",
        "beat": 14.0,
        "carrier": 300.0,
        "f_l": 293.0,
        "f_r": 307.0,
    },
)


def flac_tags(path: Path) -> dict[str, str]:
    out = subprocess.check_output(["metaflac", "--export-tags-to=-", str(path)], text=True)
    tags: dict[str, str] = {}
    for line in out.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        tags[key] = value
    return tags


def peak_stats(path: Path) -> tuple[int, int, float, float]:
    peak_l = 0
    peak_r = 0
    with sf.SoundFile(path) as handle:
        while True:
            block = handle.read(SR * 10, dtype="int16", always_2d=True)
            if block.size == 0:
                break
            # int16 no puede representar abs(-32768); ampliar antes del valor absoluto.
            left = block[:, 0].astype(np.int32)
            right = block[:, 1].astype(np.int32)
            peak_l = max(peak_l, int(np.max(np.abs(left))))
            peak_r = max(peak_r, int(np.max(np.abs(right))))
    # soundfile lee PCM de 16 bits escalado a 32768.
    dbfs_l = 20.0 * math.log10(peak_l / 32768.0) if peak_l else float("-inf")
    dbfs_r = 20.0 * math.log10(peak_r / 32768.0) if peak_r else float("-inf")
    return peak_l, peak_r, dbfs_l, dbfs_r


def read_center(path: Path) -> tuple[np.ndarray, np.ndarray]:
    start = int(round(ANALYSIS_START_S * SR))
    count = int(round(ANALYSIS_DURATION_S * SR))
    with sf.SoundFile(path) as handle:
        handle.seek(start)
        block = handle.read(count, dtype="float64", always_2d=True)
    if block.shape[0] != count:
        raise RuntimeError(f"No se pudo leer el segmento central de {path}")
    return block[:, 0], block[:, 1]


def coarse_frequency(x: np.ndarray, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    n = x.shape[0]
    window = np.hanning(n)
    mag = np.abs(np.fft.rfft(x * window))
    k = int(np.argmax(mag[1:])) + 1
    delta = 0.0
    if 1 <= k < mag.shape[0] - 1:
        a = math.log(mag[k - 1] + 1e-30)
        b = math.log(mag[k] + 1e-30)
        c = math.log(mag[k + 1] + 1e-30)
        denom = a - 2.0 * b + c
        if denom != 0.0:
            delta = 0.5 * (a - c) / denom
    return (k + delta) * sr / n


def correlation_phase(segment: np.ndarray, freq: float, sr: int) -> float:
    n = segment.shape[0]
    t = np.arange(n, dtype=np.float64)
    ref = np.exp(-1j * 2.0 * np.pi * freq * t / sr)
    return float(np.angle(np.dot(segment, ref)))


def estimate_frequency(x: np.ndarray, sr: int) -> float:
    """FFT con ventana de Hann e interpolación, refinada por diferencia de fase."""
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    freq = coarse_frequency(x, sr)
    half = x.shape[0] // 2
    for _ in range(2):
        p1 = correlation_phase(x[:half], freq, sr)
        p2 = correlation_phase(x[half : 2 * half], freq, sr)
        w0 = 2.0 * np.pi * freq / sr
        residual = float(np.angle(np.exp(1j * ((p2 - p1) - w0 * half))))
        freq = freq + residual * sr / (2.0 * np.pi * half)
    return freq


def tone_level(x: np.ndarray, freq: float, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    t = np.arange(x.shape[0], dtype=np.float64)
    ref = np.exp(-1j * 2.0 * np.pi * freq * t / sr)
    return float(np.abs(np.dot(x, ref)))


def check_track(track: dict) -> dict:
    path: Path = track["path"]
    errors: list[str] = []
    if not path.is_file():
        return {"path": str(path), "ok": False, "errors": ["archivo ausente"]}

    info = sf.info(path)
    size = path.stat().st_size
    duration = info.frames / info.samplerate if info.samplerate else float("nan")
    tags = flac_tags(path)
    peak_l, peak_r, dbfs_l, dbfs_r = peak_stats(path)

    if info.samplerate != SR:
        errors.append(f"sample rate {info.samplerate} != {SR}")
    if info.channels != 2:
        errors.append(f"canales {info.channels} != 2")
    if info.format != "FLAC":
        errors.append(f"formato {info.format} != FLAC")
    if info.subtype != "PCM_16":
        errors.append(f"subtipo {info.subtype} != PCM_16")
    if info.frames != FRAMES:
        errors.append(f"muestras {info.frames} != {FRAMES}")
    if abs(duration - DURATION_S) > 1e-9:
        errors.append(f"duración {duration} != {DURATION_S}")
    if size >= SIZE_LIMIT_BYTES:
        errors.append(f"tamaño {size} bytes >= {SIZE_LIMIT_BYTES}")
    if peak_l >= 32767 or peak_r >= 32767 or peak_l <= 0 or peak_r <= 0:
        errors.append(f"pico fuera de rango: L={peak_l} R={peak_r}")
    if abs(dbfs_l - (-18.0)) > 0.2 or abs(dbfs_r - (-18.0)) > 0.2:
        errors.append(f"pico dBFS L={dbfs_l:.3f} R={dbfs_r:.3f}, se esperaba cerca de -18")

    for key in ("TITLE", "ARTIST", "ALBUM", "COMMENT"):
        if not tags.get(key):
            errors.append(f"falta la etiqueta {key}")

    left, right = read_center(path)
    f_l = estimate_frequency(left, info.samplerate)
    f_r = estimate_frequency(right, info.samplerate)
    beat = abs(f_r - f_l)
    err_l = abs(f_l - track["f_l"])
    err_r = abs(f_r - track["f_r"])
    err_beat = abs(beat - track["beat"])
    if err_l >= FREQ_TOL_HZ:
        errors.append(f"f_L {f_l:.6f} error {err_l:.6f} Hz")
    if err_r >= FREQ_TOL_HZ:
        errors.append(f"f_R {f_r:.6f} error {err_r:.6f} Hz")
    if err_beat >= FREQ_TOL_HZ:
        errors.append(f"batido {beat:.6f} error {err_beat:.6f} Hz")

    # Diafonía: el tono del canal opuesto debe quedar muy por debajo del tono propio.
    own_l = tone_level(left, track["f_l"], info.samplerate)
    leak_l = tone_level(left, track["f_r"], info.samplerate)
    own_r = tone_level(right, track["f_r"], info.samplerate)
    leak_r = tone_level(right, track["f_l"], info.samplerate)
    leak_db_l = 20.0 * math.log10(leak_l / own_l) if own_l > 0 else 0.0
    leak_db_r = 20.0 * math.log10(leak_r / own_r) if own_r > 0 else 0.0
    if leak_db_l > -60.0 or leak_db_r > -60.0:
        errors.append(f"diafonía L {leak_db_l:.1f} dB, R {leak_db_r:.1f} dB")

    return {
        "path": str(path.relative_to(ROOT)),
        "ok": not errors,
        "errors": errors,
        "frames": info.frames,
        "duration_s": duration,
        "samplerate": info.samplerate,
        "channels": info.channels,
        "subtype": info.subtype,
        "format": info.format,
        "bytes": size,
        "mb": size / 1_000_000,
        "mib": size / (1024 * 1024),
        "peak_l": peak_l,
        "peak_r": peak_r,
        "dbfs_l": dbfs_l,
        "dbfs_r": dbfs_r,
        "tags": tags,
        "f_l": f_l,
        "f_r": f_r,
        "beat": beat,
        "err_l": err_l,
        "err_r": err_r,
        "err_beat": err_beat,
        "leak_db_l": leak_db_l,
        "leak_db_r": leak_db_r,
        "expected_l": track["f_l"],
        "expected_r": track["f_r"],
        "expected_beat": track["beat"],
    }


def print_report(result: dict) -> None:
    print(f"== {result['path']}")
    if result.get("errors") == ["archivo ausente"]:
        print("  ERROR: archivo ausente")
        return
    print(
        f"  formato: {result['format']} {result['subtype']}  "
        f"{result['samplerate']} Hz  {result['channels']} canales"
    )
    print(f"  duración: {result['duration_s']:.6f} s  ({result['frames']} muestras)")
    print(f"  tamaño: {result['bytes']} bytes  ({result['mb']:.3f} MB, {result['mib']:.3f} MiB)")
    print(
        f"  pico: L {result['peak_l']} ({result['dbfs_l']:.3f} dBFS)  "
        f"R {result['peak_r']} ({result['dbfs_r']:.3f} dBFS)"
    )
    tags = result["tags"]
    print(f"  TITLE={tags.get('TITLE', '')}")
    print(f"  ARTIST={tags.get('ARTIST', '')}")
    print(f"  ALBUM={tags.get('ALBUM', '')}")
    print(f"  COMMENT={tags.get('COMMENT', '')}")
    print(
        f"  FFT: f_L={result['f_l']:.6f} Hz (esperado {result['expected_l']}, error {result['err_l']:.6f})  "
        f"f_R={result['f_r']:.6f} Hz (esperado {result['expected_r']}, error {result['err_r']:.6f})  "
        f"|f_R-f_L|={result['beat']:.6f} Hz (esperado {result['expected_beat']}, error {result['err_beat']:.6f})"
    )
    print(f"  diafonía: L {result['leak_db_l']:.1f} dB  R {result['leak_db_r']:.1f} dB")
    if result["ok"]:
        print("  resultado: OK")
    else:
        print("  resultado: FALLO")
        for err in result["errors"]:
            print(f"    - {err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verifica la tanda binaural de 30 minutos.")
    parser.parse_args()
    failed = False
    for track in TRACKS:
        result = check_track(track)
        print_report(result)
        if not result["ok"]:
            failed = True
    if failed:
        raise SystemExit(1)
    print("Verificación completa: los 4 archivos cumplen duración, formato, pico, metadatos y FFT.")


if __name__ == "__main__":
    main()
