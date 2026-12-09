#! /home/bousen/GitHub/.venv/bin/python3


"""Un solo comando: parametri del filetto -> PDF con figura quotata e tabella.

Esempi:
    python3 genera_pdf.py --P 1.5 --alpha 30 --cn 0.15 --d 10
    python3 genera_pdf.py --P 3 --alpha 45 --cn 0.2 --cr 0.35 --valori -o M20_test.pdf

La figura e' una sola tikzpicture con tre pannelli allineati sullo stesso asse:
    (a) madrevite      piatti f_c,m e f_r,m, altezza del dente
    (b) accoppiamento  giochi c_n e c_r, impegno h_e, linee primitive e Delta D2 / 2
    (c) vite           P, alpha, f_c, f_r, b, H, h1
Segue la tabella di tutte le grandezze con formula e valore.
Il PDF viene compilato con pdflatex; i file intermedi restano in una cartella
temporanea (o in --tex se vuoi conservare il sorgente .tex).
"""

from __future__ import annotations

import argparse
import math
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from filetto import Filetto
from genera_tikz import INTESTAZIONE, Figura, larghezza_testo, num, percorso, pt

GAP_PANNELLI = 10.0   # mm sulla carta tra i pannelli


# ----------------------------------------------------------------------
# pannelli: ognuno disegna in coordinate locali (y = 0 sul fondo della vite)
# e restituisce (y_min, y_max) locali, gia' comprensivi di quote ed etichette
def estensione_vite(f: Filetto, c) -> tuple[float, float]:
    y_min = -f.t_fondo - c(6) - c(6) - c(10) - c(5)
    y_max = f.h1 + f.t_cresta + 1.3 * c(12) + c(1)
    return y_min, y_max


def pannello_vite(fig: Figura, f: Filetto, x0: float, x1: float) -> None:
    c = fig.carta
    P, h1, b, fc, fr = f.P, f.h1, f.b, f.fc, f.fr
    y_apice, y_base = h1 + f.t_cresta, -f.t_fondo
    y_sez = y_base - c(6)

    prof = f.profilo_vite(x0, x1)
    fig.r(f"\\fill[sezvite] {percorso(prof)} -- ({x1:.5f},{y_sez:.5f}) -- ({x0:.5f},{y_sez:.5f}) -- cycle;")
    fig.r(f"\\draw[profilo] {percorso(prof)};")
    fig.r(f"\\draw[costruzione] ({-P / 2:.5f},{y_base:.5f}) -- (0,{y_apice:.5f}) -- ({P / 2:.5f},{y_base:.5f}) -- cycle;")

    # alfa sopra l'apice
    R, ext = c(12), 1.3 * c(12)
    fig.r(f"\\draw[richiamo] (0,{y_apice:.5f}) -- (0,{y_apice + ext:.5f});")
    fig.r(f"\\draw[costruzione] (0,{y_apice:.5f}) -- ({ext * math.sin(f.a):.5f},{y_apice + ext * math.cos(f.a):.5f});")
    fig.r(f"\\draw[quota] (0,{y_apice:.5f}) ++({90 - f.alpha:.3f}:{R:.5f}) "
          f"arc[start angle={90 - f.alpha:.3f}, end angle=90, radius={R:.5f}];")
    am = math.radians(90 - f.alpha / 2)
    lab = fig.etichetta(r"\alpha", f.alpha, r"^\circ")
    fig.r(f"\\node[anchor=south west, inner sep=1pt] at ({(R + c(1)) * math.cos(am):.5f},"
          f"{y_apice + (R + c(1)) * math.sin(am):.5f}) {{{lab}}};")

    # H a sinistra
    xH = x0 - c(8)
    fig.richiamo((0, y_apice), (xH - c(2), y_apice))
    fig.richiamo((-P / 2, y_base), (xH - c(2), y_base))
    fig.quota((xH, y_base), (xH, y_apice), fig.etichetta("H", f.H), "left")

    # h1 a destra
    xh = x1 + c(8)
    fig.richiamo((P + fc / 2, h1), (xh + c(2), h1))
    fig.richiamo((P + b / 2, 0), (xh + c(2), 0))
    fig.quota((xh, 0), (xh, h1), fig.etichetta("h_1", h1), "right")

    # f_c sulla cresta in x = P, f_r nel vano in x = P/2
    yq = h1 + c(7)
    fig.richiamo((P - fc / 2, h1), (P - fc / 2, yq + c(2)))
    fig.richiamo((P + fc / 2, h1), (P + fc / 2, yq + c(2)))
    fig.quota((P - fc / 2, yq), (P + fc / 2, yq), fig.etichetta("f_c", fc), "above",
              "inner sep=1pt, fill=white", pos_corta="right")
    fig.quota((P / 2 - fr / 2, c(7)), (P / 2 + fr / 2, c(7)), fig.etichetta("f_r", fr), "above")

    # b e P sotto
    yb = y_sez - c(6)
    fig.richiamo((-b / 2, 0), (-b / 2, yb - c(2)))
    fig.richiamo((b / 2, 0), (b / 2, yb - c(2)))
    fig.quota((-b / 2, yb), (b / 2, yb), fig.etichetta("b", b), "below")
    yP = yb - c(10)
    fig.richiamo((-P / 2, 0), (-P / 2, yP - c(2)))
    fig.richiamo((P / 2, 0), (P / 2, yP - c(2)))
    fig.quota((-P / 2, yP), (P / 2, yP), fig.etichetta("P", P), "below")


