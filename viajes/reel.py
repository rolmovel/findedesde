"""Renderiza fotogramas estáticos del kit en un reel MP4 vertical y mudo.

Salida estándar Reels: 1080×1920 (9:16), H.264, 30 fps, píxel cuadrado,
rec.709 y sin movimiento de cámara/zoom sobre las imágenes.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

from PIL import Image


class ReelError(RuntimeError):
    pass


def ffmpeg_bin() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as e:
        raise ReelError(
            "No está instalado imageio-ffmpeg. Ejecuta: "
            "python -m pip install imageio-ffmpeg"
        ) from e


REEL_SIZE = (1080, 1920)


def _resize_jpg(src: Path, dst: Path, size=REEL_SIZE) -> None:
    """Adapta una imagen al canvas 9:16 sin añadir barras.

    Las tarjetas 4:5 se rellenan a sangre. Las zonas de texto principales se
    mantienen centradas; se recorta principalmente el fondo superior/inferior.
    """
    with Image.open(src) as im:
        im = im.convert("RGB")
        ratio = max(size[0] / im.width, size[1] / im.height)
        nuevo = im.resize((round(im.width * ratio), round(im.height * ratio)), Image.Resampling.LANCZOS)
        x = (nuevo.width - size[0]) // 2
        y = (nuevo.height - size[1]) // 2
        nuevo = nuevo.crop((x, y, x + size[0], y + size[1]))
        dst.parent.mkdir(parents=True, exist_ok=True)
        nuevo.save(dst, "JPEG", quality=94, optimize=True)


DURACIONES_POR_ESCENA = {
    "hook": 3.0,
    "oferta": 4.5,
    "actividades": 7.0,
    "cta": 5.0,
}
DURACION_DEFECTO = 3.5


def _tipo_escena(fotograma: Path) -> str:
    nombre = fotograma.stem
    if len(nombre) > 3 and nombre[:2].isdigit() and nombre[2] == "_":
        return nombre[3:]
    return nombre


def duraciones_escena(fotogramas: list[Path]) -> tuple[float, ...]:
    """Ritmo por escena, con tiempo suficiente para leer las tarjetas densas."""
    return tuple(
        DURACIONES_POR_ESCENA.get(_tipo_escena(fotograma), DURACION_DEFECTO)
        for fotograma in fotogramas
    )


def renderizar(carpeta: Path, duraciones: tuple[float, ...] | None = None,
               fps: int = 30) -> Path:
    reel_dir = carpeta / "reel"
    # Cualquier fotograma numerado (01_*.jpg, 02_*.jpg…) entra en orden.
    fuentes = sorted(p for p in reel_dir.glob("[0-9][0-9]_*.jpg") if p.is_file())
    if not fuentes:
        raise ReelError("No hay fotogramas en reel/ (01_hook.jpg, 01_foto.jpg, …)")
    if duraciones is None:
        duraciones = duraciones_escena(fuentes)

    tmp = reel_dir / "_render"
    tmp.mkdir(exist_ok=True)
    normalizadas = []
    for i, src in enumerate(fuentes):
        out = tmp / f"frame_{i:02d}.jpg"
        _resize_jpg(src, out)
        normalizadas.append(out)

    entradas = []
    filtros = []
    for i, (src, dur) in enumerate(zip(normalizadas, duraciones)):
        # Imágenes estáticas: loop de cada frame fijo; fps explícito para CFR.
        entradas += ["-loop", "1", "-framerate", str(fps), "-t", str(dur), "-i", str(src)]
        filtros.append(
            f"[{i}:v]scale=1080:1920:flags=lanczos,setsar=1,"
            f"fps={fps},trim=duration={dur},settb=AVTB,"
            f"setpts=N/({fps}*TB),format=yuv420p[v{i}]"
        )

    # Concatenación por cortes directos, sin zoom ni transiciones animadas.
    etiquetas = "".join(f"[v{i}]" for i in range(len(normalizadas)))
    filtros.append(f"{etiquetas}concat=n={len(normalizadas)}:v=1:a=0,format=yuv420p[outv]")
    filtro = ";".join(filtros)
    destino = carpeta / "reel.mp4"
    destino.unlink(missing_ok=True)
    cmd = [ffmpeg_bin(), "-y", *entradas,
           "-filter_complex", filtro,
           "-map", "[outv]", "-an", "-r", str(fps),
           "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-profile:v", "high", "-level:v", "4.1",
           "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709",
           "-color_trc", "bt709", "-movflags", "+faststart", str(destino)]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if proc.returncode != 0:
        destino.unlink(missing_ok=True)
        raise ReelError("ffmpeg falló: " + (proc.stderr[-1800:] if proc.stderr else "error desconocido"))

    portada = carpeta / "portada_reel.jpg"
    _resize_jpg(fuentes[0], portada)

    # Dejar limpio el kit final, no exportar frames auxiliares.
    for p in normalizadas:
        p.unlink(missing_ok=True)
    try:
        tmp.rmdir()
    except OSError:
        pass
    return destino


def metadata(ruta: Path) -> dict:
    proc = subprocess.run(
        [ffmpeg_bin(), "-i", str(ruta)], capture_output=True, text=True, timeout=20
    )
    info = proc.stderr
    return {"ruta": str(ruta), "bytes": ruta.stat().st_size, "ffmpeg": info[-1600:]}


def autocheck(ruta: Path) -> None:
    if not ruta.exists() or ruta.stat().st_size < 20_000:
        raise ReelError("El MP4 no se creó o es demasiado pequeño para ser válido.")
    proc = subprocess.run(
        [ffmpeg_bin(), "-v", "error", "-i", str(ruta), "-f", "null", "-"],
        capture_output=True, text=True, timeout=60,
    )
    if proc.returncode != 0:
        raise ReelError("La prueba del MP4 falló: " + proc.stderr[-1200:])


def ffprobe(ruta: Path) -> str:
    """Devuelve las propiedades del vídeo usando el binario incluido."""
    proc = subprocess.run(
        [ffmpeg_bin(), "-i", str(ruta)], capture_output=True, text=True, timeout=20
    )
    return proc.stderr


def render_y_verificar(carpeta: Path) -> Path:
    salida = renderizar(carpeta)
    autocheck(salida)
    return salida


def ffmpeg_version() -> str:
    proc = subprocess.run([ffmpeg_bin(), "-version"], capture_output=True, text=True, timeout=10)
    if proc.returncode:
        raise ReelError("No se pudo ejecutar ffmpeg: " + proc.stderr[-500:])
    return proc.stdout.splitlines()[0] if proc.stdout else "ffmpeg"


def duracion_estimada(usa_actividades: bool = True) -> float:
    escenas = ["hook", "oferta"]
    if usa_actividades:
        escenas.append("actividades")
    escenas.append("cta")
    return sum(DURACIONES_POR_ESCENA[escena] for escena in escenas)


def video_para_subida(carpeta: Path) -> Path:
    """Alias para el archivo listo para subir manualmente a Instagram."""
    return carpeta / "reel.mp4"


def comprobar_codificador() -> str:
    exe = ffmpeg_bin()
    p = subprocess.run([exe, "-hide_banner", "-encoders"], capture_output=True, text=True, timeout=15)
    if p.returncode or "libx264" not in p.stdout:
        raise ReelError("El ffmpeg instalado no incluye el codificador libx264 requerido.")
    return exe


def preparar_directorio(carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "reel").mkdir(exist_ok=True)


def export_ready(carpeta: Path) -> dict:
    mp4 = carpeta / "reel.mp4"
    return {
        "mp4": mp4.exists(),
        "portada": (carpeta / "portada_reel.jpg").exists(),
        "feed": (carpeta / "feed.jpg").exists(),
        "actividades": (carpeta / "actividades.jpg").exists(),
        "caption": (carpeta / "caption.txt").exists(),
        "landing": (carpeta / "landing" / "index.html").exists(),
        "mp4_bytes": mp4.stat().st_size if mp4.exists() else 0,
    }


def crear_readme_reel(carpeta: Path) -> None:
    (carpeta / "REEL.txt").write_text(
        "REEL LISTO PARA SUBIR\n"
        "====================\n\n"
        "reel.mp4: 1080x1920 (9:16), H.264, 30 fps, sin audio.\n"
        "Imágenes fijas con cortes directos entre escenas; no hay zoom ni paneo.\n"
        "portada_reel.jpg: usa esta miniatura al subirlo.\n\n"
        "Añade la música dentro de Instagram para usar su biblioteca licenciada.\n"
        "Pie: caption.txt. Hashtags: hashtags.txt.\n",
        encoding="utf-8",
    )
