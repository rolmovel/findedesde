"""Fuentes de tarifas por aerolínea, con interfaz común.

Cada proveedor devuelve filas normalizadas:
    destino_iata, destino, pais, fecha, hora, vuelo, precio, moneda

Proveedores:

- **Ryanair**: `oneWayFares` devuelve todas las tarifas de un origen para un
  día, sin clave ni protección anti-bot.
- **Vueling**: `apiw.vueling.com` da el calendario de precios de una ruta
  concreta (~11 meses por llamada, incluye hora y número de vuelo). Está tras
  Akamai: requiere `curl_cffi` para imitar la huella TLS de Chrome. El mapa de
  rutas (`static.vueling.com`) no lo exige.
- **easyJet no está implementada**: su API responde 403 incluso con huella TLS
  de Chrome; exige una sesión de navegador real (cookies de www.easyjet.com).
  Se puede añadir aquí si cambia.

Los calendarios de Vueling se cachean en `data/cache/vueling/` el mismo día:
una segunda pasada no repite peticiones.
"""
from __future__ import annotations

from functools import lru_cache
import statistics
import time
import urllib.parse
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import airportsdata

from .core import (DATA, RYANAIR_FARES, Config, _get_json, guardar_json,
                   leer_json)

CACHE = DATA / "cache"


@lru_cache(maxsize=1)
def _aeropuertos_iata() -> dict:
    return airportsdata.load("IATA")


@lru_cache(maxsize=1)
def _macs_iata() -> dict:
    return airportsdata.load_iata_macs()


def _zona_horaria(iata: str) -> str | None:
    aeropuerto = _aeropuertos_iata().get(iata)
    if aeropuerto and aeropuerto.get("tz"):
        return aeropuerto["tz"]

    # Vueling may use metropolitan codes such as LON, PAR, or TCI.
    mac = _macs_iata().get(iata) or {}
    zonas = {
        a.get("tz")
        for a in (mac.get("airports") or {}).values()
        if a.get("tz")
    }
    return next(iter(zonas)) if len(zonas) == 1 else None


def _salida_local(raw: str, origen_iata: str) -> datetime | None:
    """Convert Vueling's UTC-naive departure timestamp to airport local time."""
    if not raw:
        return None
    try:
        salida = datetime.fromisoformat(raw)
        zona = _zona_horaria(origen_iata)
        if not zona:
            return None
        # The availability API returns naive ISO timestamps representing UTC.
        if salida.tzinfo is None:
            salida = salida.replace(tzinfo=timezone.utc)
        return salida.astimezone(ZoneInfo(zona))
    except (ValueError, ZoneInfoNotFoundError):
        return None


class AerolineaError(Exception):
    """Error de un proveedor concreto; el escaneo sigue con los demás."""


def _filas_ryanair(filas_api: list[dict]) -> list[dict]:
    salida = []
    for fila in filas_api:
        o = fila.get("outbound") or {}
        a = o.get("arrivalAirport") or {}
        p = (fila.get("summary") or {}).get("price") or o.get("price") or {}
        if not a.get("iataCode") or p.get("value") is None:
            continue
        salida.append({
            "destino_iata": a["iataCode"],
            "destino": a.get("name") or a["iataCode"],
            "pais": a.get("countryName") or "",
            "fecha": (o.get("departureDate") or "")[:10],
            "hora": (o.get("departureDate") or "")[11:16],
            "vuelo": o.get("flightNumber") or "",
            "precio": float(p["value"]),
            "moneda": p.get("currencyCode") or "EUR",
        })
    return salida


# --------------------------------------------------------------------------- #
# Ryanair
# --------------------------------------------------------------------------- #
RYANAIR_AIRPORTS = "https://www.ryanair.com/api/views/locate/5/airports/en/active"