def estensione_madrevite(f: Filetto, c) -> tuple[float, float]:
    return f.cr - c(6) - c(6), f.h1 + f.cr + c(14)


def pannello_madrevite(fig: Figura, f: Filetto, x0: float, x1: float) -> None:
    c = fig.carta
    P, h1, cr = f.P, f.h1, f.cr
    fcm, frm = f.fcm, f.frm
    y_top = h1 + cr + c(14)
    prof = f.profilo_madrevite(x0, x1)
    fig.r(f"\\fill[sezmadre] {percorso(prof)} -- ({x1:.5f},{y_top:.5f}) -- ({x0:.5f},{y_top:.5f}) -- cycle;")
    fig.r(f"\\draw[profilo] {percorso(prof)};")

    # f_c,m sotto la cresta in x = P/2 (in aria: la vite qui non c'e')
    yq = cr - c(6)
    fig.richiamo((P / 2 - fcm / 2, cr), (P / 2 - fcm / 2, yq - c(2)))
    fig.richiamo((P / 2 + fcm / 2, cr), (P / 2 + fcm / 2, yq - c(2)))
    fig.quota((P / 2 - fcm / 2, yq), (P / 2 + fcm / 2, yq), fig.etichetta("f_{c,m}", fcm), "below",
              "inner sep=1pt, fill=white", pos_corta="right")

    # f_r,m sopra il fondo in x = P
    if frm > 1e-9:
        yq = h1 + cr + c(6)
        fig.richiamo((P - frm / 2, h1 + cr), (P - frm / 2, yq + c(2)))
        fig.richiamo((P + frm / 2, h1 + cr), (P + frm / 2, yq + c(2)))
        fig.quota((P - frm / 2, yq), (P + frm / 2, yq), fig.etichetta("f_{r,m}", frm),
                  "above", "inner sep=1pt, fill=white", pos_corta="right")

    # altezza del dente della madrevite (= h1) a destra
    xh = x1 + c(8)
    fig.richiamo((1.5 * P + fcm / 2, cr), (xh + c(2), cr))
    fig.richiamo((P + frm / 2, h1 + cr), (xh + c(2), h1 + cr))
    fig.quota((xh, cr), (xh, h1 + cr), fig.etichetta("h_1", h1), "right")


def estensione_accoppiamento(f: Filetto, c) -> tuple[float, float]:
    return -c(8), f.h1 + f.cr + c(14)


