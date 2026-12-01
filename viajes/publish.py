"""Publicación: exportación del kit (Telegram + Instagram) y envío a Telegram."""
from __future__ import annotations

import json
import urllib.request
import uuid
from datetime import datetime
from pathlib import Path

from . import cards, destinos, fotos as fotos_mod, hoteles, landing, reel, social
from .core import OUT, Oferta, Config


def _texto_actividades(d: dict) -> str:
    """Ficha de actividades en texto, para copiar al pie o revisar."""
    lineas = [f"QUÉ HACER EN {d['ciudad'].upper()}", "-" * 46]
    for i, a in enumerate(d.get("actividades") or [], 1):
        if not a.get("titulo"):
            continue
        lineas.append(f"{i}. {a['titulo']}")
        if a.get("gancho"):
            lineas.append(f"   {a['gancho']}")
        detalle = " · ".join(x for x in (a.get("zona"), a.get("duracion"), a.get("coste")) if x)
        if detalle:
            lineas.append(f"   {detalle}")
        if a.get("nota"):
            lineas.append(f"   {a['nota']}")
        lineas.append("")
    for dia in d.get("plan") or []:
        items = [i for i in (dia.get("items") or []) if i]
        if items:
            lineas.append(f"{dia['dia'].capitalize()}: " + " · ".join(items))
    if d.get("avisos"):
        lineas += ["", "AVISOS:"] + [f"· {a}" for a in d["avisos"]]
    return "\n".join(lineas) + "\n"

CABECERA_PUBLICAR = """# Kit de publicación · {destino}

Generado el {ahora}.

## Telegram
1. `telegram.jpg` + texto de `telegram.txt` (o deja que el bot lo publique).
2. Comprueba el enlace antes de enviar: `enlace.txt`.

## Instagram · reel automático
1. Sube `reel.mp4` y selecciona `portada_reel.jpg` como miniatura.
2. El reel usa imágenes fijas y cortes directos; no hay zoom ni paneo.
3. Añade música dentro de Instagram (biblioteca licenciada).
3. Pie: `caption.txt`. Primer comentario: `hashtags.txt`.
4. Story/carrusel alternativo: `feed.jpg` + `actividades.jpg`.

## Instagram · carrusel alternativo
1. `feed.jpg` como portada.
2. `actividades.jpg` como segunda página.
3. `reel/04_cta.jpg` como cierre.
4. Mismo pie y hashtags.

## Página puente (el enlace de la bio)
Instagram no permite enlaces en el pie, así que la oferta vive en `landing/`.

1. Entra en netlify.com/drop y arrastra la carpeta `landing/` completa.
2. Copia la URL que te da y pégala en la bio del perfil.
3. Las siguientes actualizaciones hazlas **desde el panel de ese sitio**
   (pestaña Deploys), no arrastrando otra vez en /drop: eso crea una URL nueva
   cada vez y te rompe el enlace de la bio.
4. O usa `python -m viajes pagina` y GitHub Pages: una URL fija para siempre.

`afiliados.txt` lista los buscadores de hotel con sus enlaces ya fechados.

## Story
`story.jpg`, con enlace a la página puente y la etiqueta de DM.

## Guion y fotos
`guion_reel.txt` describe escena a escena lo que sale en pantalla.
Las fotos reales están en `reel/fotos/` y sus licencias en `CREDITOS_FOTOS.txt`.

## Checklist antes de publicar
- [ ] Los ids de afiliado están puestos en `config.json` (mira `afiliados.txt`).
- [ ] La página puente carga y los botones llevan a las fechas correctas.
- [ ] El precio sigue vivo (abre `enlace.txt` y compáralo).
- [ ] El texto no promete un precio cerrado: siempre con hora de comprobación.
- [ ] Vuelo y hotel se presentan como reservas separadas, nunca como paquete.
- [ ] El dossier de actividades está revisado: nada de datos inventados.
- [ ] Créditos de foto: revisa `CREDITOS_FOTOS.txt` y pega el crédito corto
  en el pie o en el primer comentario si hay fotos de Commons.
"""


