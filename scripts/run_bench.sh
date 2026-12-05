#!/usr/bin/env bash
# Run the full benchmark and leave four artefacts behind.
#
# Fails fast and loudly: a benchmark that half-succeeds is worse than one that
# stops, because the half that succeeded is the half that looks good.
set -euo pipefail

cd "$(dirname "$0")/.."

CONFIG="${1:-configs/default.yaml}"
OUT="${2:-reports}"

echo "config: $CONFIG"
echo "output: $OUT"

mkdir -p "$OUT"

python -m proofmesh doctor --config "$CONFIG"

python -m proofmesh bench --config "$CONFIG" --bundle all \
    --format markdown --out "$OUT/bench.md"
python -m proofmesh bench --config "$CONFIG" --bundle all \
    --format json --out "$OUT/bench.json"
python -m proofmesh sweep --config "$CONFIG" \
    --axis agents.prover.skill \
    --values 0.25,0.4,0.55,0.7,0.85,1.0 \
    --bundle core > "$OUT/sweep.txt"
python -m proofmesh ablate --config "$CONFIG" --bundle all > "$OUT/ablation.txt"

echo
echo "wrote:"
ls -1 "$OUT"