def pannello_accoppiamento(fig: Figura, f: Filetto, x0: float, x1: float) -> None:
    c = fig.carta
    P, h1, b, cr, ta = f.P, f.h1, f.b, f.cr, f.tan_a
    y_bot, y_top = -c(8), h1 + cr + c(14)
    pv, pm = f.profilo_vite(x0, x1), f.profilo_madrevite(x0, x1)
    fig.r(f"\\fill[sezvite] {percorso(pv)} -- ({x1:.5f},{y_bot:.5f}) -- ({x0:.5f},{y_bot:.5f}) -- cycle;")
    fig.r(f"\\fill[sezmadre] {percorso(pm)} -- ({x1:.5f},{y_top:.5f}) -- ({x0:.5f},{y_top:.5f}) -- cycle;")
    fig.r(f"\\draw[profilo] {percorso(pv)};")
    fig.r(f"\\draw[profilo] {percorso(pm)};")

    # linee primitive (pieno = vuoto = P/2): distano c_n / sin(alpha) = Delta D2 / 2
    # disegnate solo sul primo periodo, per lasciare libero il resto del pannello
    yp = (b - P / 2) / (2 * ta)
    ypm = yp + f.cn / math.sin(f.a)
    xp1 = P / 2
    fig.r(f"\\draw[primitiva] ({x0:.5f},{yp:.5f}) -- ({xp1:.5f},{yp:.5f});")
    fig.r(f"\\draw[primitiva] ({x0:.5f},{ypm:.5f}) -- ({xp1:.5f},{ypm:.5f});")
    xd = x0 - c(8)
    fig.richiamo((x0, yp), (xd - c(2), yp))
    fig.richiamo((x0, ypm), (xd - c(2), ypm))
    fig.quota((xd, yp), (xd, ypm), fig.etichetta(r"\Delta D_2/2", f.dD2 / 2), "left")

    # c_n normale al fianco destro del dente in x = P, a meta' della fascia di contatto
    ym = (cr + h1) / 2
    A = (P + b / 2 - ym * ta, ym)
    n = (math.cos(f.a), math.sin(f.a))
    B = (A[0] + n[0] * f.cn, A[1] + n[1] * f.cn)
    fig.quota_esterna(A, B, fig.etichetta("c_n", f.cn), "above right", "inner sep=1pt, fill=white")

    # c_r sul fondo (x = -P/2) e sulla cresta (x = 0)
    fig.quota_esterna((-P / 2, 0), (-P / 2, cr), fig.etichetta("c_r", cr), "right",
                      "inner sep=1pt, fill=white", lato_testo="a")
    fig.quota_esterna((0, h1), (0, h1 + cr), fig.etichetta("c_r", cr), "above",
                      "inner sep=1pt, fill=white")

    # h_e a destra
    xh = x1 + c(8)
    fig.richiamo((P + f.fc / 2, h1), (xh + c(2), h1))
    fig.richiamo((1.5 * P + f.fcm / 2, cr), (xh + c(2), cr))
    fig.quota((xh, cr), (xh, h1), fig.etichetta("h_e", f.he), "right")

    # legenda delle linee primitive
    fig.r(f"\\node[anchor=west, font=\\footnotesize, fill=white, inner sep=1pt] at "
          f"({x1 + c(2):.5f},{y_bot + c(1):.5f}) {{\\tikz\\draw[primitiva] (0,0) -- (6mm,0); linee primitive}};")


def figura_completa(f: Filetto, larghezza: float, valori: bool) -> str:
    x0, x1 = -0.75 * f.P, 1.75 * f.P
    fig = Figura(larghezza / (x1 - x0), valori, f)
    c = fig.carta
    fig.r(INTESTAZIONE.replace("@K@", f"{fig.k:.5f}").replace(
        "sezvite/.style",
        "primitiva/.style={line width=0.35pt, dash pattern=on 8pt off 2pt on 1pt off 2pt},\n  sezvite/.style"))

    pannelli = [
        ("(a) Madrevite", pannello_madrevite, estensione_madrevite),
        ("(b) Accoppiamento", pannello_accoppiamento, estensione_accoppiamento),
        ("(c) Vite", pannello_vite, estensione_vite),
    ]
    # impila dall'alto verso il basso: il primo pannello ha origine piu' in alto
    estensioni = [e(f, c) for _, _, e in pannelli]
    origini, y = [], 0.0
    for i in reversed(range(len(pannelli))):
        lo, hi = estensioni[i]
        if not origini:
            oy = 0.0
        else:
            oy = y - lo + c(GAP_PANNELLI)
        origini.insert(0, oy)
        y = oy + hi

    for (titolo, disegna, _), oy, (lo, hi) in zip(pannelli, origini, estensioni):
        fig.r(f"% ---- {titolo}")
        fig.r(f"\\begin{{scope}}[shift={{(0,{oy:.5f})}}]")
        fig.r(f"\\node[anchor=south west, font=\\normalsize\\bfseries, inner sep=0pt] "
              f"at ({x0:.5f},{hi + c(1):.5f}) {{{titolo}}};")
        disegna(fig, f, x0, x1)
        fig.r("\\end{scope}")

    ya = origini[-1] + estensioni[-1][0] - c(4)
    fig.r(f"\\draw[asse, -{{Latex[length=1.8mm]}}] ({x0:.5f},{ya:.5f}) -- ({x1:.5f},{ya:.5f}) node[right] {{asse}};")
    fig.r("\\end{tikzpicture}")
    return fig.testo()


