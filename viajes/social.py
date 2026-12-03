"""Textos: ganchos, pie de publicación, hashtags y respuesta de DM.

Todo determinista a partir de los datos reales de la oferta. Nada de precios
inventados: si un dato no existe, la frase no se genera.
"""
from __future__ import annotations

import unicodedata
from datetime import date

from . import destinos, hoteles
from .core import MESES, DIAS, Oferta, Config, fecha_corta

HASHTAGS_BASE = [
    "viajesbaratos", "chollosviajes", "escapadas", "findesemana",
    "oferta", "viajar", "trip", "vuelosbaratos",
]


def _imp(v: float) -> str:
    return f"{v:,.0f}".replace(",", ".")


def _e(v: float) -> str:
    """Importe con espacio duro: el símbolo nunca salta de línea solo."""
    return f"{_imp(v)}\u00a0€"


def _sin_acentos(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", t)
                   if unicodedata.category(c) != "Mn")


def _slug(t: str) -> str:
    return "".join(c for c in _sin_acentos(t).lower() if c.isalnum())


def _fechas(o: Oferta) -> str:
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    return f"{fecha_corta(a)} → {fecha_corta(b)}"


# --------------------------------------------------------------------------- #
# Ganchos
# --------------------------------------------------------------------------- #
def ganchos(o: Oferta, cfg: Config) -> list[dict]:
    """Ganchos construidos solo con datos de la oferta.

    Nada de "sale a la mitad que el puente" si no se ha medido: cada frase
    tiene que poder defenderse abriendo el enlace.
    """
    salida = []

    dossier = destinos.utilizable(o.destino_iata)
    resumen = (dossier or {}).get("resumen") or ""
    salida.append({
        "id": "destino",
        "etiqueta": "foto real",
        "texto": (resumen if resumen else
                  f"Esto es {o.destino} en {o.noches} noches."),
    })

    if o.base_mediana and o.descuento >= 0.15:
        salida.append({
            "id": "comparativa",
            "etiqueta": "comparación",
            "texto": (f"Lo normal en esta ruta: {_e(o.base_mediana)}. "
                      f"Hoy: {_e(o.total)}."),
        })

    salida.append({
        "id": "precio",
        "etiqueta": "precio directo",
        "texto": (f"{o.destino}, {o.noches} noches. "
                  f"Vuelo ida y vuelta: {_e(o.total)}."),
    })

    if o.base_mediana and o.descuento >= 0.15:
        ahorro = o.base_mediana - o.total
        salida.append({
            "id": "ahorro",
            "etiqueta": "ahorro en euros",
            "texto": f"Te ahorras {_e(ahorro)} sobre lo habitual en esta ruta.",
        })

    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    salida.append({
        "id": "horario",
        "etiqueta": "horarios",
        "texto": (f"Sales el {DIAS[a.weekday()]} {a.day} a las {o.hora_ida} "
                  f"y vuelves el {DIAS[b.weekday()]} {b.day} a las {o.hora_vuelta}."),
    })

    return salida


# --------------------------------------------------------------------------- #
# Pie de publicación
# --------------------------------------------------------------------------- #
def hashtags(o: Oferta, cfg: Config) -> str:
    propios = [_slug(o.destino), _slug(o.origen_nombre)]
    pais = _slug(o.pais) if o.pais else ""
    etiquetas = list(dict.fromkeys(
        [p for p in propios + [pais] + HASHTAGS_BASE if p]
    ))
    return " ".join(f"#{e}" for e in etiquetas[:12])