class Ryanair:
    clave = "ryanair"
    nombre = "Ryanair"
    pausa = 0.35

    def __init__(self) -> None:
        self._salidas: dict[tuple[str, str], list[dict]] = {}

    def catalogo(self) -> dict[str, str]:
        """Todos los aeropuertos activos: {iata: ciudad}."""
        salida = {}
        for a in _get_json(RYANAIR_AIRPORTS) or []:
            ciudad = (a.get("city") or {}).get("name") or a.get("name")
            if a.get("code") and ciudad:
                salida[a["code"]] = ciudad
        return salida

    def origenes_es(self) -> dict[str, str]:
        return {
            a["code"]: (a.get("city") or {}).get("name") or a.get("name") or a["code"]
            for a in _get_json(RYANAIR_AIRPORTS) or []
            if (a.get("country") or {}).get("code") == "es" and a.get("code")
        }

    def tarifas_dia(self, origen: str, dia: date, mercado: str = "es-es") -> list[dict]:
        """Tarifa más barata por destino para un día concreto (memoizada)."""
        clave = (origen, dia.isoformat())
        if clave in self._salidas:
            return self._salidas[clave]
        params = {
            "departureAirportIataCode": origen,
            "outboundDepartureDateFrom": dia.isoformat(),
            "outboundDepartureDateTo": dia.isoformat(),
            "market": mercado,
            "adultPaxCount": 1,
            "searchMode": "ALL",
        }
        url = f"{RYANAIR_FARES}?{urllib.parse.urlencode(params)}"
        datos = _get_json(url)
        salida = _filas_ryanair(datos.get("fares") or [])
        self._salidas[clave] = salida
        return salida

    def tarifas(self, origen: str, dias: list[date], cfg: Config,
                log=print) -> tuple[list[dict], dict[str, float]]:
        """Filas de los días pedidos + bases opcionales por destino (vacías)."""
        filas = []
        for dia in dias:
            try:
                idas = self.tarifas_dia(origen, dia)
            except Exception as e:  # noqa: BLE001
                log(f"  aviso: {origen} {dia} -> {e}")
                continue
            log(f"  {origen} {dia}: {len(idas)} destinos (Ryanair)")
            filas.extend(idas)
            time.sleep(self.pausa)
        return filas, {}

    def tarifa_vuelta(self, de: str, a: str, dia: date, cfg: Config) -> dict | None:
        """Tarifa más barata de→a ese día."""
        try:
            vueltas = self.tarifas_dia(de, dia)
        except Exception:  # noqa: BLE001
            return None
        time.sleep(self.pausa)
        propias = [x for x in vueltas if x["destino_iata"] == a]
        return min(propias, key=lambda x: x["precio"]) if propias else None

    def enlace(self, origen: str, destino: str, ida: date, vuelta: date,
               vuelo_ida: str = "", vuelo_vuelta: str = "") -> str:
        q = urllib.parse.urlencode({
            "adults": 1, "teens": 0, "children": 0, "infants": 0,
            "dateOut": ida.isoformat(), "dateIn": vuelta.isoformat(),
            "isConnectedFlight": "false", "isReturn": "true", "discount": 0,
            "promoCode": "", "originIata": origen, "destinationIata": destino,
        })
        return f"https://www.ryanair.com/es/es/trip/flights/select?{q}"


# --------------------------------------------------------------------------- #
# Vueling
# --------------------------------------------------------------------------- #
VUELING_STATIONS = "https://static.vueling.com/corporativeCMS/Stations/es-ES.json"
VUELING_AVAIL = "https://apiw.vueling.com/api/v2/availability"
VUELING_CACHE = CACHE / "vueling"


