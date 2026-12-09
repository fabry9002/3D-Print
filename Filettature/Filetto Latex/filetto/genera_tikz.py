#! /home/bousen/GitHub/.venv/bin/python3

"""Genera le figure TikZ quotate e le macro LaTeX dei parametri.

Uso:
    python genera_tikz.py --P 1.5 --alpha 30 --cn 0.15 --d 10 --out figure
    python genera_tikz.py --P 3 --alpha 45 --cn 0.2 --cr 0.25 --valori

Scrive in --out:
    parametri.tex            macro \\FilP, \\FilHuno, ... con i valori (virgola decimale)
    tabella_parametri.tex    tabella booktabs di liberi e derivati
    profilo_vite.tex         tikzpicture del profilo base della vite
    accoppiamento.tex        tikzpicture dell'accoppiamento vite-madrevite

Le figure sono in scala reale (coordinate in mm) con un fattore di scala
scelto in modo che il disegno sia largo circa --larghezza mm sulla pagina.
Le quote sono legate alle coordinate: cambiando i parametri si aggiornano.
"""

from __future__ import annotations

import argparse
import math
from pathlib import Path

from filetto import Filetto

# lunghezza minima sulla carta [mm] sotto la quale le frecce vanno all'esterno
SOGLIA_FRECCE_ESTERNE = 7.0


# ----------------------------------------------------------------------
# formattazione
def num(v: float, cifre: int = 3) -> str:
    """Numero con virgola decimale per LaTeX."""
    s = f"{v:.{cifre}f}".rstrip("0").rstrip(".") if cifre else f"{v:.0f}"
    return s.replace(".", "{,}")


def larghezza_testo(lab: str) -> float:
    """Stima della larghezza sulla carta [mm] di un'etichetta in \\small."""
    visibili = lab.replace("$", "").replace("{,}", ",").replace("_", "").replace("{", "").replace("}", "")
    visibili = visibili.replace("\\alpha", "a").replace("^\\circ", "o").replace(" ", "")
    return 1.9 * len(visibili) + 2.0


def pt(p: tuple[float, float]) -> str:
    return f"({p[0]:.5f},{p[1]:.5f})"


def percorso(pts: list[tuple[float, float]]) -> str:
    return " -- ".join(pt(p) for p in pts)


class Figura:
    """Accumula i comandi TikZ e gestisce scala e quote."""

    def __init__(self, scala: float, valori: bool, f: Filetto) -> None:
        self.k = scala          # mm sulla carta per mm reale
        self.valori = valori
        self.f = f
        self.righe: list[str] = []

    def r(self, riga: str) -> None:
        self.righe.append(riga)

    def carta(self, mm_carta: float) -> float:
        """Converte una lunghezza sulla carta [mm] in mm reali."""
        return mm_carta / self.k

    def etichetta(self, simbolo: str, valore: float | None, unita: str = "") -> str:
        if self.valori and valore is not None:
            return f"${simbolo} = {num(valore)}{unita}$"
        return f"${simbolo}$"

    # --------------------------------------------------------------
    def richiamo(self, a, b) -> None:
        """Linea di richiamo (estensione)."""
        self.r(f"\\draw[richiamo] {pt(a)} -- {pt(b)};")

    def quota(self, a, b, testo: str, pos: str = "above", nodo_opz: str = "",
              pos_corta: str | None = None) -> None:
        """Quota lineare tra a e b.

        pos       posizione del testo (above, below, left, right...) a meta' quota
        pos_corta posizione del testo quando la quota e' corta e passa a frecce esterne
        """
        lung = math.dist(a, b) * self.k
        opz = f"{pos}, {nodo_opz}".strip(", ")
        if lung >= SOGLIA_FRECCE_ESTERNE:
            self.r(f"\\draw[quota] {pt(a)} -- {pt(b)} node[midway, {opz}] {{{testo}}};")
        else:
            self.quota_esterna(a, b, testo, pos_corta or pos, nodo_opz)

    def quota_esterna(self, a, b, testo: str, pos: str = "above", nodo_opz: str = "",
                      lato_testo: str = "b") -> None:
        """Quota piccola: frecce dall'esterno verso a e b, testo oltre l'estremo indicato."""
        L = self.carta(5.0)
        ux, uy = (b[0] - a[0]), (b[1] - a[1])
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        a_out = (a[0] - ux * L, a[1] - uy * L)
        b_out = (b[0] + ux * L, b[1] + uy * L)
        self.r(f"\\draw[quota1] {pt(a_out)} -- {pt(a)};")
        self.r(f"\\draw[quota1] {pt(b_out)} -- {pt(b)};")
        self.r(f"\\draw[richiamo] {pt(a)} -- {pt(b)};")
        dove = b_out if lato_testo == "b" else a_out
        opz = f"{pos}, {nodo_opz}".strip(", ")
        self.r(f"\\node[{opz}] at {pt(dove)} {{{testo}}};")

    def testo(self) -> str:
        return "\n".join(self.righe)


