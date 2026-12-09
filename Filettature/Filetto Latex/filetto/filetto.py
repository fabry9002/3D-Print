#! /home/bousen/GitHub/.venv/bin/python3

"""Geometria parametrica di un accoppiamento vite-madrevite per stampa FDM.

Sistema di riferimento della sezione assiale:
    x = coordinata assiale [mm]
    y = coordinata radiale [mm], y = 0 sul fondo della vite, verso l'esterno positivo

Il dente della vite e' centrato in x = 0, il vano tra due denti in x = +-P/2.

Parametri liberi
    P      passo
    alpha  semiangolo del fianco [gradi], dal piano normale all'asse
    fc     piatto di cresta della vite (assiale)
    fr     piatto di fondo della vite (assiale)
    cn     gioco normale ai fianchi
    cr     gioco radiale cresta-fondo (default = cn, caso carico assiale)
    d      diametro nominale (facoltativo, serve solo per d2, d3 e lambda)
    n_p    numero di principi

La madrevite non ha parametri propri: i suoi fianchi sono quelli della vite
spostati assialmente di +-cn/cos(alpha), creste e fondi distano cr dalla vite.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Filetto:
    P: float
    alpha: float = 30.0
    fc: float | None = None
    fr: float | None = None
    cn: float = 0.15
    cr: float | None = None
    d: float | None = None
    n_p: int = 1
    avvisi: list[str] = field(default_factory=list, compare=False, repr=False)

    def __post_init__(self) -> None:
        # default ISO per i piatti, cr = cn per carico assiale
        if self.fc is None:
            object.__setattr__(self, "fc", self.P / 8)
        if self.fr is None:
            object.__setattr__(self, "fr", self.P / 4)
        if self.cr is None:
            object.__setattr__(self, "cr", self.cn)
        self._verifica()

    # ------------------------------------------------------------------
    # grandezze trigonometriche
    @property
    def a(self) -> float:
        """Semiangolo in radianti."""
        return math.radians(self.alpha)

    @property
    def tan_a(self) -> float:
        return math.tan(self.a)

    # ------------------------------------------------------------------
    # profilo della vite
    @property
    def H(self) -> float:
        """Altezza del triangolo fondamentale."""
        return self.P / (2 * self.tan_a)

    @property
    def h1(self) -> float:
        """Altezza utile del dente."""
        return self.H - (self.fc + self.fr) / (2 * self.tan_a)

    @property
    def b(self) -> float:
        """Base del dente (assiale, sul fondo)."""
        return self.P - self.fr

    @property
    def t_cresta(self) -> float:
        """Troncatura del triangolo fondamentale in cresta."""
        return self.fc / (2 * self.tan_a)

    @property
    def t_fondo(self) -> float:
        """Troncatura del triangolo fondamentale al fondo."""
        return self.fr / (2 * self.tan_a)

    # ------------------------------------------------------------------
    # accoppiamento
    @property
    def s(self) -> float:
        """Spostamento assiale dei fianchi della madrevite: cn / cos(alpha)."""
        return self.cn / math.cos(self.a)

    @property
    def cr_min_radiale(self) -> float:
        """c_r minimo perche' sotto spostamento radiale tocchino prima i fianchi."""
        return self.cn / math.sin(self.a)

    @property
    def he(self) -> float:
        """Impegno radiale."""
        return self.h1 - self.cr

    @property
    def fcm(self) -> float:
        """Piatto di cresta della madrevite."""
        return self.fr - 2 * self.s + 2 * self.cr * self.tan_a

    @property
    def frm(self) -> float:
        """Piatto di fondo della madrevite."""
        return self.fc + 2 * self.s - 2 * self.cr * self.tan_a

    @property
    def ja(self) -> float:
        """Gioco assiale totale."""
        return 2 * self.s

    @property
    def dD2(self) -> float:
        """Variazione del diametro medio dovuta a cn."""
        return 2 * self.cn / math.sin(self.a)

    # ------------------------------------------------------------------
    # diametri ed elica (richiedono d)
    @property
    def d2(self) -> float | None:
        """Diametro medio: pieno = vuoto = P/2."""
        if self.d is None:
            return None
        return self.d - (self.P / 2 - self.fc) / self.tan_a

    @property
    def d3(self) -> float | None:
        """Diametro di nocciolo della vite."""
        if self.d is None:
            return None
        return self.d - 2 * self.h1

    @property
    def lam(self) -> float | None:
        """Angolo d'elica [gradi]."""
        if self.d2 is None:
            return None
        return math.degrees(math.atan(self.n_p * self.P / (math.pi * self.d2)))

    # ------------------------------------------------------------------
    def _verifica(self) -> None:
        e = self.avvisi
        if not 0 < self.alpha < 90:
            raise ValueError("alpha deve stare tra 0 e 90 gradi")
        if self.fc < 0 or self.fr < 0:
            raise ValueError("fc e fr non possono essere negativi")
        if self.h1 <= 0:
            raise ValueError("h1 <= 0: piatti troppo larghi per passo e angolo")
        if self.fcm <= 0:
            raise ValueError("cresta della madrevite <= 0: aumentare fr o cr, ridurre cn")
        if self.frm < 0:
            raise ValueError("fondo della madrevite < 0: cr troppo grande rispetto a cn")
        if self.he <= 0:
            raise ValueError("impegno radiale he <= 0: cr troppo grande")
        if self.cr < self.cr_min_radiale:
            e.append(
                f"c_r = {self.cr:.3f} < c_n/sin(alpha) = {self.cr_min_radiale:.3f}: "
                "valido per carico assiale, sotto carico radiale toccano prima le creste"
            )
        if self.d is not None and self.d / self.P < 5:
            e.append(f"d/P = {self.d / self.P:.1f} < 5: nocciolo molto ridotto")

    # ------------------------------------------------------------------
    # punti del profilo
    def profilo_vite(self, x0: float, x1: float) -> list[tuple[float, float]]:
        """Polilinea del profilo della vite tra x0 e x1 (taglia ai bordi)."""
        P, b, fc, h1 = self.P, self.b, self.fc, self.h1
        pts: list[tuple[float, float]] = []
        k0 = math.floor((x0 - P) / P)
        k1 = math.ceil((x1 + P) / P)
        for k in range(k0, k1 + 1):
            c = k * P
            pts += [(c - b / 2, 0.0), (c - fc / 2, h1), (c + fc / 2, h1), (c + b / 2, 0.0)]
        return _taglia(pts, x0, x1)

    def profilo_madrevite(self, x0: float, x1: float) -> list[tuple[float, float]]:
        """Polilinea del profilo della madrevite tra x0 e x1."""
        P, b, s, cr, h1, ta = self.P, self.b, self.s, self.cr, self.h1, self.tan_a
        pts: list[tuple[float, float]] = []
        k0 = math.floor((x0 - P) / P)
        k1 = math.ceil((x1 + P) / P)
        for k in range(k0, k1 + 1):
            c = k * P
            # vano della madrevite centrato sul dente della vite in x = c
            xl_cr = c - b / 2 - s + cr * ta          # fianco sinistro a quota cr
            xl_rt = c - b / 2 - s + (h1 + cr) * ta   # fianco sinistro a quota h1 + cr
            xr_rt = c + b / 2 + s - (h1 + cr) * ta
            xr_cr = c + b / 2 + s - cr * ta
            pts += [(xl_cr, cr), (xl_rt, h1 + cr), (xr_rt, h1 + cr), (xr_cr, cr)]
        return _taglia(pts, x0, x1)

    # ------------------------------------------------------------------
    def tabella(self) -> dict[str, float]:
        """Tutte le grandezze, per stampa o esportazione."""
        out = {
            "P": self.P, "alpha": self.alpha, "fc": self.fc, "fr": self.fr,
            "cn": self.cn, "cr": self.cr, "H": self.H, "h1": self.h1, "b": self.b,
            "he": self.he, "fcm": self.fcm, "frm": self.frm, "ja": self.ja,
            "dD2": self.dD2, "s": self.s, "crminrad": self.cr_min_radiale,
        }
        if self.d is not None:
            out.update(d=self.d, d2=self.d2, d3=self.d3, lam=self.lam, np=self.n_p)
        return out


def _taglia(pts: list[tuple[float, float]], x0: float, x1: float) -> list[tuple[float, float]]:
    """Taglia una polilinea monotona in x all'intervallo [x0, x1]."""
    out: list[tuple[float, float]] = []
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        if xb < x0 or xa > x1:
            continue
        def interp(x: float) -> float:
            return ya if xb == xa else ya + (yb - ya) * (x - xa) / (xb - xa)
        pa = (max(xa, x0), interp(max(xa, x0)))
        pb = (min(xb, x1), interp(min(xb, x1)))
        if not out or out[-1] != pa:
            out.append(pa)
        out.append(pb)
    return out


if __name__ == "__main__":
    f = Filetto(P=1.5, alpha=30, cn=0.15, d=10)
    for k, v in f.tabella().items():
        print(f"{k:>9} = {v:.4f}")
    for a in f.avvisi:
        print("AVVISO:", a)
