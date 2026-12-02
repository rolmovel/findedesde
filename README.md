# Recomendador de escapadas de fin de semana

Busca vuelos baratos de viernes a lunes desde **cualquier aeropuerto de España**
(Ryanair y Vueling), los puntúa contra su precio habitual y genera el **kit de
publicación**: la pieza para Telegram y todo el contenido soporte para Instagram
(post, story, fotogramas de reel, pie, hashtags, respuesta de DM y página puente
con los enlaces).

No es un agregador: es una cadena de montaje que convierte tarifas en contenido
listo para publicar y en clics que sí pagan.

## El embudo

```
vuelo barato  →  qué hacer en el destino  →  página puente  →  Booking
   el gancho        la razón para guardarlo      enlace en bio      comisión
```

El reel son tarjetas de texto: el gancho abre, la oferta se enseña en la
segunda escena y el cierre lleva a la bio. Las actividades son lo que hace
que el post se guarde y se comparta; en la página puente llevan una foto
pequeña del lugar de interés. Booking es el destino de monetización previsto;
la comisión y atribución concreta quedan pendientes de aprobación y validación
de la cuenta.

Solo hay una plataforma de hotel activa. Menos botones, menos dudas, y toda la
atribución en un único sitio.

## Fotos del lugar de interés

Cada actividad de la sección "qué hacer" de la página puente intenta llevar
una foto pequeña del lugar, descargada en `landing/fotos/` con sus créditos
en `landing/CREDITOS_FOTOS.txt` (también van impresos bajo la lista):

- **Unsplash** (`UNSPLASH_ACCESS_KEY`, recomendada): calidad editorial.
  Uso libre, pero su API exige crédito con enlace.
  Clave gratis creando una app en unsplash.com/developers.
- **Pexels** (`PEXELS_API_KEY` en `.env` o `pexels_key` en `config.json`):
  uso libre, sin atribución obligatoria. Clave gratis en pexels.com/api.
- **Wikimedia Commons** (sin clave, fallback): solo CC BY, CC BY-SA, CC0 y
  dominio público — se descartan NC y ND. Crédito obligatorio, ya incluido
  en la página.

El dossier puede llevar `"foto"` por actividad con el término de búsqueda
(en inglés rinde mejor); si no, se busca "título + ciudad". Es mejor
esfuerzo: si una actividad no encuentra foto usable, sale sin imagen.
Para revisar qué se descargaría sin generar el kit:
`python -m viajes fotos --id BRS` o `--consulta "…"`.
`--sin-fotos` en `kit`/`todo`/`publish`/`pagina`/`preparar` se salta la
descarga de miniaturas.

## Arranque

```powershell
python -m viajes scan          # barre los próximos 8 findes desde toda España
python -m viajes kit --demo    # genera un kit con la oferta de ejemplo
python -m viajes kit           # kit de la mejor oferta encontrada
python -m viajes publish       # kit + envío a Telegram (o previsualización)
```

Sin configuración adicional funciona en modo prueba: no publica nada, solo escribe
los ficheros en `out/`.

El proceso de publicación día a día está en [GUIA_DIARIA.md](GUIA_DIARIA.md).

## Comandos

| Comando | Qué hace |
|---|---|
| `scan` | Consulta las aerolíneas activas por cada origen, calcula la línea base por ruta, puntúa y guarda `out/ofertas.json` |
| `kit` | Genera imágenes, textos y página puente para las N mejores ofertas |
| `pagina` | Monta el sitio publicable en `docs/`: portada con la última oferta y archivo |
| `destinos` | Lista, valida o crea los dossieres de actividades por destino |
| `fotos` | Descarga y lista las fotos usables de un destino, con créditos |
| `publish` | Genera el kit de la mejor oferta y lo envía al canal de Telegram |
| `todo` | Escanea si hace falta y deja los kits listos |

Opciones útiles: `--cantidad 3`, `--id RAK`, `--gancho comparativa`, `--demo`,
`--sin-fotos`.

## Automatización diaria

```powershell
python -m viajes preparar --demo  # prueba local aislada (NO publicar)
python -m viajes preparar         # tarifas actuales, elige oferta, genera carpeta y docs/
```

La carpeta final de cada oferta queda en `out/YYYY-MM-DD/DESTINO-FECHA/` e incluye
`reel.mp4` vertical, portada, pie/hashtags, post, actividades y landing. Se publica
una oferta de lunes a viernes: el sitio `docs/` mantiene URL de portada estable y
una página por oferta; el índice enseña solo los últimos 7 días y las páginas
antiguas muestran caducidad.

La automatización **no sube a Instagram ni hace `git push`**. Después de revisar
el precio, actualiza el Pages así:

```powershell
python -m viajes pagina --cantidad 10
git add docs
git commit -m "actualiza ofertas"
git push
```

Configura GitHub Pages una vez: Settings → Pages → branch `main` → `/docs`. Luego
la bio conserva una única URL.

## El kit que genera

