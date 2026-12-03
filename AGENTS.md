# Recomendador de viajes — instrucciones operativas

Proyecto: escanea vuelos baratos de fin de semana desde aeropuertos españoles
(Ryanair + Vueling), genera kits de publicación (Instagram/Telegram) y monta
el sitio estático en `docs/` que se despliega en GitHub Pages
(`https://rolmovel.github.io/findedesde/`).

## Flujo correcto para generar una oferta

1. **Escanear**: `python -m viajes scan` (o `preparar`/`pagina` según el caso).
   Los resultados quedan en `out/ofertas.json`.
2. **Elegir la oferta** y comprobar que existe dossier en `data/destinos/<IATA>.json`.
   Si no existe, crearlo con actividades reales (sin precios inventados;
   solo `gratis`/`ticket`/`pago`).
3. **Generar el kit + montar el sitio**: `python -m viajes pagina <id>` —
   regenera `docs/`. **No usar `--sin-fotos` para la generación final**: deja
   las actividades sin miniaturas (ya pasó una vez).
4. **Elegir el día del tablero semanal**: la portada reparte las ofertas en
   huecos de lunes a viernes según el campo `generada` del `oferta.json` de
   cada oferta (en `docs/ofertas/<id>/oferta.json`). Si dos ofertas caen el
   mismo día, gana la última por orden alfabético. Para colocar una oferta en
   un hueco concreto, edita `generada` (formato `YYYY-MM-DD`, un día laborable
   de la semana en curso) y vuelve a montar el sitio:
   `python -c "from pathlib import Path; from viajes import landing; from viajes.core import Config; from viajes.cli import _portada; cfg=Config.cargar(None); c,t=_portada(cfg); landing.montar_sitio([], Path('docs'), claim=c, titulo=t, retencion_dias=cfg.retencion_ofertas_dias)"`
   (pasando el claim/título de config, como hace el CLI — si no, la portada
   sale con el claim por defecto y hay diferencias).
5. **Verificar antes de publicar**:
   - Abrir el enlace del vuelo (`vuelo.html`) y comprobar que la búsqueda sale
     rellena y el precio sigue vivo. Los precios y horarios del escáner pueden
     estar desactualizados: corregir `precio_ida`/`precio_vuelta`/`total`/
     `hora_ida`/`hora_vuelta` en el `oferta.json` y regenerar si difieren.
   - Confirmar el id de afiliado de Booking en `afiliados.txt`/config.
6. **Publicar**: commit de `docs/` + `viajes/` + `data/` a `main` y push.
   GitHub Pages tarda 1-3 minutos; verificar contra
   `raw.githubusercontent.com` si la web parece no actualizarse.

## Lo que NO hay que tocar / comportamiento esperado

- `out/` está gitignoreado (kits, fotos temporales). Lo desplegable es `docs/`.
- Las landings navegan **en la misma pestaña** (sin `target="_blank"`) por
  decisión de diseño. No reintroducir la barra "vuelo abierto en otra pestaña".
- Al volver del vuelo (botón atrás), la landing se transforma sola: el paso
  del vuelo se atenúa y el hotel toma protagonismo (`visibilitychange` +
  `sessionStorage`). Es intencionado, no un bug.
- Los enlaces de vuelo apuntan a `vuelo.html` (redirección silenciosa con
  `location.replace`), no a la aerolínea directamente — evita que las apps
  instaladas secuestren el enlace y permite el ajuste de host por dispositivo.

## Vueling: deep links (flujo verificado el 2 dic 2026)

- El formato `https://tickets.vueling.com/booking/flightSearch?o=..&d=..&dd=..&rd=..&ofn=..&rfn=..`
  pre-rellena origen/destino/fechas/pasajeros y aterriza en `selectFlight`.
- **No existe** enlace con el vuelo ya seleccionado: elegirlo es siempre
  manual, por eso la landing muestra qué vuelos elegir (`nota_vuelos`).
- Las landings enlazan primero a `vuelo.html` en nuestro dominio, no a
  Vueling directamente. La página puente usa `location.replace()` para el
  salto silencioso cuando el deep link funciona.
- El 2 dic 2026 se comprobó en navegador con UA móvil simulado, pero esa
  prueba no enviaba los Client Hints que Chromium Android real añade. El
  3 dic, con `sec-ch-ua-mobile: ?1` y UA Android, se reprodujo el 301 de
  `tickets.vueling.com` a `m.vueling.com`; el puente no puede impedir una
  redirección que devuelve el servidor de Vueling.
- Por tanto, la landing Vueling cambia el CTA en Android Chromium y
  `vuelo.html` redirige con `location.replace()` a la búsqueda de Skyscanner,
  con ruta, fechas y vuelos directos precargados, evitando rehacer la búsqueda.
  La prueba automatizada de Skyscanner recibe CAPTCHA: no prometer que liste
  el vuelo exacto hasta comprobarlo en un móvil real.
- iPhone, escritorio y Firefox Android conservan el deep link de Vueling,
  que sí les funciona; no redirigirlos a Skyscanner por este problema.
- No cambiar a `mobile.vueling.com`: la ruta probada acaba en spinner y
  página inexistente. Comprobar que el CTA apunta a `vuelo.html`.
- La disponibilidad de Vueling devuelve `departureDate` como fecha/hora UTC
  sin sufijo de zona. No cortar la cadena para mostrar la hora: convertirla
  desde UTC a la zona local del aeropuerto de salida con `airportsdata` +
  `zoneinfo`, y usar la fecha local resultante para agrupar y filtrar vuelos.
  Si el código del aeropuerto no tiene zona identificable, descartar esa fila
  antes que publicar una hora posiblemente falsa.
- Las landings Vueling incluyen una búsqueda alternativa de Skyscanner con
  origen/destino y fechas precargadas. Es solo una búsqueda para comparar:
  no garantiza que aparezca el vuelo Vueling exacto ni el mismo precio, y
  el sitio puede bloquear algunas sesiones con CAPTCHA.

## Medición (Umami)

- Script en todas las landings (`cloud.umami.is`, website-id en `landing.py`).
- Eventos: `vuelo` (CTA de aerolínea), `vuelo-skyscanner` (búsqueda alternativa),
  `hotel` y `hotel-final` (botones de hotel). Miden clics salientes, no reservas.
- `sitemap.xml` y `robots.txt` se regeneran solos en cada `montar_sitio`.
