# Filetti FDM: geometria parametrica e figure TikZ

- `filetto.py` – geometria: parametri liberi, grandezze derivate, punti dei profili di vite e madrevite, controlli di validità.
- `genera_tikz.py` – scrive in `figure/` le figure quotate e le macro LaTeX con i valori.
- `esempio.tex` – documento di esempio che usa figure, macro e tabella.
- `genera_pdf.py` – un solo comando: parametri → PDF con figura unica e tabella.

## PDF con un solo comando

```bash
python3 genera_pdf.py --P 1.5 --alpha 30 --cn 0.15 --d 10
python3 genera_pdf.py --P 3 --alpha 45 --cn 0.2 --cr 0.35 --d 20 --valori -o prova.pdf
```

Produce un PDF con la figura unica (madrevite, accoppiamento, vite allineati sullo stesso asse)
e la tabella di tutte le grandezze con formula e valore, più gli avvisi di validità.
Senza `-o` il nome del file riporta i parametri. `--tex file.tex` salva anche il sorgente LaTeX,
`--titolo "..."` cambia il titolo. Serve `pdflatex` (su Mint: `texlive-latex-recommended`,
`texlive-pictures`, `texlive-latex-extra`).

## Figure singole da includere in un altro documento

```bash
python3 genera_tikz.py --P 1.5 --alpha 30 --cn 0.15 --d 10
python3 genera_tikz.py --P 3 --alpha 45 --cn 0.2 --cr 0.35 --valori   # valori nelle quote
pdflatex esempio.tex
```

Opzioni: `--fc` e `--fr` (default P/8 e P/4), `--cr` (default = cn), `--np` principi,
`--larghezza` larghezza del disegno in mm, `--out` cartella di uscita.

File generati in `figure/`:

| File | Contenuto |
| --- | --- |
| `parametri.tex` | macro `\FilP`, `\FilHuno`, `\FilHe`, `\FilFcm`, ... da usare nel testo |
| `tabella_parametri.tex` | tabella booktabs di parametri liberi e derivati |
| `profilo_vite.tex` | profilo base con H, h1, b, P, f_c, f_r, alpha |
| `accoppiamento.tex` | vite e madrevite con c_n, c_r, f_c,m, f_r,m, h1, h_e |

Nel preambolo servono `tikz` con `\usetikzlibrary{arrows.meta, patterns}`, `booktabs`, `amsmath`.
Le figure sono in scala reale: le quote sono calcolate dalle stesse coordinate del profilo,
quindi cambiando un parametro si aggiornano disegno, quote, testo e tabella.
Le quote più corte di 7 mm sulla carta passano automaticamente a frecce esterne.