class Vueling:
    """Calendario de precios por ruta, ~11 meses por llamada.

    apiw.vueling.com está tras Akamai y rechaza el TLS de urllib: hay que ir
    con curl_cffi imitando Chrome. static.vueling.com (mapa de rutas) no lo
    exige, así que se consulta con la petición normal.
    """

    clave = "vueling"
    nombre = "Vueling"
    pausa = 0.25

    def __init__(self) -> None:
        self._sesion = None
        self._estaciones: dict[str, dict] | None = None
        self.roto = False

    # -- HTTP con huella de Chrome ------------------------------------------ #
    def _http(self):
        if self.roto:
            raise AerolineaError("Vueling desactivada tras un bloqueo previo")
        try:
            from curl_cffi import requests as cr
        except ImportError:
            raise AerolineaError(
                "Vueling requiere curl_cffi: pip install curl-cffi")
        if self._sesion is None:
            self._sesion = cr.Session(impersonate="chrome")
        return self._sesion

    def _get(self, url: str, params: dict):
        try:
            r = self._http().get(url, params=params, timeout=25, headers={
                "Accept": "application/json",
                "Origin": "https://www.vueling.com",
                "Referer": "https://www.vueling.com/",
            })
        except AerolineaError:
            raise
        except Exception as e:  # noqa: BLE001
            raise AerolineaError(f"Vueling no responde: {e}")
        if r.status_code == 404:
            return None  # ruta no operada
        if r.status_code in (401, 403, 429):
            self.roto = True
            raise AerolineaError(
                f"Vueling bloqueó la petición (HTTP {r.status_code}); "
                "se omite el resto de la aerolínea")
        if r.status_code != 200:
            raise AerolineaError(f"Vueling devolvió HTTP {r.status_code}")
        return r.json()

    # -- Mapa de rutas ------------------------------------------------------- #
    def estaciones(self) -> dict[str, dict]:
        """{iata: estación} del fichero estático, cacheado por día."""
        if self._estaciones is not None:
            return self._estaciones
        ruta = CACHE / "vueling_estaciones.json"
        cache = leer_json(ruta, {})
        if cache.get("fecha") == date.today().isoformat() and cache.get("estaciones"):
            self._estaciones = cache["estaciones"]
            return self._estaciones
        datos = _get_json(VUELING_STATIONS)
        estaciones = {
            s["code"]: s
            for s in (datos.get("stations") or {}).get("value") or []
            if s.get("code")
        }
        guardar_json(ruta, {"fecha": date.today().isoformat(),
                            "estaciones": estaciones})
        self._estaciones = estaciones
        return estaciones

    def catalogo(self) -> dict[str, str]:
        return {k: (v.get("name") or k) for k, v in self.estaciones().items()}

    def origenes_es(self) -> dict[str, str]:
        return {
            k: (v.get("name") or k)
            for k, v in self.estaciones().items()
            if v.get("countryCode") == "ES"
        }

    def _rutas_directas(self, origen: str) -> list[dict]:
        est = self.estaciones().get(origen) or {}
        return [r for r in est.get("routes") or []
                if not r.get("isConnection") and r.get("code")]

    # -- Calendario de una ruta --------------------------------------------- #
    def _calendario(self, origen: str, destino: str) -> list[dict]:
        """Filas crudas del calendario origen→destino, cacheadas por día."""
        ruta = VUELING_CACHE / f"{origen}-{destino}.json"
        cache = leer_json(ruta, {})
        if cache.get("fecha") == date.today().isoformat():
            return cache.get("rows") or []
        datos = self._get(VUELING_AVAIL, {
            "originCode": origen,
            "destinationCode": destino,
            "providerName": "DmpsRetrieveAvailabilityProvider",
            "currencyCode": "EUR",
            "lowPriceClassificationPercentage": "25",
            "includeSummary": "false",
        })
        rows = ((datos or {}).get("availability") or {}).get("value", {})
        rows = rows.get("data") or []
        guardar_json(ruta, {"fecha": date.today().isoformat(), "rows": rows})
        time.sleep(self.pausa)
        return rows

    def _filas(self, dest_info: dict, rows: list[dict],
               origen_iata: str) -> tuple[list[dict], float | None]:
        """Mejor tarifa por día + mediana real del calendario completo."""
        mejores: dict[str, dict] = {}
        precios = []
        for row in rows:
            if row.get("isInvalidPrice") or row.get("isConnectionFlight") \
                    or row.get("connectionFlight"):
                continue
            precio = row.get("price")
            if not precio or precio <= 0:
                continue
            precios.append(float(precio))
            salida = _salida_local(row.get("departureDate") or "", origen_iata)
            if not salida:
                continue
            dia = salida.date().isoformat()
            if dia not in mejores or precio < mejores[dia]["precio"]:
                mejores[dia] = {
                    "destino_iata": dest_info["code"],
                    "destino": dest_info.get("name") or dest_info["code"],
                    "pais": dest_info.get("countryName") or "",
                    "fecha": dia,
                    "hora": salida.strftime("%H:%M"),
                    "vuelo": f"VY{row.get('flightID')}" if row.get("flightID") else "",
                    "precio": float(precio),
                    "moneda": "EUR",
                }
        mediana = statistics.median(precios) if precios else None
        return list(mejores.values()), mediana

    # -- Interfaz de proveedor ---------------------------------------------- #
    def tarifas(self, origen: str, dias: list[date], cfg: Config,
                log=print) -> tuple[list[dict], dict[str, float]]:
        """Todas las rutas directas del origen, filtradas a los días pedidos.

        Devuelve además {destino: mediana} calculada sobre el calendario
        completo (~11 meses): la línea base más fiable que hay.
        """
        estaciones = self.estaciones()
        queridos = {d.isoformat() for d in dias}
        filas: list[dict] = []
        bases: dict[str, float] = {}
        rutas = self._rutas_directas(origen)
        for r in rutas:
            des = r["code"]
            try:
                rows = self._calendario(origen, des)
            except AerolineaError:
                if self.roto:
                    raise
                continue
            info = estaciones.get(des) or r
            diarias, mediana = self._filas(info, rows, origen)
            if mediana:
                bases[des] = mediana
            filas.extend(f for f in diarias if f["fecha"] in queridos)
        log(f"  {origen}: {len(rutas)} rutas Vueling, "
            f"{len(filas)} tarifas en los findes")
        return filas, bases

    def tarifa_vuelta(self, de: str, a: str, dia: date, cfg: Config) -> dict | None:
        try:
            info = self.estaciones().get(a) or {"code": a}
            rows = self._calendario(de, a)
        except Exception:  # noqa: BLE001
            return None
        diarias, _ = self._filas(info, rows, de)
        propias = [f for f in diarias if f["fecha"] == dia.isoformat()]
        return min(propias, key=lambda x: x["precio"]) if propias else None

    def enlace(self, origen: str, destino: str, ida: date, vuelta: date,
               vuelo_ida: str = "", vuelo_vuelta: str = "") -> str:
        q = {
            "o": origen, "d": destino,
            "dd": ida.isoformat(), "rd": vuelta.isoformat(),
            "adt": 1, "chd": 0, "inf": 0, "dt": 0, "b": 1,
            "c": "es-ES", "cur": "EUR",
        }
        if vuelo_ida.startswith("VY"):
            q["ofn"] = vuelo_ida
        if vuelo_vuelta.startswith("VY"):
            q["rfn"] = vuelo_vuelta
        return (f"https://tickets.vueling.com/booking/flightSearch?"
                f"{urllib.parse.urlencode(q)}")