```
out/2026-12-01/BRS-2026-12-11/
├── feed.jpg           1080x1350  post de feed
├── story.jpg          1080x1920  story
├── telegram.jpg       1080x1920  imagen del canal
├── actividades.jpg    1080x1350  qué hacer en el destino
├── landing/           página puente: index.html + feed.jpg + fotos/
├── reel/
│   ├── 01_hook.jpg    gancho a pantalla completa
│   ├── 02_oferta.jpg  la ficha con el precio
│   ├── 03_actividades.jpg
│   └── 04_cta.jpg     cierre con la llamada a la acción
├── caption.txt        pie de Instagram
├── hashtags.txt       primer comentario
├── dm.txt             respuesta lista para pegar en el DM
├── telegram.txt       texto del canal en HTML
├── actividades.txt    ficha de actividades en texto
├── destino.json       dossier aplicado
├── afiliados.txt      todos los enlaces, con aviso de los que no tienen id
├── ganchos.json       las variantes de gancho
├── ficha.txt          datos en crudo para revisar
├── enlace.txt         el enlace del vuelo
└── PUBLICAR.md        instrucciones y checklist
```

**El reel se genera automáticamente** como `reel.mp4` (1080×1920, H.264, 30 fps,
~10 s, sin audio) usando ffmpeg. Sube ese MP4 a Instagram, elige `portada_reel.jpg`
como miniatura y añade la música dentro de Instagram para usar su biblioteca licenciada.

## La página puente

Instagram no permite enlaces en el pie, así que cada oferta genera un
`landing/index.html` autónomo: el precio grande, el botón del vuelo y los botones
de hotel con las fechas aplicadas, más el aviso de afiliado.

```powershell
# la forma más rápida de publicarla
# arrastra la carpeta landing/ a netlify.com/drop y copia la URL a la bio
```

Una oferta, una carpeta, un enlace en bio.

## El sitio publicado y el enlace de la bio

```powershell
python -m viajes pagina --cantidad 3
```

Monta `docs/` con la oferta más reciente en la portada y las anteriores en
`docs/ofertas/<id>/`. Sirve directamente como GitHub Pages:

1. Settings → Pages → rama `main`, carpeta `/docs`.
2. La URL es fija (`https://usuario.github.io/recomendadorviajes/`) y no cambia
   nunca, así que la bio se configura una sola vez.
3. Cada día: `pagina`, `git add docs`, `commit`, `push`. Nada más.

Esto es importante: si arrastras la carpeta a Netlify Drop cada día, obtienes una
URL nueva cada vez y el enlace de la bio muere. Netlify Drop vale la primera vez;
las siguientes actualizaciones van desde el panel de ese mismo sitio.

## Dossieres de destino

El contenido de actividades es un activo, no una tarea diaria. Cada destino se
escribe una vez en `data/destinos/<IATA>.json` y se reutiliza siempre:

```powershell
python -m viajes destinos --crear OPO
python -m viajes destinos
```

Sin dossier válido (5 actividades con título y gancho) la oferta se publica igual,
pero sin la capa de contenido. Con unas 40 rutas cubiertas, el trabajo editorial
se termina para siempre.

Regla de oro: **nada de precios exactos**. Se marca `gratis`, `ticket` o `pago`, y
los avisos que nadie pone (moneda, enchufe, distancia al aeropuerto).

## Configuración

`config.json`:

| Campo | Para qué |
|---|---|
| `origenes` | `""` usa solo `origen`; `"ES"` barre todos los aeropuertos de España que cubran las aerolíneas activas; `["MAD","BCN",...]` lista explícita |
| `aerolineas` | `["ryanair","vueling"]`. Vueling requiere `curl-cffi` (`requirements.txt`) |
| `origenes_vueling` | Subconjunto opcional donde buscar Vueling (`"ES"` o lista). Es la fuente lenta: toda España son ~1.500 llamadas la primera pasada del día |
| `origen` / `origen_nombre` | Aeropuerto y ciudad de salida cuando `origenes` está vacío |
| `pagina_claim` / `pagina_titulo` | Titular y h1 de la portada del sitio (opcional) |
| `semanas` | Cuántos findes mirar hacia delante |
| `presupuesto_max` | Techo de ida y vuelta por persona |
| `descuento_min` | Descuento mínimo frente a la línea base para considerarlo oferta |
| `hora_vuelta_min` | Antes de esta hora, penaliza (madrugones) |
| `handle` / `cta` | Firma y llamada a la acción |
| `dry_run` | `true` no publica, solo previsualiza |

### Afiliados (solo Booking)

Cada plataforma es una plantilla con marcadores. Pega el identificador que te dé
tu panel; si quieres cambiar el formato del enlace, cambia la plantilla.

```json
"subid_prefijo": "ig-",
"afiliados": {
  "vuelos":  { "id": "", "plantilla": "", "activo": true },
  "booking": { "id": "TU_AID", "activo": true }
}
```

