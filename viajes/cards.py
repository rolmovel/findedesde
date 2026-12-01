"""Render de piezas gráficas: post de feed, story y fotogramas de reel.

Todo con Pillow, sin dependencias externas. Si algún día hay ffmpeg instalado,
se puede convertir la secuencia en MP4 (ver publish.py).
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .core import MESES, DIAS, Oferta, Config, fecha_corta

# --------------------------------------------------------------------------- #
# Paleta
# --------------------------------------------------------------------------- #
FONDO_A = (9, 19, 27)
FONDO_B = (17, 44, 54)
ACENTO = (255, 205, 92)
ACENTO_FUERTE = (255, 114, 61)
TEXTO = (246, 248, 250)
APAGADO = (146, 163, 175)

_CANDIDATOS_NEGRITA = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\calibrib.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]
_CANDIDATOS_NORMAL = [
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\arial.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]

_cache_fuentes: dict[tuple[int, bool], ImageFont.FreeTypeFont] = {}


def fuente(tam: int, negrita: bool = False) -> ImageFont.FreeTypeFont:
    tam = max(8, int(tam))
    clave = (tam, negrita)
    if clave in _cache_fuentes:
        return _cache_fuentes[clave]
    for ruta in (_CANDIDATOS_NEGRITA if negrita else _CANDIDATOS_NORMAL):
        if Path(ruta).exists():
            f = ImageFont.truetype(ruta, tam)
            break
    else:
        f = ImageFont.load_default()
    _cache_fuentes[clave] = f
    return f


# --------------------------------------------------------------------------- #
# Primitivas
# --------------------------------------------------------------------------- #
def _gradiente(w: int, h: int) -> Image.Image:
    img = Image.new("RGB", (w, h), FONDO_A)
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(FONDO_A[i] + (FONDO_B[i] - FONDO_A[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    return img


def _glow(img: Image.Image, centro, radio, color, alfa=60) -> Image.Image:
    capa = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    x, y = centro
    d.ellipse([x - radio, y - radio, x + radio, y + radio], fill=color + (alfa,))
    capa = capa.filter(ImageFilter.GaussianBlur(radio / 2.2))
    return Image.alpha_composite(img.convert("RGBA"), capa).convert("RGB")


def ancho(d: ImageDraw.ImageDraw, t: str, f) -> float:
    caja = d.textbbox((0, 0), t, font=f)
    return caja[2] - caja[0]


def envolver(d: ImageDraw.ImageDraw, t: str, f, max_w: float) -> list[str]:
    # Se parte solo por espacios normales: el espacio duro (\u00a0) mantiene
    # unido el importe con su símbolo ("55 €" nunca se separa).
    palabras, lineas, actual = t.split(" "), [], ""
    palabras = [p for p in palabras if p]
    for p in palabras:
        prueba = f"{actual} {p}".strip()
        if ancho(d, prueba, f) <= max_w or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)
    return lineas


def _ajustar(d, t: str, tam: float, max_w: float, negrita=True, minimo=18):
    """Baja el tamaño hasta que el texto quepa en una línea."""
    while tam > minimo and ancho(d, t, fuente(tam, negrita)) > max_w:
        tam *= 0.94
    return fuente(tam, negrita), tam


def _centrado(d, y, t, f, color, ancho_total=1080, anchor="ma"):
    d.text((ancho_total // 2, y), t, font=f, fill=color, anchor=anchor)


def _badge(img, cx, y, texto, f, fondo=ACENTO, tinta=(12, 22, 28)) -> Image.Image:
    d = ImageDraw.Draw(img)
    w = ancho(d, texto, f) + 56
    h = f.size + 30
    caja = [cx - w / 2, y, cx + w / 2, y + h]
    d.rounded_rectangle(caja, radius=h / 2, fill=fondo)
    d.text((cx, y + h / 2), texto, font=f, fill=tinta, anchor="mm")
    return img


def _fechas(o: Oferta) -> str:
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    return f"{fecha_corta(a)} → {fecha_corta(b)}"


def _importe(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


# --------------------------------------------------------------------------- #
# Tarjeta principal
# --------------------------------------------------------------------------- #
def tarjeta(o: Oferta, cfg: Config, h: int = 1350) -> Image.Image:
    """Pieza principal. h=1350 feed 4:5, h=1920 story."""
    W = 1080
    sy = h / 1350.0
    fs = min(1.28, sy)
    img = _gradiente(W, h)
    img = _glow(img, (W // 2, int(620 * sy)), int(430 * fs), ACENTO, 34)
    d = ImageDraw.Draw(img)

    # Barra superior
    d.rectangle([0, 0, W, max(8, int(10 * fs))], fill=ACENTO_FUERTE)

    y = 78 * sy
    f_et = fuente(30 * fs, True)
    d.text((72, y), "VIAJE ESTRELLA", font=f_et, fill=ACENTO, anchor="la")
    f_sub = fuente(30 * fs)
    d.text((W - 72, y + 4 * fs), f"desde {cfg.origen_nombre}", font=f_sub, fill=APAGADO, anchor="ra")

    # Destino
    y = 150 * sy
    f_dest, tam = _ajustar(d, o.destino.upper(), 112 * fs, W - 144)
    lineas = envolver(d, o.destino.upper(), f_dest, W - 144)
    for linea in lineas:
        d.text((72, y), linea, font=f_dest, fill=TEXTO, anchor="la")
        y += tam * 1.03
    f_pais = fuente(36 * fs)
    d.text((72, y + 16 * fs), o.pais, font=f_pais, fill=APAGADO, anchor="la")

    # Precio (número y símbolo comparten línea base)
    y = 470 * sy
    f_num = fuente(238 * fs, True)
    f_euro = fuente(120 * fs, True)
    num = _importe(o.total)
    w_num = ancho(d, num, f_num)
    w_eur = ancho(d, "€", f_euro)
    hueco = 14 * fs
    total_w = w_num + hueco + w_eur
    x0 = (W - total_w) / 2
    base = y + f_num.size * 0.78
    d.text((x0, base), num, font=f_num, fill=ACENTO, anchor="ls")
    d.text((x0 + w_num + hueco, base), "€", font=f_euro, fill=ACENTO, anchor="ls")

    y = 780 * sy
    _centrado(d, y, "ida y vuelta · por persona", fuente(34 * fs), APAGADO)

    # Separador
    y = 862 * sy
    d.line([(120, y), (W - 120, y)], fill=(255, 255, 255, 40), width=max(1, int(2 * fs)))

    # Ruta y horarios
    y = 910 * sy
    _centrado(d, y, f"{o.origen}  →  {o.destino_iata}", fuente(58 * fs, True), TEXTO)

    y = 995 * sy
    ida = date.fromisoformat(o.fecha_ida)
    vuelta = date.fromisoformat(o.fecha_vuelta)
    detalle = (f"{DIAS[ida.weekday()]} {ida.day} {o.hora_ida}"
               f"   ·   {DIAS[vuelta.weekday()]} {vuelta.day} {o.hora_vuelta}")
    f_det, _ = _ajustar(d, detalle, 34 * fs, W - 150, negrita=False)
    _centrado(d, y, detalle, f_det, TEXTO)

    y = 1062 * sy
    noches = f"{o.noches} noches · vuelo directo"
    _centrado(d, y, noches, fuente(32 * fs), APAGADO)

    # Insignia de ahorro
    if o.descuento >= 0.15 and o.base_mediana:
        texto = f"{round(o.descuento * 100)}% por debajo de lo normal"
        img = _badge(img, W // 2, 1130 * sy, texto, fuente(32 * fs, True))
        d = ImageDraw.Draw(img)

    # Pie
    f_pie = fuente(26 * fs)
    _centrado(d, h - 96 * sy, f"Precio comprobado el {o.comprobado} · puede cambiar", f_pie, APAGADO)
    _centrado(d, h - 56 * sy, cfg.handle, fuente(32 * fs, True), TEXTO)
    return img


# --------------------------------------------------------------------------- #
# Fotogramas para el reel / story
# --------------------------------------------------------------------------- #
def portada(o: Oferta, cfg: Config, titular: str) -> Image.Image:
    """Primer fotograma del reel: el gancho a pantalla completa."""
    W, H = 1080, 1920
    img = _gradiente(W, H)
    img = _glow(img, (W // 2, H // 2), 520, ACENTO_FUERTE, 26)
    d = ImageDraw.Draw(img)

    f, tam = fuente(96, True), 96
    lineas = envolver(d, titular, f, W - 170)
    while len(lineas) * tam * 1.08 > 1000 and tam > 40:
        tam *= 0.93
        f = fuente(tam, True)
        lineas = envolver(d, titular, f, W - 170)

    alto = len(lineas) * tam * 1.08
    y = (H - alto) / 2 - 60
    for linea in lineas:
        d.text((W // 2, y), linea, font=f, fill=TEXTO, anchor="ma")
        y += tam * 1.08

    f_pie = fuente(34)
    d.text((W // 2, H - 230), cfg.handle, font=fuente(38, True), fill=ACENTO, anchor="ma")
    d.text((W // 2, H - 160), "oferta completa: enlace en mi perfil", font=f_pie, fill=TEXTO, anchor="ma")
    d.text((W // 2, H - 105), "desliza para ver el precio", font=fuente(28), fill=APAGADO, anchor="ma")
    return img


def _foto_portada(foto: Path, w: int = 1080, h: int = 1920) -> Image.Image:
    """Foto real a sangre en 9:16, con veladura para que el texto se lea."""
    with Image.open(foto) as im:
        im = im.convert("RGB")
        ratio = max(w / im.width, h / im.height)
        im = im.resize((round(im.width * ratio), round(im.height * ratio)),
                       Image.Resampling.LANCZOS)
        x = (im.width - w) // 2
        y = (im.height - h) // 2
        base = im.crop((x, y, x + w, y + h)).convert("RGBA")

    # Veladura inferior (texto) y un toque arriba (status bar de Instagram).
    velo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dv = ImageDraw.Draw(velo)
    for yy in range(h):
        t = yy / (h - 1)
        a_inf = int(215 * max(0.0, (t - 0.42) / 0.58) ** 1.4)
        a_sup = int(90 * max(0.0, (0.16 - t) / 0.16))
        dv.line([(0, yy), (w, yy)], fill=(5, 10, 14, min(255, a_inf + a_sup)))
    return Image.alpha_composite(base, velo).convert("RGB")


def escena_foto(foto: Path, kicker: str, titular: str, pie: str,
                cfg: Config, h: int = 1920) -> Image.Image:
    """Fotograma a sangre sobre foto real: la imagen es el gancho.

    Nada de precio aquí: solo nombre, contexto y la promesa del plan.
    """
    W, H = 1080, h
    img = _foto_portada(foto, W, H)
    d = ImageDraw.Draw(img)

    y = H - 640
    if kicker:
        f_k = fuente(30, True)
        w_k = ancho(d, kicker.upper(), f_k) + 44
        d.rounded_rectangle([(W - w_k) / 2, y, (W + w_k) / 2, y + 58],
                            radius=29, outline=ACENTO, width=3)
        d.text((W // 2, y + 29), kicker.upper(), font=f_k, fill=ACENTO, anchor="mm")
        y += 92

    f_t, tam = fuente(92, True), 92
    lineas = envolver(d, titular, f_t, W - 140)
    while len(lineas) * tam * 1.06 > 430 and tam > 40:
        tam *= 0.93
        f_t = fuente(tam, True)
        lineas = envolver(d, titular, f_t, W - 140)
    for linea in lineas:
        d.text((W // 2, y), linea, font=f_t, fill=TEXTO, anchor="ma")
        y += tam * 1.06

    if pie:
        y += 26
        for linea in envolver(d, pie, fuente(36), W - 160):
            d.text((W // 2, y), linea, font=fuente(36), fill=(225, 232, 238), anchor="ma")
            y += 50

    d.text((W // 2, H - 92), cfg.handle, font=fuente(34, True), fill=ACENTO, anchor="ma")
    return img


def cierre(o: Oferta, cfg: Config) -> Image.Image:
    """Último fotograma: aquí y solo aquí va el mensaje del ahorro."""
    W, H = 1080, 1920
    img = _gradiente(W, H)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, 10], fill=ACENTO_FUERTE)
    d.text((W // 2, 300), "CÓMO LO PILLAS", font=fuente(64, True), fill=ACENTO, anchor="ma")

    pasos = [
        ("1", "Mira el vuelo"),
        ("2", "Elige hotel esas fechas"),
        ("3", "Reserva cada cosa en su web"),
    ]
    y = 480
    for num, texto in pasos:
        d.ellipse([150, y, 240, y + 90], fill=ACENTO)
        d.text((195, y + 45), num, font=fuente(46, True), fill=(12, 22, 28), anchor="mm")
        d.text((290, y + 45), texto, font=fuente(46, True), fill=TEXTO, anchor="lm")
        y += 150

    d.rounded_rectangle([90, 1080, W - 90, 1370], radius=40,
                        outline=ACENTO, width=6)
    d.text((W // 2, 1145), "OFERTA COMPLETA EN LA BIO", font=fuente(48, True), fill=TEXTO, anchor="ma")
    d.text((W // 2, 1225), "toca el enlace de mi perfil", font=fuente(38, True), fill=ACENTO, anchor="ma")
    d.text((W // 2, 1300), "vuelo + hotel + plan del finde",
           font=fuente(30), fill=APAGADO, anchor="ma")

    # El cierre del arco: primero se revela el destino, después la cifra.
    f_rev, tam_rev = _ajustar(d, o.destino.upper(), 76, W - 150)
    d.text((W // 2, 1475), o.destino.upper(), font=f_rev, fill=ACENTO, anchor="ma")
    d.text((W // 2, 1475 + tam_rev * 1.15), f"{o.noches} noches · ida y vuelta",
           font=fuente(34), fill=TEXTO, anchor="ma")
    d.text((W // 2, 1600), f"{_importe(o.total)} € por persona",
           font=fuente(46, True), fill=TEXTO, anchor="ma")
    if o.base_mediana and o.descuento >= 0.15:
        ahorro = o.base_mediana - o.total
        d.text((W // 2, 1648),
               f"{round(o.descuento * 100)}% menos de lo normal: "
               f"te ahorras {_importe(ahorro)} €",
               font=fuente(34), fill=ACENTO, anchor="ma")

    d.text((W // 2, H - 190), cfg.handle, font=fuente(38, True), fill=TEXTO, anchor="ma")
    d.text((W // 2, H - 120), "precios comprobados a mano, no inventados",
           font=fuente(28), fill=APAGADO, anchor="ma")
    return img


# --------------------------------------------------------------------------- #
# Tarjeta de actividades
# --------------------------------------------------------------------------- #
def tarjeta_actividades(o: Oferta, dossier: dict, cfg: Config, h: int = 1350) -> Image.Image:
    """Qué hacer en el destino. La pieza que hace que el post se guarde."""
    W = 1080
    sy = h / 1350.0
    fs = min(1.28, sy)
    img = _gradiente(W, h)
    img = _glow(img, (W // 2, int(340 * sy)), int(360 * fs), ACENTO, 26)
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, W, max(8, int(10 * fs))], fill=ACENTO_FUERTE)

    d.text((72, 74 * sy), "QUÉ HACER EN", font=fuente(30 * fs, True), fill=ACENTO, anchor="la")

    f_ciudad, _ = _ajustar(d, dossier["ciudad"].upper(), 84 * fs, W - 144)
    d.text((72, 128 * sy), dossier["ciudad"].upper(), font=f_ciudad, fill=TEXTO, anchor="la")

    actividades = [a for a in dossier.get("actividades") or [] if a.get("titulo")][:5]
    y = (262 * sy)
    alto_fila = (h - 262 * sy - 150 * sy) / max(1, len(actividades))

    for i, act in enumerate(actividades, start=1):
        cy = y + alto_fila / 2
        r = 27 * fs
        d.ellipse([72, cy - r, 72 + 2 * r, cy + r], fill=ACENTO)
        d.text((72 + r, cy + 2 * fs), str(i), font=fuente(30 * fs, True),
               fill=(12, 22, 28), anchor="mm")

        f_tit, tam_tit = _ajustar(d, act["titulo"], 38 * fs, W - 240, minimo=22)
        d.text((160, cy - 46 * fs), act["titulo"], font=f_tit, fill=TEXTO, anchor="la")

        gancho = act.get("gancho") or ""
        if gancho:
            f_g = fuente(26 * fs)
            linea = gancho if ancho(d, gancho, f_g) <= W - 240 else gancho[:64].rstrip() + "…"
            d.text((160, cy + 12 * fs), linea, font=f_g, fill=APAGADO, anchor="la")

        y += alto_fila

    d.text((W // 2, h - 92 * sy), "Itinerario por días en el enlace de la bio",
           font=fuente(27 * fs), fill=APAGADO, anchor="ma")
    d.text((W // 2, h - 52 * sy), cfg.handle, font=fuente(30 * fs, True), fill=TEXTO, anchor="ma")
    return img


# --------------------------------------------------------------------------- #
# Guardado
# --------------------------------------------------------------------------- #
def guardar(img: Image.Image, ruta: Path, calidad: int = 92) -> Path:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    img.convert("RGB").save(ruta, "JPEG", quality=calidad, optimize=True)
    return ruta