def pie(o: Oferta, cfg: Config, gancho_id: str | None = None) -> str:
    gs = ganchos(o, cfg)
    g = next((x for x in gs if x["id"] == gancho_id), gs[0])
    # Con gancho "destino" la foto vende: el precio y el ahorro van al final.
    final_ahorro = g["id"] == "destino"
    lineas = [g["texto"], ""]

    lineas.append(f"📍 {o.destino}, {o.pais}" if o.pais else f"📍 {o.destino}")
    lineas.append(f"✈️ {o.origen_nombre} ({o.origen}) → {o.destino_iata} · "
                  f"{o.aerolinea} · ida y vuelta")
    lineas.append(f"🗓️ {_fechas(o)} · {o.noches} noches")
    if not final_ahorro:
        lineas.append(f"💶 {_e(o.total)} por persona")

    # El descuento ya va en el gancho de comparación: no se repite
    if not final_ahorro and g["id"] != "comparativa" and \
            o.base_mediana and o.descuento >= 0.15:
        lineas.append("")
        lineas.append(f"📉 Un {round(o.descuento * 100)}% por debajo de lo habitual "
                      f"en esta ruta ({_e(o.base_mediana)}).")

    if o.es_puente:
        lineas.append("")
        lineas.append(f"⚠️ Ojo: coincide con {o.nota_puente}. Suele salir más caro "
                      f"que el finde siguiente.")

    alojamiento = hoteles.principal(o, cfg)
    if alojamiento:
        lineas += [
            "",
            f"🏨 Hotel en {alojamiento['nombre']} para esas mismas fechas: "
            f"en el enlace de la bio.",
        ]

    dossier = destinos.utilizable(o.destino_iata)
    if dossier:
        lineas += ["", f"🗺️ Qué hacer en {o.destino}:"]
        for a in (dossier.get("actividades") or [])[:3]:
            if a.get("titulo"):
                lineas.append(f"· {a['titulo']} — {a.get('gancho', '')}".rstrip(" —"))
        lineas.append("El plan día a día, en la bio.")

    if final_ahorro:
        lineas.append("")
        lineas.append(f"💶 Y el vuelo: {_e(o.total)} por persona, ida y vuelta.")
        if o.base_mediana and o.descuento >= 0.15:
            ahorro = o.base_mediana - o.total
            lineas.append(f"📉 Un {round(o.descuento * 100)}% por debajo de lo habitual "
                          f"en esta ruta ({_e(o.base_mediana)}): te ahorras {_e(ahorro)}.")

    lineas += [
        "",
        "🔗 Oferta completa (vuelo + hotel + plan): toca el enlace de mi perfil.",
        "",
        "⚠️ Tarifa básica: solo una bolsa pequeña bajo el asiento (40x30x20 en "
        "Ryanair y Vueling). La maleta de cabina se paga aparte y puede subir mucho el total.",
        f"🕒 Precio comprobado el {o.comprobado}. Vuelvo a mirarlo antes de que reserves.",
        "",
        f"📩 {cfg.cta}",
        "",
        hashtags(o, cfg),
    ]
    return "\n".join(lineas)


