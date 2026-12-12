#!/usr/bin/env bash
set -euo pipefail

FILE="$1"
PARENT_DIR=$(dirname "$FILE")
BASE_NAME=$(basename "$FILE" .sc)
OUT_DIR="${PARENT_DIR}/${BASE_NAME}"

mkdir -p "$OUT_DIR"

solidcraft-cli run --in "$FILE" --results '{"commands":[{"command":"config.table"}]}' \
  | jq -r '.results[0].rows[].name' \
  | while IFS= read -r row; do
      SAFE_ROW=$(printf '%s' "$row" | tr '/\\:*?"<>|' '_')
      OUT_FILE="${OUT_DIR}/${BASE_NAME}_${SAFE_ROW}.3mf"

      PAYLOAD=$(jq -n --arg r "$row" --arg p "$OUT_FILE" '{
        commands: [
          {command: "config.activate", params: {row: $r}},
          {command: "file.export_3mf", params: {path: $p, quality: "fine"}}
        ]
      }')

      solidcraft-cli run --in "$FILE" "$PAYLOAD"
      echo "Esportato: $OUT_FILE"
    done