# --------------------------------------------------------------------------- #
# Registro y resolución de orígenes
# --------------------------------------------------------------------------- #
PROVEEDORES = {
    "ryanair": Ryanair,
    "vueling": Vueling,
}


def proveedores(cfg: Config, log=print) -> list:
    """Instancias de las aerolíneas activas, en orden de config."""
    nombres = cfg.aerolineas or ["ryanair"]
    salida = []
    for n in nombres:
        cls = PROVEEDORES.get(str(n).lower())
        if cls is None:
            log(f"  aviso: aerolínea desconocida en config: {n}")
            continue
        salida.append(cls())
    return salida or [Ryanair()]


def _aeropuertos_espana(cfg: Config, provs: list) -> dict[str, str]:
    """{iata: ciudad} de todos los aeropuertos españoles que cubre algún
    proveedor. Nombres en español (Vueling) con prioridad sobre los ingleses
    (Ryanair). Cacheado un día en data/aeropuertos_es.json."""
    ruta = DATA / "aeropuertos_es.json"
    claves = sorted(p.clave for p in provs)
    cache = leer_json(ruta, {})
    if (cache.get("fecha") == date.today().isoformat()
            and cache.get("proveedores") == claves and cache.get("aeropuertos")):
        return cache["aeropuertos"]

    # Primero los nombres ingleses, luego machaca con los españoles.
    por_nombre = sorted(provs, key=lambda p: p.clave != "vueling")
    salida: dict[str, str] = {}
    for p in por_nombre:
        try:
            salida.update(p.origenes_es())
        except Exception:  # noqa: BLE001
            continue
    guardar_json(ruta, {"fecha": date.today().isoformat(),
                        "proveedores": claves, "aeropuertos": salida})
    return salida


def origenes_escaneo(cfg: Config, provs: list | None = None,
                     log=print) -> dict[str, str]:
    """Resuelve a qué orígenes escanear: {iata: nombre_ciudad}.

    `origenes` en config puede ser:
      - "" / ausente  → solo cfg.origen (comportamiento clásico)
      - "ES"          → todos los aeropuertos de España que cubran los
                        proveedores activos
      - ["MAD", ...]  → lista explícita de IATA
    `origenes_<aerolínea>` (p. ej. `origenes_vueling`) limita ese proveedor a
    un subconjunto (igual formato). Devuelve dict plano; el filtrado por
    proveedor lo hace `origenes_para`.
    """
    sel = getattr(cfg, "origenes", "") or ""
    if not sel:
        return {cfg.origen: cfg.origen_nombre}

    if provs is None:
        provs = proveedores(cfg, log)

    if isinstance(sel, str):
        if sel.upper() == "ES":
            return _aeropuertos_espana(cfg, provs)
        sel = [s.strip() for s in sel.split(",") if s.strip()]

    catalogo: dict[str, str] = {}
    for p in provs:
        try:
            catalogo.update(p.catalogo())
        except Exception:  # noqa: BLE001
            continue
    return {iata.upper(): catalogo.get(iata.upper(), iata.upper())
            for iata in sel}


def origenes_para(cfg: Config, prov, todos: dict[str, str]) -> dict[str, str]:
    """Subconjunto de orígenes donde un proveedor concreto busca.

    Con `origenes_vueling: ["MAD","BCN"]` Vueling solo escanea esos dos, que
    es la palanca para recortar el tiempo de escaneo (es la fuente lenta).
    """
    sel = getattr(cfg, f"origenes_{prov.clave}", "") or ""
    if not sel:
        return todos
    if isinstance(sel, str):
        if sel.upper() == "ES":
            try:
                return {k: v for k, v in prov.origenes_es().items()
                        if k in todos}
            except Exception:  # noqa: BLE001
                return todos
        sel = [s.strip().upper() for s in sel.split(",") if s.strip()]
    queridos = {str(s).upper() for s in sel}
    return {k: v for k, v in todos.items() if k in queridos}
