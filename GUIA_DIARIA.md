# Guía diaria

El objetivo de esta rutina es que publicar una oferta cueste **20 minutos**, no una
tarde. Todo lo pesado (buscar, puntuar, maquetar, redactar) ya está hecho cuando
te sientas: tú solo decides, verificas y publicas.

---

## Antes de empezar: dos fases

**Fase 1 · semanas 1 y 2 — modo revisión.**
`dry_run` activo. El escáner corre solo por la noche y deja los kits en `out/`.
Tú revisas, publicas a mano y aprendes qué ofertas funcionan. Aquí también se
valida que Booking registre los clics.

**Fase 2 · a partir de la semana 3 — Telegram automático.**
`VIAJES_DRY_RUN=0`. El bot publica solo por la mañana. Tú solo haces Instagram.

No saltes a la fase 2 antes de haber visto **una reserva real** atribuida. Si no
se atribuye, automatizar solo sirve para trabajar gratis más rápido.

---

## Proceso automatizado

### Prueba local (no publica)

```powershell
python -m viajes preparar --demo
```

Esto crea un ejemplo de prueba en `out/prueba_demo/`, renderiza el MP4 y una
web de vista previa aislada. El ejemplo lleva una alerta **NO PUBLICAR**: el vuelo
y las fechas de demostración no representan disponibilidad vigente.

### Preparar oferta real

```powershell
python -m viajes preparar
```

El comando busca tarifas actuales, enseña la lista y **espera a que elijas un IATA**.
Después crea la carpeta del día con reel, portada, textos de Instagram, lámina de
actividades y landing individual; también actualiza el sitio fuente de Pages en
`docs/`. No publica a Instagram ni hace `git push` por ti.

La carpeta final está en `out/YYYY-MM-DD/DESTINO-FECHA/`:

- `reel.mp4` — vídeo H.264 vertical, 1080×1920, mudo; súbelo a Instagram.
- `portada_reel.jpg` — miniatura del reel.
- `caption.txt`, `hashtags.txt` — textos de la publicación.
- `feed.jpg`, `actividades.jpg` — imágenes para carrusel/stories.
- `landing/` — página individual de la oferta, con Booking y actividades.

Antes de subir, abre `enlace.txt` y verifica la tarifa; confirma que `afiliados.txt`
indica Booking configurado. No publiques una demo ni una oferta ya caducada.

### Actualizar GitHub Pages

Una URL fija en la bio apunta a `https://TU-USUARIO.github.io/TU-REPO/`.
La portada lista solo ofertas con fecha dentro de los últimos 7 días; las páginas
individuales siguen guardadas para que los reels antiguos no queden rotos y muestran
“oferta caducada” cuando corresponde.

```powershell
python -m viajes pagina --cantidad 10
# inspecciona docs/index.html
# cuando esté revisado:
git add docs
git commit -m "actualiza ofertas"
git push
```

Configura una sola vez: GitHub → Settings → Pages → Deploy from a branch → `main`
→ `/docs`. La automatización no ejecuta `git push`: tú revisas la oferta y decides
cuándo hacerla pública.

## El día en 20 minutos

| Min | Bloque |
|---|---|
| 3 | Revisar lo que ha encontrado el escáner |
| 2 | Verificar que el precio sigue vivo |
| 1 | Generar el kit |
| 1 | Publicar la página puente y actualizar la bio |
| 1 | Telegram |
| 5 | Montar el reel |
| 3 | Publicar en Instagram |
| 5 | Responder DMs (por la tarde) |

### 1 · Revisar el escaneo (3 min)

```powershell
python -m viajes scan --limite 5
```

Mira la tabla y quédate con **una oferta estrella y una de reserva**. Reglas:

- Descuento por debajo del 20% → no es noticia, no se publica.
- Vuelta antes de las 07:00 → no lo vendas como finde cómodo; o lo cuentas o lo descartas.
- Puente de por medio → no es oferta, es calendario. El escáner ya lo penaliza.
- Si dudas entre dos, la del vuelo más barato en términos absolutos.

### 2 · Verificar el precio (2 min) — el paso que no se salta

