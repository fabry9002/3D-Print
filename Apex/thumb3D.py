#!/usr/bin/env python3
import argparse
import hashlib
import io
import os
import signal
import sys
import zipfile
from pathlib import Path
import xml.etree.ElementTree as ET

from PIL import Image, ImageDraw, ImageFont, PngImagePlugin, UnidentifiedImageError

DIMENSIONE = (256, 256)
ESTENSIONI_SUPPORTATE = (".3mf", ".sc")
NOME_CARTELLA_THUMB = ".thumb"
CARTELLE_ESCLUSE = {"old"}

CACHE_BASE = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "thumbnails"
CACHE_LARGE = CACHE_BASE / "large"

PERCORSI_ANTEPRIMA = (
    "cache/thumbnail.png",          # SolidCraft (.sc)
    "Metadata/plate_1.png",         # Bambu / OrcaSlicer (.3mf)
    "Metadata/thumbnail.png",       # Prusa / Cura (.3mf)
    "Metadata/thumbnail_middle.png",
    "Metadata/plate_1_small.png",
    "Metadata/thumbnail_small.png",
)

Image.MAX_IMAGE_PIXELS = 50_000_000

BADGE_COLORI = {
    ".3mf":  (30, 140, 60),    # verde
    ".sc":   (30, 90, 200),    # blu
    "gcode": (200, 40, 40),    # rosso
}


# ---------------------------------------------------------------------------
# Badge formato
# ---------------------------------------------------------------------------

def _carica_font(size: int) -> ImageFont.ImageFont:
    for percorso in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
    ):
        try:
            return ImageFont.truetype(percorso, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _scegli_badge(file_target: Path) -> tuple[str, tuple[int, int, int]] | None:
    """Ritorna (etichetta, colore) oppure None se non c'è badge da mostrare.

    Priorità:
      1. se il nome file contiene 'gcode' (anche con - o _) → badge rosso "G-code"
      2. altrimenti badge per estensione (.3mf/.sc)
    """
    nome_norm = file_target.stem.lower().replace("-", "").replace("_", "")
    if "gcode" in nome_norm:
        return ("G-code", BADGE_COLORI["gcode"])

    estensione = file_target.suffix.lower()
    colore = BADGE_COLORI.get(estensione)
    if colore is None:
        return None
    return (estensione.lstrip(".").upper(), colore)


def disegna_badge(img: Image.Image, etichetta: str,
                  colore: tuple[int, int, int]) -> None:
    font = _carica_font(28)

    draw = ImageDraw.Draw(img)
    bbox = draw.textbbox((0, 0), etichetta, font=font)
    testo_w = bbox[2] - bbox[0]
    testo_h = bbox[3] - bbox[1]

    padding_x, padding_y = 10, 6
    margine = 8
    badge_w = testo_w + padding_x * 2
    badge_h = testo_h + padding_y * 2

    x0, y0 = margine, margine
    x1, y1 = x0 + badge_w, y0 + badge_h

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=6,
        fill=colore + (230,),
        outline=(255, 255, 255, 220),
        width=2,
    )

    tx = x0 + padding_x - bbox[0]
    ty = y0 + padding_y - bbox[1]
    draw.text((tx, ty), etichetta, font=font, fill=(255, 255, 255, 255))


# ---------------------------------------------------------------------------
# Helper per le cartelle escluse
# ---------------------------------------------------------------------------

def _sotto_esclusa(p: Path, radice: Path, escluse: set[str],
                   includi_nome: bool = False) -> bool:
    """True se una componente del percorso (sotto radice) è in `escluse`."""
    try:
        parti = p.relative_to(radice).parts
    except ValueError:
        return False
    if not includi_nome:
        parti = parti[:-1]
    return any(parte.lower() in escluse for parte in parti)


# ---------------------------------------------------------------------------
# Pulizia anteprime orfane
# ---------------------------------------------------------------------------

def _iter_cartelle_thumb(radice: Path, ricorsivo: bool, escluse: set[str]):
    """Restituisce le cartelle .thumb da visitare, saltando quelle escluse."""
    if not ricorsivo:
        diretta = radice / NOME_CARTELLA_THUMB
        if diretta.is_dir():
            yield diretta
        return

    diretta = radice / NOME_CARTELLA_THUMB
    if diretta.is_dir() and not _sotto_esclusa(diretta, radice, escluse,
                                               includi_nome=True):
        yield diretta
    for c in radice.rglob(NOME_CARTELLA_THUMB):
        if c != diretta and not _sotto_esclusa(c, radice, escluse,
                                               includi_nome=True):
            yield c


