# GatewayExperience

Librería abierta de tonos binaurales sintetizados, pensada para uso personal. Cada pista es una señal estéreo limpia: uno o varios tonos puros en el canal izquierdo y los tonos correspondientes en el canal derecho. La diferencia entre cada par L/R es el batido binaural, que se percibe al escuchar con audífonos.

Todo el audio de este repositorio se genera de forma local y reproducible con `scripts/generar_binaurales.py`. No incluye grabaciones comerciales, voces guiadas ni material protegido por derechos de autor.

## Contenido

El catálogo reúne 12 pistas puras, sin ruido de fondo, de 30 minutos exactos. Las cuatro primeras corresponden a la tanda 1; las ocho siguientes, a la tanda 2. Dos pistas de theta son multicapa: varias portadoras y batidos suenan a la vez.

El tamaño se expresa en megabytes decimales (1 MB = 1 000 000 bytes). Cada archivo queda por debajo de 50 MB y, por tanto, del límite de 100 MB de GitHub.

Las frecuencias de canal de cada capa se calculan así:

- `f_L = portadora - batido / 2`
- `f_R = portadora + batido / 2`

La notación `C[B]` indica portadora `C` Hz y batido `B` Hz.

### delta/

| Archivo | Batido (Hz) | Portadora (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/delta/2Hz_delta_portadora150_30min.flac](audios/delta/2Hz_delta_portadora150_30min.flac) | 2.0 | 150 | 149.0 | 151.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.966 MB (40 965 898 bytes) | Delta: sueño profundo y reposo |
| [audios/delta/2.5Hz_delta_portadora100_30min.flac](audios/delta/2.5Hz_delta_portadora100_30min.flac) | 2.5 | 100 | 98.75 | 101.25 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.849 MB (40 848 586 bytes) | Delta: sueño profundo y reposo |

### theta/

| Archivo | Capas / batido | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/theta/4Hz_theta_portadora200_30min.flac](audios/theta/4Hz_theta_portadora200_30min.flac) | 4.0 Hz, portadora 200 Hz | 198.0 | 202.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.965 MB (40 965 347 bytes) | Theta profundo: estados profundos, Gateway, MBT |
| [audios/theta/6Hz_theta_portadora200_30min.flac](audios/theta/6Hz_theta_portadora200_30min.flac) | 6.0 Hz, portadora 200 Hz | 197.0 | 203.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.920 MB (40 919 551 bytes) | Theta medio: ensoñación y Gateway |
| [audios/theta/7.8Hz_theta_portadora250_30min.flac](audios/theta/7.8Hz_theta_portadora250_30min.flac) | 7.8 Hz, portadora 250 Hz | 246.1 | 253.9 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.938 MB (40 937 714 bytes) | Theta alto y resonancia Schumann |
| [audios/theta/Focus10_multicapa_30min.flac](audios/theta/Focus10_multicapa_30min.flac) | `50[0.25]`, `100[1.5]`, `200[4.0]`, `250[4.0]`, `300[4.0]` | 49.875, 99.25, 198.0, 248.0, 298.0 | 50.125, 100.75, 202.0, 252.0, 302.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 42.274 MB (42 274 353 bytes) | Focus 10: cuerpo dormido, mente despierta |
| [audios/theta/Focus12_multicapa_30min.flac](audios/theta/Focus12_multicapa_30min.flac) | Lecho Focus 10 más `400[10.0]`, `500[10.0]`, `600[10.0]` | 49.875, 99.25, 198.0, 248.0, 298.0, 395.0, 495.0, 595.0 | 50.125, 100.75, 202.0, 252.0, 302.0, 405.0, 505.0, 605.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 43.905 MB (43 904 759 bytes) | Focus 12: conciencia expandida; lecho Focus 10 más Alpha |

### alpha/

| Archivo | Batido (Hz) | Portadora (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/alpha/8Hz_alpha_portadora200_30min.flac](audios/alpha/8Hz_alpha_portadora200_30min.flac) | 8.0 | 200 | 196.0 | 204.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.417 MB (40 417 118 bytes) | Alpha bajo: calma atenta |
| [audios/alpha/10Hz_alpha_portadora250_30min.flac](audios/alpha/10Hz_alpha_portadora250_30min.flac) | 10.0 | 250 | 245.0 | 255.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.819 MB (40 818 638 bytes) | Alpha: calma atenta y transición |

### beta-bajo/

| Archivo | Batido (Hz) | Portadora (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac](audios/beta-bajo/14Hz_beta-bajo_portadora300_30min.flac) | 14.0 | 300 | 293.0 | 307.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.967 MB (40 966 967 bytes) | Beta bajo: foco sostenido para trabajo |

### beta-medio/

| Archivo | Batido (Hz) | Portadora (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/beta-medio/18Hz_beta-medio_portadora300_30min.flac](audios/beta-medio/18Hz_beta-medio_portadora300_30min.flac) | 18.0 | 300 | 291.0 | 309.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.890 MB (40 889 519 bytes) | Beta medio: alerta y concentración activa |

### gamma/