def _carpeta(o: Oferta, base: Path | None = None) -> Path:
    raiz = base or OUT
    return raiz / datetime.now().strftime("%Y-%m-%d") / o.id


def _escenas_foto(o: Oferta, dossier: dict | None,
                  cfg: Config) -> list[tuple[str, str, str]]:
    """(kicker, titular, pie) de cada escena sobre foto.

    El nombre del destino nunca aparece aquí: la intriga es el gancho.
    El resumen del dossier abre y los ganchos de actividades siguen;
    la revelación (nombre + precio + ahorro) es la última escena.
    """
    resumen = (dossier or {}).get("resumen") or ""
    escenas = [("Escapada de fin de semana",
                resumen or "Esto está más cerca de lo que crees.",
                f"{o.noches} noches · desde {cfg.origen_nombre}")]
    acts = [a for a in (dossier or {}).get("actividades") or [] if a.get("titulo")]
    for act in acts[:2]:
        escenas.append(("", act.get("gancho") or act["titulo"], ""))
    while len(escenas) < 3:
        if len(escenas) == 1:
            escenas.append(("El plan", f"{o.noches} noches bien aprovechadas",
                            "itinerario día a día en el enlace de la bio"))
        else:
            escenas.append(("La pista", "lo sabrás en la última escena",
                            "quédate hasta el final"))
    return escenas


def _escribir_guion(o: Oferta, carpeta: Path,
                    escenas: list[tuple[str, str, str]]) -> None:
    """guion_reel.txt: qué sale en cada escena y cuánto dura."""
    frames = sorted((carpeta / "reel").glob("[0-9][0-9]_*.jpg"))
    durs = reel.duraciones_escena(frames)
    lineas = [
        f"GUION DEL REEL · {o.destino} ({o.destino_iata})",
        "=" * 46,
        f"Total: ~{sum(durs):.0f} s · {len(frames)} escenas · 1080x1920 mudo",
        "",
    ]
    t = 0.0
    for (nombre, pantalla, nota), dur in zip(escenas, durs):
        lineas.append(f"{t:04.1f}s – {t + dur:04.1f}s   {nombre}")
        lineas.append(f"          en pantalla: {pantalla}")
        if nota:
            lineas.append(f"          nota: {nota}")
        t += dur
    lineas += [
        "",
        "Regla del formato: las fotos generan la intriga; el nombre del",
        "destino, el precio y el ahorro se revelan en la última escena.",
        "Música: añádela en Instagram. Pie: caption.txt.",
        "",
    ]
    (carpeta / "guion_reel.txt").write_text("\n".join(lineas), encoding="utf-8")