def elimina_vecchie_anteprime(radice: Path, ricorsivo: bool,
                              escluse: set[str]) -> int:
    """Rimuove legacy e orfani, saltando le cartelle in `escluse`."""
    eliminate = 0

    # 1) Legacy: .nomefile.3mf.png sparse accanto ai sorgenti
    for ext in ESTENSIONI_SUPPORTATE:
        pattern = f".*{ext}.png"
        iteratore = radice.rglob(pattern) if ricorsivo else radice.glob(pattern)
        for vecchio_file in iteratore:
            if _sotto_esclusa(vecchio_file, radice, escluse):
                continue
            try:
                vecchio_file.unlink()
                eliminate += 1
            except OSError as e:
                print(f"[ERRORE] Impossibile eliminare {vecchio_file.name}: {e}",
                      file=sys.stderr)

    # 2) Orfani dentro .thumb/
    for cartella_thumb in _iter_cartelle_thumb(radice, ricorsivo, escluse):
        genitore = cartella_thumb.parent
        for png in cartella_thumb.glob("*.png"):
            sorgente = genitore / png.stem
            if not sorgente.is_file():
                try:
                    png.unlink()
                    eliminate += 1
                except OSError as e:
                    print(f"[ERRORE] Impossibile eliminare {png.name}: {e}",
                          file=sys.stderr)
        try:
            if not any(cartella_thumb.iterdir()):
                cartella_thumb.rmdir()
        except OSError:
            pass

    return eliminate


# ---------------------------------------------------------------------------
# Cache Nemo / freedesktop
# ---------------------------------------------------------------------------

def aggiorna_cache_nemo(file_target: Path, img_256: Image.Image) -> None:
    uri = file_target.resolve().as_uri()
    md5_name = hashlib.md5(uri.encode("utf-8")).hexdigest() + ".png"

    fail_dir = CACHE_BASE / "fail"
    if fail_dir.exists():
        for fail_file in fail_dir.rglob(md5_name):
            try:
                fail_file.unlink()
            except OSError:
                pass

    stat = file_target.stat()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Thumb::URI", uri)
    meta.add_text("Thumb::MTime", str(int(stat.st_mtime)))
    meta.add_text("Thumb::Size", str(stat.st_size))

    CACHE_LARGE.mkdir(parents=True, exist_ok=True)
    tmp_path = CACHE_LARGE / f".tmp_{os.getpid()}_{md5_name}"
    final_path = CACHE_LARGE / md5_name
    img_256.save(tmp_path, "PNG", pnginfo=meta)
    tmp_path.replace(final_path)


# ---------------------------------------------------------------------------
# Elaborazione di un singolo file
# ---------------------------------------------------------------------------

def _estrai_info_stampa(zf) -> tuple[str | None, str | None]:
    """Estrae tempo di stampa e grammatura da slice_info.config."""
    if "Metadata/slice_info.config" not in zf.namelist():
        return None, None
    try:
        xml_data = zf.read("Metadata/slice_info.config")
        root = ET.fromstring(xml_data)
        plate = root.find(".//plate")
        if plate is None:
            return None, None
        
        tempo_str = None
        peso_str = None
        
        # prediction: secondi
        pred = plate.find("metadata[@key='prediction']")
        if pred is not None and pred.get("value"):
            sec = int(float(pred.get("value")))
            ore = sec // 3600
            minuti = (sec % 3600) // 60
            tempo_str = f"{ore}h{minuti:02d}m" if ore else f"{minuti}m"
        
        # weight: grammi
        peso = plate.find("metadata[@key='weight']")
        if peso is not None and peso.get("value"):
            peso_str = f"{float(peso.get('value')):.0f}g"
        
        return tempo_str, peso_str
    except Exception:
        return None, None

