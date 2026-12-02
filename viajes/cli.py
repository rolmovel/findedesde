"""Interfaz de línea de comandos del recomendador."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

from . import destinos, fotos as fotos_mod, landing, publish, social
from .core import (OUT, RAIZ, Config, Oferta, escanear, guardar_json, leer_json,
                   puntuar, registrar_historial)
from . import reel as reel_mod


# --------------------------------------------------------------------------- #
# Oferta de demostración (datos reales comprobados el 1 dic 2026)
# --------------------------------------------------------------------------- #
def oferta_demo(cfg: Config) -> Oferta:
    o = Oferta(
        origen="MAD", origen_nombre="Madrid",
        destino_iata="RAK", destino="Marrakech", pais="Marruecos",
        fecha_ida="2026-12-11", hora_ida="13:10", vuelo_ida="FR9430",
        precio_ida=19.99,
        fecha_vuelta="2026-12-14", hora_vuelta="08:15", vuelo_vuelta="FR6723",
        precio_vuelta=34.85,
        noches=3, total=54.84,
        base_mediana=202.0, descuento=round(1 - 54.84 / 202.0, 3),
        enlace=("https://www.ryanair.com/es/es/trip/flights/select?"
                "adults=1&teens=0&children=0&infants=0&dateOut=2026-12-11"
                "&dateIn=2026-12-14&isConnectedFlight=false&isReturn=true"
                "&discount=0&promoCode=&originIata=MAD&destinationIata=RAK"),
        comprobado="DEMO: no es una tarifa actual",
    )
    o.score = puntuar(o, cfg)
    return o


# --------------------------------------------------------------------------- #
# Presentación
# --------------------------------------------------------------------------- #
def _coincide(o: Oferta, patron: str) -> bool:
    """Acepta id completa (MAD-BRS-2026-12-11), ruta (MAD-BRS) o destino (BRS)."""
    p = patron.strip().upper()
    return p in (o.id.upper(), f"{o.origen}-{o.destino_iata}", o.destino_iata)


def tabla(ofertas: list[Oferta]) -> str:
    if not ofertas:
        return "Sin ofertas que cumplan los filtros."
    cab = (f"{'RUTA':<10}{'DESTINO':<16}{'FECHAS':<24}{'NOC':>4}"
           f"{'TOTAL':>9}{'BASE':>8}{'DTO':>7}{'SCORE':>7}  AEROLÍNEA")
    lineas = [cab, "-" * len(cab)]
    for o in ofertas:
        ruta = f"{o.origen}-{o.destino_iata}"
        fechas = f"{o.fecha_ida[5:]} → {o.fecha_vuelta[5:]}"
        base = f"{o.base_mediana:.0f}" if o.base_mediana else "—"
        dto = f"{round(o.descuento * 100)}%" if o.descuento else "—"
        nombre = f"{o.destino} ({o.destino_iata})"
        lineas.append(f"{ruta[:9]:<10}{nombre[:15]:<16}{fechas:<24}{o.noches:>4}"
                      f"{o.total:>8.0f}€{base:>8}{dto:>7}{o.score:>7.0f}  {o.aerolinea}")
    return "\n".join(lineas)


# --------------------------------------------------------------------------- #
# Comandos
# --------------------------------------------------------------------------- #
def _portada(cfg: Config) -> tuple[str, str]:
    """(claim, titulo) de la portada del sitio según los orígenes configurados."""
    claim = cfg.pagina_claim or (
        f"ESCAPADAS DESDE {cfg.origen_nombre.upper()}"
        if not getattr(cfg, "origenes", "")
        else "ESCAPADAS DESDE TODA ESPAÑA"
    )
    titulo = cfg.pagina_titulo or "Vuelos baratos + planes para el finde"
    return claim, titulo


def cmd_scan(cfg: Config, args) -> int:
    ofertas = escanear(cfg)
    if args.limite:
        ofertas = ofertas[: args.limite]
    print()
    print(tabla(ofertas))
    if ofertas:
        guardar_json(OUT / "ofertas.json", [o.a_dict() for o in ofertas])
        registrar_historial(ofertas)
        print(f"\nGuardadas en {OUT / 'ofertas.json'}")
        print("\n" + social.ficha(ofertas[0], cfg))
    return 0 if ofertas else 1


def _cargar_ofertas(args, cfg: Config) -> list[Oferta]:
    if getattr(args, "demo", False):
        return [oferta_demo(cfg)]
    ruta = Path(args.archivo) if getattr(args, "archivo", None) else OUT / "ofertas.json"
    datos = leer_json(ruta, [])
    if not datos:
        print(f"No hay ofertas en {ruta}. Ejecuta primero: python -m viajes scan")
        print("O prueba con: python -m viajes kit --demo")
        return []
    return [Oferta.desde_dict(d) for d in datos]


def cmd_kit(cfg: Config, args) -> int:
    ofertas = _cargar_ofertas(args, cfg)
    if not ofertas:
        return 1
    if getattr(args, "id", None):
        ofertas = [o for o in ofertas if _coincide(o, args.id)]
        if not ofertas:
            print(f"No encuentro la oferta {args.id}")
            return 1
    top = ofertas[: args.cantidad]
    for o in top:
        carpeta = publish.exportar_kit(o, cfg, gancho_id=args.gancho,
                                       sin_fotos=getattr(args, "sin_fotos", False))
        print(f"\n[{o.destino}] kit en {carpeta}")
        for nombre in ("feed.jpg", "story.jpg", "caption.txt", "dm.txt",
                       "PUBLICAR.md"):
            print(f"   · {carpeta / nombre}")
    return 0


def cmd_publish(cfg: Config, args) -> int:
    ofertas = _cargar_ofertas(args, cfg)
    if not ofertas:
        return 1
    o = ofertas[0]
    carpeta = publish.exportar_kit(o, cfg, gancho_id=args.gancho,
                                   sin_fotos=getattr(args, "sin_fotos", False))
    res = publish.enviar_telegram(o, cfg, carpeta / "telegram.jpg")
    print(f"\nKit: {carpeta}")
    if res.get("dry_run"):
        print(f"Telegram en modo prueba: {res['vista_previa']}")
        print("Configura TELEGRAM_BOT_TOKEN y TELEGRAM_CHAT_ID para publicar de verdad.")
    else:
        print(f"Telegram: {'ok' if res.get('ok') else res}")
    return 0


def cmd_todo(cfg: Config, args) -> int:
    ofertas = _cargar_ofertas(args, cfg)
    if not ofertas:
        print("Escaneando…")
        ofertas = escanear(cfg)
        if ofertas:
            guardar_json(OUT / "ofertas.json", [o.a_dict() for o in ofertas])
            registrar_historial(ofertas)
    if not ofertas:
        return 1
    print()
    print(tabla(ofertas[: args.cantidad]))
    for o in ofertas[: args.cantidad]:
        carpeta = publish.exportar_kit(o, cfg, gancho_id=args.gancho,
                                       sin_fotos=getattr(args, "sin_fotos", False))
        print(f"  → {carpeta}")
    res = publish.enviar_telegram(ofertas[0], cfg, _carpeta_de(ofertas[0]) / "telegram.jpg")
    if res.get("dry_run"):
        print(f"\nTelegram en modo prueba: {res['vista_previa']}")
    return 0


def cmd_pagina(cfg: Config, args) -> int:
    ofertas = _cargar_ofertas(args, cfg)
    if not ofertas:
        return 1
    if getattr(args, "id", None):
        ofertas = [o for o in ofertas if _coincide(o, args.id)]
        if not ofertas:
            print(f"No encuentro la oferta {args.id}")
            return 1

    top = ofertas[: args.cantidad]
    generadas = []
    for o in top:
        carpeta = publish.exportar_kit(o, cfg, gancho_id=args.gancho,
                                       sin_fotos=getattr(args, "sin_fotos", False))
        generadas.append(carpeta / "landing")

    raiz = Path(cfg.pagina_salida)
    if not raiz.is_absolute():
        raiz = RAIZ / raiz
    claim, titulo = _portada(cfg)
    sitio = landing.montar_sitio(
        generadas, raiz,
        retencion_dias=cfg.retencion_ofertas_dias,
        claim=claim, titulo=titulo,
    )

    print(f"\nSitio montado en {sitio}")
    print(f"  portada   → {top[0].destino} ({top[0].id})")
    print(f"  archivadas→ {len(generadas)} oferta(s)")
    print("\nPara publicarlo (GitHub Pages, rama main, carpeta /docs):")
    print('  git add docs && git commit -m "ofertas" && git push')
    return 0


def cmd_preparar(cfg: Config, args) -> int:
    """Workflow: ofertas → selección → carpeta editorial + Pages actualizado."""
    if args.demo:
        print("MODO DEMO: los precios/fechas son ficticios de prueba; no publiques ni reserves.")
        ofertas = [oferta_demo(cfg)]
    else:
        print("Buscando tarifas actuales de viernes a lunes…")
        ofertas = escanear(cfg)
        if ofertas:
            guardar_json(OUT / "ofertas.json", [o.a_dict() for o in ofertas])
            registrar_historial(ofertas)

    if not ofertas:
        print("No hay ofertas que pasen los filtros. No se ha generado contenido.")
        return 1

    print("\n" + tabla(ofertas[: min(args.limite, 10)]))
    if args.demo:
        seleccion = ofertas[0]
    elif getattr(args, "id", None):
        seleccion = next((o for o in ofertas if _coincide(o, args.id)), None)
        if seleccion is None:
            print(f"{args.id.upper()} no está entre las ofertas de hoy.")
            return 1
    else:
        seleccion = None
        while seleccion is None:
            try:
                respuesta = input("\nElige ruta o destino (MAD-BRS o BRS; Q para salir): ").strip().upper()
            except EOFError:
                print("\nNo hay consola interactiva. Vuelve a ejecutar con --id BRS o --id MAD-BRS.")
                return 2
            if respuesta in {"Q", "SALIR"}:
                print("Cancelado; no se ha creado la carpeta diaria.")
                return 0
            seleccion = next((o for o in ofertas if _coincide(o, respuesta)), None)
            if seleccion is None:
                print("Código no encontrado en la lista, prueba otra vez.")

    afiliados_activos = [
        k for k, v in (cfg.afiliados or {}).items()
        if k != "vuelos" and (v or {}).get("activo", True) is not False
    ]
    afiliado_ok = any(
        str(((cfg.afiliados or {}).get(k) or {}).get("id", "")).strip()
        for k in afiliados_activos
    )
    if not args.demo and not afiliado_ok:
        print("\nAVISO: config.json no contiene ningún identificador de afiliado de hotel.")
        print("La landing se puede revisar, pero no debes promocionar el enlace como afiliado.")

    kit_dir = publish.exportar_kit(seleccion, cfg,
                                   sin_fotos=getattr(args, "sin_fotos", False))
    demo_dir = OUT / "prueba_demo" / datetime.now().strftime("%Y-%m-%d")
    demo_dir.mkdir(parents=True, exist_ok=True)
    # La salida demo no contamina el sitio real: genera un preview aislado.
    claim, titulo = _portada(cfg)
    if args.demo:
        sitio = landing.montar_sitio(
            [kit_dir / "landing"], demo_dir / "site_preview",
            retencion_dias=cfg.retencion_ofertas_dias,
            claim=claim, titulo=titulo,
        )
        destino = demo_dir / "publicacion_hoy"
    else:
        sitio = landing.montar_sitio(
            [kit_dir / "landing"], RAIZ / cfg.pagina_salida,
            retencion_dias=cfg.retencion_ofertas_dias,
            claim=claim, titulo=titulo,
        )
        destino = OUT / "publicacion_hoy"
    destino.mkdir(parents=True, exist_ok=True)

    # El estado de demo se escribe en la carpeta para impedir que se confunda
    # con una tarifa real.
    resumen = {
        "modo": "DEMO" if args.demo else "REAL",
        "publicable": not args.demo,
        "seleccion": seleccion.a_dict(),
        "kit": str(kit_dir),
        "pages_source": str(sitio),
        "reel": str(kit_dir / "reel.mp4") if (kit_dir / "reel.mp4").exists() else None,
    }
    guardar_json(destino / "estado.json", resumen)
    (destino / "ABRIR_CARPETA.txt").write_text(
        f"Carpeta del día: {kit_dir}\n"
        f"Oferta: {seleccion.destino} ({seleccion.destino_iata})\n"
        f"Modo: {'DEMO - NO PUBLICAR' if args.demo else 'real - verificar tarifa antes de subir'}\n"
        f"\nInstagram: reel.mp4, portada_reel.jpg, caption.txt, hashtags.txt, feed.jpg, actividades.jpg\n"
        f"Web Pages: {sitio}\n"
        f"\nComandos para publicar la web:\n"
        f"  git add {cfg.pagina_salida}\n"
        f"  git commit -m \"actualiza ofertas\"\n"
        f"  git push\n",
        encoding="utf-8",
    )
    if args.demo:
        (destino / "LEEME.txt").write_text(
            "ESTA ES UNA PRUEBA LOCAL (DEMO). NO PUBLICAR.\n\n"
            "No subas esta carpeta a Instagram ni hagas commit de site_preview.\n"
            "La tarifa del ejemplo no es actual.\n\n"
            "Proceso real: python -m viajes preparar\n"
            "GitHub Pages: Settings -> Pages -> main -> /docs\n",
            encoding="utf-8",
        )

    print(f"\nCarpeta de oferta: {kit_dir}")
    print(f"  Reel MP4: {'listo' if (kit_dir / 'reel.mp4').exists() else 'no generado'}")
    print(f"  Página web/Pages: {sitio}")
    print(f"  Kit del día: {destino}")
    print(f"  Aviso: {destino / 'LEEME.txt'}")
    print("\nIMPORTANTE: Pages solo se actualiza al hacer commit/push. No se publicó automáticamente.")
    if args.demo:
        print("DEMO: NO subas a Instagram ni a GitHub Pages.")
    else:
        print("Antes de publicar: vuelve a abrir el enlace del vuelo y valida el precio; confirma el id de afiliado.")
    return 0


def cmd_destinos(cfg: Config, args) -> int:
    if getattr(args, "crear", None):
        iata = args.crear.upper()
        ofertas = _cargar_ofertas(args, cfg)
        o = next((x for x in ofertas if x.destino_iata == iata), None)
        if not o:
            print(f"No hay oferta para {iata} en out/ofertas.json. Ejecuta scan primero.")
            return 1
        ruta = destinos.crear(o)
        print(f"Esqueleto creado en {ruta}")
        print("Rellena al menos 5 actividades con título y gancho, o el dossier no se usará.")
        return 0

    filas = destinos.listar()
    if not filas:
        print("Todavía no hay dossieres en data/destinos/")
        return 0

    print(f"\n{'IATA':<6}{'CIUDAD':<18}{'ACT.':>5}  ESTADO")
    print("-" * 54)
    for d in filas:
        estado = "listo" if not d["fallos"] else "; ".join(d["fallos"])
        print(f"{d['iata']:<6}{d['ciudad'][:17]:<18}{d['actividades']:>5}  {estado}")

    pendientes = [d["iata"] for d in filas if d["fallos"]]
    if pendientes:
        print(f"\nPendientes de completar: {', '.join(pendientes)}")
    return 0


def cmd_fotos(cfg: Config, args) -> int:
    """Descarga fotos reales y usables del destino, para revisar el gancho."""
    consulta = getattr(args, "consulta", "") or ""
    if not consulta and getattr(args, "id", None):
        iata = args.id.upper()
        d = destinos.cargar(iata)
        if d:
            consulta = fotos_mod.consulta_destino(d.get("ciudad", ""), d.get("pais", ""))
        else:
            ofertas = leer_json(OUT / "ofertas.json", [])
            fila = next((x for x in ofertas if x.get("destino_iata") == iata), None)
            if not fila:
                print(f"No conozco {iata}: ni dossier ni oferta escaneada.")
                return 1
            consulta = fotos_mod.consulta_destino(
                fila.get("destino", ""), fila.get("pais", ""))
    if not consulta:
        print("Indica el destino: --id RAK o --consulta \"Marrakech Marruecos\"")
        return 1

    destino_dir = OUT / "fotos" / social._slug(consulta)
    print(f"Buscando fotos de «{consulta}»…")
    fotos = fotos_mod.obtener(consulta, destino_dir,
                              clave_pexels=cfg.pexels_key,
                              clave_unsplash=cfg.unsplash_key,
                              n=args.cantidad)
    if not fotos:
        print("No se descargó nada usable. Prueba otra consulta o configura "
              "UNSPLASH_ACCESS_KEY / PEXELS_API_KEY.")
        return 1
    (destino_dir / "CREDITOS.txt").write_text(
        fotos_mod.texto_creditos(fotos), encoding="utf-8")
    print(f"\n{len(fotos)} foto(s) en {destino_dir}")
    for f in fotos:
        print(f"  · {f.local.name:<12} {f.autor} — {f.licencia} ({f.fuente})")
    print(f"\nCréditos: {destino_dir / 'CREDITOS.txt'}")
    if not cfg.unsplash_key and not cfg.pexels_key:
        print("Solo Commons (sin clave). Con UNSPLASH_ACCESS_KEY en .env "
              "salen fotos editoriales, mucho mejores.")
    return 0


def _carpeta_de(o: Oferta) -> Path:
    return publish._carpeta(o)


# --------------------------------------------------------------------------- #
def main(argv: list[str] | None = None) -> int:
    # Consolas cp1252 (Windows): que un acento raro no tumbe el comando.
    try:
        sys.stdout.reconfigure(errors="replace")
        sys.stderr.reconfigure(errors="replace")
    except Exception:  # noqa: BLE001
        pass
    p = argparse.ArgumentParser(
        prog="viajes",
        description="Recomendador de escapadas de fin de semana desde tu ciudad.",
    )
    p.add_argument("--config", help="ruta a config.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("scan", help="barre los próximos findes y puntúa ofertas")
    s.add_argument("--limite", type=int, default=10)
    s.set_defaults(fn=cmd_scan)

    k = sub.add_parser("kit", help="genera el kit de publicación (Telegram + Instagram)")
    k.add_argument("--demo", action="store_true", help="usa la oferta de ejemplo")
    k.add_argument("--archivo", help="json de ofertas alternativo")
    k.add_argument("--id", help="destino, ruta o id (p. ej. RAK, MAD-RAK o MAD-RAK-2026-12-11)")
    k.add_argument("--cantidad", type=int, default=1)
    k.add_argument("--gancho", help="id del gancho a usar")
    k.add_argument("--sin-fotos", action="store_true",
                   help="no descarga las miniaturas de actividades de la landing")
    k.set_defaults(fn=cmd_kit)

    pub = sub.add_parser("publish", help="genera el kit y publica en Telegram")
    pub.add_argument("--demo", action="store_true")
    pub.add_argument("--archivo")
    pub.add_argument("--gancho")
    pub.add_argument("--sin-fotos", action="store_true")
    pub.set_defaults(fn=cmd_publish)

    todo = sub.add_parser("todo", help="escanea (si hace falta) y genera los kits")
    todo.add_argument("--demo", action="store_true")
    todo.add_argument("--archivo")
    todo.add_argument("--cantidad", type=int, default=1)
    todo.add_argument("--gancho")
    todo.add_argument("--sin-fotos", action="store_true")
    todo.set_defaults(fn=cmd_todo)

    pag = sub.add_parser("pagina", help="monta el sitio de la bio (portada + archivo)")
    pag.add_argument("--demo", action="store_true")
    pag.add_argument("--archivo")
    pag.add_argument("--id")
    pag.add_argument("--cantidad", type=int, default=3)
    pag.add_argument("--gancho")
    pag.add_argument("--sin-fotos", action="store_true")
    pag.set_defaults(fn=cmd_pagina)

    prep = sub.add_parser("preparar", help="escanea y prepara oferta, reel y Pages")
    prep.add_argument("--demo", action="store_true", help="genera datos ficticios locales, no publicables")
    prep.add_argument("--id", help="destino o ruta elegida, p. ej. BRS o MAD-BRS")
    prep.add_argument("--limite", type=int, default=8)
    prep.add_argument("--sin-fotos", action="store_true")
    prep.set_defaults(fn=cmd_preparar)

    fot = sub.add_parser("fotos", help="descarga fotos reales y usables de un destino")
    fot.add_argument("--id", help="IATA con dossier u oferta (p. ej. RAK)")
    fot.add_argument("--consulta", help="búsqueda libre (p. ej. 'Marrakech Marruecos')")
    fot.add_argument("--cantidad", type=int, default=3)
    fot.set_defaults(fn=cmd_fotos)

    des = sub.add_parser("destinos", help="dossieres de actividades por destino")
    des.add_argument("--listar", action="store_true")
    des.add_argument("--crear", help="crea el esqueleto de un IATA (p. ej. RAK)")
    des.add_argument("--archivo")
    des.add_argument("--demo", action="store_true")
    des.set_defaults(fn=cmd_destinos)

    args = p.parse_args(argv)
    cfg = Config.cargar(Path(args.config) if args.config else None)
    return args.fn(cfg, args)


if __name__ == "__main__":
    sys.exit(main())
