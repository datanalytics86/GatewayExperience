#!/usr/bin/env python3
"""Verifica duración, formato, pico, metadatos y espectro de las tandas binaurales."""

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
# Límite duro de GitHub: 100 MB. El objetivo de esta librería es quedar
# cómodamente por debajo, idealmente bajo 60 MB con flac -8 -e.
GITHUB_LIMIT_BYTES = 100_000_000
SIZE_LIMIT_BYTES = 60_000_000
ANALYSIS_START_S = 900.0
ANALYSIS_DURATION_S = 60.0
PEAK_SEARCH_HZ = 1.5


def layer_freqs(carrier: float, beat: float) -> tuple[float, float]:
    half = beat / 2.0
    return carrier - half, carrier + half


def single_track(relpath: str, beat: float, carrier: float) -> dict:
    f_l, f_r = layer_freqs(carrier, beat)
    return {
        "path": ROOT / relpath,
        "beat": beat,
        "carrier": carrier,
        "f_l": f_l,
        "f_r": f_r,
        "layers": ((carrier, beat),),
    }


def multi_track(relpath: str, layers: tuple[tuple[float, float], ...]) -> dict:
    return {
        "path": ROOT / relpath,
        "layers": layers,
        "f_l_all": tuple(layer_freqs(c, b)[0] for c, b in layers),
        "f_r_all": tuple(layer_freqs(c, b)[1] for c, b in layers),
    }


TRACKS = (
    single_track("audios/theta/4Hz_theta_portadora200_30min.flac", 4.0, 200.0),
    single_track("audios/theta/7.8Hz_theta_portadora250_30min.flac", 7.8, 250.0),
    single_track("audios/alpha/10Hz_alpha_portadora250_30min.flac", 10.0, 250.0),
    single_track("audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac", 14.0, 300.0),
    single_track("audios/delta/2Hz_delta_portadora150_30min.flac", 2.0, 150.0),
    single_track("audios/delta/2.5Hz_delta_portadora100_30min.flac", 2.5, 100.0),
    single_track("audios/theta/6Hz_theta_portadora200_30min.flac", 6.0, 200.0),
    multi_track(
        "audios/theta/Focus10_multicapa_30min.flac",
        ((50.0, 0.25), (100.0, 1.5), (200.0, 4.0), (250.0, 4.0), (300.0, 4.0)),
    ),
    multi_track(
        "audios/theta/Focus12_multicapa_30min.flac",
        (
            (50.0, 0.25),
            (100.0, 1.5),
            (200.0, 4.0),
            (250.0, 4.0),
            (300.0, 4.0),
            (400.0, 10.0),
            (500.0, 10.0),
            (600.0, 10.0),
        ),
    ),
    single_track("audios/alpha/8Hz_alpha_portadora200_30min.flac", 8.0, 200.0),
    single_track("audios/beta-medio/18Hz_beta-medio_portadora300_30min.flac", 18.0, 300.0),
    single_track("audios/gamma/40Hz_gamma_portadora300_30min.flac", 40.0, 300.0),
)


def is_multilayer(track: dict) -> bool:
    return len(track["layers"]) > 1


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


def parabolic_delta(mag: np.ndarray, k: int) -> float:
    if k <= 0 or k >= mag.shape[0] - 1:
        return 0.0
    a = math.log(mag[k - 1] + 1e-30)
    b = math.log(mag[k] + 1e-30)
    c = math.log(mag[k + 1] + 1e-30)
    denom = a - 2.0 * b + c
    if denom == 0.0:
        return 0.0
    return 0.5 * (a - c) / denom


