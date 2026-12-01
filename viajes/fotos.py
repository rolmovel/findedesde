"""Fotos reales del destino para el reel, con licencia usable.

El nuevo gancho es la imagen, así que la fuente importa tanto como la foto:

- Pexels (PEXELS_API_KEY): uso libre incluso comercial, sin atribución
  obligatoria. Es la fuente preferida por calidad y por formato vertical.
- Wikimedia Commons (sin clave): solo se aceptan CC BY, CC BY-SA, CC0 y
  dominio público. La atribución es obligatoria: se escribe en
  CREDITOS_FOTOS.txt para pegarla en el pie o en el primer comentario.

Se descartan CC-NC y CC-ND: el reel promociona una oferta y no admite
derivados restringidos.
"""
from __future__ import annotations

import html
import json
import re
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from .core import UA

PEXELS_API = "https://api.pexels.com/v1/search"
UNSPLASH_API = "https://api.unsplash.com/search/photos"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"

# Requerido por las API guidelines de Unsplash: atribución con utm.
UTM = "utm_source=recomendadorviajes&utm_medium=referral"

# Wikimedia exige un UA descriptivo (robot policy): con el UA de navegador
# del proyecto responde 429. Para Commons va uno propio y honesto.
UA_BOT = "recomendadorviajes/1.0 (herramienta local de contenido de viajes)"


