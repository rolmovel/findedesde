"""Núcleo del recomendador: configuración, festivos, tarifas y scoring.

Solo biblioteca estándar. La única dependencia del proyecto (Pillow) se usa en cards.py.
"""
from __future__ import annotations

import json
import statistics
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DATA = RAIZ / "data"
OUT = RAIZ / "out"

RYANAIR_FARES = "https://www.ryanair.com/api/farfnd/v4/oneWayFares"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/122.0 Safari/537.36"
)

# --------------------------------------------------------------------------- #
# Festivos nacionales en España (suficiente para detectar puentes)
# --------------------------------------------------------------------------- #
FESTIVOS = {
    date(2026, 1, 1), date(2026, 1, 6), date(2026, 4, 3), date(2026, 5, 1),
    date(2026, 8, 15), date(2026, 10, 12), date(2026, 11, 1), date(2026, 12, 6),
    date(2026, 12, 8), date(2026, 12, 25),
    date(2027, 1, 1), date(2027, 1, 6), date(2027, 3, 26), date(2027, 5, 1),
    date(2027, 8, 15), date(2027, 10, 12), date(2027, 11, 1), date(2027, 12, 6),
    date(2027, 12, 8), date(2027, 12, 25),
}

MESES = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]


def fecha_corta(d: date) -> str:
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"


# --------------------------------------------------------------------------- #
# Configuración
# --------------------------------------------------------------------------- #
@dataclass
class Config:
    origen: str = "MAD"
    origen_nombre: str = "Madrid"
    semanas: int = 8
    presupuesto_max: float = 140.0
    noches_min: int = 2
    hora_vuelta_min: str = "07:00"
    max_candidatos: int = 10
    top: int = 5
    descuento_min: float = 0.20
    tipo_cambio_mad: float = 10.75
    handle: str = "@findesdesdemadrid"
    cta: str = "Escríbeme DM y te paso el enlace"
    telegram_token: str = ""
    telegram_chat: str = ""
    dry_run: bool = True
    afiliados: dict = field(default_factory=dict)
    subid_prefijo: str = ""
    pagina_salida: str = "docs"
    retencion_ofertas_dias: int = 7
    prueba: bool = False
    redirige_hotel: bool = False
    pexels_key: str = ""
    unsplash_key: str = ""
    fotos_auto: bool = True

    @staticmethod
    def cargar(ruta: Path | None = None) -> "Config":
        import os

        cfg = Config()
        ruta = ruta or (RAIZ / "config.json")
        if ruta.exists():
            datos = json.loads(ruta.read_text(encoding="utf-8"))
            for k, v in datos.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
        # El entorno manda sobre el fichero
        for clave, env in (
            ("origen", "VIAJES_ORIGEN"),
            ("telegram_token", "TELEGRAM_BOT_TOKEN"),
            ("telegram_chat", "TELEGRAM_CHAT_ID"),
            ("pexels_key", "PEXELS_API_KEY"),
            ("unsplash_key", "UNSPLASH_ACCESS_KEY"),
        ):
            if os.environ.get(env):
                setattr(cfg, clave, os.environ[env])
        if os.environ.get("VIAJES_DRY_RUN", "").lower() in ("0", "false", "no"):
            cfg.dry_run = False
        return cfg


# --------------------------------------------------------------------------- #
# Utilidades de fichero
# --------------------------------------------------------------------------- #
def leer_json(ruta: Path, por_defecto):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return por_defecto


def guardar_json(ruta: Path, datos) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False, indent=2), encoding="utf-8")


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def _get_json(url: str, timeout: int = 20, intentos: int = 2):
    ultimo = None
    for n in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            ultimo = e
            time.sleep(0.8 * (n + 1))
    raise RuntimeError(f"No se pudo consultar {url}: {ultimo}")


def tipo_cambio_mad(cfg: Config) -> float:
    """EUR -> MAD, cacheado por día. Cae al valor de config si falla."""
    cache = DATA / "fx.json"
    hoy = date.today().isoformat()
    datos = leer_json(cache, {})
    if datos.get("fecha") == hoy and datos.get("mad"):
        return float(datos["mad"])
    for url, extractor in (
        ("https://api.frankfurter.dev/v1/latest?base=EUR&symbols=MAD",
         lambda j: j["rates"]["MAD"]),
        ("https://open.er-api.com/v6/latest/EUR",
         lambda j: j["rates"]["MAD"]),
    ):
        try:
            tasa = float(extractor(_get_json(url, timeout=6, intentos=1)))
        except Exception:  # noqa: BLE001
            continue
        guardar_json(cache, {"fecha": hoy, "mad": tasa})
        return tasa
    return cfg.tipo_cambio_mad