| Archivo | Batido (Hz) | Portadora (Hz) | Canal L (Hz) | Canal R (Hz) | Duración | Formato | Tamaño | Uso recomendado |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [audios/gamma/40Hz_gamma_portadora300_30min.flac](audios/gamma/40Hz_gamma_portadora300_30min.flac) | 40.0 | 300 | 280.0 | 320.0 | 30:00 | FLAC 16-bit, 44100 Hz, estéreo | 40.392 MB (40 391 527 bytes) | Gamma: procesamiento cognitivo |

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
- Nivel de pico: −18 dBFS por canal, antes de la cuantización a 16 bits. Tras cuantizar, el pico medido es −18.001 dBFS. En pistas multicapa se suman las capas y se normaliza el pico total de L y de R a ese mismo nivel.
- Envolvente: fade-in y fade-out de coseno alzado, de 10 segundos cada uno.
- Oscilador: acumulador de fase en `float64`. En cada muestra, `phase += 2 * pi * f / sr`. El paso es constante, así que la frecuencia no deriva. Cada capa tiene su propio oscilador por canal.
- Validación de Nyquist: en cada capa, `f_L` y `f_R` deben ser mayores que 0 y menores que `sample_rate / 2`.
- Codificación FLAC: codificador de referencia `flac`, nivel de compresión 8 y búsqueda exhaustiva de modelo (`flac -8 -e`).
- Metadatos Vorbis incrustados: `TITLE`, `ARTIST`, `ALBUM` y `COMMENT`. En pistas multicapa, `COMMENT` detalla cada capa y las frecuencias exactas de L y R.

## Generar audio

Requisitos:

- Python 3.10 o posterior.
- Codificador de referencia FLAC (`flac` y `metaflac`). En Debian o Ubuntu: `sudo apt install flac`.

Instalación de dependencias de Python:

```bash
python3 -m pip install -r scripts/requirements.txt
```

Regenerar la tanda 1 (cuatro pistas puras de 30 minutos):

```bash
python3 scripts/generar_binaurales.py --tanda-inicial
```

Regenerar la tanda 2 (ocho pistas puras de 30 minutos, incluidas las dos multicapa):

```bash
python3 scripts/generar_binaurales.py --tanda-2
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

Generar una pista multicapa. `--layer` se puede repetir. Se aceptan las notaciones `portadora:batido` y `portadora[batido]`. `C[B]` genera `L = C - B/2` y `R = C + B/2`. No combinar `--layer` con `--beat` ni `--carrier`.

```bash
python3 scripts/generar_binaurales.py \
  --layer 50[0.25] \
  --layer 100[1.5] \
  --layer 200[4.0] \
  --layer 250[4.0] \
  --layer 300[4.0] \
  --duration 1800 \
  --format flac \
  --output audios/theta/Focus10_multicapa_30min.flac \
  --title "Focus 10 — multicapa"
```

La misma tanda Focus 10 con notación de dos puntos:

```bash
python3 scripts/generar_binaurales.py \
  --layer 50:0.25 \
  --layer 100:1.5 \
  --layer 200:4.0 \
  --layer 250:4.0 \
  --layer 300:4.0 \
  --duration 1800 \
  --format flac \
  --output /tmp/Focus10_multicapa_30min.flac
```

Generar la misma pista de una capa en WAV de 16 bits:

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

Las variantes con ruido rosa de 30 minutos superan los 100 MB incluso en FLAC, porque el ruido casi no se comprime. Esas pistas conviene publicarlas en GitHub Releases o mediante Git LFS, no como archivos sueltos en el repositorio.

Otros argumentos útiles:

- `--sample-rate`: por defecto 44100.
- `--peak-dbfs`: pico del tono por canal. Por defecto −18.
- `--fade`: duración del fade-in y del fade-out, en segundos. Por defecto 10.
- `--self-test`: compara el acumulador de fase con un bucle muestra a muestra.

## Verificación

```bash
python3 scripts/verificar_binaurales.py
```

El verificador comprueba los 12 archivos del catálogo: duración de 1800 s, 44 100 Hz, 2 canales, FLAC de 16 bits, tamaño por debajo de 60 MB y del límite de 100 MB de GitHub, pico sin recorte medido en `int32`, etiquetas `TITLE`, `ARTIST`, `ALBUM` y `COMMENT`, y una estimación espectral independiente en el canal L y en el canal R sobre un segmento central de 60 segundos. La tolerancia de frecuencia es 0.05 Hz. En las pistas de una capa se contrastan `f_L`, `f_R` y `|f_R - f_L|`. En las pistas multicapa se localiza cada pico esperado de cada capa, por FFT independiente en L y en R.

## Fuentes legítimas complementarias

Estas fuentes publican material o herramientas relacionadas. No forman parte de esta librería y pueden tener sus propias licencias o condiciones de uso.

- Consens-us Gateway Hemi-Sync Lab: https://consens-us.nl/hemisync
- SBaGenX: https://github.com/lm7137/SBaGenX
- myNoise, generador binaural: https://mynoise.net/NoiseMachines/binauralBrainwaveGenerator.php
- Tom Campbell, MBT: https://www.my-big-toe.com/shop/mbt-product-overview/
- Monroe Expand: https://info.monroeinstitute.org/get-expand-app
