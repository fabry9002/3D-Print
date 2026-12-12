#!/usr/bin/env python3
import json
import os
import subprocess
import sys

CONFIG_FILE = "versioni.json"
ERROR_FILE = "ERROR.txt"
CLI = "/usr/bin/solidcraft-cli"

def main():
    if not os.path.isfile(CONFIG_FILE):
        print(f"File non trovato: {CONFIG_FILE}", file=sys.stderr)
        sys.exit(1)

    with open(CONFIG_FILE, encoding="utf-8-sig") as f:
        data = json.load(f)

    source = data.get("source")
    prefix = data.get("prefix", "")
    configs = data.get("configs", {})

    if not source:
        print("Manca 'source' in versioni.json", file=sys.stderr)
        sys.exit(1)

    errori = []

    for name, params in configs.items():
        output = f"{prefix}{name}.3mf"
        if os.path.exists(output):
            print(f"[SKIP] {output} esiste già")
            continue

        cmd = [CLI, "run", source]
        for k, v in params.items():
            cmd.extend(["--param", f"{k}={v}"])
        cmd.extend(["--out", output])

        print(f"[RUN] {name}: {' '.join(cmd)}")
        try:
            result = subprocess.run(cmd, capture_output=True, text=True)
            if result.returncode != 0:
                # Estrai il messaggio di errore (prima riga utile)
                msg = (result.stderr or result.stdout or "").strip()
                # Prendi solo la prima riga significativa
                prima_riga = next((l for l in msg.splitlines() if l.strip()), "errore sconosciuto")
                print(f"[ERRORE] {name} (exit {result.returncode})", file=sys.stderr)
                print(msg, file=sys.stderr)
                errori.append((name, prima_riga))
            else:
                if result.stdout.strip():
                    print(result.stdout)
        except FileNotFoundError:
            print(f"[ERRORE] CLI non trovata: {CLI}", file=sys.stderr)
            sys.exit(1)

    if errori:
        with open(ERROR_FILE, "w", encoding="utf-8") as ef:
            ef.write("Configurazioni fallite:\n\n")
            for name, msg in errori:
                ef.write(f"- {name}: {msg}\n")
        print(f"\n{len(errori)} configurazione/i fallita/e. Vedi {ERROR_FILE}")
    else:
        # Se non ci sono errori, rimuovi eventuale ERROR.txt vecchio
        if os.path.exists(ERROR_FILE):
            os.remove(ERROR_FILE)

    print("Fine.")

if __name__ == "__main__":
    main()