# --------------------------------------------------------------------------- #
# Ryanair
# --------------------------------------------------------------------------- #
def tarifas_salida(origen: str, dia: date, mercado: str = "es-es") -> list[dict]:
    """Tarifa más barata por destino para un día concreto."""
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
    salida = []
    for fila in datos.get("fares") or []:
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


def a_euros(precio: float, moneda: str, cfg: Config) -> float:
    if moneda == "EUR":
        return precio
    if moneda == "MAD":
        return precio / tipo_cambio_mad(cfg)
    return precio


def enlace(origen: str, destino: str, ida: date, vuelta: date, adultos: int = 1) -> str:
    q = urllib.parse.urlencode({
        "adults": adultos, "teens": 0, "children": 0, "infants": 0,
        "dateOut": ida.isoformat(), "dateIn": vuelta.isoformat(),
        "isConnectedFlight": "false", "isReturn": "true", "discount": 0,
        "promoCode": "", "originIata": origen, "destinationIata": destino,
    })
    return f"https://www.ryanair.com/es/es/trip/flights/select?{q}"


# --------------------------------------------------------------------------- #
# Calendario
# --------------------------------------------------------------------------- #
def proximos_viernes(hoy: date, semanas: int) -> list[date]:
    delta = (4 - hoy.weekday()) % 7  # 4 = viernes
    if delta == 0 and datetime.now().hour >= 18:
        delta = 7  # el viernes ya está muy avanzado
    primero = hoy + timedelta(days=delta)
    return [primero + timedelta(weeks=i) for i in range(semanas)]


def puente(viernes: date) -> tuple[bool, str]:
    """Detecta si el finde es puente (festivo pegado al finde)."""
    ventana = [viernes + timedelta(days=d) for d in range(-1, 5)]  # jue..mar
    fiestas = sorted(d for d in ventana if d in FESTIVOS)
    if not fiestas:
        return False, ""
    texto = ", ".join(f"{d.day} {MESES[d.month - 1]}" for d in fiestas)
    return True, f"puente ({texto})"


# --------------------------------------------------------------------------- #
# Oferta
# --------------------------------------------------------------------------- #
@dataclass
class Oferta:
    origen: str
    origen_nombre: str
    destino_iata: str
    destino: str
    pais: str
    fecha_ida: str
    hora_ida: str
    vuelo_ida: str
    precio_ida: float
    fecha_vuelta: str
    hora_vuelta: str
    vuelo_vuelta: str
    precio_vuelta: float
    noches: int
    total: float
    base_mediana: float | None = None
    descuento: float = 0.0
    score: float = 0.0
    es_puente: bool = False
    nota_puente: str = ""
    enlace: str = ""
    comprobado: str = ""

    @property
    def id(self) -> str:
        return f"{self.destino_iata}-{self.fecha_ida}"

    def moneda(self, valor: float) -> str:
        return f"{valor:,.0f} €".replace(",", ".")

    def a_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def desde_dict(d: dict) -> "Oferta":
        campos = {k: v for k, v in d.items() if k in Oferta.__dataclass_fields__}
        return Oferta(**campos)


# --------------------------------------------------------------------------- #
# Scoring
# --------------------------------------------------------------------------- #
def _minutos(hhmm: str) -> int:
    try:
        h, m = hhmm.split(":")
        return int(h) * 60 + int(m)
    except Exception:  # noqa: BLE001
        return 0


def puntuar(o: Oferta, cfg: Config) -> float:
    score = 100.0 * max(o.descuento, 0.0)

    # Barato en términos absolutos también es una oferta: pesa un 25%
    score += max(0.0, (150.0 - o.total)) / 150.0 * 25.0

    # Madrugones y llegadas nocturnas penalizan
    h_vuelta = _minutos(o.hora_vuelta)
    h_ida = _minutos(o.hora_ida)
    if h_vuelta < _minutos(cfg.hora_vuelta_min):
        score -= 25
    if h_vuelta < 7 * 60:
        score -= 15
    if h_ida >= 21 * 60:
        score -= 12

    # Más noches, mejor relación
    if o.noches >= 3:
        score += 8
    if o.noches == cfg.noches_min and h_vuelta < 10 * 60:
        score -= 10

    # Un puente no es una oferta: es un impuesto al calendario
    if o.es_puente:
        score -= 30

    return round(score, 1)