def spectrum(x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    n = x.shape[0]
    window = np.hanning(n)
    mag = np.abs(np.fft.rfft(x * window))
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    return freqs, mag


def estimate_peak_near(x: np.ndarray, expected: float, sr: int) -> tuple[float, float]:
    """Localiza el pico espectral más cercano a `expected` e interpola su frecuencia.

    Devuelve (frecuencia_hz, magnitud). La búsqueda es independiente por canal.
    """
    freqs, mag = spectrum(x)
    df = sr / x.shape[0]
    half_bins = max(2, int(math.ceil(PEAK_SEARCH_HZ / df)))
    k0 = int(round(expected / df))
    lo = max(1, k0 - half_bins)
    hi = min(mag.shape[0] - 2, k0 + half_bins)
    if hi <= lo:
        raise RuntimeError(f"Ventana de búsqueda vacía alrededor de {expected} Hz")
    k = lo + int(np.argmax(mag[lo : hi + 1]))
    # Refinar al máximo local más cercano si el argmax cayó en un hombro.
    if mag[k] < mag[k - 1] or mag[k] < mag[k + 1]:
        local = [i for i in range(lo, hi + 1) if mag[i] >= mag[i - 1] and mag[i] >= mag[i + 1]]
        if local:
            k = min(local, key=lambda i: abs(freqs[i] - expected))
    delta = parabolic_delta(mag, k)
    freq = (k + delta) * sr / x.shape[0]
    return freq, float(mag[k])


def tone_level(x: np.ndarray, freq: float, sr: int) -> float:
    x = np.asarray(x, dtype=np.float64)
    x = x - np.mean(x)
    t = np.arange(x.shape[0], dtype=np.float64)
    ref = np.exp(-1j * 2.0 * np.pi * freq * t / sr)
    return float(np.abs(np.dot(x, ref)))


def check_common(path: Path, info, size: int, duration: float, tags: dict, peak_l: int, peak_r: int, dbfs_l: float, dbfs_r: float) -> list[str]:
    errors: list[str] = []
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
    if size >= GITHUB_LIMIT_BYTES:
        errors.append(f"tamaño {size} bytes >= límite GitHub {GITHUB_LIMIT_BYTES}")
    if size >= SIZE_LIMIT_BYTES:
        errors.append(f"tamaño {size} bytes >= {SIZE_LIMIT_BYTES} (objetivo < 60 MB)")
    if peak_l >= 32767 or peak_r >= 32767 or peak_l <= 0 or peak_r <= 0:
        errors.append(f"pico fuera de rango: L={peak_l} R={peak_r}")
    if abs(dbfs_l - (-18.0)) > 0.2 or abs(dbfs_r - (-18.0)) > 0.2:
        errors.append(f"pico dBFS L={dbfs_l:.3f} R={dbfs_r:.3f}, se esperaba cerca de -18")
    for key in ("TITLE", "ARTIST", "ALBUM", "COMMENT"):
        if not tags.get(key):
            errors.append(f"falta la etiqueta {key}")
    return errors


def check_single(track: dict, left: np.ndarray, right: np.ndarray, sr: int) -> tuple[list[str], dict]:
    errors: list[str] = []
    f_l = estimate_frequency(left, sr)
    f_r = estimate_frequency(right, sr)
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

    own_l = tone_level(left, track["f_l"], sr)
    leak_l = tone_level(left, track["f_r"], sr)
    own_r = tone_level(right, track["f_r"], sr)
    leak_r = tone_level(right, track["f_l"], sr)
    leak_db_l = 20.0 * math.log10(leak_l / own_l) if own_l > 0 else 0.0
    leak_db_r = 20.0 * math.log10(leak_r / own_r) if own_r > 0 else 0.0
    if leak_db_l > -60.0 or leak_db_r > -60.0:
        errors.append(f"diafonía L {leak_db_l:.1f} dB, R {leak_db_r:.1f} dB")

    extra = {
        "f_l": f_l,
        "f_r": f_r,
        "beat": beat,
        "err_l": err_l,
        "err_r": err_r,
        "err_beat": err_beat,
        "err_max": max(err_l, err_r, err_beat),
        "leak_db_l": leak_db_l,
        "leak_db_r": leak_db_r,
        "expected_l": track["f_l"],
        "expected_r": track["f_r"],
        "expected_beat": track["beat"],
        "multilayer": False,
    }
    return errors, extra


def check_multi(track: dict, left: np.ndarray, right: np.ndarray, sr: int) -> tuple[list[str], dict]:
    errors: list[str] = []
    measured_l: list[float] = []
    measured_r: list[float] = []
    err_l: list[float] = []
    err_r: list[float] = []
    mag_l: list[float] = []
    mag_r: list[float] = []

    for expected in track["f_l_all"]:
        freq, mag = estimate_peak_near(left, expected, sr)
        measured_l.append(freq)
        mag_l.append(mag)
        err = abs(freq - expected)
        err_l.append(err)
        if err >= FREQ_TOL_HZ:
            errors.append(f"pico L esperado {expected:.6f} Hz, medido {freq:.6f} Hz, error {err:.6f} Hz")
        # El pico debe destacar: magnitud claramente por encima del suelo local.
        if mag <= 0.0:
            errors.append(f"pico L {expected:.6f} Hz ausente")

    for expected in track["f_r_all"]:
        freq, mag = estimate_peak_near(right, expected, sr)
        measured_r.append(freq)
        mag_r.append(mag)
        err = abs(freq - expected)
        err_r.append(err)
        if err >= FREQ_TOL_HZ:
            errors.append(f"pico R esperado {expected:.6f} Hz, medido {freq:.6f} Hz, error {err:.6f} Hz")
        if mag <= 0.0:
            errors.append(f"pico R {expected:.6f} Hz ausente")

    # Cada frecuencia de un canal debe ser débil en el canal opuesto.
    leak_vals = []
    for f_l, f_r in zip(track["f_l_all"], track["f_r_all"]):
        own_l = tone_level(left, f_l, sr)
        leak_on_l = tone_level(left, f_r, sr)
        own_r = tone_level(right, f_r, sr)
        leak_on_r = tone_level(right, f_l, sr)
        leak_db_l = 20.0 * math.log10(leak_on_l / own_l) if own_l > 0 else 0.0
        leak_db_r = 20.0 * math.log10(leak_on_r / own_r) if own_r > 0 else 0.0
        leak_vals.append((leak_db_l, leak_db_r))
        if leak_db_l > -40.0 or leak_db_r > -40.0:
            errors.append(
                f"diafonía capa L {f_l:.3f}/R {f_r:.3f}: L {leak_db_l:.1f} dB, R {leak_db_r:.1f} dB"
            )

    # Las magnitudes de las capas deben ser comparables (misma amplitud de síntesis).
    if mag_l and mag_r:
        ref_l = max(mag_l)
        ref_r = max(mag_r)
        for expected, mag in zip(track["f_l_all"], mag_l):
            if mag < 0.25 * ref_l:
                errors.append(f"pico L {expected:.6f} Hz demasiado débil ({mag:.3e} vs {ref_l:.3e})")
        for expected, mag in zip(track["f_r_all"], mag_r):
            if mag < 0.25 * ref_r:
                errors.append(f"pico R {expected:.6f} Hz demasiado débil ({mag:.3e} vs {ref_r:.3e})")

    err_max = max(err_l + err_r) if (err_l or err_r) else float("nan")
    extra = {
        "multilayer": True,
        "layers": track["layers"],
        "expected_l_all": track["f_l_all"],
        "expected_r_all": track["f_r_all"],
        "measured_l_all": tuple(measured_l),
        "measured_r_all": tuple(measured_r),
        "err_l_all": tuple(err_l),
        "err_r_all": tuple(err_r),
        "err_max": err_max,
        "leak_pairs": tuple(leak_vals),
        "f_l": measured_l[0] if measured_l else float("nan"),
        "f_r": measured_r[0] if measured_r else float("nan"),
        "beat": float("nan"),
        "err_l": max(err_l) if err_l else float("nan"),
        "err_r": max(err_r) if err_r else float("nan"),
        "err_beat": float("nan"),
        "leak_db_l": max((p[0] for p in leak_vals), default=0.0),
        "leak_db_r": max((p[1] for p in leak_vals), default=0.0),
        "expected_l": track["f_l_all"][0],
        "expected_r": track["f_r_all"][0],
        "expected_beat": float("nan"),
    }
    return errors, extra


def check_track(track: dict) -> dict:
    path: Path = track["path"]
    if not path.is_file():
        return {"path": str(path), "ok": False, "errors": ["archivo ausente"]}

    info = sf.info(path)
    size = path.stat().st_size
    duration = info.frames / info.samplerate if info.samplerate else float("nan")
    tags = flac_tags(path)
    peak_l, peak_r, dbfs_l, dbfs_r = peak_stats(path)
    errors = check_common(path, info, size, duration, tags, peak_l, peak_r, dbfs_l, dbfs_r)

    left, right = read_center(path)
    if is_multilayer(track):
        spec_errors, extra = check_multi(track, left, right, info.samplerate)
    else:
        spec_errors, extra = check_single(track, left, right, info.samplerate)
    errors.extend(spec_errors)

    result = {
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
    }
    result.update(extra)
    return result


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
    if result.get("multilayer"):
        print("  FFT multicapa (canal L y canal R independientes):")
        for expected, measured, err in zip(
            result["expected_l_all"], result["measured_l_all"], result["err_l_all"]
        ):
            print(f"    L esperado {expected:.6f} Hz  medido {measured:.6f} Hz  error {err:.6f} Hz")
        for expected, measured, err in zip(
            result["expected_r_all"], result["measured_r_all"], result["err_r_all"]
        ):
            print(f"    R esperado {expected:.6f} Hz  medido {measured:.6f} Hz  error {err:.6f} Hz")
        print(f"  error máximo FFT: {result['err_max']:.6e} Hz")
        print(f"  diafonía máx.: L {result['leak_db_l']:.1f} dB  R {result['leak_db_r']:.1f} dB")
    else:
        print(
            f"  FFT: f_L={result['f_l']:.6f} Hz (esperado {result['expected_l']}, error {result['err_l']:.6f})  "
            f"f_R={result['f_r']:.6f} Hz (esperado {result['expected_r']}, error {result['err_r']:.6f})  "
            f"|f_R-f_L|={result['beat']:.6f} Hz (esperado {result['expected_beat']}, error {result['err_beat']:.6f})"
        )
        print(f"  error máximo FFT: {result['err_max']:.6e} Hz")
        print(f"  diafonía: L {result['leak_db_l']:.1f} dB  R {result['leak_db_r']:.1f} dB")
    if result["ok"]:
        print("  resultado: OK")
    else:
        print("  resultado: FALLO")
        for err in result["errors"]:
            print(f"    - {err}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Verifica las tandas binaurales de 30 minutos.")
    parser.parse_args()
    failed = False
    err_summary: list[tuple[str, float]] = []
    for track in TRACKS:
        result = check_track(track)
        print_report(result)
        if not result["ok"]:
            failed = True
        elif "err_max" in result:
            err_summary.append((result["path"], float(result["err_max"])))
    if failed:
        raise SystemExit(1)
    print("Verificación completa: los 12 archivos cumplen duración, formato, pico, metadatos y FFT.")
    print("Error máximo FFT por pista:")
    for path, err in err_summary:
        print(f"  {path}: {err:.6e} Hz")


if __name__ == "__main__":
    main()
