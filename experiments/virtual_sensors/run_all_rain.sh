#!/usr/bin/env bash
# Full rain sweep, in order. Logs to results/rain_sweep.log
PY=/c/Darya/apps/backend/.venv/Scripts/python.exe
cd "$(dirname "$0")"
mkdir -p results
{
echo "== sweep 2 (mm losses)"
$PY -W ignore -u run_rain_dl.py mlp_mm deepsets_mm neighbour_attention_mm neighbour_attention_hurdle
$PY -W ignore -u run_rain_gnn.py
$PY -W ignore -u run_rain_ml.py ridge knn svr random_forest extra_trees hist_gbm lightgbm_sqrt
for v in allyears block thin75 thin50 thin25; do
  echo "== variant $v"
  $PY -W ignore -u run_rain_classic.py $v
  $PY -W ignore -u run_rain_ml.py lightgbm_mm --variant $v
  $PY -W ignore -u run_rain_dl.py mlp_mm --variant $v
  $PY -W ignore -u run_rain_gnn.py graph_transformer_knn --variant $v
done
$PY -W ignore -u run_rain_dl.py ft_transformer_mm
echo SWEEP_DONE
} >> results/rain_sweep.log 2>&1
