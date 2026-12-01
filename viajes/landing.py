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

from . import destinos, hoteles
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
.acts li{padding:13px 0;border-bottom:1px solid rgba(255,255,255,.08)}
.acts li:last-child{border-bottom:0}
.acts strong{display:block;font-size:15.5px;margin-bottom:3px}
.acts span{color:var(--apagado);font-size:14px;line-height:1.5}
.plan{margin-top:12px;font-size:14px;color:var(--apagado);line-height:1.7}
.plan b{color:var(--texto)}
"""

PLANTILLA = """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{destino} · {precio} € ida y vuelta</title>
<meta name="description" content="{destino}, {noches} noches desde {precio} €. Vuelo y hotel para las mismas fechas.">
<style>{estilo}</style>
</head>
<body>
<main>
  <img class="hero" src="feed.jpg" alt="{destino}, {noches} noches desde {precio} €">
  <h1>{destino}</h1>
  <p class="sub">{fechas} · {noches} noches · desde {origen}</p>
  <div class="precio"><b>{precio} €</b><span>ida y vuelta por persona</span></div>

  <a class="cta principal" href="{enlace_vuelo}" target="_blank" rel="nofollow sponsored noopener">
    {texto_vuelo}
  </a>

  <h2>{titulo_hotel}</h2>
  {botones_hotel}

  {bloque_actividades}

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
</body>
</html>
"""


def _fechas(o: Oferta) -> str:
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    return f"{DIAS[a.weekday()]} {a.day} {MESES[a.month - 1]} → {DIAS[b.weekday()]} {b.day} {MESES[b.month - 1]}"


def escribir(o: Oferta, cfg: Config, carpeta: Path, subcarpeta: str = "landing") -> Path:
    destino_dir = (carpeta / subcarpeta) if subcarpeta else carpeta
    destino_dir.mkdir(parents=True, exist_ok=True)

    botones = []
    lista = hoteles.enlaces(o, cfg)
    for e in lista:
        botones.append(
            f'<a class="cta secundario" href="{html.escape(e["url"], quote=True)}" '
            f'target="_blank" rel="nofollow sponsored noopener">'
            f'Buscar en {e["nombre"]}</a>'
        )
    if not botones:
        botones.append('<p class="detalle">Sin buscadores configurados.</p>')

    if len(lista) == 1:
        titulo_hotel = f"Hotel en {lista[0]['nombre']} para esas fechas"
    elif lista:
        titulo_hotel = "Hotel para esas fechas"
    else:
        titulo_hotel = "Hotel"

    enlace_vuelo, _es_afiliado = hoteles.vuelo(o, cfg)

    dossier = destinos.utilizable(o.destino_iata)
    bloque_actividades = ""
    if dossier:
        entradas = "\n".join(
            f'<li><strong>{html.escape(a["titulo"])}</strong>'
            f'<span>{html.escape(a.get("gancho", ""))}</span></li>'
            for a in (dossier.get("actividades") or [])[:6]
            if a.get("titulo")
        )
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
            + (f'<h2>El plan</h2><div class="plan">{plan}</div>' if plan else "")
            + avisos
        )

    pagina = PLANTILLA.format(
        estilo=ESTILO,
        titulo_hotel=html.escape(titulo_hotel),
        bloque_actividades=bloque_actividades,
        destino=html.escape(o.destino),
        origen=html.escape(o.origen_nombre),
        fechas=html.escape(_fechas(o)),
        noches=o.noches,
        precio=f"{o.total:.0f}",
        enlace_vuelo=html.escape(enlace_vuelo, quote=True),
        texto_vuelo=("Ver el vuelo y comparar" if _es_afiliado
                     else "Ver el vuelo en Ryanair"),
        botones_hotel="\n  ".join(botones),
        aviso_afiliado=(
            "Enlaces de afiliado: si reservas a través de ellos puedo recibir una "
            "comisión, sin coste extra para ti."
            if any(e.get("configurado") for e in lista)
            else "AVISO DE PRUEBA: enlace de Booking sin identificador de afiliado. "
                 "No se recibirá comisión hasta configurar y validar el enlace real."
        ),
        comprobado=html.escape(o.comprobado),
    )
    ruta = destino_dir / "index.html"
    ruta.write_text(pagina, encoding="utf-8")

    origen_img = carpeta / "feed.jpg"
    if origen_img.exists():
        shutil.copy2(origen_img, destino_dir / "feed.jpg")
    return ruta


def _fecha_oferta(carpeta: Path) -> date | None:
    try:
        meta = json.loads((carpeta / "oferta.json").read_text(encoding="utf-8"))
        return date.fromisoformat(meta["fecha_ida"])
    except Exception:
        return None


def _index_html(carpeta: Path, ofertas: list[dict]) -> str:
    lista = []
    for item in ofertas:
        lista.append(
            f'<a class="item" href="ofertas/{html.escape(item["id"], quote=True)}/">'
            f'<img src="ofertas/{html.escape(item["id"], quote=True)}/feed.jpg" '
            f'alt="{html.escape(item["destino"])}">'
            f'<div><b>{html.escape(item["destino"])}</b>'
            f'<span>{html.escape(item["fechas"])} · desde {item["precio"]:.0f} € ida y vuelta</span>'
            f'<small>{html.escape(item["estado"])}</small></div></a>'
        )
    cuerpo = "".join(lista) or '<p class="empty">Estamos buscando las próximas escapadas. Vuelve pronto.</p>'
    return f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Escapadas desde Madrid · ofertas recientes</title>
<meta name="description" content="Vuelos baratos desde Madrid y actividades para escapadas de fin de semana.">
<script defer src="https://cloud.umami.is/script.js" data-website-id="cbfe44c9-efd6-499c-8f53-76c314d7ea6e"></script>
<style>
:root{{--bg:#0a131a;--bg2:#112c36;--gold:#ffcd5c;--fg:#f6f8fa;--muted:#92a3af}}
*{{box-sizing:border-box}}body{{margin:0;padding:24px 16px 48px;background:linear-gradient(180deg,var(--bg),var(--bg2));color:var(--fg);font-family:system-ui,-apple-system,Segoe UI,sans-serif;min-height:100vh}}
main{{max-width:760px;margin:auto}}header{{padding:14px 0 24px}}header small{{color:var(--gold);font-weight:700;letter-spacing:1px}}h1{{font-size:clamp(28px,6vw,46px);margin:8px 0}}header p{{color:var(--muted)}}.item{{display:flex;gap:16px;padding:12px;margin:12px 0;border-radius:16px;background:rgba(255,255,255,.06);color:inherit;text-decoration:none;align-items:center}}.item:hover{{outline:1px solid var(--gold)}}.item img{{width:110px;height:110px;object-fit:cover;border-radius:12px}}.item b{{display:block;font-size:21px}}.item span,.item small{{display:block;color:var(--muted);margin-top:5px}}.item small{{color:var(--gold)}}.empty,.legal{{color:var(--muted);line-height:1.6}}.legal{{font-size:12px;margin-top:30px}}
</style></head><body><main><header><small>ESCAPADAS DESDE MADRID</small><h1>Vuelos baratos + planes para el finde</h1><p>Ofertas publicadas en los últimos 7 días. Los precios pueden cambiar: compruébalos al abrir el enlace.</p></header><section>{cuerpo}</section><p class="legal">Los vuelos y alojamientos se reservan por separado. Los enlaces de Booking pueden ser de afiliado; si reservas, podemos recibir una comisión sin coste extra para ti.</p></main></body></html>'''


def montar_sitio(landings: list[Path], raiz: Path, retencion_dias: int = 7,
                 hoy: date | None = None) -> Path:
    """Monta Pages: landing estable, archivo por oferta e índice de últimos N días.

    Las páginas individuales nunca se borran. Solo el índice oculta ofertas
    antiguas y las marca como caducadas cuando alguien entra a un enlace viejo.
    """
    hoy = hoy or date.today()
    raiz.mkdir(parents=True, exist_ok=True)
    (raiz / ".nojekyll").write_text("", encoding="utf-8")

    # Copia ofertas proporcionadas sin borrar el archivo anterior.
    for carpeta in landings:
        destino = raiz / "ofertas" / carpeta.parent.name
        destino.mkdir(parents=True, exist_ok=True)
        shutil.copytree(carpeta, destino, dirs_exist_ok=True)
        meta_src = carpeta.parent / "oferta.json"
        if meta_src.exists():
            shutil.copy2(meta_src, destino / "oferta.json")
        ficha_src = carpeta.parent / "destino.json"
        if ficha_src.exists():
            shutil.copy2(ficha_src, destino / "destino.json")

    # Mantener/crear todas las páginas individuales y cambiar su banner según fecha.
    registros = []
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
        if vigente and meta.get("modo") != "DEMO" and not str(meta.get("comprobado", "")).startswith("DEMO"):
            registros.append({
                "id": carpeta.name,
                "destino": destino,
                "precio": float(meta.get("total", 0)),
                "fechas": f"{meta.get('fecha_ida', '')} → {meta.get('fecha_vuelta', '')}",
                "estado": "Oferta reciente",
            })

    # Orden más reciente primero. La portada es índice fijo, no cambia su URL.
    registros.sort(key=lambda x: x["id"], reverse=True)
    (raiz / "index.html").write_text(_index_html(raiz, registros), encoding="utf-8")
    return raiz
