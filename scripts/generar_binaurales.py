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

Una pista puede llevar una sola capa (--beat y --carrier) o varias capas
simultáneas (--layer, repetible). La notación C[B] o C:B define una capa
con portadora C y batido B: L = C - B/2, R = C + B/2. En modo multicapa
las capas se suman con igual amplitud y la mezcla se normaliza para que
el pico total de L y de R quede en el nivel pedido (por defecto -18 dBFS).

El PCM de 16 bits se codifica en FLAC sin pérdida con el codificador de
referencia `flac`, nivel de compresión 8 y búsqueda exhaustiva de modelo
(`-8 -e`). La búsqueda exhaustiva mantiene el nivel 8 y deja cada pista
pura de 30 minutos por debajo del límite de 100 MB de GitHub.
"""

from __future__ import annotations

import argparse
import math
import re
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

LAYER_COLON = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*:\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*$"
)
LAYER_BRACKET = re.compile(
    r"^\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*\[\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))\s*\]\s*$"
)


@dataclass(frozen=True)
class Layer:
    carrier: float
    beat: float

    @property
    def frequencies(self) -> tuple[float, float]:
        return channel_frequencies(self.beat, self.carrier)

    def notation(self) -> str:
        return f"{fmt_hz(self.carrier)}[{fmt_hz(self.beat)}]"


@dataclass(frozen=True)
class Preset:
    beat: float
    carrier: float
    relpath: str
    band: str
    title: str
    use: str

    @property
    def layers(self) -> tuple[Layer, ...]:
        return (Layer(self.carrier, self.beat),)


@dataclass(frozen=True)
class MultiPreset:
    layers: tuple[Layer, ...]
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

FOCUS10_LAYERS = (
    Layer(50.0, 0.25),
    Layer(100.0, 1.5),
    Layer(200.0, 4.0),
    Layer(250.0, 4.0),
    Layer(300.0, 4.0),
)

FOCUS12_LAYERS = FOCUS10_LAYERS + (
    Layer(400.0, 10.0),
    Layer(500.0, 10.0),
    Layer(600.0, 10.0),
)

TANDA_2 = (
    Preset(
        beat=2.0,
        carrier=150.0,
        relpath="delta/2Hz_delta_portadora150_30min.flac",
        band="Delta",
        title="Delta 2.0 Hz — portadora 150 Hz",
        use="Delta (sueño profundo / reposo)",
    ),
    Preset(
        beat=2.5,
        carrier=100.0,
        relpath="delta/2.5Hz_delta_portadora100_30min.flac",
        band="Delta",
        title="Delta 2.5 Hz — portadora 100 Hz",
        use="Delta (sueño profundo / reposo)",
    ),
    Preset(
        beat=6.0,
        carrier=200.0,
        relpath="theta/6Hz_theta_portadora200_30min.flac",
        band="Theta",
        title="Theta 6.0 Hz — portadora 200 Hz",
        use="Theta medio (ensoñación / Gateway)",
    ),
    MultiPreset(
        layers=FOCUS10_LAYERS,
        relpath="theta/Focus10_multicapa_30min.flac",
        band="Theta",
        title="Focus 10 — multicapa",
        use="Focus 10 (cuerpo dormido, mente despierta)",
    ),
    MultiPreset(
        layers=FOCUS12_LAYERS,
        relpath="theta/Focus12_multicapa_30min.flac",
        band="Theta",
        title="Focus 12 — multicapa",
        use="Focus 12 (conciencia expandida; lecho Focus 10 más Alpha)",
    ),
    Preset(
        beat=8.0,
        carrier=200.0,
        relpath="alpha/8Hz_alpha_portadora200_30min.flac",
        band="Alpha",
        title="Alpha 8.0 Hz — portadora 200 Hz",
        use="Alpha bajo (calma atenta)",
    ),
    Preset(
        beat=18.0,
        carrier=300.0,
        relpath="beta-medio/18Hz_beta-medio_portadora300_30min.flac",
        band="Beta medio",
        title="Beta medio 18.0 Hz — portadora 300 Hz",
        use="Beta medio (alerta y concentración activa)",
    ),
    Preset(
        beat=40.0,
        carrier=300.0,
        relpath="gamma/40Hz_gamma_portadora300_30min.flac",
        band="Gamma",
        title="Gamma 40.0 Hz — portadora 300 Hz",
        use="Gamma (procesamiento cognitivo)",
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


def parse_layer(text: str) -> Layer:
    match = LAYER_BRACKET.fullmatch(text) or LAYER_COLON.fullmatch(text)
    if match is None:
        raise argparse.ArgumentTypeError(
            f"Capa inválida {text!r}. Usa portadora:batido o portadora[batido], "
            "por ejemplo 200:4.0 o 50[0.25]."
        )
    carrier = float(match.group(1))
    beat = float(match.group(2))
    return Layer(carrier, beat)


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


def default_comment_single(
    beat: float, carrier: float, f_l: float, f_r: float, pink_db: float | None
) -> str:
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


def default_comment_layers(layers: tuple[Layer, ...], pink_db: float | None) -> str:
    if len(layers) == 1:
        layer = layers[0]
        f_l, f_r = layer.frequencies
        return default_comment_single(layer.beat, layer.carrier, f_l, f_r, pink_db)
    noise = (
        "Sin ruido de fondo."
        if pink_db is None
        else f"Cama de ruido rosa a {pink_db:.1f} dBFS RMS por canal."
    )
    parts = []
    for layer in layers:
        f_l, f_r = layer.frequencies
        parts.append(
            f"{layer.notation()} L {fmt_hz(f_l)} Hz R {fmt_hz(f_r)} Hz"
        )
    joined = "; ".join(parts)
    return (
        f"Señal binaural multicapa sintetizada. {len(layers)} capas simultáneas: {joined}. "
        f"{noise} Nivel de pico aproximado -18 dBFS. "
        "Uso con audífonos estéreo. No usar al conducir ni en caso de epilepsia o marcapasos."
    )


# Compatibilidad con el nombre anterior usado por la tanda inicial.
def default_comment(beat: float, carrier: float, f_l: float, f_r: float, pink_db: float | None) -> str:
    return default_comment_single(beat, carrier, f_l, f_r, pink_db)


@dataclass
class RenderSpec:
    layers: tuple[Layer, ...]
    duration: float
    sample_rate: int
    peak_dbfs: float
    fade_s: float
    pink_noise_db: float | None
    seed: int
    tone_amp: float | None = None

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
    def is_multilayer(self) -> bool:
        return len(self.layers) > 1

    @property
    def beat(self) -> float:
        return self.layers[0].beat

    @property
    def carrier(self) -> float:
        return self.layers[0].carrier

    @property
    def frequencies(self) -> tuple[float, float]:
        return self.layers[0].frequencies

    @property
    def amp(self) -> float:
        if self.tone_amp is not None:
            return self.tone_amp
        return db_to_amp(self.peak_dbfs)


def make_spec(
    layers: tuple[Layer, ...],
    duration: float,
    sample_rate: int,
    peak_dbfs: float,
    fade_s: float,
    pink_noise_db: float | None,
    seed: int,
    tone_amp: float | None = None,
) -> RenderSpec:
    if not layers:
        raise ValueError("Hace falta al menos una capa binaural.")
    return RenderSpec(
        layers=layers,
        duration=duration,
        sample_rate=sample_rate,
        peak_dbfs=peak_dbfs,
        fade_s=fade_s,
        pink_noise_db=pink_noise_db,
        seed=seed,
        tone_amp=tone_amp,
    )


def iter_stereo_float(spec: RenderSpec, noise_scales: tuple[float, float] | None):
    osc_l = [PhaseOscillator(layer.frequencies[0], spec.sample_rate) for layer in spec.layers]
    osc_r = [PhaseOscillator(layer.frequencies[1], spec.sample_rate) for layer in spec.layers]
    pink_l = PinkNoise()
    pink_r = PinkNoise()
    rng_l = np.random.default_rng(spec.seed)
    rng_r = np.random.default_rng(spec.seed + 1)
    written = 0
    n_total = spec.n_frames
    amp = spec.amp
    while written < n_total:
        n = min(CHUNK_FRAMES, n_total - written)
        if len(osc_l) == 1:
            left = osc_l[0].render(n) * amp
            right = osc_r[0].render(n) * amp
        else:
            left = np.zeros(n, dtype=np.float64)
            right = np.zeros(n, dtype=np.float64)
            for ol, orr in zip(osc_l, osc_r):
                left += ol.render(n)
                right += orr.render(n)
            left *= amp
            right *= amp
        if noise_scales is not None:
            left = left + noise_scales[0] * pink_l.generate(n, rng_l)
            right = right + noise_scales[1] * pink_r.generate(n, rng_r)
        env = fade_envelope(written, n, n_total, spec.fade_frames)
        left *= env
        right *= env
        yield np.column_stack((left, right))
        written += n


def measure_tone_peak(spec: RenderSpec) -> float:
    """Pico absoluto de la suma de capas, con fade, sin ruido."""
    probe = make_spec(
        spec.layers,
        spec.duration,
        spec.sample_rate,
        spec.peak_dbfs,
        spec.fade_s,
        None,
        spec.seed,
        tone_amp=1.0,
    )
    peak = 0.0
    for chunk in iter_stereo_float(probe, None):
        peak = max(peak, float(np.max(np.abs(chunk))))
    if peak <= 0.0:
        raise RuntimeError("La suma de capas produjo un pico nulo.")
    return peak


def normalize_multilayer_amp(spec: RenderSpec) -> RenderSpec:
    peak = measure_tone_peak(spec)
    target = db_to_amp(spec.peak_dbfs)
    scale = target / peak
    print(
        f"  normalización multicapa: pico unitario {peak:.6f}, "
        f"escala {scale:.8f} para pico {spec.peak_dbfs:.1f} dBFS.",
        file=sys.stderr,
    )
    return make_spec(
        spec.layers,
        spec.duration,
        spec.sample_rate,
        spec.peak_dbfs,
        spec.fade_s,
        spec.pink_noise_db,
        spec.seed,
        tone_amp=scale,
    )


def tone_mix_peak(spec: RenderSpec) -> float:
    """Pico de la mezcla de tonos, sin ruido.

    En una sola capa coincide con la amplitud del oscilador. En multicapa
    `spec.amp` es la amplitud de cada capa; el pico útil es el de la suma.
    """
    if not spec.is_multilayer:
        return spec.amp
    return measure_tone_peak(spec) * spec.amp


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
    worst = tone_mix_peak(spec) + noise_peak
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
    if spec.is_multilayer and spec.tone_amp is None:
        spec = normalize_multilayer_amp(spec)

    noise_scales = None
    tone_scale = 1.0
    if spec.pink_noise_db is not None:
        noise_scales, tone_scale = measure_pink_scales(spec)
        if tone_scale != 1.0:
            new_tone_peak = tone_mix_peak(spec) * tone_scale
            spec = make_spec(
                spec.layers,
                spec.duration,
                spec.sample_rate,
                20.0 * math.log10(new_tone_peak),
                spec.fade_s,
                spec.pink_noise_db,
                spec.seed,
                tone_amp=spec.amp * tone_scale,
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
            "FLAC se codifica sin pérdida a 16 bits. Admite una capa (--beat/--carrier) "
            "o varias capas simultáneas (--layer)."
        )
    )
    parser.add_argument("--beat", type=float, help="Frecuencia de batido en Hz, |f_R - f_L|.")
    parser.add_argument("--carrier", type=float, help="Portadora central en Hz, (f_L + f_R) / 2.")
    parser.add_argument(
        "--layer",
        action="append",
        type=parse_layer,
        default=None,
        metavar="PORTADORA:BATIDO",
        help=(
            "Capa binaural repetible. Formatos: 200:4.0 o 50[0.25]. "
            "C[B] genera L = C - B/2 y R = C + B/2. No combinar con --beat/--carrier."
        ),
    )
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
        help="Genera las cuatro pistas puras de 30 minutos de la tanda 1 en audios/.",
    )
    parser.add_argument(
        "--tanda-2",
        action="store_true",
        help="Genera las ocho pistas puras de 30 minutos de la tanda 2 en audios/.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "audios",
        help="Directorio base de --tanda-inicial y --tanda-2. Por defecto audios/.",
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="Compara el acumulador vectorial con un bucle muestra a muestra y termina.",
    )
    return parser


def validate_layer(layer: Layer, sample_rate: int) -> None:
    if layer.beat <= 0:
        raise SystemExit("El batido de cada capa debe ser mayor que 0.")
    if layer.carrier <= layer.beat / 2.0:
        raise SystemExit(
            "La portadora de cada capa debe ser mayor que la mitad del batido, "
            "para que ambas frecuencias sean positivas."
        )
    f_l, f_r = layer.frequencies
    nyquist = sample_rate / 2.0
    if f_l <= 0.0 or f_r <= 0.0:
        raise SystemExit(
            f"Las frecuencias de canal deben ser positivas. "
            f"Capa {layer.notation()}: L {f_l:g} Hz, R {f_r:g} Hz."
        )
    if f_l >= nyquist or f_r >= nyquist:
        raise SystemExit(
            f"Las frecuencias de canal deben quedar por debajo de Nyquist ({nyquist:g} Hz). "
            f"Capa {layer.notation()}: L {f_l:g} Hz, R {f_r:g} Hz."
        )


def validate_tone(beat: float, carrier: float, duration: float, sample_rate: int, peak_dbfs: float, fade: float) -> None:
    if sample_rate <= 0:
        raise SystemExit("--sample-rate debe ser mayor que 0.")
    validate_layer(Layer(carrier, beat), sample_rate)
    if duration <= 0:
        raise SystemExit("--duration debe ser mayor que 0.")
    if peak_dbfs >= 0:
        raise SystemExit("--peak-dbfs debe ser menor que 0 para evitar recorte.")
    if fade < 0:
        raise SystemExit("--fade no puede ser negativo.")


def validate_layers(
    layers: tuple[Layer, ...],
    duration: float,
    sample_rate: int,
    peak_dbfs: float,
    fade: float,
) -> None:
    if sample_rate <= 0:
        raise SystemExit("--sample-rate debe ser mayor que 0.")
    if not layers:
        raise SystemExit("Hace falta al menos una capa.")
    for layer in layers:
        validate_layer(layer, sample_rate)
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

    parsed = parse_layer("50[0.25]")
    if parsed.carrier != 50.0 or parsed.beat != 0.25:
        raise SystemExit("El parseo de 50[0.25] falló.")
    parsed = parse_layer("200:4.0")
    if parsed.carrier != 200.0 or parsed.beat != 4.0:
        raise SystemExit("El parseo de 200:4.0 falló.")
    f_l, f_r = channel_frequencies(0.25, 50.0)
    if abs(f_l - 49.875) > 1e-12 or abs(f_r - 50.125) > 1e-12:
        raise SystemExit("El cálculo L/R de 50[0.25] falló.")
    print("self-test: ok")


def tags_for_layers(args: argparse.Namespace, layers: tuple[Layer, ...]) -> dict[str, str]:
    if len(layers) == 1:
        layer = layers[0]
        title = args.title or f"Binaural {fmt_hz(layer.beat)} Hz — portadora {fmt_hz(layer.carrier)} Hz"
    else:
        notation = ", ".join(layer.notation() for layer in layers)
        title = args.title or f"Binaural multicapa — {notation}"
    comment = args.comment or default_comment_layers(layers, args.pink_noise_db)
    return {
        "TITLE": title,
        "ARTIST": args.artist,
        "ALBUM": args.album,
        "COMMENT": comment,
    }


def tags_for(args: argparse.Namespace, beat: float, carrier: float) -> dict[str, str]:
    return tags_for_layers(args, (Layer(carrier, beat),))


def resolve_layers(args: argparse.Namespace) -> tuple[Layer, ...]:
    if args.layer:
        if args.beat is not None or args.carrier is not None:
            raise SystemExit("No combines --layer con --beat/--carrier.")
        return tuple(args.layer)
    missing = [name for name in ("beat", "carrier") if getattr(args, name) is None]
    if missing:
        raise SystemExit(
            "Faltan argumentos: indica --beat y --carrier, o una o más capas con --layer."
        )
    return (Layer(args.carrier, args.beat),)


def generate_one(args: argparse.Namespace) -> None:
    missing = [name for name in ("duration", "output") if getattr(args, name) is None]
    if missing:
        raise SystemExit("Faltan argumentos: " + ", ".join("--" + name for name in missing))
    layers = resolve_layers(args)
    validate_layers(layers, args.duration, args.sample_rate, args.peak_dbfs, args.fade)
    fmt = infer_format(args.output, args.format)
    spec = make_spec(
        layers,
        args.duration,
        args.sample_rate,
        args.peak_dbfs,
        args.fade,
        args.pink_noise_db,
        args.seed,
    )
    if len(layers) == 1:
        f_l, f_r = layers[0].frequencies
        print(
            f"Generando {args.output}: batido {fmt_hz(layers[0].beat)} Hz, "
            f"L {fmt_hz(f_l)} Hz, R {fmt_hz(f_r)} Hz, {spec.n_frames} muestras, {fmt}."
        )
    else:
        desc = ", ".join(layer.notation() for layer in layers)
        print(
            f"Generando {args.output}: {len(layers)} capas ({desc}), "
            f"{spec.n_frames} muestras, {fmt}."
        )
    render_file(args.output, spec, fmt, tags_for_layers(args, layers))
    print(f"Listo: {args.output}")


def preset_layers(preset: Preset | MultiPreset) -> tuple[Layer, ...]:
    return preset.layers


def generate_presets(args: argparse.Namespace, presets: tuple, tanda_name: str) -> None:
    if args.pink_noise_db is not None:
        raise SystemExit(f"La {tanda_name} es pura: no combines esa opción con --pink-noise-db.")
    duration = 1800.0
    for preset in presets:
        validate_layers(preset_layers(preset), duration, args.sample_rate, args.peak_dbfs, args.fade)
    for preset in presets:
        path = args.output_dir / preset.relpath
        layers = preset_layers(preset)
        spec = make_spec(
            layers,
            duration,
            args.sample_rate,
            args.peak_dbfs,
            args.fade,
            None,
            args.seed,
        )
        comment = default_comment_layers(layers, None) + f" Uso: {preset.use}."
        tags = {
            "TITLE": preset.title,
            "ARTIST": args.artist,
            "ALBUM": args.album,
            "COMMENT": comment,
        }
        if len(layers) == 1:
            f_l, f_r = layers[0].frequencies
            print(
                f"Generando {path}: {preset.band}, batido {fmt_hz(layers[0].beat)} Hz, "
                f"L {fmt_hz(f_l)} Hz, R {fmt_hz(f_r)} Hz."
            )
        else:
            desc = ", ".join(layer.notation() for layer in layers)
            print(f"Generando {path}: {preset.band}, {len(layers)} capas ({desc}).")
        render_file(path, spec, "flac", tags)
        print(f"Listo: {path}")


def generate_tanda(args: argparse.Namespace) -> None:
    generate_presets(args, TANDA_INICIAL, "tanda inicial")


def generate_tanda_2(args: argparse.Namespace) -> None:
    generate_presets(args, TANDA_2, "tanda 2")


def main(argv: list[str] | None = None) -> None:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.self_test:
        self_test()
        return
    if args.tanda_inicial and args.tanda_2:
        raise SystemExit("Elige solo una tanda: --tanda-inicial o --tanda-2.")
    if args.tanda_inicial:
        generate_tanda(args)
        return
    if args.tanda_2:
        generate_tanda_2(args)
        return
    generate_one(args)


if __name__ == "__main__":
    main()
