# R8: transfer learning from GloFAS simulation to the gauges

*Research prototype, not an official flood-warning service. Numbers describe past data only.*

**Question (pre-registered in `docs/PLAN_ROUND6.md`, amendment 2):** neural networks failed earlier (E2) for lack of gauge data. Does pretraining on about 10 years of simulated flow (GloFAS, 2015 on, 5 nodes, about 18,000 to 19,500 samples) and fine-tuning on the gauges (about 1,100 samples for 2025, 2,200 for 2026) make a network useful? One LSTM (hidden size 32, 60-day window) predicts the log change at leads 3, 7, 14 from flow up to T-1, ERA5 weather up to T-5 and day of year; mean of 5 seeds. Variants: `pretrained_finetuned`, `pretrained_only` (zero-shot), control `scratch` (gauges only). Grid H, May to September, against the default ridge. Files: `paired_differences.csv`, `verdict.csv`, `persistence_nse.csv`.

**Why not cross-basin transfer (GRDC-Caravan)?** GRDC-Caravan has no station in Pakistan or the Indus basin, and Zenodo served about 5 KB/s here, so the snow-fed basins' series (about 300 MB) were out of reach. See amendment 2.

## Result: no cell passes for any variant

| Variant | Cells passing (of 9) | Clearly worse |
|---|---|---|
| pretrained_finetuned | 0 | 0 |
| pretrained_only (zero-shot) | 0 | 2 |
| scratch (control) | 0 | 0 |

Persistence-NSE, 2025 / 2026 (ridge for reference):

| Cell | Ridge | Pretrained + fine-tuned | Pretrained only | Scratch |
|---|---|---|---|---|
| Tarbela inflow lead 7 | 0.31 / 0.39 | 0.14 / 0.42 | 0.09 / 0.00 | 0.17 / 0.34 |
| Tarbela inflow lead 14 | 0.42 / 0.58 | 0.22 / 0.55 | 0.21 / -0.44 | 0.22 / 0.44 |
| Mangla inflow lead 14 | 0.17 / 0.22 | 0.10 / 0.20 | -0.15 / -0.91 | -0.13 / -0.15 |
| Warsak outflow lead 14 | 0.21 / 0.50 | 0.44 / 0.19 | 0.25 / -1.73 | 0.34 / 0.17 |

## What we found

1. **Zero-shot transfer from the simulator fails badly** (down to -1.7 in 2026). GloFAS's day-to-day changes differ from the gauges' (regulation upstream, timing bias); this matches E8 and S3, where GloFAS-derived inputs gave nothing.
2. **Fine-tuning recovers most of the gap and helps over scratch at Mangla** (lead 14: 0.10 / 0.20 against -0.13 / -0.15), so pretraining does stabilise the network. But it still does not beat the ridge in either year at any Grid H cell.
3. With 2026's twice-larger gauge set, fine-tuned networks come close to the ridge at Tarbela (0.42 against 0.39 at lead 7; 0.25 against 0.23 at lead 3). This is consistent with networks becoming competitive as gauge years accumulate, which a later season can test.