def _get_json_ua(url: str, ua: str, timeout: int = 20):
    req = urllib.request.Request(
        url, headers={"User-Agent": ua, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


class FotosError(RuntimeError):
    pass


@dataclass
class Foto:
    url: str
    autor: str
    fuente: str          # "unsplash" | "pexels" | "commons"
    licencia: str
    pagina: str          # URL de la ficha, para atribuir
    ancho: int = 0
    alto: int = 0
    calidad: bool = False  # Quality/Featured picture en Commons
    ping_descarga: str = ""  # endpoint download_location (Unsplash)
    local: Path | None = field(default=None, compare=False)

    @property
    def vertical(self) -> bool:
        return self.alto >= self.ancho > 0


# --------------------------------------------------------------------------- #
# Fuentes
# --------------------------------------------------------------------------- #
def buscar_pexels(consulta: str, clave: str, n: int = 6) -> list[Foto]:
    """Fotos verticales de Pexels. Uso libre sin atribución obligatoria."""
    params = urllib.parse.urlencode({
        "query": consulta,
        "per_page": max(n * 3, 12),
        "orientation": "portrait",
        "size": "large",
        "locale": "es-ES",
    })
    req = urllib.request.Request(
        f"{PEXELS_API}?{params}",
        headers={"Authorization": clave, "User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        datos = json.loads(r.read().decode("utf-8"))
    fotos = []
    for p in datos.get("photos") or []:
        src = p.get("src") or {}
        url = src.get("large2x") or src.get("large") or src.get("portrait")
        if not url:
            continue
        fotos.append(Foto(
            url=url,
            autor=(p.get("photographer") or "").strip() or "Pexels",
            fuente="pexels",
            licencia="Pexels License (uso libre)",
            pagina=p.get("url") or "",
            ancho=int(p.get("width") or 0),
            alto=int(p.get("height") or 0),
        ))
    return fotos[:n]


def buscar_unsplash(consulta: str, clave: str, n: int = 6) -> list[Foto]:
    """Fotos editoriales de Unsplash. Fuente de mayor calidad visual.

    Obliga a tres cosas (API guidelines): usar las URLs de la API, hacer
    ping a download_location al descargar y atribuir con enlace + utm.
    """
    params = urllib.parse.urlencode({
        "query": consulta,
        "per_page": max(n * 4, 20),
        "orientation": "portrait",
        "content_filter": "high",
    })
    req = urllib.request.Request(
        f"{UNSPLASH_API}?{params}",
        headers={"Authorization": f"Client-ID {clave}", "User-Agent": UA},
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        datos = json.loads(r.read().decode("utf-8"))
    fotos = []
    for p in datos.get("results") or []:
        urls = p.get("urls") or {}
        url = urls.get("full") or urls.get("regular")
        if not url:
            continue
        usuario = p.get("user") or {}
        links = p.get("links") or {}
        fotos.append(Foto(
            url=url,
            autor=(usuario.get("name") or "").strip() or "Unsplash",
            fuente="unsplash",
            licencia="Unsplash License (uso libre)",
            pagina=f"{links.get('html', '')}?{UTM}" if links.get("html") else "",
            ancho=int(p.get("width") or 0),
            alto=int(p.get("height") or 0),
            ping_descarga=links.get("download_location") or "",
        ))
    return fotos[:n]


def _licencia_commons_ok(corta: str) -> bool:
    """Solo CC0, dominio público, CC BY y CC BY-SA. Nada de NC ni ND."""
    t = (corta or "").lower()
    if not t:
        return False
    if "nc" in t or "nd" in t or "noncommercial" in t or "non-free" in t:
        return False
    return ("cc0" in t or "public domain" in t or "cc-zero" in t
            or t.startswith("cc by"))


def _limpia_html(t: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", t or "")).strip()


def buscar_commons(consulta: str, n: int = 6) -> list[Foto]:
    """Fotos de Wikimedia Commons con licencia reutilizable."""
    params = urllib.parse.urlencode({
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrsearch": f"{consulta} filetype:bitmap",
        "gsrnamespace": "6",
        "gsrlimit": str(max(n * 5, 25)),
        "prop": "imageinfo|categories",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1600",
        "cllimit": "50",
    })
    datos = _get_json_ua(f"{COMMONS_API}?{params}", UA_BOT)
    paginas = list((datos.get("query") or {}).get("pages", {}).values())
    fotos = []
    for p in paginas:
        info = (p.get("imageinfo") or [{}])[0]
        cats = " ".join(c.get("title", "") for c in (p.get("categories") or []))
        calidad = ("Quality images" in cats or "Featured pictures" in cats)
        meta = info.get("extmetadata") or {}
        licencia = _limpia_html((meta.get("LicenseShortName") or {}).get("value", ""))
        if not _licencia_commons_ok(licencia):
            continue
        if info.get("mime") not in ("image/jpeg", "image/png"):
            continue
        if min(info.get("width") or 0, info.get("height") or 0) < 800:
            continue
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        autor = _limpia_html((meta.get("Artist") or {}).get("value", ""))
        fotos.append(Foto(
            url=url,
            autor=autor or "Wikimedia Commons",
            fuente="commons",
            licencia=licencia,
            pagina=info.get("descriptionurl") or "",
            ancho=int(info.get("width") or 0),
            alto=int(info.get("height") or 0),
            calidad=calidad,
        ))
    # Impacto primero: quality/featured > vertical > relevancia de búsqueda.
    # `paginas` llega en orden de relevancia, así que no se reordena por
    # resolución: solo se promueven calidad y formato vertical.
    fotos.sort(key=lambda f: (not f.calidad, not f.vertical))
    return fotos[:n]


# --------------------------------------------------------------------------- #
# Descarga y créditos
# --------------------------------------------------------------------------- #
def descargar(fotos: list[Foto], carpeta: Path, n: int = 3) -> list[Foto]:
    carpeta.mkdir(parents=True, exist_ok=True)
    buenas = []
    for f in fotos:
        if len(buenas) >= n:
            break
        destino = carpeta / f"foto_{len(buenas) + 1:02d}.jpg"
        try:
            ua = UA_BOT if f.fuente == "commons" else UA
            req = urllib.request.Request(f.url, headers={"User-Agent": ua})
            with urllib.request.urlopen(req, timeout=30) as r:
                datos = r.read()
            if len(datos) < 25_000:
                continue
            tmp = destino.with_suffix(".bin")
            tmp.write_bytes(datos)
            with Image.open(tmp) as im:
                im.convert("RGB").save(destino, "JPEG", quality=92, optimize=True)
            tmp.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            continue
        f.local = destino
        buenas.append(f)
    return buenas


def texto_creditos(fotos: list[Foto]) -> str:
    lineas = [
        "FOTOS DEL REEL · créditos y licencias",
        "=" * 46,
        "",
        "Unsplash: la API exige atribuir — pega el crédito corto en el pie",
        "o en el primer comentario.",
        "Pexels: uso libre, atribución no obligatoria (se agradece).",
        "Wikimedia Commons: crédito obligatorio para CC BY / CC BY-SA.",
        "",
    ]
    for i, f in enumerate(fotos, 1):
        nombre = f.local.name if f.local else f"foto_{i:02d}.jpg"
        lineas += [
            f"{i}. {nombre}",
            f"   Autor: {f.autor}",
            f"   Fuente: {f.fuente} · Licencia: {f.licencia}",
            f"   Ficha: {f.pagina}",
            "",
        ]
    autores = ", ".join(dict.fromkeys(f.autor for f in fotos))
    lineas += [
        "Crédito corto para pegar:",
        f"Fotos: {autores} ({', '.join(dict.fromkeys(f.fuente for f in fotos))})",
        "",
    ]
    return "\n".join(lineas)


def consulta_destino(destino: str, pais: str = "") -> str:
    return f"{destino} {pais}".strip()


def _buscar(corta: str, larga: str, clave_unsplash: str, clave_pexels: str,
            n: int) -> list[Foto]:
    """Unsplash > Pexels > Commons. Solo se consulta lo que hay clave.

    `corta` (la ciudad a secas) rinde mejor en Unsplash/Pexels, cuyo
    contenido está en inglés; `larga` (ciudad + país) desambigua en Commons.
    """
    salida: list[Foto] = []
    if clave_unsplash:
        try:
            salida = buscar_unsplash(corta, clave_unsplash, n=n)
        except Exception:  # noqa: BLE001
            salida = []
    if len(salida) < n and clave_pexels:
        try:
            salida += buscar_pexels(corta, clave_pexels, n=n)
        except Exception:  # noqa: BLE001
            pass
    if len(salida) < n:
        try:
            salida += buscar_commons(larga, n=n)
        except Exception:  # noqa: BLE001
            pass
    return salida


def _ping_descargas(fotos: list[Foto], clave_unsplash: str) -> None:
    """Unsplash pide avisar de cada descarga en download_location."""
    if not clave_unsplash:
        return
    for f in fotos:
        if f.fuente == "unsplash" and f.ping_descarga:
            try:
                req = urllib.request.Request(
                    f.ping_descarga,
                    headers={"Authorization": f"Client-ID {clave_unsplash}",
                             "User-Agent": UA})
                urllib.request.urlopen(req, timeout=10).read()
            except Exception:  # noqa: BLE001
                pass


def obtener(consulta: str, carpeta: Path, clave_pexels: str = "",
            clave_unsplash: str = "", n: int = 3,
            consultas_extra: tuple[str, ...] = (),
            consulta_stock: str = "") -> list[Foto]:
    """Descarga hasta n fotos usables.

    `consultas_extra` va primero: son términos por escena del dossier
    (p. ej. "Clifton Suspension Bridge") y dan una foto cada una, para que
    la imagen cuadre con el texto que le cae encima.
    """
    corta = consulta_stock or consulta.split()[0]
    candidatas: list[Foto] = []
    vistos: set[str] = set()

    def _libre(res: list[Foto], solo_stock: bool = False) -> Foto | None:
        return next((f for f in res
                     if f.url not in vistos
                     and (not solo_stock or f.fuente != "commons")), None)

    for q in consultas_extra:
        if len(candidatas) >= n:
            break
        # Orden de preferencia por escena: stock con la consulta específica,
        # stock con la ciudad, y solo entonces Commons (calidad menor).
        res = _buscar(q, q, clave_unsplash, clave_pexels, 3)
        pick = _libre(res, solo_stock=True)
        if pick is None:
            res2 = _buscar(corta, consulta, clave_unsplash, clave_pexels, 3)
            pick = _libre(res2, solo_stock=True)
            if pick is None:
                pick = _libre(res) or _libre(res2)
        if pick:
            vistos.add(pick.url)
            candidatas.append(pick)
    if len(candidatas) < n:
        for f in _buscar(corta, consulta, clave_unsplash, clave_pexels, n):
            if len(candidatas) >= n:
                break
            if f.url not in vistos:
                vistos.add(f.url)
                candidatas.append(f)
    fotos = descargar(candidatas, carpeta, n=n)
    _ping_descargas(fotos, clave_unsplash)
    return fotos


def obtener_para_kit(o, carpeta_fotos: Path, cfg, n: int = 3,
                     dossier: dict | None = None) -> list[Foto]:
    """Fotos del destino de la oferta + fichero de créditos en el kit."""
    consulta = consulta_destino(o.destino, o.pais)
    extras = tuple(q for q in ((dossier or {}).get("fotos") or []) if q)
    fotos = obtener(consulta, carpeta_fotos,
                    clave_pexels=getattr(cfg, "pexels_key", ""),
                    clave_unsplash=getattr(cfg, "unsplash_key", ""),
                    n=n, consultas_extra=extras,
                    consulta_stock=(dossier or {}).get("ciudad") or o.destino)
    (carpeta_fotos.parent.parent / "CREDITOS_FOTOS.txt").write_text(
        texto_creditos(fotos), encoding="utf-8")
    return fotos