# ----------------------------------------------------------------------
GRUPPI = [
    ("Vite", [
        ("P", "P", "passo", "dato", ""),
        (r"\alpha", "alpha", "semiangolo del fianco", "dato", ""),
        ("f_c", "fc", "piatto di cresta", "dato", ""),
        ("f_r", "fr", "piatto di fondo", "dato", ""),
        ("H", "H", "altezza del triangolo fondamentale", "calcolato", r"P/(2\tan\alpha)"),
        ("h_1", "h1", "altezza del dente", "calcolato", r"H-(f_c+f_r)/(2\tan\alpha)"),
        ("b", "b", "base del dente", "calcolato", r"P-f_r"),
    ]),
    ("Madrevite", [
        ("f_{c,m}", "fcm", "piatto di cresta", "calcolato", r"f_r-2c_n/\cos\alpha+2c_r\tan\alpha"),
        ("f_{r,m}", "frm", "piatto di fondo", "calcolato", r"f_c+2c_n/\cos\alpha-2c_r\tan\alpha"),
        ("h_1", "h1", "altezza del dente", "calcolato", "come la vite"),
    ]),
    ("Accoppiamento", [
        ("c_n", "cn", "gioco normale ai fianchi", "dato", ""),
        ("c_r", "cr", "gioco radiale cresta--fondo", "dato", ""),
        ("h_e", "he", "impegno radiale", "calcolato", r"h_1-c_r"),
        ("j_a", "ja", "gioco assiale totale", "calcolato", r"2c_n/\cos\alpha"),
        (r"\Delta D_2", "dD2", "differenza dei diametri medi", "calcolato", r"2c_n/\sin\alpha"),
        (r"c_{r,\mathrm{rad}}", "crminrad", "$c_r$ minimo per carico radiale", "calcolato", r"c_n/\sin\alpha"),
    ]),
]
GRUPPO_D = ("Diametri ed elica", [
    ("d", "d", "diametro nominale", "dato", ""),
    ("d_2", "d2", "diametro medio della vite", "calcolato", r"d-(P/2-f_c)/\tan\alpha"),
    ("d_3", "d3", "diametro di nocciolo", "calcolato", r"d-2h_1"),
    ("n_p", "np", "numero di principi", "dato", ""),
    (r"\lambda", "lam", "angolo d'elica", "calcolato", r"\arctan\big(n_pP/(\pi d_2)\big)"),
])
ANGOLI = {"alpha", "lam"}


def tabella(f: Filetto) -> str:
    t = f.tabella()
    gruppi = GRUPPI + ([GRUPPO_D] if f.d is not None else [])
    r = [r"\begin{tabular}{@{}l l l l r l@{}}", r"\toprule",
         r"Simbolo & Grandezza & Tipo & Formula & Valore & \\", r"\midrule"]
    for i, (nome, voci) in enumerate(gruppi):
        if i:
            r.append(r"\addlinespace")
        r.append(rf"\multicolumn{{6}}{{@{{}}l}}{{\textbf{{{nome}}}}} \\")
        for sim, k, desc, tipo, formula in voci:
            if k == "np":
                val, unita = num(t[k], 0), ""
            elif k in ANGOLI:
                val, unita = num(t[k], 2), r"$^\circ$"
            else:
                val, unita = num(t[k], 3), "mm"
            form = f"${formula}$" if formula and formula != "come la vite" else formula
            stile = r"\textit{dato}" if tipo == "dato" else "calcolato"
            r.append(f"${sim}$ & {desc} & {stile} & {form} & {val} & {unita} \\\\")
    r += [r"\bottomrule", r"\end{tabular}"]
    return "\n".join(r)


def avviso_tex(a: str) -> str:
    """Rende leggibili in LaTeX i messaggi di avviso di filetto.py."""
    a = re.sub(r"(\d)\.(\d)", r"\1{,}\2", a)
    for k, v in [("c_n/sin(alpha)", r"$c_n/\sin\alpha$"), ("c_r", "$c_r$"), ("d/P", "$d/P$"),
                 ("<", "$<$"), ("_", r"\_")]:
        a = a.replace(k, v) if k != "_" else re.sub(r"(?<!\$c)_", r"\\_", a)
    return a