INTESTAZIONE = r"""% Generato da genera_tikz.py: non modificare a mano, rigenerare.
% Richiede: \usetikzlibrary{arrows.meta, patterns}
\begin{tikzpicture}[x=@K@mm, y=@K@mm, font=\small,
  profilo/.style={line width=0.8pt},
  quota/.style={line width=0.3pt, {Latex[length=1.8mm,width=1.1mm]}-{Latex[length=1.8mm,width=1.1mm]}},
  quota1/.style={line width=0.3pt, -{Latex[length=1.8mm,width=1.1mm]}},
  richiamo/.style={line width=0.2pt},
  asse/.style={line width=0.25pt, dash pattern=on 6pt off 2pt on 1pt off 2pt},
  costruzione/.style={line width=0.3pt, dashed},
  sezvite/.style={pattern=north east lines, pattern color=black!45},
  sezmadre/.style={pattern=north west lines, pattern color=black!45},
]"""


def apri(fig: Figura) -> None:
    fig.r(INTESTAZIONE.replace("@K@", f"{fig.k:.5f}"))


# ----------------------------------------------------------------------
def profilo_vite(f: Filetto, larghezza: float, valori: bool) -> str:
    P, h1, b, fc, fr, ta = f.P, f.h1, f.b, f.fc, f.fr, f.tan_a
    x0, x1 = -0.75 * P, 1.75 * P
    fig = Figura(larghezza / (x1 - x0), valori, f)
    c = fig.carta
    apri(fig)

    y_apice = h1 + f.t_cresta
    y_base = -f.t_fondo
    y_fondo_sez = y_base - c(6)

    prof = f.profilo_vite(x0, x1)
    fig.r("% sezione della vite")
    fig.r(f"\\fill[sezvite] {percorso(prof)} -- ({x1:.5f},{y_fondo_sez:.5f}) "
          f"-- ({x0:.5f},{y_fondo_sez:.5f}) -- cycle;")
    fig.r(f"\\draw[profilo] {percorso(prof)};")

    fig.r("% triangolo fondamentale")
    fig.r(f"\\draw[costruzione] ({-P / 2:.5f},{y_base:.5f}) -- (0,{y_apice:.5f}) "
          f"-- ({P / 2:.5f},{y_base:.5f}) -- cycle;")

    fig.r("% angolo alfa, quotato come angolo opposto al vertice sopra l'apice")
    R = c(12)
    ext = 1.3 * R
    fig.r(f"\\draw[richiamo] (0,{y_apice:.5f}) -- (0,{y_apice + ext:.5f});")
    fig.r(f"\\draw[costruzione] (0,{y_apice:.5f}) -- "
          f"({ext * math.sin(f.a):.5f},{y_apice + ext * math.cos(f.a):.5f});")
    fig.r(f"\\draw[quota] (0,{y_apice:.5f}) ++({90 - f.alpha:.3f}:{R:.5f}) "
          f"arc[start angle={90 - f.alpha:.3f}, end angle=90, radius={R:.5f}];")
    am = math.radians(90 - f.alpha / 2)
    lab_alpha = fig.etichetta(r"\alpha", f.alpha, r"^\circ")
    fig.r(f"\\node[anchor=south west, inner sep=1pt] at "
          f"({(R + c(1)) * math.cos(am):.5f},{y_apice + (R + c(1)) * math.sin(am):.5f}) "
          f"{{{lab_alpha}}};")

    fig.r("% H a sinistra")
    xH = x0 - c(8)
    fig.richiamo((0, y_apice), (xH - c(2), y_apice))
    fig.richiamo((-P / 2, y_base), (xH - c(2), y_base))
    fig.quota((xH, y_base), (xH, y_apice), fig.etichetta("H", f.H), "left")

    fig.r("% h1 a destra")
    xh = x1 + c(8)
    fig.richiamo((P + fc / 2, h1), (xh + c(2), h1))
    fig.richiamo((P + b / 2, 0), (xh + c(2), 0))
    fig.quota((xh, 0), (xh, h1), fig.etichetta("h_1", h1), "right")

    fig.r("% f_c sulla cresta del dente in x = P")
    yq = h1 + c(7)
    fig.richiamo((P - fc / 2, h1), (P - fc / 2, yq + c(2)))
    fig.richiamo((P + fc / 2, h1), (P + fc / 2, yq + c(2)))
    fig.quota((P - fc / 2, yq), (P + fc / 2, yq), fig.etichetta("f_c", fc), "above",
              "inner sep=1pt, fill=white", pos_corta="right")

    fig.r("% f_r sul fondo in x = P/2")
    yq = c(7)
    fig.quota((P / 2 - fr / 2, yq), (P / 2 + fr / 2, yq), fig.etichetta("f_r", fr), "above")

    fig.r("% b e P sotto la sezione")
    yb = y_fondo_sez - c(6)
    fig.richiamo((-b / 2, 0), (-b / 2, yb - c(2)))
    fig.richiamo((b / 2, 0), (b / 2, yb - c(2)))
    fig.quota((-b / 2, yb), (b / 2, yb), fig.etichetta("b", b), "below")
    yP = yb - c(10)
    fig.richiamo((-P / 2, 0), (-P / 2, yP - c(2)))
    fig.richiamo((P / 2, 0), (P / 2, yP - c(2)))
    fig.quota((-P / 2, yP), (P / 2, yP), fig.etichetta("P", P), "below")

    fig.r("% asse del filetto")
    ya = yP - c(10)
    fig.r(f"\\draw[asse, -{{Latex[length=1.8mm]}}] ({x0:.5f},{ya:.5f}) -- ({x1:.5f},{ya:.5f}) "
          f"node[right] {{asse}};")
    fig.r(f"\\node[fill=white, inner sep=1pt] at ({1.5 * P:.5f},{y_fondo_sez + c(3):.5f}) {{vite}};")
    fig.r("\\end{tikzpicture}")
    return fig.testo()


