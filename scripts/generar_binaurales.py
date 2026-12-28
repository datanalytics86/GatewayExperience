#!/usr/bin/env python3
"""Generador reproducible de tonos binaurales.

Sintetiza una señal estéreo real: un oscilador independiente por canal,
sin mezcla ni diafonía. Cada oscilador usa un acumulador de fase float64

    dphi = 2 * pi * f / sr
    phase += dphi

por muestra. La forma vectorial de cada bloque es la solución cerrada de
esa recurrencia. El paso dphi es constante, de modo que la frecuencia no
deriva. Tras cada bloque la fase se reduce con módulo 2*pi para mantener
acotado el argumento de sin().

El PCM de 16 bits se codifica en FLAC sin pérdida con el codificador de
referencia `flac`, nivel de compresión 8 y búsqueda exhaustiva de modelo
(`-8 -e`). La búsqueda exhaustiva mantiene el nivel 8 y deja cada pista
de 30 minutos por debajo de 50 MB.
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent

SR_DEFAULT = 44100
PEAK_DBFS_DEFAULT = -18.0
FADE_S_DEFAULT = 10.0
CHUNK_FRAMES = SR_DEFAULT * 5
ARTIST_DEFAULT = "GatewayExperience"
ALBUM_DEFAULT = "Librería binaural sintetizada"
# soundfile normaliza el nivel FLAC de libsndfile en [0, 1]; 1.0 equivale a 8.
# El codificador de referencia usa el entero 8 de forma directa.
FLAC_COMPRESSION_LEVEL = 8
PCM_FULL_SCALE = 32767.0


@dataclass(frozen=True)
class Preset:
    beat: float
    carrier: float
    relpath: str
    band: str
    title: str
    use: str


TANDA_INICIAL = (
    Preset(
        beat=4.0,
        carrier=200.0,
        relpath="theta/4Hz_theta_portadora200_30min.flac",
        band="Theta",
        title="Theta 4.0 Hz — portadora 200 Hz",
        use="Theta profundo (estados profundos / Gateway / MBT)",
    ),
    Preset(
        beat=7.8,
        carrier=250.0,
        relpath="theta/7.8Hz_theta_portadora250_30min.flac",
        band="Theta",
        title="Theta 7.8 Hz — portadora 250 Hz",
        use="Theta alto / resonancia Schumann",
    ),
    Preset(
        beat=10.0,
        carrier=250.0,
        relpath="alpha/10Hz_alpha_portadora250_30min.flac",
        band="Alpha",
        title="Alpha 10.0 Hz — portadora 250 Hz",
        use="Alpha (calma atenta / transición)",
    ),
    Preset(
        beat=14.0,
        carrier=300.0,
        relpath="beta-bajo/14Hz_beta-bajo_portadora300_30min.flac",
        band="Beta bajo",
        title="Beta bajo 14.0 Hz — portadora 300 Hz",
        use="Beta bajo (foco sostenido para trabajo)",
    ),
)


def fmt_hz(value: float) -> str:
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    if "." not in text:
        text += ".0"
    return text


def db_to_amp(db: float) -> float:
    return float(10.0 ** (db / 20.0))


def channel_frequencies(beat: float, carrier: float) -> tuple[float, float]:
    half = np.float64(beat) / np.float64(2.0)
    f_l = float(np.float64(carrier) - half)
    f_r = float(np.float64(carrier) + half)
    return f_l, f_r


class PhaseOscillator:
    """Oscilador senoidal con acumulador de fase float64 por muestra."""

    def __init__(self, freq_hz: float, sample_rate: int) -> None:
        self.freq_hz = np.float64(freq_hz)
        self.sample_rate = np.float64(sample_rate)
        self.dphi = np.float64(2.0) * np.pi * self.freq_hz / self.sample_rate
        self.phase = np.float64(0.0)
        self.two_pi = np.float64(2.0) * np.pi

    def render(self, n: int) -> np.ndarray:
        # Equivale a: for i in range(n): y[i] = sin(phase); phase += dphi
        idx = np.arange(n, dtype=np.float64)
        samples = np.sin(self.phase + idx * self.dphi)
        self.phase = np.remainder(self.phase + np.float64(n) * self.dphi, self.two_pi)
        return samples


class PinkNoise:
    """Ruido rosa por el filtro de Paul Kellet, con estado entre bloques."""

    def __init__(self) -> None:
        self.b0 = 0.0
        self.b1 = 0.0
        self.b2 = 0.0
        self.b3 = 0.0
        self.b4 = 0.0
        self.b5 = 0.0
        self.b6 = 0.0

    def generate(self, n: int, rng: np.random.Generator) -> np.ndarray:
        white = rng.standard_normal(n)
        out = np.empty(n, dtype=np.float64)
        b0, b1, b2, b3, b4, b5, b6 = (
            self.b0,
            self.b1,
            self.b2,
            self.b3,
            self.b4,
            self.b5,
            self.b6,
        )
        for i in range(n):
            w = float(white[i])
            b0 = 0.99886 * b0 + w * 0.0555179
            b1 = 0.99332 * b1 + w * 0.0750759
            b2 = 0.96900 * b2 + w * 0.1538520
            b3 = 0.86650 * b3 + w * 0.3104856
            b4 = 0.55000 * b4 + w * 0.5329522
            b5 = -0.7616 * b5 - w * 0.0168980
            out[i] = b0 + b1 + b2 + b3 + b4 + b5 + b6 + w * 0.5362
            b6 = w * 0.115926
        self.b0, self.b1, self.b2, self.b3, self.b4, self.b5, self.b6 = (
            b0,
            b1,
            b2,
            b3,
            b4,
            b5,
            b6,
        )
        return out


def fade_envelope(start: int, n: int, n_total: int, fade_n: int) -> np.ndarray:
    env = np.ones(n, dtype=np.float64)
    if fade_n <= 0:
        return env
    idx = np.arange(start, start + n, dtype=np.int64)
    fade_in = idx < fade_n
    if np.any(fade_in):
        # Coseno alzado: 0 en la primera muestra y 1 al terminar el fade-in.
        env[fade_in] = 0.5 * (1.0 - np.cos(np.pi * idx[fade_in] / fade_n))
    fade_start = n_total - fade_n
    fade_out = idx >= fade_start
    if np.any(fade_out):
        denom = max(fade_n - 1, 1)
        rel = (idx[fade_out] - fade_start) / denom
        env[fade_out] = 0.5 * (1.0 + np.cos(np.pi * rel))
    return env


def to_int16(stereo: np.ndarray) -> np.ndarray:
    clipped = np.clip(stereo, -1.0, 1.0)
    return np.rint(clipped * PCM_FULL_SCALE).astype(np.int16)


def default_comment(beat: float, carrier: float, f_l: float, f_r: float, pink_db: float | None) -> str:
    noise = (
        "Sin ruido de fondo."
        if pink_db is None
        else f"Cama de ruido rosa a {pink_db:.1f} dBFS RMS por canal."
    )
    return (
        "Señal binaural sintetizada. "
        f"Batido {fmt_hz(beat)} Hz, portadora {fmt_hz(carrier)} Hz, "
        f"canal L {fmt_hz(f_l)} Hz, canal R {fmt_hz(f_r)} Hz. "
        f"{noise} Nivel de pico aproximado -18 dBFS. "
        "Uso con audífonos estéreo. No usar al conducir ni en caso de epilepsia o marcapasos."
    )


@dataclass
class RenderSpec:
    beat: float
    carrier: float
    duration: float
    sample_rate: int
    peak_dbfs: float
    fade_s: float
    pink_noise_db: float | None
    seed: int

    @property
    def n_frames(self) -> int:
        frames = int(round(self.duration * self.sample_rate))
        if frames <= 0:
            raise ValueError("La duración debe producir al menos una muestra.")
        return frames

    @property
    def fade_frames(self) -> int:
        fade_n = int(round(self.fade_s * self.sample_rate))
        half = self.n_frames // 2
        return max(0, min(fade_n, half))

    @property
    def frequencies(self) -> tuple[float, float]:
        return channel_frequencies(self.beat, self.carrier)

    @property
    def amp(self) -> float:
        return db_to_amp(self.peak_dbfs)


def iter_stereo_float(spec: RenderSpec, noise_scales: tuple[float, float] | None):
    f_l, f_r = spec.frequencies
    osc_l = PhaseOscillator(f_l, spec.sample_rate)
    osc_r = PhaseOscillator(f_r, spec.sample_rate)
    pink_l = PinkNoise()
    pink_r = PinkNoise()
    rng_l = np.random.default_rng(spec.seed)
    rng_r = np.random.default_rng(spec.seed + 1)
    written = 0
    n_total = spec.n_frames
    while written < n_total:
        n = min(CHUNK_FRAMES, n_total - written)
        left = osc_l.render(n) * spec.amp
        right = osc_r.render(n) * spec.amp
        if noise_scales is not None:
            left = left + noise_scales[0] * pink_l.generate(n, rng_l)
            right = right + noise_scales[1] * pink_r.generate(n, rng_r)
        env = fade_envelope(written, n, n_total, spec.fade_frames)
        left *= env
        right *= env
        yield np.column_stack((left, right))
        written += n


def measure_pink_scales(spec: RenderSpec) -> tuple[tuple[float, float], float]:
    """Escala el ruido rosa para que su RMS por canal coincida con --pink-noise-db.

    Devuelve las escalas y un factor de seguridad global si la suma de picos
    podría recortar. El factor se aplica también al tono.
    """
    assert spec.pink_noise_db is not None
    target_rms = db_to_amp(spec.pink_noise_db)
    pink_l = PinkNoise()
    pink_r = PinkNoise()
    rng_l = np.random.default_rng(spec.seed)
    rng_r = np.random.default_rng(spec.seed + 1)
    sumsq = np.zeros(2, dtype=np.float64)
    peak = np.zeros(2, dtype=np.float64)
    count = 0
    remaining = spec.n_frames
    while remaining > 0:
        n = min(CHUNK_FRAMES, remaining)
        noise_l = pink_l.generate(n, rng_l)
        noise_r = pink_r.generate(n, rng_r)
        sumsq[0] += float(np.dot(noise_l, noise_l))
        sumsq[1] += float(np.dot(noise_r, noise_r))
        peak[0] = max(peak[0], float(np.max(np.abs(noise_l))))
        peak[1] = max(peak[1], float(np.max(np.abs(noise_r))))
        count += n
        remaining -= n
    rms = np.sqrt(sumsq / count)
    if np.any(rms <= 0):
        raise RuntimeError("El generador de ruido rosa produjo RMS nulo.")
    scales = (target_rms / float(rms[0]), target_rms / float(rms[1]))
    noise_peak = max(peak[0] * scales[0], peak[1] * scales[1])
    worst = spec.amp + noise_peak
    safety = 1.0
    if worst > 0.99:
        safety = 0.99 / worst
        print(
            f"Aviso: la mezcla podría recortar; se aplica un factor de seguridad {safety:.6f}.",
            file=sys.stderr,
        )
    return (scales[0] * safety, scales[1] * safety), safety


def require_flac() -> str:
    path = shutil.which("flac")
    if path is None:
        raise SystemExit(
            "No se encontró el codificador `flac`. Instálalo (por ejemplo, `sudo apt install flac`) "
            "y vuelve a ejecutar el script."
        )
    return path


def write_flac(path: Path, spec: RenderSpec, stereo_chunks, tags: dict[str, str]) -> None:
    flac = require_flac()
    path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        flac,
        f"-{FLAC_COMPRESSION_LEVEL}",
        "-e",
        "--force",
        "--silent",
        f"--sample-rate={spec.sample_rate}",
        "--channels=2",
        "--bps=16",
        "--sign=signed",
        "--endian=little",
        f"--tag=TITLE={tags['TITLE']}",
        f"--tag=ARTIST={tags['ARTIST']}",
        f"--tag=ALBUM={tags['ALBUM']}",
        f"--tag=COMMENT={tags['COMMENT']}",
        "-o",
        str(path),
        "-",
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for chunk in stereo_chunks:
            proc.stdin.write(to_int16(chunk).tobytes(order="C"))
    except BrokenPipeError as exc:
        proc.wait()
        raise SystemExit(f"El codificador flac cerró la entrada al escribir {path}.") from exc
    finally:
        proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise SystemExit(f"flac terminó con código {rc} al escribir {path}.")


def write_wav(path: Path, spec: RenderSpec, stereo_chunks, tags: dict[str, str]) -> None:
    import soundfile as sf

    path.parent.mkdir(parents=True, exist_ok=True)
    with sf.SoundFile(
        path,
        mode="w",
        samplerate=spec.sample_rate,
        channels=2,
        subtype="PCM_16",
        format="WAV",
    ) as outfile:
        outfile.title = tags["TITLE"]
        outfile.artist = tags["ARTIST"]
        outfile.album = tags["ALBUM"]
        outfile.comment = tags["COMMENT"]
        for chunk in stereo_chunks:
            outfile.write(to_int16(chunk))


def render_file(
    path: Path,
    spec: RenderSpec,
    fmt: str,
    tags: dict[str, str],
) -> None:
    noise_scales = None
    tone_scale = 1.0
    if spec.pink_noise_db is not None:
        noise_scales, tone_scale = measure_pink_scales(spec)
        if tone_scale != 1.0:
            spec = RenderSpec(
                beat=spec.beat,
                carrier=spec.carrier,
                duration=spec.duration,
                sample_rate=spec.sample_rate,
                peak_dbfs=20.0 * math.log10(spec.amp * tone_scale),
                fade_s=spec.fade_s,
                pink_noise_db=spec.pink_noise_db,
                seed=spec.seed,
            )

    def chunks():
        total = spec.n_frames
        done = 0
        next_report = 0
        for chunk in iter_stereo_float(spec, noise_scales):
            yield chunk
            done += chunk.shape[0]
            if done >= next_report or done == total:
                pct = 100.0 * done / total
                print(f"  {path.name}: {pct:5.1f} %", file=sys.stderr)
                next_report = done + spec.sample_rate * 60

    if fmt == "flac":
        write_flac(path, spec, chunks(), tags)
    elif fmt == "wav":
        write_wav(path, spec, chunks(), tags)
    else:
        raise ValueError(f"Formato no soportado: {fmt}")


def infer_format(path: Path, explicit: str | None) -> str:
    suffix = path.suffix.lower().lstrip(".")
    if explicit is None:
        if suffix not in {"flac", "wav"}:
            raise SystemExit("Indica --format flac|wav o usa una extensión .flac o .wav.")
        return suffix
    if suffix and suffix != explicit:
        raise SystemExit(f"La extensión .{suffix} no coincide con --format {explicit}.")
    return explicit


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Genera tonos binaurales estéreo en float64 con acumulador de fase. "
            "FLAC se codifica sin pérdida a 16 bits."
        )
    )
    parser.add_argument("--beat", type=float, help="Frecuencia de batido en Hz, |f_R - f_L|.")
    parser.add_argument("--carrier", type=float, help="Portadora central en Hz, (f_L + f_R) / 2.")
    parser.add_argument("--duration", type=float, help="Duración en segundos.")
    parser.add_argument("--output", type=Path, help="Archivo de salida .flac o .wav.")
    parser.add_argument("--format", choices=("flac", "wav"), help="Formato de salida. Por defecto se infiere de la extensión.")
    parser.add_argument("--sample-rate", type=int, default=SR_DEFAULT, help="Frecuencia de muestreo. Por defecto 44100.")
    parser.add_argument("--peak-dbfs", type=float, default=PEAK_DBFS_DEFAULT, help="Pico por canal en dBFS. Por defecto -18.")
    parser.add_argument("--fade", type=float, default=FADE_S_DEFAULT, help="Fade-in y fade-out en segundos. Por defecto 10.")
    parser.add_argument(
        "--pink-noise-db",
        type=float,
        default=None,
        help="Nivel RMS del ruido rosa por canal, en dBFS. Si se omite, la señal es pura.",
    )
    parser.add_argument("--seed", type=int, default=12345, help="Semilla del ruido rosa. Por defecto 12345.")
    parser.add_argument("--title", default=None, help="Etiqueta TITLE.")
    parser.add_argument("--artist", default=ARTIST_DEFAULT, help="Etiqueta ARTIST.")
    parser.add_argument("--album", default=ALBUM_DEFAULT, help="Etiqueta ALBUM.")
    parser.add_argument("--comment", default=None, help="Etiqueta COMMENT.")
    parser.add_argument(
        "--tanda-inicial",
        action="store_true",
        help="Genera las cuatro pistas puras de 30 minutos en audios/.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "audios",
        help="Directorio base de --tanda-inicial. Por defecto audios/.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Compara el acumulador vectorial con un bucle muestra a muestra y termina.",
    )
    return parser


def validate_tone(beat: float, carrier: float, duration: float, sample_rate: int, peak_dbfs: float, fade: float) -> None:
    if beat <= 0:
        raise SystemExit("--beat debe ser mayor que 0.")
    if carrier <= beat / 2.0:
        raise SystemExit("La portadora debe ser mayor que la mitad del batido, para que ambas frecuencias sean positivas.")
    if sample_rate <= 0:
        raise SystemExit("--sample-rate debe ser mayor que 0.")
    f_l, f_r = channel_frequencies(beat, carrier)
    nyquist = sample_rate / 2.0
    if f_l >= nyquist or f_r >= nyquist:
        raise SystemExit(
            f"Las frecuencias de canal deben quedar por debajo de Nyquist ({nyquist:g} Hz). "
            f"Se pidió L {f_l:g} Hz y R {f_r:g} Hz."
        )
    if duration <= 0:
        raise SystemExit("--duration debe ser mayor que 0.")
    if peak_dbfs >= 0:
        raise SystemExit("--peak-dbfs debe ser menor que 0 para evitar recorte.")
    if fade < 0:
        raise SystemExit("--fade no puede ser negativo.")


def self_test() -> None:
    sr = 44100
    freq = 246.1
    n = 50000
    amp = db_to_amp(-18.0)
    dphi = float(np.float64(2.0) * np.pi * np.float64(freq) / np.float64(sr))
    phase = 0.0
    reference = np.empty(n, dtype=np.float64)
    for i in range(n):
        reference[i] = math.sin(phase) * amp
        phase += dphi

    osc = PhaseOscillator(freq, sr)
    parts = []
    remaining = n
    while remaining:
        take = min(4096, remaining)
        parts.append(osc.render(take) * amp)
        remaining -= take
    vectorized = np.concatenate(parts)
    err = float(np.max(np.abs(reference - vectorized)))
    print(f"self-test: error máximo frente al bucle por muestra = {err:.3e}")
    if err > 1e-9:
        raise SystemExit("El acumulador vectorial se desvía del bucle por muestra.")
    print("self-test: ok")


def tags_for(args: argparse.Namespace, beat: float, carrier: float) -> dict[str, str]:
    f_l, f_r = channel_frequencies(beat, carrier)
    title = args.title or f"Binaural {fmt_hz(beat)} Hz — portadora {fmt_hz(carrier)} Hz"
    comment = args.comment or default_comment(beat, carrier, f_l, f_r, args.pink_noise_db)
    return {
        "TITLE": title,
        "ARTIST": args.artist,
        "ALBUM": args.album,
        "COMMENT": comment,
    }


def generate_one(args: argparse.Namespace) -> None:
    missing = [name for name in ("beat", "carrier", "duration", "output") if getattr(args, name) is None]
    if missing:
        raise SystemExit("Faltan argumentos: " + ", ".join("--" + name for name in missing))
    validate_tone(args.beat, args.carrier, args.duration, args.sample_rate, args.peak_dbfs, args.fade)
    fmt = infer_format(args.output, args.format)
    spec = RenderSpec(
        beat=args.beat,
        carrier=args.carrier,
        duration=args.duration,
        sample_rate=args.sample_rate,
        peak_dbfs=args.peak_dbfs,
        fade_s=args.fade,
        pink_noise_db=args.pink_noise_db,
        seed=args.seed,
    )
    f_l, f_r = spec.frequencies
    print(
        f"Generando {args.output}: batido {fmt_hz(args.beat)} Hz, "
        f"L {fmt_hz(f_l)} Hz, R {fmt_hz(f_r)} Hz, {spec.n_frames} muestras, {fmt}."
    )
    render_file(args.output, spec, fmt, tags_for(args, args.beat, args.carrier))
    print(f"Listo: {args.output}")


def generate_tanda(args: argparse.Namespace) -> None:
    if args.pink_noise_db is not None:
        raise SystemExit("La tanda inicial es pura: no combines --tanda-inicial con --pink-noise-db.")
    duration = 1800.0
    for preset in TANDA_INICIAL:
        validate_tone(preset.beat, preset.carrier, duration, args.sample_rate, args.peak_dbfs, args.fade)
    for preset in TANDA_INICIAL:
        path = args.output_dir / preset.relpath
        f_l, f_r = channel_frequencies(preset.beat, preset.carrier)
        spec = RenderSpec(
            beat=preset.beat,
            carrier=preset.carrier,
            duration=duration,
            sample_rate=args.sample_rate,
            peak_dbfs=args.peak_dbfs,
            fade_s=args.fade,
            pink_noise_db=None,
            seed=args.seed,
        )
        tags = {
            "TITLE": preset.title,
            "ARTIST": args.artist,
            "ALBUM": args.album,
            "COMMENT": default_comment(preset.beat, preset.carrier, f_l, f_r, None) + f" Uso: {preset.use}.",
        }
        print(
            f"Generando {path}: {preset.band}, batido {fmt_hz(preset.beat)} Hz, "
            f"L {fmt_hz(f_l)} Hz, R {fmt_hz(f_r)} Hz."
        )
        render_file(path, spec, "flac", tags)
        print(f"Listo: {path}")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.tanda_inicial:
        generate_tanda(args)
        return
    generate_one(args)


if __name__ == "__main__":
    main()