def documento(f: Filetto, figura: str, titolo: str) -> str:
    avvisi = ""
    if f.avvisi:
        voci = "\n".join("  \\item " + avviso_tex(a) for a in f.avvisi)
        avvisi = "\\subsection*{Avvisi}\n\\begin{itemize}\n" + voci + "\n\\end{itemize}\n"
    dati = (f"$P = {num(f.P)}$~mm, $\\alpha = {num(f.alpha, 2)}^\\circ$, "
            f"$f_c = {num(f.fc)}$~mm, $f_r = {num(f.fr)}$~mm, "
            f"$c_n = {num(f.cn)}$~mm, $c_r = {num(f.cr)}$~mm"
            + (f", $d = {num(f.d)}$~mm" if f.d is not None else ""))
    return rf"""\documentclass[10pt,a4paper]{{article}}
    
\usepackage[T1]{{fontenc}}
\usepackage{{lmodern}}
\usepackage{{amsmath}}
\usepackage{{booktabs}}
\usepackage{{tikz}}
\usetikzlibrary{{arrows.meta, patterns}}
\usepackage[margin=15mm]{{geometry}}
\pagestyle{{empty}}
\setlength{{\parindent}}{{0pt}}
\begin{{document}}
{{\Large\bfseries {titolo}}}\par\medskip
Dati: {dati}.\par
Sezione assiale in scala; giochi e piatti quotati sulle stesse coordinate del profilo.\par\bigskip
\begin{{center}}
{figura}
\end{{center}}
\clearpage
{{\large\bfseries Grandezze del filetto}}\par\medskip
{tabella(f)}
\par\bigskip
{avvisi}
\end{{document}}
"""


# ----------------------------------------------------------------------
def compila(tex: str, pdf: Path, conserva_tex: Path | None) -> None:
    if shutil.which("pdflatex") is None:
        sys.exit("pdflatex non trovato: installa texlive (texlive-latex-extra, texlive-pictures)")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "filetto.tex"
        src.write_text(tex, encoding="utf-8")
        res = subprocess.run(
            ["pdflatex", "-interaction=nonstopmode", "-halt-on-error", src.name],
            cwd=tmp, capture_output=True, text=True,
        )
        if res.returncode != 0:
            log = (Path(tmp) / "filetto.log").read_text(errors="replace")
            errori = [l for l in log.splitlines() if l.startswith("!")]
            sys.exit("Compilazione fallita:\n" + "\n".join(errori[:10] or log.splitlines()[-20:]))
        shutil.copy(Path(tmp) / "filetto.pdf", pdf)
    if conserva_tex is not None:
        conserva_tex.write_text(tex, encoding="utf-8")


def nome_default(f: Filetto) -> str:
    def s(v: float) -> str:
        return f"{v:g}".replace(".", ",")
    base = f"filetto P{s(f.P)} a{s(f.alpha)} cn{s(f.cn)} cr{s(f.cr)}"
    if f.d is not None:
        base = f"filetto d{s(f.d)} " + base.removeprefix("filetto ")
    return base + ".pdf"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--P", type=float, required=True, help="passo [mm]")
    ap.add_argument("--alpha", type=float, default=30.0, help="semiangolo del fianco [gradi]")
    ap.add_argument("--fc", type=float, help="piatto di cresta [mm] (default P/8)")
    ap.add_argument("--fr", type=float, help="piatto di fondo [mm] (default P/4)")
    ap.add_argument("--cn", type=float, default=0.15, help="gioco normale ai fianchi [mm]")
    ap.add_argument("--cr", type=float, help="gioco radiale [mm] (default = cn)")
    ap.add_argument("--d", type=float, help="diametro nominale [mm]")
    ap.add_argument("--np", type=int, default=1, help="numero di principi")
    ap.add_argument("--valori", action="store_true", help="scrive i valori anche nelle quote")
    ap.add_argument("--larghezza", type=float, default=115.0, help="larghezza del profilo sulla carta [mm]")
    ap.add_argument("--titolo", help="titolo del documento")
    ap.add_argument("-o", "--output", type=Path, help="file PDF di uscita")
    ap.add_argument("--tex", type=Path, help="salva anche il sorgente .tex in questo file")
    a = ap.parse_args()

    try:
        f = Filetto(P=a.P, alpha=a.alpha, fc=a.fc, fr=a.fr, cn=a.cn, cr=a.cr, d=a.d, n_p=a.np)
    except ValueError as e:
        sys.exit(f"Parametri non validi: {e}")

    titolo = a.titolo or (f"Filetto FDM: $P = {num(f.P)}$~mm, $\\alpha = {num(f.alpha, 2)}^\\circ$"
                          + (f", $d = {num(f.d)}$~mm" if f.d is not None else ""))
    tex = documento(f, figura_completa(f, a.larghezza, a.valori), titolo)
    pdf = a.output or Path(nome_default(f))
    compila(tex, pdf, a.tex)
    for avviso in f.avvisi:
        print("AVVISO:", avviso)
    print(f"PDF scritto: {pdf}")


if __name__ == "__main__":
    main()