def disegna_info_stampa(img: Image.Image, tempo: str | None,
                        grammi: str | None) -> None:
    """Disegna in basso a destra un'etichetta con tempo di stampa e grammatura."""
    parti = [p for p in (tempo, grammi) if p]
    if not parti:
        return

    testo = "  ·  ".join(parti)
    font = _carica_font(20)

    draw = ImageDraw.Draw(img)
    bbox = draw.textbbox((0, 0), testo, font=font)
    testo_w = bbox[2] - bbox[0]
    testo_h = bbox[3] - bbox[1]

    padding_x, padding_y = 8, 4
    margine = 8
    box_w = testo_w + padding_x * 2
    box_h = testo_h + padding_y * 2

    x1 = img.width - margine
    y1 = img.height - margine
    x0 = x1 - box_w
    y0 = y1 - box_h

    draw.rounded_rectangle(
        (x0, y0, x1, y1),
        radius=5,
        fill=(0, 0, 0, 190),
        outline=(255, 255, 255, 180),
        width=1,
    )

    tx = x0 + padding_x - bbox[0]
    ty = y0 + padding_y - bbox[1]
    draw.text((tx, ty), testo, font=font, fill=(255, 255, 255, 255))

def elabora_file(file_target: Path, solo_cache: bool = False) -> str:
    """Genera anteprima in .thumb/ + cache Nemo.

    Se `solo_cache=True`, aggiorna SOLO la cache Nemo e non scrive in .thumb/.
    Ritorna: 'ok', 'noimg' (ZIP valido senza PNG), 'nonzip', 'errore'.
    """
    cartella_thumb = file_target.parent / NOME_CARTELLA_THUMB
    file_thumb = cartella_thumb / f"{file_target.name}.png"
    dati_immagine = None
    info_stampa = (None, None)

    try:
        with zipfile.ZipFile(file_target, "r") as zf:
            contenuto = zf.namelist()

            for percorso in PERCORSI_ANTEPRIMA:
                if percorso in contenuto:
                    dati_immagine = zf.read(percorso)
                    break

            if dati_immagine is None:
                for nome in contenuto:
                    nome_low = nome.lower()
                    if (nome_low.startswith("metadata/")
                            or nome_low.startswith("cache/")) \
                            and nome_low.endswith(".png"):
                        dati_immagine = zf.read(nome)
                        break

            if file_target.suffix.lower() == ".3mf":
                info_stampa = _estrai_info_stampa(zf)

    except zipfile.BadZipFile:
        return "nonzip"
    except OSError as e:
        print(f"[ERRORE] {file_target}: {e}", file=sys.stderr)
        return "errore"

    if dati_immagine is None:
        return "noimg"

    try:
        img = Image.open(io.BytesIO(dati_immagine)).convert("RGBA")
    except (UnidentifiedImageError, OSError):
        return "noimg"

    img.thumbnail(DIMENSIONE, Image.Resampling.LANCZOS)

    tela_256 = Image.new("RGBA", DIMENSIONE, (0, 0, 0, 0))
    offset_x = (DIMENSIONE[0] - img.width) // 2
    offset_y = (DIMENSIONE[1] - img.height) // 2
    tela_256.paste(img, (offset_x, offset_y))

    badge = _scegli_badge(file_target)
    if badge is not None:
        etichetta, colore = badge
        disegna_badge(tela_256, etichetta, colore)
        if etichetta == "G-code":
            tempo, peso = info_stampa
            if tempo or peso:
                disegna_info_stampa(tela_256, tempo, peso)

    if not solo_cache:
        try:
            cartella_thumb.mkdir(exist_ok=True)
            tela_256.save(file_thumb, "PNG")
        except OSError as e:
            print(f"[ERRORE] Impossibile salvare {file_thumb}: {e}", file=sys.stderr)
            return "errore"

    aggiorna_cache_nemo(file_target, tela_256)
    return "ok"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="thumb3D.py",
        description=(
            "Genera miniature 256x256 per file .3mf e .sc.\n"
            "Estrae l'anteprima interna dall'archivio ZIP (che sia 3MF o SolidCraft), "
            "la centra su tela trasparente, applica un badge colorato col formato "
            "e la salva in .thumb/ accanto al file, aggiornando anche la cache "
            "delle miniature di Nemo/GNOME (~/.cache/thumbnails/large/)."
        ),
        epilog=(
            "ESEMPI\n"
            "  %(prog)s\n"
            "      Elabora ricorsivamente la cartella corrente e tutte le sue\n"
            "      sottocartelle (escluse quelle chiamate 'old').\n\n"
            "  %(prog)s -n\n"
            "      Solo la cartella corrente, senza scendere nelle sottocartelle.\n\n"
            "  %(prog)s --escludi backup --escludi tmp\n"
            "      Esclude anche 'backup' e 'tmp' (case-insensitive) oltre a 'old'.\n\n"
            "BADGE\n"
            "  .3mf  ->  verde   '3MF'\n"
            "  .sc   ->  blu     'SC'\n"
            "  gcode ->  rosso   'G-code'  (se il nome file contiene gcode/g-code/g_code)\n\n"
            "CARTELLE ESCLUSE\n"
            "  I file dentro cartelle escluse NON producono/aggiornano .thumb/,\n"
            "  ma aggiornano comunque la cache Nemo, così le anteprime restano\n"
            "  visibili nel file manager.\n\n"
            "STRUTTURA GENERATA\n"
            "  cartella/\n"
            "    modello.3mf\n"
            "    .thumb/\n"
            "      modello.3mf.png      <- miniatura 256x256 con badge\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "-n", "--no-ricorsivo",
        action="store_true",
        help="Elabora solo la cartella corrente, senza scendere nelle sottocartelle "
             "(default: ricorsivo).",
    )
    parser.add_argument(
        "--escludi",
        action="append",
        default=[],
        metavar="NOME",
        help="Nome di cartella da escludere (case-insensitive). Ripetibile. "
             "I file in queste cartelle aggiornano solo la cache Nemo, non .thumb/. "
             "La cartella 'old' è esclusa di default.",
    )
    return parser.parse_args()