# ----------------------------------------------------------------------
def accoppiamento(f: Filetto, larghezza: float, valori: bool) -> str:
    P, h1, b, cr, ta = f.P, f.h1, f.b, f.cr, f.tan_a
    x0, x1 = -0.75 * P, 1.75 * P
    fig = Figura(larghezza / (x1 - x0), valori, f)
    c = fig.carta
    apri(fig)

    y_bot = -c(8)
    y_top = h1 + cr + c(16)
    pv = f.profilo_vite(x0, x1)
    pm = f.profilo_madrevite(x0, x1)

    fig.r("% sezioni")
    fig.r(f"\\fill[sezvite] {percorso(pv)} -- ({x1:.5f},{y_bot:.5f}) -- ({x0:.5f},{y_bot:.5f}) -- cycle;")
    fig.r(f"\\fill[sezmadre] {percorso(pm)} -- ({x1:.5f},{y_top:.5f}) -- ({x0:.5f},{y_top:.5f}) -- cycle;")
    fig.r(f"\\draw[profilo] {percorso(pv)};")
    fig.r(f"\\draw[profilo] {percorso(pm)};")

    fig.r("% c_n normale al fianco sinistro del dente in x = 0")
    ym = (cr + h1) / 2
    A = (-b / 2 + ym * ta, ym)
    n = (-math.cos(f.a), math.sin(f.a))
    B = (A[0] + n[0] * f.cn, A[1] + n[1] * f.cn)
    fig.quota_esterna(A, B, fig.etichetta("c_n", f.cn), "above left", "inner sep=1pt, fill=white")

    fig.r("% c_r sul fondo in x = -P/2")
    fig.quota_esterna((-P / 2, 0), (-P / 2, cr), fig.etichetta("c_r", cr), "right",
                      "inner sep=1pt, fill=white", lato_testo="a")

    fig.r("% c_r sulla cresta in x = 0")
    fig.quota_esterna((0, h1), (0, h1 + cr), fig.etichetta("c_r", cr), "above",
                      "inner sep=1pt, fill=white")

    fig.r("% f_c,m sulla cresta del dente della madrevite in x = P/2, quotata sotto")
    fcm = f.fcm
    yq = -c(4)
    fig.richiamo((P / 2 - fcm / 2, cr), (P / 2 - fcm / 2, yq - c(2)))
    fig.richiamo((P / 2 + fcm / 2, cr), (P / 2 + fcm / 2, yq - c(2)))
    fig.quota((P / 2 - fcm / 2, yq), (P / 2 + fcm / 2, yq), fig.etichetta("f_{c,m}", fcm),
              "below", "inner sep=1pt, fill=white", pos_corta="right")

    fig.r("% f_r,m sul fondo della madrevite in x = P")
    frm = f.frm
    if frm > 1e-9:
        yq = h1 + cr + c(6)
        fig.richiamo((P - frm / 2, h1 + cr), (P - frm / 2, yq + c(2)))
        fig.richiamo((P + frm / 2, h1 + cr), (P + frm / 2, yq + c(2)))
        fig.quota((P - frm / 2, yq), (P + frm / 2, yq), fig.etichetta("f_{r,m}", frm),
                  "above", "inner sep=1pt, fill=white", pos_corta="right")

    fig.r("% h1 e he a destra, distanziate in base alla larghezza delle etichette")
    lab_h1 = fig.etichetta("h_1", h1)
    lab_he = fig.etichetta("h_e", f.he)
    xh1 = x1 + c(7)
    xhe = xh1 + c(6 + larghezza_testo(lab_h1))
    fig.richiamo((P + f.fc / 2, h1), (xhe + c(2), h1))
    fig.richiamo((P + b / 2, 0), (xh1 + c(2), 0))
    fig.richiamo((1.5 * P + fcm / 2, cr), (xhe + c(2), cr))
    fig.quota((xh1, 0), (xh1, h1), lab_h1, "right")
    fig.quota((xhe, cr), (xhe, h1), lab_he, "right")

    fig.r("% etichette dei pezzi")
    fig.r(f"\\node[fill=white, inner sep=1pt, anchor=west] at ({x0 + c(2):.5f},{y_top - c(4):.5f}) {{madrevite}};")
    fig.r(f"\\node[fill=white, inner sep=1pt, anchor=east] at ({x1 - c(2):.5f},{y_bot + c(3):.5f}) {{vite}};")

    fig.r("% asse")
    ya = y_bot - c(10)
    fig.r(f"\\draw[asse, -{{Latex[length=1.8mm]}}] ({x0:.5f},{ya:.5f}) -- ({x1:.5f},{ya:.5f}) "
          f"node[right] {{asse}};")
    fig.r("\\end{tikzpicture}")
    return fig.testo()