Abre `out/<fecha>/<ID>/enlace.txt` y comprueba el precio real en la web.

- Si subió **menos del 10%**: adelante, y ajusta el número en el texto si hace falta.
- Si subió **más del 10%**: se descarta y pasas a la de reserva.

Publicar un precio muerto es la forma más rápida de perder la cuenta. Un seguidor
que llega y ve otro precio no vuelve.

### 3 · Generar el kit (30 s)

```powershell
python -m viajes kit --id BRS
```

### 4 · Publicar la página puente (1 min)

**Con URL fija (recomendado):**

```powershell
python -m viajes pagina --cantidad 3   # monta todo en docs/
git add docs && git commit -m "ofertas" && git push
```

En GitHub: Settings → Pages → rama `main`, carpeta `/docs`. La URL es siempre la
misma, así que la bio no se toca nunca. La portada muestra la última oferta y las
anteriores quedan en `/ofertas/<id>/`.

**Sin GitHub (Netlify):**

1. Arrastra la carpeta `landing/` a [netlify.com/drop](https://app.netlify.com/drop) **una vez**.
2. Copia la URL y pégala en la bio.
3. Las siguientes actualizaciones, **desde el panel de ese sitio** (pestaña
   Deploys), no volviendo a /drop: eso crea una URL nueva cada vez y te rompe el
   enlace de la bio.

### 5 · Telegram (1 min, o 0 en fase 2)

Copia `telegram.txt` y adjunta `telegram.jpg`. En fase 2 lo hace el bot.

### 6 · Montar el reel (5 min)

En CapCut o Canva:

1. Nuevo proyecto vertical, importa los fotogramas de `reel/` en orden:
   `01_hook` → `02_oferta` → `03_actividades` → `04_cta`.
2. Duraciones: **2 s · 3 s · 3 s · 2 s**.
3. Zoom lento al segundo (de 100% a 108%).
4. **Exporta sin música.** La música se añade dentro de Instagram: su biblioteca
   está licenciada y evitas bloqueos por copyright.
5. Exporta 1080x1920, 30 fps, sin marca de agua.

El primer fotograma es la miniatura: tiene que leerse en un móvil a un metro.

### 7 · Publicar en Instagram (3 min)

- Sube el reel, pega `caption.txt`.
- Primer comentario: `hashtags.txt`.
- Ubicación: el destino. Da alcance local gratis.
- Comparte a story con el sticker de enlace apuntando a la página puente.

**Mejores horas en España:** 13:00–15:00 y 20:00–22:30. Si solo puedes una, come
a esa hora.

### 8 · Responder DMs (5 min, por la tarde)

Copia `dm.txt` y personaliza la primera línea con el nombre si lo tienes.

- Termina siempre con una pregunta ("¿te miro otras fechas?"): mantiene abierta la
  ventana de 24 horas de Instagram y te da información de demanda.
- Si alguien pide una fecha concreta, apúntalo. Es tu mejor fuente de ideas.

---

## Destino nuevo: 20 minutos, una sola vez

El contenido de actividades no se escribe cada día: se guarda por destino en
`data/destinos/<IATA>.json` y se reutiliza cada vez que el escáner lo propone.

```powershell
python -m viajes destinos --crear OPO   # crea el esqueleto
python -m viajes destinos               # estado de todos
```

Rellena cinco actividades con título y gancho, más el plan de tres días. Reglas:

- **Nada de precios exactos.** Marca `gratis`, `ticket` o `pago`. Si pones una
  cifra, lleva fecha de comprobación o no va.
- Un gancho por actividad: una frase que dé ganas, no la ficha del museo.
- Los avisos que nadie pone: moneda, enchufe, distancia al aeropuerto, qué cierra
  ese día de la semana.
- Si dudas de un dato, no lo escribas. Un dato falso en un destino te cuesta la
  credibilidad en todos.

Ryanair vuela a unas 40 rutas desde Madrid. Con las 40 cubiertas, el trabajo
editorial se acaba para siempre: el escáner va sacando destinos que ya tienes
escritos.

---

## Qué días publicar

| Día | Qué |
|---|---|
| Lunes | No se publica. Se revisa lo de la semana y se preparan los kits |
| Martes a jueves | 1 reel al día. Es cuando la gente planea el finde |
| Viernes | Oferta de última hora: mucha gente decide ese día |
| Sábado | Story con la oferta que mejor funcionó |
| Domingo | Nada, o repaso de métricas |

Publicar tres ofertas el mismo día se canibaliza. Una al día y bien hecha.

---

## Semáforo de decisión

| Situación | Acción |
|---|---|
| Descuento ≥ 30% y precio < 80 € | Publicar como estrella |
| Descuento 20-30% | Publicar como secundaria o story |
| Descuento < 20% | Descartar |
| Precio subió > 10% al verificar | Descartar |
| Vuelta antes de las 07:00 | Story, no reel |
| Destino con mala fama en esa época | No publicar aunque sea barato |
| Sin id de Booking configurado | No publicar: estás regalando el clic |

---

## Métricas: dos minutos, una vez al día

Apunta en `data/registro.csv` (ábrelo con Excel o LibreOffice):

| Columna | Qué |
|---|---|
| `fecha` | Día de publicación |
| `destino` | Código IATA |
| `subid` | El `label` que llevaba el enlace |
| `vistas_24h` | Alcance a las 24 h |
| `dms` | Mensajes recibidos |
| `clics_booking` | Clics registrados en el panel |
| `reservas` | Reservas confirmadas |
| `comision` | Euros |

Lo que miras, en este orden:

1. **Clics por cada 1.000 vistas.** Si es < 5, el gancho o la página puente fallan.
2. **Reservas por cada 100 clics.** Si es < 2, el destino o las fechas no convencen.
3. **Comisión por publicación.** Es el número que decide si esto sigue.

### Cuándo parar

- **30 días sin un solo clic registrado** → el problema es el canal o la atribución.
  Prueba el wrapper de CJ; si sigue igual, cambia de canal (Telegram, web propia).
- **90 días sin una sola reserva** → el modelo no funciona con este ticket. Sube el
  ticket (casas para grupos, más noches) o pasa a suscripción.

---

## Errores típicos

- **Publicar sin la hora de comprobación.** El pie ya la lleva: no la borres.
- **Cambiar el enlace de la bio antes de tiempo.** Si la oferta anterior sigue
  recibiendo clics, déjala 24 h más.
- **Usar el mismo `subid` en Instagram y TikTok.** No sabrás cuál funciona.
- **Prometer "todo incluido".** El vuelo no incluye maleta ni el hotel. Nunca.
- **Presentar vuelo + hotel como un pack.** Son dos reservas separadas y así se
  cuenta: te ahorra el problema legal del viaje combinado.
- **Automatizar antes de verificar la atribución.**

---

## Respuestas rápidas para el DM

**"¿Es por persona?"**
> Sí, los 39 € son por persona, ida y vuelta. Para dos serían 78 € en total.

**"¿Incluye maleta?"**
> Tarifa básica: solo mochila de 40x20x25. La maleta de cabina son 25-45 € por
> trayecto y se paga aparte.

**"¿El hotel está incluido?"**
> No, va aparte. Te paso el enlace de Booking con tus fechas ya puestas.

**"¿Y si no puedo ir?"**
> Ahí ya depende de la tarifa que contrates. Ryanair básica no reembolsa; te
> conviene mirar el seguro al reservar.

**"¿Me lo miras para otra fecha?"**
> Claro, dime qué finde y te digo qué sale.

---

## Cuando algo falla

| Problema | Qué hacer |
|---|---|
| `scan` devuelve 0 ofertas | Es normal en festivos (25 dic). Revisa la fecha y vuelve al día siguiente |
| El kit no se genera | Mira que `out/ofertas.json` exista; si no, ejecuta `scan` |
| Netlify Drop no carga | Cualquier hospedaje estático vale; o GitHub Pages |
| Booking no registra clics | Prueba la plantilla wrapper de CJ. Si sigue, el navegador in-app es el problema |
| Telegram no publica | Comprueba el token, que el bot sea admin del canal y `VIAJES_DRY_RUN=0` |