def main():
    if hasattr(signal, "SIGPIPE"):
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)

    args = parse_args()
    ricorsivo = not args.no_ricorsivo
    radice = Path.cwd()

    escluse = {n.lower() for n in CARTELLE_ESCLUSE}
    escluse.update(n.lower() for n in args.escludi)

    print(f"Cartella di lavoro: {radice}")
    print(f"Modalità: {'ricorsiva (sottocartelle incluse)' if ricorsivo else 'solo cartella corrente'}")
    if escluse:
        print(f"Cartelle escluse (solo cache Nemo): {', '.join(sorted(escluse))}")
    print()

    eliminate = elimina_vecchie_anteprime(radice, ricorsivo, escluse)
    print(f"Vecchie anteprime eliminate: {eliminate}\n")

    iteratore = radice.rglob("*") if ricorsivo else radice.glob("*")

    files_completi: list[Path] = []
    files_solo_cache: list[Path] = []

    for f in iteratore:
        if not f.is_file():
            continue
        if f.suffix.lower() not in ESTENSIONI_SUPPORTATE:
            continue
        if _sotto_esclusa(f, radice, escluse):
            files_solo_cache.append(f)
        else:
            files_completi.append(f)

    files_completi.sort()
    files_solo_cache.sort()

    create = senza_img = non_zip = errori = 0

    for file_target in files_completi:
        rel = file_target.relative_to(radice)
        esito = elabora_file(file_target, solo_cache=False)
        if esito == "ok":
            create += 1
            print(f"[OK] {rel}")
        elif esito == "noimg":
            senza_img += 1
            print(f"[--] Nessuna immagine interna: {rel}")
        elif esito == "nonzip":
            non_zip += 1
            print(f"[!!] Non è un archivio ZIP valido: {rel}")
        else:
            errori += 1

    cache_old = 0
    if files_solo_cache:
        print(f"\nAggiornamento cache Nemo per file in cartelle escluse: "
              f"{len(files_solo_cache)} file")
        for file_target in files_solo_cache:
            rel = file_target.relative_to(radice)
            esito = elabora_file(file_target, solo_cache=True)
            if esito == "ok":
                cache_old += 1
                print(f"[CACHE] {rel}")
            else:
                print(f"[--] {rel}: {esito}")

    print(
        f"\nCompletato: {create} anteprime e icone Nemo aggiornate, "
        f"{senza_img} senza immagine interna, "
        f"{non_zip} non-ZIP, {errori} errori, "
        f"{cache_old} cache Nemo in cartelle escluse."
    )


if __name__ == "__main__":
    main()
