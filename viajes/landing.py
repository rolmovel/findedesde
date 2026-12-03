"""Página puente: el enlace que va en la bio de Instagram.

Instagram no permite enlaces en el pie, así que cada oferta genera una landing
propia con el vuelo (el gancho) y los buscadores de hotel (el ingreso).
"""
from __future__ import annotations

import html
import shutil
from datetime import date, datetime, timedelta
from pathlib import Path
import json
from urllib.parse import urlencode

from . import destinos, fotos as fotos_mod, hoteles
from .core import DIAS, MESES, Config, Oferta

ESTILO = """
:root{--fondo:#0a131a;--fondo2:#112c36;--acento:#ffcd5c;--texto:#f6f8fa;--apagado:#92a3af}
*{box-sizing:border-box;margin:0;padding:0}
body{background:linear-gradient(180deg,var(--fondo),var(--fondo2) 60%,var(--fondo));
 color:var(--texto);font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;
 min-height:100vh;padding:24px 18px 48px;display:flex;justify-content:center}
main{width:100%;max-width:420px}
img.hero{width:100%;border-radius:16px;display:block;margin-bottom:22px}
h1{font-size:30px;line-height:1.1;letter-spacing:-.5px;margin-bottom:6px}
.sub{color:var(--apagado);font-size:15px;margin-bottom:20px}
.precio{display:flex;align-items:baseline;gap:8px;margin-bottom:4px}
.precio b{font-size:52px;color:var(--acento);letter-spacing:-2px}
.precio span{color:var(--apagado);font-size:15px}
.cta{display:block;text-align:center;text-decoration:none;border-radius:14px;
 padding:17px;font-weight:700;font-size:17px;margin-top:14px}
.principal{background:var(--acento);color:#0c161c}
.secundario{background:transparent;color:var(--texto);border:1.5px solid rgba(255,255,255,.22)}
.secundario:hover{border-color:var(--acento)}
h2{font-size:13px;text-transform:uppercase;letter-spacing:1.6px;color:var(--apagado);
 margin:30px 0 6px;font-weight:600}
.detalle{color:var(--apagado);font-size:13px;line-height:1.6;margin-top:22px}
.detalle strong{color:var(--texto)}
.aviso{background:rgba(255,255,255,.05);border-left:3px solid var(--acento);
 padding:14px 16px;border-radius:8px;font-size:13px;line-height:1.55;color:var(--apagado);margin-top:26px}
.acts{list-style:none;margin-top:8px}
.acts li{display:flex;gap:13px;align-items:flex-start;
 padding:13px 0;border-bottom:1px solid rgba(255,255,255,.08)}
.acts li:last-child{border-bottom:0}
.acts img{width:76px;height:76px;object-fit:cover;border-radius:12px;flex:none}
.acts .txt{flex:1;min-width:0}
.acts strong{display:block;font-size:15.5px;margin-bottom:3px}
.acts span{color:var(--apagado);font-size:14px;line-height:1.5}
.creditos{color:var(--apagado);font-size:11.5px;line-height:1.5;margin-top:10px}
.plan{margin-top:12px;font-size:14px;color:var(--apagado);line-height:1.7}
.plan b{color:var(--texto)}
.paso{position:relative;margin-top:26px}
.paso .cta{margin-top:0}
.paso .cta+.cta{margin-top:14px}
.num{position:absolute;top:-11px;left:14px;z-index:1;background:var(--acento);
 color:#0c161c;font-size:11px;font-weight:800;letter-spacing:1.1px;
 padding:4px 10px;border-radius:20px}
.desde{display:inline-block;background:rgba(255,205,92,.14);
 border:1px solid rgba(255,205,92,.55);color:var(--acento);font-size:13px;
 font-weight:800;letter-spacing:1.1px;text-transform:uppercase;
 padding:7px 14px;border-radius:20px;margin:0 0 14px}
.desde b{margin-left:2px}
.regreso{display:none;background:var(--acento);color:#0c161c;border-radius:14px;
 padding:16px 18px;font-size:16px;font-weight:700;line-height:1.45;margin:26px 0 4px}
.regreso small{display:block;font-weight:500;font-size:13.5px;margin-top:5px;opacity:.75}
.de-vuelta .regreso{display:block}
.de-vuelta img.hero{display:none}
.de-vuelta .desde,.de-vuelta h1,.de-vuelta .sub,.de-vuelta .precio{opacity:.55}
.de-vuelta img.hero~.desde{margin-top:0}
.de-vuelta .paso-vuelo{opacity:.35}
.de-vuelta .paso-vuelo .cta{padding:12px;font-size:14px;font-weight:600}
.de-vuelta .paso-hotel .cta{box-shadow:0 0 0 2.5px rgba(255,255,255,.85),0 6px 22px rgba(255,205,92,.35)}
"""

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{destino} desde {origen} · {precio} € ida y vuelta</title>
<meta name="description" content="{destino}, {noches} noches saliendo de {origen} ({origen_iata}) desde {precio} €. Vuelo y hotel para las mismas fechas.">
<style>{estilo}</style>
</head>
<body>
<main>
  <img class="hero" src="feed.jpg" alt="{destino}, {noches} noches desde {precio} € saliendo de {origen}">
  <div class="desde">✈ Sale de <b>{origen} · {origen_iata}</b></div>
  <h1>{destino}</h1>
  <p class="sub">{fechas} · {noches} noches · {aerolinea}</p>
  <div class="precio"><b>{precio} €</b><span>ida y vuelta por persona</span></div>

  <h2>Resérvalo en dos pasos</h2>
  <div class="paso paso-vuelo">
    <span class="num">PASO 1 · VUELO {origen_iata} → {destino_iata}</span>
    <a class="cta principal" id="cta-vuelo" data-umami-event="vuelo"
       href="vuelo.html" rel="noopener">
      {texto_vuelo}
    </a>
    {nota_vuelos}
    {enlace_skyscanner}
  </div>
  <div class="regreso">¿Ya tienes el vuelo? Solo te falta el hotel en {destino}
    <small>Para las mismas fechas, del paso 2 aquí abajo ↓</small>
  </div>
  <div class="paso paso-hotel">
    <span class="num">PASO 2 · HOTEL</span>
    {botones_hotel}
  </div>

  {bloque_actividades}

  {bloque_hotel_final}

  <p class="detalle">
    <strong>Ojo:</strong> el vuelo y el hotel se reservan por separado, cada uno en su
    web. Así ves el precio real de cada cosa y eliges tú.
  </p>

  <div class="aviso">
    {aviso_afiliado}
    <br><br>
    Vuelo comprobado el {comprobado}. Los precios cambian, a veces en horas.
  </div>