# ----------------------------------------------------------------------
MACRO = {
    "P": "FilP", "alpha": "FilAlpha", "fc": "FilFc", "fr": "FilFr", "cn": "FilCn",
    "cr": "FilCr", "H": "FilH", "h1": "FilHuno", "b": "FilB", "he": "FilHe",
    "fcm": "FilFcm", "frm": "FilFrm", "ja": "FilJa", "dD2": "FilDeltaDdue",
    "s": "FilS", "crminrad": "FilCrMinRad", "d": "FilD", "d2": "FilDdue",
    "d3": "FilDtre", "lam": "FilLambda", "np": "FilNp",
}


def parametri_tex(f: Filetto) -> str:
    righe = ["% Generato da genera_tikz.py: valori in mm, angoli in gradi."]
    for k, v in f.tabella().items():
        cifre = 0 if k == "np" else (2 if k in ("alpha", "lam") else 3)
        righe.append(f"\\newcommand{{\\{MACRO[k]}}}{{{num(v, cifre)}}}")
    return "\n".join(righe) + "\n"


TABELLA = [
    # (simbolo, chiave, tipo, descrizione)
    ("P", "P", "libero", "passo"),
    (r"\alpha", "alpha", "libero", "semiangolo del fianco [°]"),
    ("f_c", "fc", "libero", "piatto di cresta della vite"),
    ("f_r", "fr", "libero", "piatto di fondo della vite"),
    ("c_n", "cn", "libero", "gioco normale ai fianchi"),
    ("c_r", "cr", "libero", "gioco radiale cresta--fondo"),
    ("H", "H", "derivato", "altezza del triangolo fondamentale"),
    ("h_1", "h1", "derivato", "altezza del dente"),
    ("b", "b", "derivato", "base del dente"),
    ("h_e", "he", "derivato", "impegno radiale"),
    ("f_{c,m}", "fcm", "derivato", "cresta della madrevite"),
    ("f_{r,m}", "frm", "derivato", "fondo della madrevite"),
    ("j_a", "ja", "derivato", "gioco assiale totale"),
    (r"\Delta D_2", "dD2", "derivato", "variazione del diametro medio"),
]
TABELLA_D = [
    ("d", "d", "libero", "diametro nominale"),
    ("d_2", "d2", "derivato", "diametro medio"),
    ("d_3", "d3", "derivato", "diametro di nocciolo"),
    (r"\lambda", "lam", "derivato", "angolo d'elica [°]"),
]