# --------------------------------------------------------------------------- #
# Escaneo
# --------------------------------------------------------------------------- #
def escanear(cfg: Config, verbose: bool = True) -> list[Oferta]:
    hoy = date.today()
    viernes = proximos_viernes(hoy, cfg.semanas)
    log = print if verbose else (lambda *a, **k: None)

    log(f"Origen {cfg.origen} · {len(viernes)} findes · hoy {hoy}")

    # 1) Salidas de todos los viernes
    observaciones: dict[str, list[float]] = {}
    idas: list[dict] = []
    for v in viernes:
        try:
            filas = tarifas_salida(cfg.origen, v)
        except Exception as e:  # noqa: BLE001
            log(f"  aviso: {v} -> {e}")
            continue
        log(f"  {fecha_corta(v)}: {len(filas)} destinos")
        for f in filas:
            f["precio_eur"] = a_euros(f["precio"], f["moneda"], cfg)
            f["viernes"] = v
            idas.append(f)
            observaciones.setdefault(f["destino_iata"], []).append(f["precio_eur"])
        time.sleep(0.35)

    if not idas:
        return []

    # 2) Línea base por ruta (mediana de lo visto en el horizonte)
    def base(dest: str) -> float | None:
        vals = observaciones.get(dest, [])
        return statistics.median(vals) if len(vals) >= 3 else None

    # 3) Candidatos: lo más barato respecto a su propia línea base
    candidatos = []
    for f in idas:
        b = base(f["destino_iata"])
        ratio = (f["precio_eur"] / b) if b else 1.0
        if f["precio_eur"] > cfg.presupuesto_max * 0.6:
            continue
        candidatos.append((ratio, f))
    candidatos.sort(key=lambda x: (x[0], x[1]["precio_eur"]))
    candidatos = candidatos[: cfg.max_candidatos]

    # 4) Vuelta: domingo y lunes; se queda la mejor
    ofertas: list[Oferta] = []
    for _, f in candidatos:
        v = f["viernes"]
        opciones = [(v + timedelta(days=2), 2), (v + timedelta(days=3), 3)]
        for fecha_vuelta, noches in opciones:
            if noches < cfg.noches_min:
                continue
            try:
                vueltas = tarifas_salida(f["destino_iata"], fecha_vuelta)
            except Exception:  # noqa: BLE001
                continue
            time.sleep(0.3)
            propias = [x for x in vueltas if x["destino_iata"] == cfg.origen]
            if not propias:
                continue
            r = min(propias, key=lambda x: x["precio"])
            total = round(f["precio_eur"] + a_euros(r["precio"], r["moneda"], cfg), 2)
            if total > cfg.presupuesto_max:
                continue
            b = base(f["destino_iata"])
            desc = round(1 - total / (b * 1.9), 3) if b else 0.0
            of = Oferta(
                origen=cfg.origen,
                origen_nombre=cfg.origen_nombre,
                destino_iata=f["destino_iata"],
                destino=f["destino"],
                pais=f["pais"],
                fecha_ida=v.isoformat(),
                hora_ida=f["hora"],
                vuelo_ida=f["vuelo"],
                precio_ida=round(f["precio_eur"], 2),
                fecha_vuelta=fecha_vuelta.isoformat(),
                hora_vuelta=r["hora"],
                vuelo_vuelta=r["vuelo"],
                precio_vuelta=round(a_euros(r["precio"], r["moneda"], cfg), 2),
                noches=noches,
                total=total,
                base_mediana=round(b * 1.9, 0) if b else None,
                descuento=desc,
                enlace=enlace(cfg.origen, f["destino_iata"], v, fecha_vuelta),
                comprobado=datetime.now().strftime("%d/%m/%Y %H:%M"),
            )
            pu, nota = puente(v)
            of.es_puente, of.nota_puente = pu, nota
            of.score = puntuar(of, cfg)
            ofertas.append(of)

    # 5) Deduplicar por destino (nos quedamos con la mejor) y ordenar
    mejores: dict[str, Oferta] = {}
    for o in ofertas:
        # Si hay línea base y el total no mejora lo habitual, no es una oferta
        if o.base_mediana and o.descuento < cfg.descuento_min:
            continue
        if o.destino_iata not in mejores or o.score > mejores[o.destino_iata].score:
            mejores[o.destino_iata] = o
    return sorted(mejores.values(), key=lambda x: -x.score)


def registrar_historial(ofertas: list[Oferta]) -> None:
    """Guarda lo observado para que la línea base mejore con el tiempo."""
    ruta = DATA / "historial.json"
    hist = leer_json(ruta, [])
    ahora = datetime.now().isoformat(timespec="seconds")
    for o in ofertas:
        hist.append({
            "destino": o.destino_iata,
            "ida": o.fecha_ida,
            "vuelta": o.fecha_vuelta,
            "total": o.total,
            "visto": ahora,
        })
    hist = hist[-5000:]
    guardar_json(ruta, hist)
