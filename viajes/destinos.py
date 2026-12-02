"""Dossieres de destino: qué hacer, cuándo y con qué presupuesto.

La idea es que el contenido editorial sea un activo, no una tarea diaria. Cada
destino se escribe una vez, se guarda en data/destinos/<IATA>.json y se reutiliza
cada vez que el escáner lo proponga.

Regla: no se inventan precios. El coste se marca como gratis / ticket / pago y,
si hay cifra, lleva la fecha en la que se comprobó.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from .core import DATA, Oferta

DIR = DATA / "destinos"
MIN_ACTIVIDADES = 5

ESQUELETO = {
    "iata": "",
    "ciudad": "",
    "pais": "",
    "actualizado": "",
    "resumen": "",
    "actividades": [],
    "plan": [],
    "avisos": [],
}


def ruta(iata: str) -> Path:
    return DIR / f"{iata.upper()}.json"


def existe(iata: str) -> bool:
    return ruta(iata).exists()


def cargar(iata: str) -> dict | None:
    r = ruta(iata)
    if not r.exists():
        return None
    try:
        return json.loads(r.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None


def guardar(dossier: dict) -> Path:
    DIR.mkdir(parents=True, exist_ok=True)
    r = ruta(dossier["iata"])
    r.write_text(json.dumps(dossier, ensure_ascii=False, indent=2), encoding="utf-8")
    return r


def esqueleto(o: Oferta) -> dict:
    """Ficha vacía lista para rellenar (a mano o con un agente)."""
    d = dict(ESQUELETO)
    d.update({
        "iata": o.destino_iata,
        "ciudad": o.destino,
        "pais": o.pais,
        "actualizado": date.today().isoformat(),
        "resumen": f"Qué hacer en {o.destino} en un fin de semana.",
        "actividades": [
            {
                "titulo": "",
                "gancho": "",
                "zona": "",
                "duracion": "",
                "coste": "gratis",
                "cuando": "todo el día",
                "nota": "",
                # Término de búsqueda de la miniatura de la página puente,
                # en inglés (así responde mejor Commons, Pexels y Unsplash).
                # Si está vacío se busca "título + ciudad".
                "foto": "",
            }
            for _ in range(MIN_ACTIVIDADES)
        ],
        "plan": [
            {"dia": "viernes", "items": []},
            {"dia": "sábado", "items": []},
            {"dia": "domingo", "items": []},
        ],
        "avisos": [],
    })
    return d


def crear(o: Oferta) -> Path:
    d = cargar(o.destino_iata) or esqueleto(o)
    return guardar(d)


def validar(d: dict) -> list[str]:
    """Problemas que impiden usar el dossier en una publicación."""
    fallos = []
    if not d.get("ciudad"):
        fallos.append("falta la ciudad")
    actividades = [a for a in (d.get("actividades") or []) if a.get("titulo")]
    if len(actividades) < MIN_ACTIVIDADES:
        fallos.append(f"solo {len(actividades)} actividades con título (mínimo {MIN_ACTIVIDADES})")
    sin_gancho = [a["titulo"] for a in actividades if not a.get("gancho")]
    if sin_gancho:
        fallos.append(f"actividades sin gancho: {', '.join(sin_gancho)}")
    return fallos


def utilizable(iata: str) -> dict | None:
    d = cargar(iata)
    if not d:
        return None
    return d if not validar(d) else None


def listar() -> list[dict]:
    if not DIR.exists():
        return []
    salida = []
    for r in sorted(DIR.glob("*.json")):
        try:
            d = json.loads(r.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        salida.append({
            "iata": d.get("iata", r.stem),
            "ciudad": d.get("ciudad", ""),
            "actividades": len([a for a in d.get("actividades", []) if a.get("titulo")]),
            "fallos": validar(d),
        })
    return salida