</main>
{script_regreso}
</body>
</html>
"""


def _fechas(o: Oferta) -> str:
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    return f"{DIAS[a.weekday()]} {a.day} {MESES[a.month - 1]} → {DIAS[b.weekday()]} {b.day} {MESES[b.month - 1]}"


def _boton_hotel(e: dict, evento: str) -> str:
    rel = "nofollow sponsored noopener" if e.get("configurado") else "nofollow noopener"
    return (
        f'<a class="cta principal" href="{html.escape(e["url"], quote=True)}" '
        f'rel="{rel}" '
        f'data-umami-event="{evento}">'
        f'Reservar hotel en {e["nombre"]}</a>'
    )


def _url_skyscanner(o: Oferta) -> str:
    ida = date.fromisoformat(o.fecha_ida).strftime("%y%m%d")
    vuelta = date.fromisoformat(o.fecha_vuelta).strftime("%y%m%d")
    params = urlencode({
        "adultsv2": 1,
        "cabinclass": "economy",
        "childrenv2": "",
        "currency": "EUR",
        "locale": "es-ES",
        "market": "ES",
        "preferdirects": "true",
        "rtn": 1,
    })
    return (f"https://www.skyscanner.net/transport/flights/"
            f"{o.origen.lower()}/{o.destino_iata.lower()}/{ida}/{vuelta}/?{params}")


def escribir(o: Oferta, cfg: Config, carpeta: Path, subcarpeta: str = "landing",
             sin_fotos: bool = False) -> Path:
    destino_dir = (carpeta / subcarpeta) if subcarpeta else carpeta
    destino_dir.mkdir(parents=True, exist_ok=True)

    lista = hoteles.enlaces(o, cfg)
    botones = [_boton_hotel(e, "hotel") for e in lista]
    if not botones:
        botones.append('<p class="detalle">Sin buscadores configurados.</p>')
    if any(e.get("configurado") for e in lista):
        aviso_afiliado = ("Enlaces de afiliado: si reservas a través de ellos puedo recibir "
                          "una comisión, sin coste extra para ti.")
    else:
        aviso_afiliado = ("Los enlaces de hotel son directos al buscador: todavía no llevan "
                          "identificador de afiliado configurado.")

    # Al final de la página se repite el CTA: cuando ya se han imaginado el
    # viaje es cuando más cerca están de reservar el hotel.
    bloque_hotel_final = ""
    if lista:
        repetidos = "\n    ".join(_boton_hotel(e, "hotel-final") for e in lista)
        bloque_hotel_final = f"<h2>Solo te falta el hotel</h2>\n  {repetidos}"

    enlace_vuelo, _es_afiliado = hoteles.vuelo(o, cfg)
    enlace_skyscanner = ""
    if "tickets.vueling.com" in enlace_vuelo:
        enlace_skyscanner = (
            f'<a class="cta secundario" href="{html.escape(_url_skyscanner(o), quote=True)}" '
            'rel="nofollow noopener" data-umami-event="vuelo-skyscanner">'
            'Comparar vuelos en Skyscanner · mismas fechas</a>'
        )

    # Las aerolíneas no enlazan a un vuelo ya elegido: el enlace rellena la
    # búsqueda y el usuario aún tiene que escoger el vuelo en la lista.
    # Decirle cuál es evita que busque a ciegas.
    nota_vuelos = ""
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    if o.vuelo_ida or o.vuelo_vuelta:
        tramos = (f"{o.vuelo_ida} ({DIAS[a.weekday()]} {a.day} "
                  f"{MESES[a.month - 1]}, {o.hora_ida})")
        if o.vuelo_vuelta:
            tramos += (f" de ida y el {o.vuelo_vuelta} ({DIAS[b.weekday()]} "
                       f"{b.day} {MESES[b.month - 1]}, {o.hora_vuelta}) de vuelta")
        nota_vuelos = (
            f'<p class="detalle" style="margin-top:12px">'
            f'Elige el <strong>{html.escape(tramos)}</strong>.</p>'
        )

    # Vueling redirige los móviles Chromium a m.vueling.com y pierde la
    # búsqueda. En Android mostramos una guía manual (sin meta-refresh, que
    # también dispararía el redirect); el resto conserva el salto silencioso.
    es_vueling = "tickets.vueling.com" in enlace_vuelo
    url_vuelo_js = json.dumps(enlace_vuelo)
    guia_movil = ""
    if es_vueling:
        fecha_ida_txt = f"{DIAS[a.weekday()]} {a.day} {MESES[a.month - 1]}"
        fecha_vuelta_txt = f"{DIAS[b.weekday()]} {b.day} {MESES[b.month - 1]}"
        vuelos_txt = ""
        if o.vuelo_ida or o.vuelo_vuelta:
            vuelos_txt = (
                f"Elige el <b>{html.escape(o.vuelo_ida)} "
                f"({fecha_ida_txt}, {html.escape(o.hora_ida)})</b> de ida"
            )
            if o.vuelo_vuelta:
                vuelos_txt += (
                    f" y el <b>{html.escape(o.vuelo_vuelta)} "
                    f"({fecha_vuelta_txt}, {html.escape(o.hora_vuelta)})</b> de vuelta"
                )
        guia_movil = (
            '<div id="guia-movil" style="display:none;min-height:100vh;'
            'background:#0a131a;color:#f6f8fa;'
            "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
            'padding:40px 22px;box-sizing:border-box">'
            '<div style="max-width:420px;margin:auto">'
            '<p style="color:#ffcd5c;font-size:13px;font-weight:800;'
            'letter-spacing:1.2px;text-transform:uppercase">'
            'Continúa la búsqueda en Vueling</p>'
            '<h1 style="font-size:22px;margin:14px 0 18px;line-height:1.25">'
            'Busca estos datos:</h1>'
            f'<p style="font-size:18px;margin-bottom:8px"><b>'
            f'{html.escape(o.origen_nombre)} ({html.escape(o.origen)}) → '
            f'{html.escape(o.destino)} ({html.escape(o.destino_iata)})</b></p>'
            f'<p style="color:#92a3af;font-size:15px;margin-bottom:14px">'
            f'Ida {fecha_ida_txt} · vuelta {fecha_vuelta_txt} · 1 adulto</p>'
            + (f'<p style="font-size:15px;line-height:1.55;margin-bottom:22px">'
               f'{vuelos_txt}</p>' if vuelos_txt else "")
            + '<a href="https://www.vueling.com/es" style="display:block;'
            'text-align:center;background:#ffcd5c;color:#0c161c;border-radius:14px;'
            'padding:16px;font-weight:700;font-size:17px;text-decoration:none">'
            'Abrir Vueling</a></div></div>'
        )

    meta_refresh = (
        "" if es_vueling else
        f'<meta http-equiv="refresh" content="0;url={html.escape(enlace_vuelo, quote=True)}">'
    )
    mobile_script = (
        'if(/Android/i.test(navigator.userAgent)||'
        '(navigator.userAgentData&&navigator.userAgentData.mobile)){'
        'document.getElementById("guia-movil").style.display="block";'
        'document.title="Busca tu vuelo en Vueling"}else{location.replace(u)}'
        if es_vueling else "location.replace(u)"
    )
    (destino_dir / "vuelo.html").write_text(
        '<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<title>Cargando…</title></head><body style="margin:0">'
        + meta_refresh + guia_movil +
        f'<script>var u={url_vuelo_js};{mobile_script}</script>'
        '</body></html>',
        encoding="utf-8",
    )

    # Al volver a la pestaña tras abrir el vuelo, la página se transforma:
    # el vuelo pasa a segundo plano y el hotel toma el protagonismo. Es el
    # único momento de atención garantizada en móvil, donde una pestaña
    # abierta en segundo plano es invisible.
    script_regreso = ""
    if lista:
        script_regreso = (
            "<script>"
            'document.getElementById("cta-vuelo").addEventListener("click",function(){'
            'try{sessionStorage.setItem("vuelo-visto","1")}catch(e){}});'
            'document.addEventListener("visibilitychange",function(){'
            "if(!document.hidden){"
            'try{if(sessionStorage.getItem("vuelo-visto")==="1")'
            'document.body.classList.add("de-vuelta")}catch(e){}}});'
            "</script>"
        )

    dossier = destinos.utilizable(o.destino_iata)
    bloque_actividades = ""
    if dossier:
        # Miniatura por actividad (mejor esfuerzo): si alguna no sale,
        # esa entrada simplemente se queda sin imagen.
        minis: dict = {}
        if getattr(cfg, "fotos_auto", True) and not sin_fotos:
            try:
                minis = fotos_mod.miniaturas_actividades(
                    dossier, destino_dir / "fotos", cfg, n=6)
            except Exception:  # noqa: BLE001
                minis = {}
        acts = [a for a in (dossier.get("actividades") or []) if a.get("titulo")][:6]
        filas = []
        for i, a in enumerate(acts):
            foto = minis.get(i)
            img = (f'<img src="fotos/{foto.local.name}" '
                   f'alt="{html.escape(a["titulo"], quote=True)}" loading="lazy">'
                   if foto and foto.local else "")
            filas.append(
                f'<li>{img}<div class="txt"><strong>{html.escape(a["titulo"])}</strong>'
                f'<span>{html.escape(a.get("gancho", ""))}</span></div></li>'
            )
        entradas = "\n".join(filas)
        creditos = fotos_mod.creditos_landing(minis, destino_dir)
        plan = ""
        for dia in dossier.get("plan") or []:
            items = [i for i in (dia.get("items") or []) if i]
            if items:
                plan += (f'<div><b>{html.escape(dia["dia"].capitalize())}:</b> '
                         f'{html.escape(" · ".join(items))}</div>')
        avisos = ""
        if dossier.get("avisos"):
            avisos = ('<div class="aviso">'
                      + "<br>".join(html.escape(a) for a in dossier["avisos"])
                      + "</div>")
        bloque_actividades = (
            f'<h2>Qué hacer en {html.escape(dossier["ciudad"])}</h2>'
            f'<ul class="acts">{entradas}</ul>'
            + (f'<p class="creditos">{html.escape(creditos)}</p>' if creditos else "")
            + (f'<h2>El plan</h2><div class="plan">{plan}</div>' if plan else "")
            + avisos
        )

    pagina = PLANTILLA.format(
        estilo=ESTILO,
        bloque_actividades=bloque_actividades,
        bloque_hotel_final=bloque_hotel_final,
        destino=html.escape(o.destino),
        origen=html.escape(o.origen_nombre),
        origen_iata=html.escape(o.origen),
        destino_iata=html.escape(o.destino_iata),
        aerolinea=html.escape(o.aerolinea),
        fechas=html.escape(_fechas(o)),
        noches=o.noches,
        precio=f"{o.total:.0f}",
        enlace_vuelo=html.escape(enlace_vuelo, quote=True),
        nota_vuelos=nota_vuelos,
        enlace_skyscanner=enlace_skyscanner,
        script_regreso=script_regreso,
        texto_vuelo=("Ver el vuelo y comparar · luego el hotel aquí" if _es_afiliado
                     else f"Ver el vuelo en {html.escape(o.aerolinea)} · luego el hotel aquí"),
        botones_hotel="\n  ".join(botones),
        aviso_afiliado=html.escape(aviso_afiliado),
        comprobado=html.escape(o.comprobado),
    )
    ruta = destino_dir / "index.html"
    ruta.write_text(pagina, encoding="utf-8")

    origen_img = carpeta / "feed.jpg"
    destino_img = destino_dir / "feed.jpg"
    if origen_img.exists() and origen_img.resolve() != destino_img.resolve():
        shutil.copy2(origen_img, destino_img)
    return ruta


def _fecha_oferta(carpeta: Path) -> date | None:
    try:
        meta = json.loads((carpeta / "oferta.json").read_text(encoding="utf-8"))
        return date.fromisoformat(meta["fecha_ida"])
    except Exception:
        return None


def _index_html(carpeta: Path, semana: list[dict],
                claim: str = "ESCAPADAS DESDE TODA ESPAÑA",
                titulo: str = "Vuelos baratos + planes para el finde") -> str:
    """Portada: un hueco por día laborable de la semana.

    Los días con oferta generada la muestran activa; los demás quedan
    con un interrogante hasta que se publique la suya. Cada tarjeta
    marca el aeropuerto de salida: es lo primero que mira el usuario.
    """
    lista = []
    for item in semana:
        dia = item["dia"]
        oferta = item.get("oferta")
        if oferta:
            salida = oferta.get("origen_nombre") or oferta.get("origen") or ""
            ruta = (f'{oferta["origen"]} → {oferta["destino_iata"]}'
                    if oferta.get("origen") and oferta.get("destino_iata") else "")
            aerolinea = f' · {oferta["aerolinea"]}' if oferta.get("aerolinea") else ""
            lista.append(
                f'<a class="item" href="ofertas/{html.escape(oferta["id"], quote=True)}/">'
                f'<img src="ofertas/{html.escape(oferta["id"], quote=True)}/feed.jpg" '
                f'alt="{html.escape(oferta["destino"])}">'
                f'<div><span class="salida">SALE DE {html.escape(salida).upper()}</span>'
                f'<b>{html.escape(oferta["destino"])}'
                f' <em class="iata">{html.escape(ruta)}</em></b>'
                f'<span>{html.escape(oferta["fechas"])} · desde {oferta["precio"]:.0f} € ida y vuelta{aerolinea}</span>'
                f'<small>{dia}{(" · " + html.escape(oferta["estado"])) if oferta["estado"] else ""}</small></div></a>'
            )
        else:
            lista.append(
                f'<div class="item pendiente"><span class="interrogante">?</span>'
                f'<div><b>{dia}</b>'
                f'<span>La oferta se publica ese día</span></div></div>'
            )
    cuerpo = "".join(lista)
    return f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(claim.title())} · ofertas de la semana</title>
<meta name="description" content="Vuelos baratos desde aeropuertos de España y actividades para escapadas de fin de semana. Una oferta nueva de lunes a viernes.">
<script defer src="https://cloud.umami.is/script.js" data-website-id="cbfe44c9-efd6-499c-8f53-76c314d7ea6e"></script>
<style>
:root{{--bg:#0a131a;--bg2:#112c36;--gold:#ffcd5c;--fg:#f6f8fa;--muted:#92a3af}}
*{{box-sizing:border-box}}body{{margin:0;padding:24px 16px 48px;background:linear-gradient(180deg,var(--bg),var(--bg2));color:var(--fg);font-family:system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh}}
main{{max-width:760px;margin:auto}}header{{padding:14px 0 24px}}header small{{color:var(--gold);font-weight:700;letter-spacing:1px}}h1{{font-size:clamp(28px,6vw,46px);margin:8px 0}}header p{{color:var(--muted)}}.item{{display:flex;gap:16px;padding:12px;margin:12px 0;border-radius:16px;background:rgba(255,255,255,.06);color:inherit;text-decoration:none;align-items:center}}a.item:hover{{outline:1px solid var(--gold)}}.item img{{width:110px;height:110px;object-fit:cover;border-radius:12px}}.item b{{display:block;font-size:21px;margin-top:2px}}.item .iata{{font-style:normal;color:var(--muted);font-size:14px;font-weight:400}}.item span,.item small{{display:block;color:var(--muted);margin-top:5px}}.item small{{color:var(--gold)}}.salida{{display:inline-block;color:var(--gold);font-size:11.5px;font-weight:800;letter-spacing:.9px;text-transform:uppercase;background:rgba(255,205,92,.12);border:1px solid rgba(255,205,92,.4);padding:3px 10px;border-radius:12px}}.pendiente{{opacity:.55}}.interrogante{{width:110px;height:110px;flex:none;border-radius:12px;display:flex;align-items:center;justify-content:center;font-size:58px;font-weight:800;color:var(--gold);background:rgba(255,255,255,.05);border:1.5px dashed rgba(255,255,255,.18)}}.legal{{color:var(--muted);line-height:1.6;font-size:12px;margin-top:30px}}
</style></head><body><main><header><small>{html.escape(claim)}</small><h1>{html.escape(titulo)}</h1><p>Una oferta nueva de lunes a viernes. Los precios pueden cambiar: compruébalos al abrir el enlace.</p></header><section>{cuerpo}</section><p class="legal">Los vuelos y alojamientos se reservan por separado. Los enlaces de hotel pueden ser de afiliado; si reservas, podemos recibir una comisión sin coste extra para ti.</p></main></body></html>'''


def montar_sitio(landings: list[Path], raiz: Path, retencion_dias: int = 7,
                 hoy: date | None = None,
                 claim: str = "ESCAPADAS DESDE TODA ESPAÑA",
                 titulo: str = "Vuelos baratos + planes para el finde") -> Path:
    """Monta Pages: landing estable, archivo por oferta y tablero de la semana.

    La portada muestra un hueco por día laborable (lunes a viernes): activo
    si ese día se generó oferta, con interrogante si todavía no. Las páginas
    individuales nunca se borran; solo cambia su aviso de vigencia cuando
    alguien entra a un enlace viejo.
    """
    hoy = hoy or date.today()
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / ".nojekyll").write_text("", encoding="utf-8")

    # Copia ofertas proporcionadas sin borrar el archivo anterior. La carpeta
    # de la oferta se recrea entera para que no queden ficheros obsoletos
    # de una generación anterior (p. ej. miniaturas ya no usadas).
    for carpeta in landings:
        destino = raiz / "ofertas" / carpeta.parent.name
        if destino.exists():
            shutil.rmtree(destino)
        shutil.copytree(carpeta, destino, dirs_exist_ok=True)
        meta_src = carpeta.parent / "oferta.json"
        if meta_src.exists():
            shutil.copy2(meta_src, destino / "oferta.json")
        ficha_src = carpeta.parent / "destino.json"
        if ficha_src.exists():
            shutil.copy2(ficha_src, destino / "destino.json")

    # La portada es el tablero de la semana laborable actual: un hueco por
    # día, activo si ese día se generó una oferta, interrogante si no.
    lunes = hoy - timedelta(days=hoy.weekday())
    semana = [
        {"dia": nombre, "fecha": lunes + timedelta(days=i), "oferta": None}
        for i, nombre in enumerate(("Lunes", "Martes", "Miércoles", "Jueves", "Viernes"))
    ]

    # Mantener/crear todas las páginas individuales y cambiar su banner según fecha.
    ofertas_dir = raiz / "ofertas"
    for carpeta in sorted(ofertas_dir.iterdir()) if ofertas_dir.exists() else []:
        if not carpeta.is_dir() or not (carpeta / "index.html").exists():
            continue
        d = _fecha_oferta(carpeta)
        try:
            meta = json.loads((carpeta / "oferta.json").read_text(encoding="utf-8"))
        except Exception:
            meta = {}
        destino = meta.get("destino", carpeta.name)
        generada_txt = meta.get("generada")
        try:
            generada = date.fromisoformat(generada_txt) if generada_txt else None
        except ValueError:
            generada = None
        if generada is None:
            try:
                generada = date.fromisoformat(carpeta.name.rsplit("-", 3)[-3])
            except Exception:
                generada = d
        fin = date.fromisoformat(meta["fecha_vuelta"]) if meta.get("fecha_vuelta") else None
        limite_reciente = hoy - timedelta(days=max(0, retencion_dias - 1))
        dentro_ventana = bool(generada and limite_reciente <= generada <= hoy)
        vuelo_no_caducado = bool(fin is None or fin >= hoy)
        vigente = dentro_ventana and vuelo_no_caducado
        pagina = carpeta / "index.html"
        contenido = pagina.read_text(encoding="utf-8")
        tracking = '<script defer src="https://cloud.umami.is/script.js" data-website-id="cbfe44c9-efd6-499c-8f53-76c314d7ea6e"></script>'
        if "cloud.umami.is/script.js" not in contenido:
            contenido = contenido.replace("</head>", tracking + "\n</head>", 1)
        aviso_id = 'id="estado-oferta"'
        if aviso_id not in contenido:
            bloque = ('<div id="estado-oferta" class="aviso estado">'
                      'OFERTA VIGENTE · verifica el precio antes de reservar.</div>')
            contenido = contenido.replace('<h1>', bloque + '<h1>', 1)
        estado = ("OFERTA VIGENTE · verifica el precio antes de reservar."
                  if vigente else "OFERTA CADUCADA · consulta las ofertas actuales.")
        import re
        contenido = re.sub(
            r'<div id="estado-oferta" class="aviso estado">.*?</div>',
            f'<div id="estado-oferta" class="aviso estado">{html.escape(estado)}</div>',
            contenido, count=1, flags=re.S,
        )
        enlace_caducada = '<a class="cta principal" href="../../" rel="noopener">Ver ofertas recientes</a>'
        contenido = contenido.replace(enlace_caducada, "")
        if not vigente:
            contenido = contenido.replace('</main>', enlace_caducada + '</main>')
        pagina.write_text(contenido, encoding="utf-8")
        if meta.get("modo") == "DEMO" or str(meta.get("comprobado", "")).startswith("DEMO"):
            continue
        for slot in semana:
            if slot["fecha"] == generada:
                slot["oferta"] = {
                    "id": carpeta.name,
                    "destino": destino,
                    "destino_iata": meta.get("destino_iata", ""),
                    "origen": meta.get("origen", ""),
                    "origen_nombre": meta.get("origen_nombre", ""),
                    "aerolinea": meta.get("aerolinea", ""),
                    "precio": float(meta.get("total", 0)),
                    "fechas": f"{meta.get('fecha_ida', '')} → {meta.get('fecha_vuelta', '')}",
                    "estado": "" if vigente else "Oferta caducada",
                }
                break

    # La portada es índice fijo: no cambia su URL con cada oferta nueva.
    (raiz / "index.html").write_text(
        _index_html(raiz, semana, claim=claim, titulo=titulo), encoding="utf-8")

    # Sitemap y robots para Search Console: solo la portada y las páginas
    # de oferta. Los vuelo.html son redirecciones, no contenido.
    base = "https://rolmovel.github.io/findedesde"
    entradas = [(f"{base}/", hoy.isoformat())]
    if ofertas_dir.exists():
        for carpeta in sorted(ofertas_dir.iterdir()):
            if carpeta.is_dir() and (carpeta / "index.html").exists():
                try:
                    meta = json.loads((carpeta / "oferta.json").read_text(encoding="utf-8"))
                    d = date.fromisoformat(meta["generada"]) if meta.get("generada") else None
                except Exception:
                    d = None
                entradas.append((f"{base}/ofertas/{carpeta.name}/",
                                 (d or hoy).isoformat()))
    urls = "\n".join(
        f"  <url><loc>{u}</loc><lastmod>{f}</lastmod></url>" for u, f in entradas)
    (raiz / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}\n</urlset>\n", encoding="utf-8")
    (raiz / "robots.txt").write_text(
        "User-agent: *\nAllow: /\n"
        f"Sitemap: {base}/sitemap.xml\n", encoding="utf-8")
    return raiz
