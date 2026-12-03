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
- La solución desplegada y verificada es **enlazar primero a `vuelo.html` en
  nuestro dominio**, que hace una redirección silenciosa con
  `location.replace()` al deep link oficial. No enlazar directamente desde la
  landing a Vueling: la página puente evita la interceptación que se observó
  en móviles con la app instalada.
- El 2 dic 2026 se comprobó el flujo `vuelo.html` → `tickets.vueling.com`
  → `selectFlight` con origen, destino y fechas cargados, también con UA de
  Android e iPhone. La página intermedia debe seguir silenciosa, como pidió
  el usuario.
- No cambiar a `mobile.vueling.com`: la ruta probada acaba en spinner y
  página inexistente. Para una oferta nueva, generar `vuelo.html` con la
  plantilla y comprobar que el CTA de la landing apunta a ese archivo.

## Medición (Umami)

- Script en todas las landings (`cloud.umami.is`, website-id en `landing.py`).
- Eventos: `vuelo` (clic en el vuelo), `hotel` y `hotel-final` (botones de
  hotel). Miden clics salientes, no reservas.
- `sitemap.xml` y `robots.txt` se regeneran solos en cada `montar_sitio`.
