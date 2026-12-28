# GatewayExperience

Librería abierta de tonos binaurales sintetizados, pensada para uso personal. Cada pista es una señal estéreo limpia: un tono puro en el canal izquierdo y otro tono puro en el canal derecho. La diferencia entre ambas frecuencias es el batido binaural, que se percibe al escuchar con audífonos.

Todo el audio de este repositorio se genera de forma local y reproducible con `scripts/generar_binaurales.py`. No incluye grabaciones comerciales, voces guiadas ni material protegido por derechos de autor.

## Contenido

Las cuatro pistas iniciales son señales puras, sin ruido de fondo, de 30 minutos exactos.

| Archivo | Banda | Batido (Hz) | Portadora centro (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/theta/4Hz_theta_portadora200_30min.flac](audios/theta/4Hz_theta_portadora200_30min.flac) | Theta | 4.0 | 200 | 198.0 | 202.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.965 MB (40 965 347 bytes) | Theta profundo: estados profundos, Gateway, MBT |
| [audios/theta/7.8Hz_theta_portadora250_30min.flac](audios/theta/7.8Hz_theta_portadora250_30min.flac) | Theta | 7.8 | 250 | 246.1 | 253.9 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.938 MB (40 937 714 bytes) | Theta alto y resonancia Schumann |
| [audios/alpha/10Hz_alpha_portadora250_30min.flac](audios/alpha/10Hz_alpha_portadora250_30min.flac) | Alpha | 10.0 | 250 | 245.0 | 255.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.819 MB (40 818 638 bytes) | Alpha: calma atenta y transición |
| [audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac](audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac) | Beta bajo | 14.0 | 300 | 293.0 | 307.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.967 MB (40 966 967 bytes) | Beta bajo: foco sostenido para trabajo |

El tamaño se expresa en megabytes decimales (1 MB = 1 000 000 bytes). Cada archivo queda por debajo de 50 MB.

Las frecuencias de canal se calculan así:

- `f_L = portadora - batido / 2`
- `f_R = portadora + batido / 2`

## Notas técnicas de uso

- Los audífonos estéreo son obligatorios. En altavoces los dos canales se mezclan en el aire y el batido binaural no se forma.
- Usar un volumen moderado o bajo. El pico de cada canal está en −18.001 dBFS, por debajo del recorte. Subir el volumen del equipo solo hasta un nivel cómodo.
- No usar estas pistas al conducir ni al operar maquinaria.
- No usar en caso de epilepsia, antecedentes de convulsiones o si se porta un marcapasos. Suspender la escucha ante mareo, zumbido o malestar.
- Estas pistas son una herramienta de audio para uso personal. No son un dispositivo médico y no sustituyen atención profesional.

## Parámetros de síntesis

- Frecuencia de muestreo: 44 100 Hz.
- Profundidad: PCM de 16 bits dentro de FLAC sin pérdida.
- Canales: 2, independientes. No hay mezcla entre izquierdo y derecho.
- Nivel de pico: −18 dBFS por canal, antes de la cuantización a 16 bits. Tras cuantizar, el pico medido es −18.001 dBFS.
- Envolvente: fade-in y fade-out de coseno alzado, de 10 segundos cada uno.
- Oscilador: acumulador de fase en `float64`. En cada muestra, `phase += 2 * pi * f / sr`. El paso es constante, así que la frecuencia no deriva.
- Codificación FLAC: codificador de referencia `flac`, nivel de compresión 8 y búsqueda exhaustiva de modelo (`flac -8 -e`). La búsqueda exhaustiva conserva el nivel 8 y reduce el tamaño por debajo de 50 MB.
- Metadatos Vorbis incrustados: `TITLE`, `ARTIST`, `ALBUM` y `COMMENT`.

## Generar audio

Requisitos:

- Python 3.10 o posterior.
- Codificador de referencia FLAC (`flac` y `metaflac`). En Debian o Ubuntu: `sudo apt install flac`.

Instalación de dependencias de Python:

```bash
python3 -m pip install -r scripts/requirements.txt
```

Regenerar la tanda inicial de cuatro pistas puras de 30 minutos:

```bash
python3 scripts/generar_binaurales.py --tanda-inicial
```

Generar una frecuencia nueva, por ejemplo un batido de 6.3 Hz con portadora de 220 Hz y 10 minutos:

```bash
python3 scripts/generar_binaurales.py \
  --beat 6.3 \
  --carrier 220 \
  --duration 600 \
  --format flac \
  --output audios/theta/6.3Hz_theta_portadora220_10min.flac \
  --title "Theta 6.3 Hz — portadora 220 Hz" \
  --artist "GatewayExperience" \
  --album "Librería binaural sintetizada" \
  --comment "Señal binaural pura. Batido 6.3 Hz, portadora 220 Hz, L 216.85 Hz, R 223.15 Hz."
```

Generar la misma pista en WAV de 16 bits:

```bash
python3 scripts/generar_binaurales.py \
  --beat 10 \
  --carrier 250 \
  --duration 1800 \
  --format wav \
  --output /tmp/10Hz_alpha_portadora250_30min.wav \
  --title "Alpha 10.0 Hz — portadora 250 Hz"
```

Añadir una cama de ruido rosa. `--pink-noise-db` fija el nivel RMS del ruido en cada canal, en dBFS. Si se omite, la señal es pura.

```bash
python3 scripts/generar_binaurales.py \
  --beat 10 \
  --carrier 250 \
  --duration 1800 \
  --format flac \
  --pink-noise-db -36 \
  --seed 12345 \
  --output /tmp/10Hz_alpha_ruido_rosa.flac \
  --title "Alpha 10.0 Hz con ruido rosa" \
  --comment "Tono binaural con cama de ruido rosa a -36 dBFS RMS por canal."
```

Otros argumentos útiles:

- `--sample-rate`: por defecto 44100.
- `--peak-dbfs`: pico del tono por canal. Por defecto −18.
- `--fade`: duración del fade-in y del fade-out, en segundos. Por defecto 10.
- `--self-test`: compara el acumulador de fase con un bucle muestra a muestra.

## Verificación

```bash
python3 scripts/verificar_binaurales.py
```

El verificador comprueba, para cada pista de la tanda: duración de 1800 s, 44 100 Hz, 2 canales, FLAC de 16 bits, tamaño menor que 50 MB, pico sin recorte, etiquetas `TITLE`, `ARTIST`, `ALBUM` y `COMMENT`, y una estimación espectral independiente en el canal L y en el canal R sobre un segmento central de 60 segundos. La tolerancia de frecuencia es 0.05 Hz para `f_L`, `f_R` y `|f_R - f_L|`.

## Fuentes legítimas complementarias

Estas fuentes publican material o herramientas relacionadas. No forman parte de esta librería y pueden tener sus propias licencias o condiciones de uso.

- Consens-us Gateway Hemi-Sync Lab: https://consens-us.nl/hemisync
- SBaGenX: https://github.com/lm7137/SBaGenX
- myNoise, generador binaural: https://mynoise.net/NoiseMachines/binauralBrainwaveGenerator.php
- Tom Campbell, MBT: https://www.my-big-toe.com/shop/mbt-product-overview/
- Monroe Expand: https://info.monroeinstitute.org/get-expand-app