def exportar_kit(o: Oferta, cfg: Config, base: Path | None = None,
                 gancho_id: str | None = None, sin_fotos: bool = False) -> Path:
    carpeta = _carpeta(o, base)
    es_demo = str(o.comprobado).startswith("DEMO")
    if es_demo and base is None:
        carpeta = OUT / "prueba_demo" / datetime.now().strftime("%Y-%m-%d") / o.id
    reel_dir = carpeta / "reel"
    reel_dir.mkdir(parents=True, exist_ok=True)
    # Si la carpeta se regenera, los fotogramas de la vez anterior no se mezclan.
    for viejo in reel_dir.glob("[0-9][0-9]_*.jpg"):
        viejo.unlink()

    dossier = destinos.utilizable(o.destino_iata)

    # El gancho ahora es la foto real del destino; el ahorro va solo al final.
    descargadas = []
    if getattr(cfg, "fotos_auto", True) and not sin_fotos:
        try:
            descargadas = fotos_mod.obtener_para_kit(
                o, reel_dir / "fotos", cfg, n=3, dossier=dossier)
        except Exception as e:  # noqa: BLE001
            print(f"  AVISO: sin fotos de {o.destino} ({e}); usando tarjetas.")
    con_fotos = len(descargadas) >= 2

    ganchos = social.ganchos(o, cfg)
    if gancho_id:
        gancho = next((g for g in ganchos if g["id"] == gancho_id), ganchos[0])
    elif con_fotos:
        gancho = next(g for g in ganchos if g["id"] == "destino")
    else:
        gancho = ganchos[0]

    feed = cards.tarjeta(o, cfg, h=1350)
    story = cards.tarjeta(o, cfg, h=1920)
    cta = cards.cierre(o, cfg)

    cards.guardar(feed, carpeta / "feed.jpg")
    cards.guardar(story, carpeta / "story.jpg")
    cards.guardar(story, carpeta / "telegram.jpg")

    escenas_guion: list[tuple[str, str, str]] = []
    _num = [0]

    def _escena(img, sufijo: str, pantalla: str, nota: str = "") -> None:
        _num[0] += 1
        nombre = f"{_num[0]:02d}_{sufijo}.jpg"
        cards.guardar(img, reel_dir / nombre)
        escenas_guion.append((nombre, pantalla, nota))

    if con_fotos:
        textos = _escenas_foto(o, dossier, cfg)
        for i, f in enumerate(descargadas):
            kicker, titular, pie_f = textos[i]
            _escena(cards.escena_foto(f.local, kicker, titular, pie_f, cfg),
                    "foto", " — ".join(x for x in (titular, pie_f) if x),
                    f"foto real: {f.autor} ({f.fuente}, {f.licencia})")
        if len(descargadas) == 2 and dossier:
            acts = cards.tarjeta_actividades(o, dossier, cfg, h=1920)
            _escena(acts, "actividades", "QUÉ HACER (tarjeta)",
                    "rellena el hueco entre las fotos y el cierre")
        _escena(cta, "cta",
                f"{o.total:.0f} € i/v · {round(o.descuento * 100)}% menos · bio",
                "el ahorro solo aparece aquí")
    else:
        _escena(cards.portada(o, cfg, gancho["texto"]), "hook",
                gancho["texto"], "gancho de texto (sin fotos disponibles)")
        _escena(story, "oferta", f"{o.total:.0f} € ida y vuelta",
                "tarjeta de la oferta")
        if dossier:
            acts = cards.tarjeta_actividades(o, dossier, cfg, h=1920)
            _escena(acts, "actividades", "QUÉ HACER (tarjeta)")
        _escena(cta, "cta", "Cómo lo pillas + enlace en bio")

    if dossier:
        acts_feed = cards.tarjeta_actividades(o, dossier, cfg, h=1350)
        cards.guardar(acts_feed, carpeta / "actividades.jpg")
        (carpeta / "destino.json").write_text(
            json.dumps(dossier, ensure_ascii=False, indent=2), encoding="utf-8")
        (carpeta / "actividades.txt").write_text(
            _texto_actividades(dossier), encoding="utf-8")

    _escribir_guion(o, carpeta, escenas_guion)

    (carpeta / "caption.txt").write_text(
        social.pie(o, cfg, gancho["id"]), encoding="utf-8")
    (carpeta / "hashtags.txt").write_text(
        social.hashtags(o, cfg) + "\n", encoding="utf-8")
    (carpeta / "dm.txt").write_text(social.dm(o, cfg) + "\n", encoding="utf-8")
    (carpeta / "telegram.txt").write_text(social.telegram(o, cfg) + "\n", encoding="utf-8")
    (carpeta / "ficha.txt").write_text(social.ficha(o, cfg) + "\n", encoding="utf-8")
    (carpeta / "enlace.txt").write_text(o.enlace + "\n", encoding="utf-8")
    (carpeta / "ganchos.json").write_text(
        json.dumps(ganchos, ensure_ascii=False, indent=2), encoding="utf-8")
    datos_oferta = o.a_dict()
    datos_oferta["modo"] = "DEMO" if str(o.comprobado).startswith("DEMO") else "REAL"
    datos_oferta["generada"] = datetime.now().date().isoformat()
    (carpeta / "oferta.json").write_text(
        json.dumps(datos_oferta, ensure_ascii=False, indent=2), encoding="utf-8")
    linea = hoteles.enlaces(o, cfg)
    url_vuelo, vuelo_afiliado = hoteles.vuelo(o, cfg)
    texto_afiliados = "\n\n".join(
        f"{e['nombre']} ({e['comision']})\n"
        f"  {'OK' if e['configurado'] else 'SIN IDENTIFICADOR: configura el id antes de publicar'}\n"
        f"  {e['url']}"
        for e in linea
    ) or "Sin plataformas de hotel configuradas."
    texto_afiliados += (
        f"\n\nVuelo\n  {'Red de afiliados' if vuelo_afiliado else 'Directo a la aerolínea (0% comisión)'}"
        f"\n  {url_vuelo}"
    )
    (carpeta / "afiliados.txt").write_text(texto_afiliados + "\n", encoding="utf-8")

    landing.escribir(o, cfg, carpeta)

    (carpeta / "PUBLICAR.md").write_text(
        CABECERA_PUBLICAR.format(destino=o.destino,
                                 ahora=datetime.now().strftime("%d/%m/%Y %H:%M")),
        encoding="utf-8")

    try:
        mp4 = reel.render_y_verificar(carpeta)
        reel.crear_readme_reel(carpeta)
        (carpeta / "REEL_PENDIENTE.txt").unlink(missing_ok=True)
        print(f"  Reel renderizado: {mp4.name} ({mp4.stat().st_size // 1024} KB)")
    except reel.ReelError as e:
        (carpeta / "reel.mp4").unlink(missing_ok=True)
        (carpeta / "REEL_PENDIENTE.txt").write_text(str(e) + "\n", encoding="utf-8")
        print(f"  AVISO: no se pudo renderizar el reel: {e}")

    return carpeta