def tabella_tex(f: Filetto) -> str:
    t = f.tabella()
    voci = TABELLA + (TABELLA_D if f.d is not None else [])
    r = [
        "% Generato da genera_tikz.py. Richiede booktabs.",
        r"\begin{tabular}{l l l r}",
        r"\toprule",
        r"Simbolo & Tipo & Descrizione & Valore [mm] \\",
        r"\midrule",
    ]
    for sim, k, tipo, desc in voci:
        cifre = 2 if k in ("alpha", "lam") else 3
        r.append(f"${sim}$ & {tipo} & {desc} & {num(t[k], cifre)} \\\\")
    r += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(r) + "\n"


# ----------------------------------------------------------------------
def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--P", type=float, required=True, help="passo [mm]")
    ap.add_argument("--alpha", type=float, default=30.0, help="semiangolo [gradi]")
    ap.add_argument("--fc", type=float, help="piatto di cresta (default P/8)")
    ap.add_argument("--fr", type=float, help="piatto di fondo (default P/4)")
    ap.add_argument("--cn", type=float, default=0.15, help="gioco normale ai fianchi [mm]")
    ap.add_argument("--cr", type=float, help="gioco radiale (default = cn)")
    ap.add_argument("--d", type=float, help="diametro nominale [mm]")
    ap.add_argument("--np", type=int, default=1, help="numero di principi")
    ap.add_argument("--valori", action="store_true", help="mostra i valori nelle quote")
    ap.add_argument("--larghezza", type=float, default=110.0, help="larghezza del disegno [mm]")
    ap.add_argument("--out", type=Path, default=Path("figure"))
    a = ap.parse_args()

    f = Filetto(P=a.P, alpha=a.alpha, fc=a.fc, fr=a.fr, cn=a.cn, cr=a.cr, d=a.d, n_p=a.np)
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "parametri.tex").write_text(parametri_tex(f), encoding="utf-8")
    (a.out / "tabella_parametri.tex").write_text(tabella_tex(f), encoding="utf-8")
    (a.out / "profilo_vite.tex").write_text(profilo_vite(f, a.larghezza, a.valori), encoding="utf-8")
    (a.out / "accoppiamento.tex").write_text(accoppiamento(f, a.larghezza, a.valori), encoding="utf-8")
    for avviso in f.avvisi:
        print("AVVISO:", avviso)
    print(f"Scritto in {a.out}/")


if __name__ == "__main__":
    main()
