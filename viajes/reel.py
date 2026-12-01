"""Renderiza los fotogramas del kit en un reel MP4 vertical y mudo."""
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


def _resize_jpg(src: Path, dst: Path, size=(1080, 1920)) -> None:
    with Image.open(src) as im:
        im = im.convert("RGB")
        ratio = max(size[0] / im.width, size[1] / im.height)
        nuevo = im.resize((round(im.width * ratio), round(im.height * ratio)), Image.Resampling.LANCZOS)
        x = (nuevo.width - size[0]) // 2
        y = (nuevo.height - size[1]) // 2
        nuevo = nuevo.crop((x, y, x + size[0], y + size[1]))
        dst.parent.mkdir(parents=True, exist_ok=True)
        nuevo.save(dst, "JPEG", quality=94, optimize=True)


def renderizar(carpeta: Path, duraciones: tuple[float, ...] = (2.2, 2.8, 3.2, 2.2),
               fps: int = 30) -> Path:
    reel_dir = carpeta / "reel"
    nombres = ["01_hook.jpg", "02_oferta.jpg", "03_actividades.jpg", "04_cta.jpg"]
    fuentes = [reel_dir / n for n in nombres]
    if not all(p.is_file() for p in fuentes):
        # Si no hay dossier de actividades, permite un reel de 3 escenas.
        nombres = ["01_hook.jpg", "02_oferta.jpg", "04_cta.jpg"]
        fuentes = [reel_dir / n for n in nombres]
        duraciones = (2.5, 3.5, 2.5)
    faltan = [p.name for p in fuentes if not p.is_file()]
    if faltan:
        raise ReelError("Faltan fotogramas: " + ", ".join(faltan))

    tmp = reel_dir / "_render"
    tmp.mkdir(exist_ok=True)
    normalizadas = []
    for i, src in enumerate(fuentes):
        out = tmp / f"frame_{i:02d}.jpg"
        _resize_jpg(src, out)
        normalizadas.append(out)

    total = sum(duraciones)
    entradas = []
    filtros = []
    for i, (src, dur) in enumerate(zip(normalizadas, duraciones)):
        entradas += ["-loop", "1", "-t", str(dur), "-i", str(src)]
        # zoom lento y sutil, manteniendo el formato de salida vertical
        frames = max(1, round(dur * fps))
        filtros.append(
            f"[{i}:v]fps={fps},scale=1200:2134,"
            f"zoompan=z='min(zoom+0.0007,1.035)':d={frames}:"
            f"s=1080x1920:fps={fps},trim=duration={dur},"
            f"settb=AVTB,setpts=N/({fps}*TB),format=yuv420p[v{i}]"
        )

    # Transición corta por fundido cruzado entre escenas.
    anterior = "v0"
    acumulado = duraciones[0]
    for i in range(1, len(normalizadas)):
        salida = f"x{i}"
        offset = acumulado - 0.25 * i
        filtros.append(
            f"[{anterior}][v{i}]xfade=transition=fade:duration=0.25:offset={offset:.3f}[{salida}]"
        )
        anterior = salida
        acumulado += duraciones[i]

    filtro = ";".join(filtros)
    destino = carpeta / "reel.mp4"
    destino.unlink(missing_ok=True)
    cmd = [ffmpeg_bin(), "-y", *entradas,
           "-filter_complex", filtro,
           "-map", f"[{anterior}]", "-an", "-r", str(fps),
           "-c:v", "libx264", "-preset", "medium", "-crf", "21",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(destino)]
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
    return sum((2.2, 2.8, 3.2, 2.2) if usa_actividades else (2.5, 3.5, 2.5))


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
        "reel.mp4: 1080x1920, H.264, 30 fps, sin audio.\n"
        "portada_reel.jpg: usa esta miniatura al subirlo.\n\n"
        "Añade la música dentro de Instagram para usar su biblioteca licenciada.\n"
        "Pie: caption.txt. Hashtags: hashtags.txt.\n",
        encoding="utf-8",
    )