# --------------------------------------------------------------------------- #
# Telegram
# --------------------------------------------------------------------------- #
def _multipart(campos: dict, archivos: dict) -> tuple[bytes, str]:
    frontera = "----dsh" + uuid.uuid4().hex
    cuerpo = bytearray()
    for k, v in campos.items():
        cuerpo += f"--{frontera}\r\n".encode()
        cuerpo += f'Content-Disposition: form-data; name="{k}"\r\n\r\n'.encode()
        cuerpo += f"{v}\r\n".encode()
    for k, (nombre, datos, tipo) in archivos.items():
        cuerpo += f"--{frontera}\r\n".encode()
        cuerpo += (f'Content-Disposition: form-data; name="{k}"; '
                   f'filename="{nombre}"\r\n').encode()
        cuerpo += f"Content-Type: {tipo}\r\n\r\n".encode()
        cuerpo += datos + b"\r\n"
    cuerpo += f"--{frontera}--\r\n".encode()
    return bytes(cuerpo), f"multipart/form-data; boundary={frontera}"


def enviar_telegram(o: Oferta, cfg: Config, imagen: Path) -> dict:
    """Publica la oferta en el canal. En dry-run solo escribe la previsualización."""
    texto = social.telegram(o, cfg)

    if cfg.dry_run or not cfg.telegram_token or not cfg.telegram_chat:
        destino = OUT / "telegram_preview.txt"
        destino.parent.mkdir(parents=True, exist_ok=True)
        destino.write_text(
            f"[DRY-RUN] canal={cfg.telegram_chat or '(sin configurar)'}\n"
            f"[imagen] {imagen}\n\n{texto}\n", encoding="utf-8")
        return {"ok": False, "dry_run": True, "vista_previa": str(destino)}

    url = f"https://api.telegram.org/bot{cfg.telegram_token}/sendPhoto"
    cuerpo, tipo = _multipart(
        {"chat_id": cfg.telegram_chat, "caption": texto, "parse_mode": "HTML"},
        {"photo": (imagen.name, imagen.read_bytes(), "image/jpeg")},
    )
    req = urllib.request.Request(url, data=cuerpo, headers={"Content-Type": tipo})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.loads(r.read().decode("utf-8"))
