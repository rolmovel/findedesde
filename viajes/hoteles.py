"""Enlaces de afiliado a buscadores de hotel, anclados a las fechas de la oferta.

Cada plataforma usa su propio parámetro de identificación. Aquí se guardan como
plantillas para que puedas pegar exactamente la que te dé tu panel de afiliado
sin tocar el código.

Si una plataforma no tiene identificador configurado, el enlace se genera igual
pero se marca como tal: sirve para probar, no para cobrar.
"""
from __future__ import annotations

from urllib.parse import quote, quote_plus

from .core import Config, Oferta

NOMBRES = {
    "hotellook": "Hotellook",
    "booking": "Booking",
    "agoda": "Agoda",
    "expedia": "Expedia",
}

# La comisión es orientativa y depende del acuerdo de cada cuenta.
COMISION = {
    "hotellook": "red de afiliados (Travelpayouts)",
    "booking": "~4% del importe de la estancia",
    "agoda": "~4-7% según mercado",
    "expedia": "~2-4%",
}

PLANTILLAS = {
    # Booking ya no tiene programa directo: el alta va por CJ y el enlace bueno
    # suele ser el deep link de CJ envolviendo la URL de búsqueda. Si usas el
    # wrapper, pega su plantilla en config.json y deja {destino_url} dentro.
    "booking": (
        "https://www.booking.com/searchresults.es.html?ss={destino}"
        "&checkin={entrada}&checkout={salida}&group_adults={adultos}"
        "&no_rooms=1&selected_currency=EUR&aid={id}&label={subid}"
    ),
    # MUERTO: Hotellook cerró su programa el 20-oct-2025 (marca discontinuada).
    # Los enlaces nuevos llevan a una página de error. No reactivar; la plantilla
    # se conserva solo como referencia. Booking sigue vivo vía Travelpayouts.
    "hotellook": (
        "https://search.hotellook.com/hotels?destination={destino}"
        "&checkIn={entrada}&checkOut={salida}&adults={adultos}&marker={id}"
    ),
    "agoda": (
        "https://www.agoda.com/search?textToSearch={destino}"
        "&checkIn={entrada}&los={noches}&adults={adultos}&cid={id}"
    ),
    "expedia": (
        "https://www.expedia.es/Hotel-Search?destination={destino}"
        "&startDate={entrada}&endDate={salida}&adults={adultos}&affcid={id}"
    ),
}

# Orden de preferencia: el primero configurado manda.
# hotellook queda fuera: su programa cerró en 2025 y los enlaces devuelven error.
ORDEN = ["booking", "agoda", "expedia"]


def subid(o: Oferta, cfg: Config) -> str:
    """Etiqueta de seguimiento por oferta, para saber qué publicación convierte."""
    base = f"{o.origen}-{o.destino_iata}-{o.fecha_ida[5:].replace('-', '')}"
    prefijo = getattr(cfg, "subid_prefijo", "") or ""
    return f"{prefijo}{base}".lower()[:30]


def enlaces(o: Oferta, cfg: Config, adultos: int = 2) -> list[dict]:
    """Devuelve un enlace por plataforma, ya con fechas y destino aplicados."""
    configurados = cfg.afiliados or {}
    salida = []

    for clave in ORDEN:
        # Si hay configuración de afiliados, solo cuentan las plataformas
        # declaradas en ella: promocionar una sola no debe arrastrar las demás.
        if configurados and clave not in configurados:
            continue
        conf = configurados.get(clave) or {}
        if conf.get("activo") is False:
            continue

        plantilla = conf.get("plantilla") or PLANTILLAS[clave]
        identificador = str(conf.get("id") or "").strip()

        parametros = {
            "destino": quote_plus(o.destino),
            "entrada": o.fecha_ida,
            "salida": o.fecha_vuelta,
            "noches": o.noches,
            "adultos": adultos,
            "id": identificador,
            "subid": subid(o, cfg),
            "destino_url": "",
        }

        try:
            # Si la plantilla es un wrapper (deep link de CJ), dentro va la URL
            # de búsqueda de la plataforma, codificada.
            if "{destino_url}" in plantilla:
                interna = PLANTILLAS[clave].format(**parametros)
                parametros["destino_url"] = quote(interna, safe="")
            url = plantilla.format(**parametros)
        except KeyError:
            # Plantilla propia con un marcador desconocido: se ignora
            continue

        salida.append({
            "clave": clave,
            "nombre": NOMBRES[clave],
            "url": url,
            "comision": COMISION[clave],
            "configurado": bool(identificador),
        })

    return salida


def principal(o: Oferta, cfg: Config, adultos: int = 2) -> dict | None:
    """Primer enlace con identificador; si no hay ninguno, el primero disponible."""
    todos = enlaces(o, cfg, adultos)
    for e in todos:
        if e["configurado"]:
            return e
    return todos[0] if todos else None


def vuelo(o: Oferta, cfg: Config, adultos: int = 1) -> tuple[str, bool]:
    """Enlace del vuelo: por red de afiliados si está configurada, si no directo.

    Devuelve (url, es_afiliado). Vender el vuelo por una OTA que paga comisión
    rinde poco (~1%), pero algo es; si no hay plantilla, se va a la aerolínea.
    """
    conf = (cfg.afiliados or {}).get("vuelos") or {}
    plantilla = conf.get("plantilla") or ""
    identificador = str(conf.get("id") or "").strip()
    if not plantilla or not identificador:
        return o.enlace, False
    try:
        url = plantilla.format(
            origen=o.origen,
            destino=quote_plus(o.destino),
            iata=o.destino_iata,
            entrada=o.fecha_ida,
            salida=o.fecha_vuelta,
            adultos=adultos,
            id=identificador,
        )
    except KeyError:
        return o.enlace, False
    return url, True


def resumen(o: Oferta, cfg: Config, adultos: int = 2) -> str:
    """Texto corto para pie o DM."""
    e = principal(o, cfg, adultos)
    if not e:
        return ""
    return f"Hoteles en {o.destino} del {o.fecha_ida} al {o.fecha_vuelta}: {e['url']}"