Con `afiliados` configurado, **solo se usan las plataformas declaradas**: si algún
día quieres añadir otra, la añades aquí y aparece sola.

Marcadores disponibles: `{destino}`, `{entrada}`, `{salida}`, `{noches}`,
`{adultos}`, `{id}`, `{subid}` y, solo en `vuelos`, `{origen}` e `{iata}`.

**El `subid` sirve para identificar la oferta**, pero solo se atribuye si el
programa/red admite ese parámetro y lo mapea correctamente. Se genera por oferta
(`ig-mad-brs-1211`); confirma en el panel o con soporte cuál es el parámetro real.
No se da por hecho que Booking acepte `label` como tracking de afiliado.

### Afiliación de Booking: pendiente de validar

La configuración actual **no tiene un identificador de Booking cargado**. El
alta, la disponibilidad del programa y el formato de enlaces dependen de la cuenta
y del panel de afiliado que te apruebe. No asumas que un `aid`, `label` o URL
directa atribuye comisión.

Cuando tengas acceso:

1. Copia el enlace profundo/deep link que genera tu panel para Booking.
2. Configura la plantilla respetando exactamente el formato oficial que te dé la red.
3. Haz una prueba y verifica el identificador de seguimiento en el panel antes de promocionar.

`afiliados.txt` y la página puente avisan si falta identificador. El enlace sin
identificador sirve para previsualizar la búsqueda, pero no lo trates como
monetizado. No se garantiza comisión hasta que el seguimiento quede validado.

Las credenciales de Telegram van por entorno, nunca en el fichero:

```powershell
$env:TELEGRAM_BOT_TOKEN = "123:ABC..."
$env:TELEGRAM_CHAT_ID   = "@tu_canal"
$env:VIAJES_DRY_RUN     = "0"
```

## Telegram en 5 minutos

1. Habla con `@BotFather`, `/newbot`, copia el token.
2. Crea el canal, añade el bot como administrador.
3. `TELEGRAM_CHAT_ID` es `@nombre_del_canal` (o el id numérico).
4. `python -m viajes publish` con `VIAJES_DRY_RUN=0`.

## Publicar solo

```powershell
schtasks /Create /SC WEEKLY /D MON,TUE,WED,THU,FRI /ST 07:30 /TN "Escapas" ^
  /TR "powershell -ExecutionPolicy Bypass -File %CD%\scripts\nightly.ps1" /F
```

El script hace `scan` y `publish`. Se publica una oferta de lunes a viernes; con
`dry_run` activo solo deja los ficheros: útil las primeras semanas para revisar
antes de automatizar.

## Decisiones y límites (leer antes de confiar)

- **La línea base es una estimación.** Mediana de las tarifas de ida observadas en
  el horizonte × 1,9. Sirve para ordenar, no es historia real. `data/historial.json`
  va acumulando observaciones y es la pieza que hay que mejorar primero.
- **La atribución sigue pendiente.** Instagram abre los enlaces en su navegador
  interno y el tracking depende de las condiciones del programa de afiliado. No
  se presupone tasa de comisión ni ventana de atribución. Antes de escalar, confirma
  en el panel o con soporte que tu enlace específico y su subID registran clics y
  reservas; no hagas una reserva de pago solo para probar si eso infringe las
  condiciones del programa.
- **Pasar de "vuelo barato" a "hotel" pierde gente.** Es un cambio de intención en
  mitad del embudo. La página puente existe justo para eso: una sola pantalla, dos
  botones, cero fricción.
- **Ryanair y Vueling.** Ryanair tiene API pública sin clave. Vueling
  (`apiw.vueling.com`) exige `curl_cffi` para imitar la huella TLS de Chrome; su
  calendario por ruta cubre ~11 meses por llamada, así que además da una línea
  base real por ruta. Los calendarios se cachean el mismo día en
  `data/cache/vueling/`. **easyJet no está**: su API está tras Akamai y exige una
  sesión de navegador real (403 incluso con huella de Chrome).
- **Sin precios de hotel.** Booking responde 202 a las peticiones automatizadas.
  Se enlaza a la búsqueda con fechas, sin inventar importes.
- **Nada de precios inventados.** Todo importe de vuelo sale de la API y lleva hora
  de comprobación impresa en la pieza.
- **No se presenta vuelo + hotel como paquete.** Reservas separadas, enlaces
  separados, aviso explícito. Es deliberado: evitar la consideración de viaje
  combinado.

## Estructura

```
viajes/
├── core.py      configuración, festivos, scoring y orquestación del escaneo
├── aerolineas.py proveedores de tarifas (Ryanair, Vueling) y catálogo ES
├── cards.py     render de imágenes con Pillow (oferta y actividades)
├── social.py    ganchos, pie, hashtags, DM
├── destinos.py  dossieres de actividades por destino
├── hoteles.py   enlaces de afiliado a buscadores de hotel
├── landing.py   página puente y montaje del sitio
├── publish.py   exportación del kit y envío a Telegram
└── cli.py       interfaz de línea de comandos
```
