#!/usr/bin/env bash
# 运行全部 ESBMC 模型，结果写入 ../analyze/ESBMC/raw/。
# 依赖：ESBMC 8.8（https://github.com/esbmc/esbmc/releases）
set -u
ESBMC="${ESBMC:-$HOME/opt/esbmc/release/bin/esbmc}"
OUT="../../analyze/ESBMC/raw"
mkdir -p "$OUT"
for model in money_model.py inventory_model.py; do
  echo "### $model" > "$OUT/$(basename "$model" .py).log"
  "$ESBMC" "$model" >> "$OUT/$(basename "$model" .py).log" 2>&1
  tail -3 "$OUT/$(basename "$model" .py).log"
done
for model in clock_model.py inventory_model_mutant.py; do
  echo "### $model (expected counterexample)" > "$OUT/$(basename "$model" .py).log"
  "$ESBMC" "$model" >> "$OUT/$(basename "$model" .py).log" 2>&1
  tail -3 "$OUT/$(basename "$model" .py).log"
done
echo "### overflow_model.c (expected overflow)" > "$OUT/overflow_model.log"
"$ESBMC" overflow_model.c --overflow-check >> "$OUT/overflow_model.log" 2>&1
tail -3 "$OUT/overflow_model.log"