# --------------------------------------------------------------------------- #
# Respuesta de DM
# --------------------------------------------------------------------------- #
def dm(o: Oferta, cfg: Config) -> str:
    a = date.fromisoformat(o.fecha_ida)
    b = date.fromisoformat(o.fecha_vuelta)
    lineas = [
        f"¡Hola! Aquí tienes lo de {o.destino} 👇",
        "",
        f"✈️ {o.origen_nombre} ({o.origen}) → {o.destino_iata}, "
        f"{o.aerolinea}, ida y vuelta",
        f"📅 Salida {DIAS[a.weekday()]} {a.day} {MESES[a.month - 1]} a las {o.hora_ida}",
        f"    Vuelta {DIAS[b.weekday()]} {b.day} {MESES[b.month - 1]} a las {o.hora_vuelta}",
        f"🌙 {o.noches} noches",
        f"💶 {_imp(o.total)} € por persona (tarifa básica)",
        "",
        f"🔗 {o.enlace}",
    ]

    alojamientos = hoteles.enlaces(o, cfg)
    if alojamientos:
        cabecera = ("🏨 Hotel para esas mismas fechas:"
                    if len(alojamientos) > 1
                    else f"🏨 Hotel en {alojamientos[0]['nombre']} para esas fechas:")
        lineas += ["", cabecera]
        lineas += [f"· {e['nombre']}: {e['url']}" for e in alojamientos]

    if any(e.get("configurado") for e in alojamientos):
        nota_afiliado = ("· Los enlaces de hotel son de afiliado. A ti te cuesta lo mismo "
                         "y a mí me ayuda a seguir buscando.")
    else:
        nota_afiliado = ("· El enlace de hotel es directo al buscador: todavía no lleva "
                         "identificador de afiliado.")
    lineas += [
        "",
        "Tres cosas antes de que corras:",
        "· La tarifa básica incluye solo una bolsa pequeña bajo el asiento (40x30x20 "
        "en Ryanair y Vueling). Si llevas maleta de cabina, se paga aparte.",
        f"· El precio lo comprobé el {o.comprobado}. En vuelos baratos aguanta poco, "
        "así que si te encaja, no lo dejes para mañana.",
        "· Vuelo y hotel se reservan por separado: así ves el precio real de cada uno.",
        nota_afiliado,
    ]

    dossier = destinos.utilizable(o.destino_iata)
    if dossier:
        lineas += ["", f"🗺️ Plan para {o.noches} noches en {o.destino}:"]
        for dia in dossier.get("plan") or []:
            items = [i for i in (dia.get("items") or []) if i]
            if items:
                lineas.append(f"· {dia['dia'].capitalize()}: " + " · ".join(items))
        if dossier.get("avisos"):
            lineas.append("")
            lineas.append("Avisos: " + " ".join(dossier["avisos"]))

    lineas += ["", "¿Te miro otras fechas o desde otro aeropuerto?"]
    return "\n".join(lineas)


def telegram(o: Oferta, cfg: Config) -> str:
    """Versión corta para el canal (límite de pie de foto: 1024)."""
    partes = [
        f"<b>{o.destino}</b> · {o.noches} noches",
        f"✈️ Sale de <b>{o.origen_nombre} ({o.origen})</b> · {o.aerolinea}",
        f"🗓️ {_fechas(o)}",
        f"💶 <b>{_imp(o.total)} €</b> ida y vuelta",
    ]
    if o.base_mediana and o.descuento >= 0.15:
        partes.append(f"📉 {round(o.descuento * 100)}% por debajo de lo normal")
    if o.es_puente:
        partes.append(f"⚠️ {o.nota_puente}")
    partes += ["", f'<a href="{o.enlace}">✈️ Reservar el vuelo</a>']

    hotel = hoteles.principal(o, cfg)
    if hotel:
        partes.append(f'<a href="{hotel["url"]}">🏨 Buscar hotel para esas fechas</a>')

    partes += [f'<i>comprobado {o.comprobado}</i>']
    texto = "\n".join(partes)
    return texto[:1000]


# --------------------------------------------------------------------------- #
# Ficha de texto completa (para revisar o copiar a mano)
# --------------------------------------------------------------------------- #
def ficha(o: Oferta, cfg: Config) -> str:
    lineas = [
        f"FICHA · {o.destino} ({o.destino_iata})",
        "-" * 46,
        f"Ruta   : {o.origen_nombre} ({o.origen}) → {o.destino_iata} · {o.aerolinea}",
        f"Ida    : {o.fecha_ida} {o.hora_ida}  {o.vuelo_ida}  {o.precio_ida:.2f} €",
        f"Vuelta : {o.fecha_vuelta} {o.hora_vuelta}  {o.vuelo_vuelta}  {o.precio_vuelta:.2f} €",
        f"Total  : {o.total:.2f} € por persona · {o.noches} noches",
    ]
    if o.base_mediana:
        lineas.append(f"Base   : {o.base_mediana:.0f} € habitual → {round(o.descuento * 100)}% de descuento")
    lineas += [
        f"Score  : {o.score}",
        f"Puente : {o.nota_puente or 'no'}",
        f"Enlace : {o.enlace}",
        f"Visto  : {o.comprobado}",
    ]
    return "\n".join(lineas)
