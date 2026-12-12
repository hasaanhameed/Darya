# Leaderboard

*Research prototype, not an official flood-warning service.* Monsoon (Jul-Sep) scores, median over the series of each node group; persistence is 0 by construction. 'medium_csi_lead2' pools the outflow series at FFC Medium (few events, read with care); 'peak_timing_abs_days' is the mean absolute error of the monsoon peak day (lead 2). Multi-seed runs are seed ensembles. Rebuild with `python -m scripts.update_leaderboard`.

## main stem, 2022

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E9 | ridge_peak_weighted | 0.42 | 0.52 | 0.33 | 0.54 | 0.00 |
| E4 | ridge_rain_ORACLE_future_rain | 0.35 | 0.50 | 0.54 | 0.64 | 0.00 |
| E4 | ridge_rain | 0.36 | 0.49 | 0.45 | 0.62 | 0.00 |
| E4 | ridge_rain_glofas_satellite | 0.34 | 0.48 | 0.43 | 0.69 | 0.00 |
| E9 | ridge_scaled_events | 0.34 | 0.48 | 0.33 | 0.46 | 0.50 |
| E3 | hybrid_directed_d3 | 0.42 | 0.46 | 0.40 | 0.38 | 0.50 |
| E6 | cmal_median | 0.43 | 0.46 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | 0.43 | 0.46 | 0.40 | 0.38 | 0.50 |
| E4 | ridge_satellite | 0.42 | 0.46 | 0.40 | 0.23 | 0.50 |
| E3 | hybrid_reversed_d2 | 0.43 | 0.46 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_reach_d1 | 0.42 | 0.46 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_directed_d2 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E10 | ridge | 0.44 | 0.45 | 0.39 | 0.38 | 0.50 |
| E10 | ridge_last_all | 0.44 | 0.45 | 0.39 | 0.38 | 0.50 |
| E3 | hybrid_reach_d2 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_directed_d1 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_directed_d4 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_learned_d2 | 0.42 | 0.45 | 0.39 | 0.38 | 0.50 |
| E3 | hybrid_random_d2_g2 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_random_d2_g4 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_random_d2_g3 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | hybrid_plus_satellite | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | hybrid_total_catchment_rain | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_random_d2_g1 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | hybrid_incremental_rain | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | ridge_no_rain | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E11 | ridge | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E1 | ridge | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E7 | e7_autoregressive_ridge | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E9 | ridge | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | hybrid_all_inputs | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E3 | hybrid_none | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E6 | mc_dropout_median | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E6 | deep_ensemble_mean | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E2 | hybrid_ridge_plus_residual | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E7 | e7_autoregressive_hybrid_e2 | 0.41 | 0.45 | 0.39 | 0.38 | 0.50 |
| E4 | hybrid_no_rain_no_glofas | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E4 | hybrid_no_rain | 0.41 | 0.45 | 0.40 | 0.38 | 0.50 |
| E3 | hybrid_random_d2_g0 | 0.42 | 0.45 | 0.40 | 0.38 | 0.50 |
| E10 | ridge_last3 | 0.40 | 0.44 | 0.40 | 0.38 | 0.50 |
| E4 | ridge_glofas | 0.39 | 0.43 | 0.38 | 0.38 | 0.50 |
| E11 | legal_ridge_with_glofas_lag5_6 | 0.39 | 0.43 | 0.38 | 0.38 | 0.50 |
| E9 | ridge_peak_weighted_scaled_events | 0.39 | 0.42 | 0.24 | 0.43 | 0.50 |
| E8 | routing_ii_oracle_operator_ORACLE | -0.18 | 0.39 | 0.54 | 0.46 | 1.00 |
| E8 | routing_iv_learned_then_true_release_ORACLE | -0.17 | 0.39 | 0.53 | 0.46 | 1.00 |
| E10 | ridge_last2 | 0.30 | 0.35 | 0.33 | 0.38 | 1.00 |
| E6 | quantile_regression_median | 0.32 | 0.32 | 0.26 | 0.31 | 1.00 |
| E9 | lightgbm | 0.37 | 0.31 | 0.26 | 0.31 | 1.00 |
| E1 | lightgbm | 0.37 | 0.31 | 0.26 | 0.31 | 1.00 |
| E8 | routing_i_no_operator_hold | -0.16 | 0.26 | 0.29 | 0.43 | 1.00 |
| E8 | routing_learned_operator | -0.18 | 0.26 | 0.29 | 0.43 | 1.00 |
| E8 | routing_with_lateral_inflow | -0.13 | 0.25 | 0.29 | 0.46 | 1.00 |
| E8 | routing_i_no_operator_passthrough | -0.28 | 0.21 | 0.26 | 0.38 | 1.00 |
| E9 | lightgbm_scaled_events | 0.25 | 0.21 | 0.21 | 0.23 | 0.50 |
| E7 | e7_state_plus_graph | 0.18 | 0.20 | 0.09 | 0.21 | 1.00 |
| E10 | ridge_last1 | 0.17 | 0.19 | 0.11 | 0.36 | 1.00 |
| E2 | e2a_window_60_days | 0.15 | 0.11 | 0.14 | 0.21 | 1.00 |
| E2 | e2a_upstream_plain_inputs | 0.14 | 0.11 | 0.14 | 0.21 | 1.00 |
| E8 | routing_no_residual | -0.49 | 0.11 | 0.22 | 0.31 | 1.00 |
| E2 | e2a_upstream_hidden_concat | 0.15 | 0.09 | 0.14 | 0.15 | 1.00 |
| E7 | e7_state_gain_decay | 0.01 | 0.04 | 0.02 | 0.23 | 1.00 |
| E11 | glofas_anchored_not_asof | -0.10 | 0.01 | 0.06 | 0.50 | 1.00 |
| E2 | e2c_hide_50pct_of_past_obs | 0.01 | 0.01 | 0.06 | 0.15 | 1.00 |
| E3 | pure_directed_d2_upstream_flows_hidden | -0.05 | 0.01 | 0.11 | 0.15 | 1.00 |
| E3 | pure_directed_d1 | -0.03 | 0.01 | 0.10 | 0.15 | 1.00 |
| E3 | pure_directed_d2 | -0.05 | 0.00 | 0.11 | 0.15 | 1.00 |
| E11 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 1.00 |
| E1 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 1.00 |
| E1 | persistence_trend | 0.05 | 0.00 | 0.00 | 0.50 | 1.00 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 | 0.50 | 1.00 |
| E10 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 1.00 |
| E3 | pure_reach_d2 | -0.06 | -0.01 | 0.10 | 0.15 | 1.00 |
| E3 | pure_none | -0.05 | -0.01 | 0.09 | 0.15 | 1.00 |
| E2 | e2c_no_flow_inputs | -0.02 | -0.01 | 0.05 | 0.13 | 1.00 |
| E3 | pure_directed_d3 | -0.05 | -0.01 | 0.11 | 0.15 | 1.00 |
| E3 | pure_reach_d1_upstream_flows_hidden | -0.06 | -0.02 | 0.10 | 0.15 | 1.00 |
| E2 | e2b_own_history_only | -0.07 | -0.02 | 0.10 | 0.15 | 1.00 |
| E3 | pure_reversed_d2 | -0.06 | -0.02 | 0.08 | 0.15 | 1.00 |
| E3 | pure_directed_d4 | -0.08 | -0.02 | 0.10 | 0.15 | 1.00 |
| E3 | pure_reach_d1 | -0.06 | -0.02 | 0.09 | 0.15 | 1.00 |
| E3 | pure_random_d2_g4 | -0.08 | -0.03 | 0.08 | 0.15 | 1.00 |
| E3 | pure_random_d2_g0 | -0.07 | -0.03 | 0.07 | 0.14 | 1.00 |
| E3 | pure_learned_d2 | -0.07 | -0.03 | 0.07 | 0.15 | 1.00 |
| E3 | pure_random_d2_g3 | -0.10 | -0.03 | 0.06 | 0.14 | 1.00 |
| E7 | e7_state_kalman | -0.17 | -0.04 | 0.00 | 0.15 | 1.00 |
| E3 | pure_random_d2_g2 | -0.09 | -0.04 | 0.07 | 0.15 | 1.00 |
| E1 | muskingum | -0.30 | -0.05 | 0.01 | 0.38 | 0.50 |
| E3 | pure_random_d2_g1 | -0.13 | -0.07 | 0.04 | 0.14 | 1.00 |
| E10 | chronos_small_ctx128 | -0.14 | -0.11 | -0.03 | 0.29 | 1.00 |
| E10 | chronos_small_ctx64 | -0.15 | -0.13 | -0.06 | 0.29 | 1.00 |
| E10 | chronos_tiny_ctx128 | -0.28 | -0.21 | -0.13 | 0.25 | 1.00 |
| E10 | chronos_tiny_ctx64 | -0.27 | -0.22 | -0.14 | 0.25 | 1.00 |
| E8 | routing_bare_physics | -2.72 | -0.46 | 0.06 | 0.25 | 0.50 |
| E7 | e7_graph_only | -3.17 | -0.63 | -0.20 | 0.42 | 0.50 |
| E8 | routing_no_error_correction | -3.68 | -0.66 | -0.13 | 0.33 | 0.50 |
| E1 | climatology | -9.05 | -2.38 | -0.78 | 0.00 | 2.00 |
| E11 | glofas_bias_corrected_not_asof | -11.25 | -2.79 | -0.80 | 0.00 | 1.00 |
| E11 | glofas_raw_not_asof | -12.43 | -3.07 | -0.88 | 0.00 | 1.00 |
| E7 | e7_open_loop | -9.56 | -3.08 | -1.13 | 0.00 | 1.00 |
| E11 | legal_glofas_lag5_bias_corrected | -12.18 | -3.61 | -1.50 | 0.00 | 1.00 |

## main stem, 2025

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E4 | ridge_rain_ORACLE_future_rain | 0.41 | 0.54 | 0.55 | 0.77 | 1.00 |
| E4 | ridge_rain | 0.41 | 0.48 | 0.38 | 0.70 | 1.00 |
| E9 | ridge_peak_weighted | 0.39 | 0.47 | 0.34 | 0.70 | 0.50 |
| E8 | routing_no_error_correction | 0.31 | 0.45 | 0.41 | 0.61 | 1.00 |
| E11 | legal_ridge_with_glofas_lag5_6 | 0.30 | 0.45 | 0.36 | 0.61 | 0.50 |
| E4 | ridge_glofas | 0.30 | 0.45 | 0.36 | 0.61 | 0.50 |
| E9 | ridge_peak_weighted_scaled_events | 0.24 | 0.44 | 0.27 | 0.68 | 0.50 |
| E8 | routing_iv_learned_then_true_release_ORACLE | 0.33 | 0.44 | 0.49 | 0.62 | 0.50 |
| E4 | ridge_no_rain | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E10 | ridge | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E10 | ridge_last_all | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E9 | ridge | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E7 | e7_autoregressive_ridge | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E1 | ridge | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E11 | ridge | 0.30 | 0.44 | 0.40 | 0.64 | 0.50 |
| E4 | hybrid_no_rain_no_glofas | 0.38 | 0.44 | 0.40 | 0.64 | 0.50 |
| E4 | hybrid_no_rain | 0.38 | 0.44 | 0.40 | 0.64 | 0.50 |
| E4 | hybrid_incremental_rain | 0.38 | 0.44 | 0.40 | 0.64 | 0.50 |
| E4 | hybrid_total_catchment_rain | 0.38 | 0.43 | 0.40 | 0.64 | 0.50 |
| E6 | cmal_median | 0.38 | 0.43 | 0.39 | 0.64 | 0.50 |
| E3 | hybrid_none | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E4 | hybrid_all_inputs | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E4 | hybrid_plus_satellite | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E8 | routing_ii_oracle_operator_ORACLE | 0.33 | 0.43 | 0.49 | 0.60 | 0.50 |
| E6 | deep_ensemble_mean | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E2 | hybrid_ridge_plus_residual | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E7 | e7_autoregressive_hybrid_e2 | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E6 | mc_dropout_median | 0.38 | 0.43 | 0.40 | 0.61 | 0.50 |
| E3 | hybrid_learned_d2 | 0.38 | 0.43 | 0.39 | 0.61 | 0.50 |
| E3 | hybrid_directed_d3 | 0.38 | 0.42 | 0.39 | 0.65 | 0.50 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | 0.38 | 0.42 | 0.39 | 0.61 | 0.50 |
| E3 | hybrid_directed_d1 | 0.38 | 0.42 | 0.39 | 0.65 | 0.50 |
| E3 | hybrid_reversed_d2 | 0.38 | 0.42 | 0.39 | 0.61 | 0.50 |
| E3 | hybrid_directed_d4 | 0.38 | 0.42 | 0.39 | 0.62 | 1.50 |
| E3 | hybrid_reach_d1 | 0.38 | 0.42 | 0.39 | 0.65 | 0.50 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | 0.38 | 0.42 | 0.39 | 0.65 | 1.50 |
| E3 | hybrid_directed_d2 | 0.38 | 0.42 | 0.39 | 0.65 | 1.50 |
| E3 | hybrid_reach_d2 | 0.38 | 0.42 | 0.39 | 0.65 | 1.50 |
| E3 | hybrid_random_d2_g2 | 0.38 | 0.42 | 0.39 | 0.65 | 1.50 |
| E3 | hybrid_random_d2_g3 | 0.37 | 0.42 | 0.39 | 0.65 | 0.50 |
| E3 | hybrid_random_d2_g4 | 0.37 | 0.42 | 0.39 | 0.65 | 0.50 |
| E3 | hybrid_random_d2_g1 | 0.37 | 0.41 | 0.39 | 0.65 | 1.50 |
| E3 | hybrid_random_d2_g0 | 0.37 | 0.41 | 0.39 | 0.65 | 1.50 |
| E4 | ridge_satellite | 0.28 | 0.41 | 0.26 | 0.61 | 1.00 |
| E10 | ridge_last2 | 0.34 | 0.40 | 0.37 | 0.57 | 0.50 |
| E10 | ridge_last3 | 0.33 | 0.38 | 0.36 | 0.43 | 0.50 |
| E9 | ridge_scaled_events | 0.33 | 0.36 | 0.31 | 0.54 | 0.50 |
| E9 | lightgbm | 0.33 | 0.33 | 0.28 | 0.46 | 2.00 |
| E1 | lightgbm | 0.33 | 0.33 | 0.28 | 0.46 | 2.00 |
| E10 | ridge_last1 | 0.27 | 0.32 | 0.31 | 0.52 | 0.50 |
| E4 | ridge_rain_glofas_satellite | 0.32 | 0.32 | 0.32 | 0.65 | 1.50 |
| E8 | routing_learned_operator | 0.30 | 0.32 | 0.29 | 0.67 | 1.00 |
| E6 | quantile_regression_median | 0.24 | 0.32 | 0.27 | 0.50 | 2.00 |
| E9 | lightgbm_scaled_events | 0.34 | 0.32 | 0.21 | 0.62 | 0.50 |
| E8 | routing_i_no_operator_hold | 0.30 | 0.31 | 0.27 | 0.67 | 1.00 |
| E8 | routing_i_no_operator_passthrough | 0.27 | 0.31 | 0.29 | 0.50 | 1.50 |
| E8 | routing_with_lateral_inflow | 0.27 | 0.31 | 0.29 | 0.62 | 1.50 |
| E1 | muskingum | 0.35 | 0.28 | 0.25 | 0.56 | 1.50 |
| E8 | routing_no_residual | 0.20 | 0.27 | 0.28 | 0.52 | 1.00 |
| E8 | routing_bare_physics | -0.34 | 0.20 | 0.27 | 0.27 | 1.00 |
| E3 | pure_directed_d3 | 0.11 | 0.16 | 0.17 | 0.54 | 2.00 |
| E3 | pure_directed_d4 | 0.11 | 0.15 | 0.16 | 0.48 | 2.00 |
| E3 | pure_directed_d2_upstream_flows_hidden | 0.10 | 0.15 | 0.17 | 0.54 | 2.00 |
| E7 | e7_graph_only | -0.41 | 0.15 | 0.27 | 0.23 | 0.50 |
| E3 | pure_reach_d2 | 0.11 | 0.15 | 0.17 | 0.52 | 2.00 |
| E2 | e2a_upstream_hidden_concat | 0.10 | 0.15 | 0.18 | 0.48 | 2.00 |
| E3 | pure_directed_d2 | 0.10 | 0.14 | 0.17 | 0.50 | 2.00 |
| E3 | pure_directed_d1 | 0.09 | 0.14 | 0.15 | 0.52 | 2.00 |
| E3 | pure_reach_d1_upstream_flows_hidden | 0.10 | 0.13 | 0.14 | 0.52 | 2.00 |
| E3 | pure_reversed_d2 | 0.09 | 0.13 | 0.15 | 0.52 | 2.00 |
| E3 | pure_reach_d1 | 0.09 | 0.13 | 0.15 | 0.52 | 2.00 |
| E3 | pure_random_d2_g2 | 0.11 | 0.13 | 0.14 | 0.54 | 2.00 |
| E3 | pure_random_d2_g1 | 0.10 | 0.12 | 0.15 | 0.48 | 2.00 |
| E3 | pure_random_d2_g0 | 0.09 | 0.12 | 0.13 | 0.48 | 2.00 |
| E3 | pure_random_d2_g4 | 0.10 | 0.11 | 0.12 | 0.52 | 2.00 |
| E3 | pure_random_d2_g3 | 0.08 | 0.11 | 0.12 | 0.54 | 2.00 |
| E3 | pure_learned_d2 | 0.07 | 0.11 | 0.13 | 0.48 | 2.00 |
| E2 | e2a_upstream_plain_inputs | 0.09 | 0.11 | 0.14 | 0.48 | 2.00 |
| E2 | e2a_window_60_days | 0.09 | 0.11 | 0.14 | 0.48 | 2.00 |
| E2 | e2b_own_history_only | 0.05 | 0.10 | 0.13 | 0.46 | 2.00 |
| E3 | pure_none | 0.06 | 0.09 | 0.11 | 0.48 | 2.00 |
| E11 | glofas_anchored_not_asof | -0.01 | 0.07 | 0.11 | 0.59 | 0.50 |
| E2 | e2c_hide_50pct_of_past_obs | 0.04 | 0.06 | 0.09 | 0.42 | 2.00 |
| E2 | e2c_no_flow_inputs | 0.02 | 0.05 | 0.08 | 0.52 | 2.00 |
| E7 | e7_state_gain_decay | 0.04 | 0.04 | 0.13 | 0.45 | 0.00 |
| E10 | chronos_small_ctx64 | 0.01 | 0.03 | 0.05 | 0.50 | 2.00 |
| E7 | e7_state_kalman | -0.01 | 0.02 | 0.14 | 0.46 | 0.50 |
| E10 | chronos_tiny_ctx128 | 0.03 | 0.02 | 0.02 | 0.52 | 2.00 |
| E10 | chronos_tiny_ctx64 | 0.02 | 0.02 | 0.03 | 0.54 | 2.00 |
| E7 | e7_state_plus_graph | 0.04 | 0.01 | 0.11 | 0.45 | 0.00 |
| E1 | persistence | 0.00 | 0.00 | 0.00 | 0.47 | 2.00 |
| E11 | persistence | 0.00 | 0.00 | 0.00 | 0.47 | 2.00 |
| E10 | persistence | 0.00 | 0.00 | 0.00 | 0.47 | 2.00 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 | 0.47 | 2.00 |
| E10 | chronos_small_ctx128 | 0.01 | -0.01 | -0.01 | 0.57 | 2.00 |
| E1 | persistence_trend | 0.01 | -0.03 | 0.00 | 0.50 | 2.00 |
| E7 | e7_open_loop | -1.57 | -0.24 | 0.13 | 0.00 | 1.00 |
| E11 | glofas_raw_not_asof | -2.15 | -0.37 | 0.10 | 0.00 | 1.00 |
| E11 | glofas_bias_corrected_not_asof | -2.42 | -0.49 | 0.02 | 0.00 | 1.00 |
| E1 | climatology | -2.67 | -0.61 | -0.07 | 0.00 | 1.50 |
| E11 | legal_glofas_lag5_bias_corrected | -3.39 | -0.86 | -0.18 | 0.00 | 2.00 |

## headwater, 2022

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E8 | routing_ii_oracle_operator_ORACLE | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| E8 | routing_iv_learned_then_true_release_ORACLE | 0.84 | 0.90 | 0.92 | 1.00 | 0.00 |
| E1 | lightgbm | 0.05 | 0.11 | 0.19 | 0.38 | 2.00 |
| E9 | lightgbm | 0.05 | 0.11 | 0.19 | 0.38 | 2.00 |
| E6 | cmal_median | 0.03 | 0.10 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_learned_d2 | 0.01 | 0.09 | 0.08 | 0.38 | 2.00 |
| E9 | ridge_peak_weighted | 0.06 | 0.09 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_directed_d3 | 0.01 | 0.08 | 0.07 | 0.38 | 2.00 |
| E3 | pure_reversed_d2 | 0.04 | 0.08 | 0.10 | 0.38 | 2.00 |
| E3 | pure_learned_d2 | 0.03 | 0.08 | 0.12 | 0.38 | 2.00 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | -0.00 | 0.07 | 0.07 | 0.38 | 2.00 |
| E3 | hybrid_reach_d1 | 0.01 | 0.06 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_directed_d4 | -0.01 | 0.06 | 0.07 | 0.38 | 2.00 |
| E8 | routing_i_no_operator_hold | 0.06 | 0.06 | 0.05 | 0.38 | 2.00 |
| E2 | e2b_own_history_only | 0.02 | 0.06 | 0.02 | 0.43 | 2.00 |
| E3 | hybrid_directed_d1 | 0.01 | 0.05 | 0.08 | 0.38 | 2.00 |
| E10 | ridge_last2 | 0.02 | 0.05 | 0.10 | 0.43 | 2.00 |
| E9 | ridge_scaled_events | 0.04 | 0.05 | 0.09 | 0.38 | 2.00 |
| E2 | e2a_upstream_hidden_concat | 0.01 | 0.05 | 0.03 | 0.38 | 2.00 |
| E3 | pure_reach_d1 | 0.02 | 0.05 | 0.02 | 0.38 | 2.00 |
| E3 | pure_directed_d1 | 0.02 | 0.04 | 0.03 | 0.38 | 2.00 |
| E6 | quantile_regression_median | 0.00 | 0.04 | 0.09 | 0.38 | 2.00 |
| E3 | hybrid_reach_d2 | 0.01 | 0.04 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | -0.02 | 0.04 | 0.06 | 0.43 | 2.00 |
| E3 | pure_directed_d4 | 0.01 | 0.04 | 0.07 | 0.38 | 2.00 |
| E3 | hybrid_directed_d2 | 0.01 | 0.04 | 0.07 | 0.38 | 2.00 |
| E2 | e2a_window_60_days | 0.01 | 0.04 | 0.03 | 0.38 | 2.00 |
| E3 | pure_reach_d1_upstream_flows_hidden | 0.02 | 0.04 | 0.01 | 0.38 | 2.00 |
| E10 | ridge_last1 | 0.01 | 0.04 | 0.09 | 0.38 | 2.00 |
| E9 | ridge_peak_weighted_scaled_events | 0.03 | 0.04 | 0.06 | 0.50 | 2.00 |
| E2 | e2a_upstream_plain_inputs | 0.01 | 0.04 | 0.03 | 0.38 | 2.00 |
| E4 | hybrid_incremental_rain | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E4 | hybrid_plus_satellite | 0.01 | 0.03 | 0.09 | 0.38 | 2.00 |
| E3 | hybrid_none | 0.03 | 0.03 | 0.09 | 0.38 | 2.00 |
| E4 | hybrid_all_inputs | 0.03 | 0.03 | 0.09 | 0.38 | 2.00 |
| E8 | routing_with_lateral_inflow | -0.08 | 0.03 | 0.04 | 0.38 | 2.00 |
| E7 | e7_state_gain_decay | 0.03 | 0.03 | 0.05 | 0.43 | 2.00 |
| E4 | hybrid_total_catchment_rain | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E6 | mc_dropout_median | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E2 | hybrid_ridge_plus_residual | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E7 | e7_autoregressive_hybrid_e2 | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E6 | deep_ensemble_mean | 0.02 | 0.03 | 0.09 | 0.38 | 2.00 |
| E3 | pure_directed_d2 | 0.00 | 0.03 | 0.01 | 0.38 | 2.00 |
| E8 | routing_learned_operator | -0.09 | 0.03 | 0.04 | 0.38 | 2.00 |
| E10 | ridge_last3 | 0.03 | 0.03 | 0.09 | 0.43 | 2.00 |
| E9 | lightgbm_scaled_events | 0.03 | 0.03 | 0.05 | 0.33 | 2.00 |
| E3 | pure_directed_d2_upstream_flows_hidden | 0.01 | 0.03 | 0.00 | 0.38 | 2.00 |
| E3 | pure_directed_d3 | -0.00 | 0.03 | 0.05 | 0.38 | 2.00 |
| E3 | hybrid_random_d2_g4 | 0.01 | 0.03 | 0.09 | 0.38 | 2.00 |
| E4 | hybrid_no_rain | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E7 | e7_autoregressive_ridge | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E4 | ridge_satellite | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E11 | ridge | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E1 | ridge | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E9 | ridge | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E4 | ridge_no_rain | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E4 | hybrid_no_rain_no_glofas | -0.00 | 0.02 | 0.09 | 0.38 | 2.00 |
| E3 | pure_reach_d2 | 0.01 | 0.02 | 0.01 | 0.38 | 2.00 |
| E3 | hybrid_random_d2_g2 | 0.01 | 0.02 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_reversed_d2 | 0.01 | 0.02 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_random_d2_g3 | 0.00 | 0.02 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_random_d2_g1 | 0.00 | 0.02 | 0.08 | 0.38 | 2.00 |
| E10 | ridge | -0.01 | 0.01 | 0.08 | 0.38 | 2.00 |
| E10 | ridge_last_all | -0.01 | 0.01 | 0.08 | 0.38 | 2.00 |
| E3 | hybrid_random_d2_g0 | -0.00 | 0.01 | 0.08 | 0.38 | 2.00 |
| E8 | routing_no_error_correction | -0.09 | 0.01 | 0.04 | 0.38 | 2.00 |
| E3 | pure_none | -0.00 | 0.01 | 0.00 | 0.38 | 2.00 |
| E2 | e2c_no_flow_inputs | 0.02 | 0.01 | 0.03 | 0.38 | 2.00 |
| E2 | e2c_hide_50pct_of_past_obs | 0.02 | 0.01 | 0.05 | 0.38 | 2.00 |
| E3 | pure_random_d2_g4 | -0.02 | 0.01 | 0.01 | 0.38 | 2.00 |
| E4 | ridge_rain_ORACLE_future_rain | 0.00 | 0.00 | 0.04 | 0.50 | 2.00 |
| E4 | ridge_rain_glofas_satellite | 0.00 | 0.00 | 0.07 | 0.50 | 2.00 |
| E4 | ridge_rain | 0.00 | 0.00 | 0.07 | 0.50 | 2.00 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 | 0.50 | 2.00 |
| E1 | persistence_trend | 0.00 | 0.00 | 0.00 | 0.50 | 2.00 |
| E1 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 2.00 |
| E11 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 2.00 |
| E10 | persistence | 0.00 | 0.00 | 0.00 | 0.50 | 2.00 |
| E4 | ridge_glofas | -0.01 | -0.00 | 0.07 | 0.43 | 2.00 |
| E11 | legal_ridge_with_glofas_lag5_6 | -0.01 | -0.00 | 0.07 | 0.43 | 2.00 |
| E8 | routing_no_residual | -0.10 | -0.00 | 0.02 | 0.38 | 2.00 |
| E3 | pure_random_d2_g2 | -0.01 | -0.01 | 0.01 | 0.38 | 2.00 |
| E7 | e7_state_kalman | -0.12 | -0.01 | 0.04 | 0.43 | 2.00 |
| E3 | pure_random_d2_g1 | -0.01 | -0.01 | 0.01 | 0.38 | 2.00 |
| E8 | routing_bare_physics | -0.13 | -0.01 | 0.02 | 0.50 | 2.00 |
| E10 | chronos_tiny_ctx128 | -0.14 | -0.01 | 0.07 | 0.43 | 2.00 |
| E3 | pure_random_d2_g0 | -0.01 | -0.02 | 0.01 | 0.38 | 2.00 |
| E3 | pure_random_d2_g3 | -0.02 | -0.02 | 0.01 | 0.38 | 2.00 |
| E10 | chronos_small_ctx128 | -0.07 | -0.06 | -0.02 | 0.43 | 2.00 |
| E10 | chronos_small_ctx64 | -0.10 | -0.06 | -0.05 | 0.43 | 2.00 |
| E10 | chronos_tiny_ctx64 | -0.14 | -0.08 | -0.06 | 0.43 | 2.00 |
| E11 | glofas_anchored_not_asof | -0.12 | -0.17 | -0.19 | 0.56 | 2.00 |
| E8 | routing_i_no_operator_passthrough | -1.76 | -0.65 | -0.37 | 0.38 | 1.33 |
| E1 | climatology | -3.24 | -0.90 | -0.34 | 0.00 | 1.33 |
| E11 | glofas_bias_corrected_not_asof | -7.69 | -2.61 | -1.23 | 0.00 | 2.00 |
| E7 | e7_open_loop | -8.89 | -2.91 | -1.30 | 0.00 | 1.67 |
| E11 | glofas_raw_not_asof | -10.47 | -3.62 | -1.77 | 0.00 | 2.00 |
| E11 | legal_glofas_lag5_bias_corrected | -9.33 | -4.00 | -2.53 | 0.00 | 1.33 |
| E1 | muskingum |  |  |  |  |  |
| E7 | e7_graph_only |  |  |  |  |  |
| E7 | e7_state_plus_graph |  |  |  |  |  |

## headwater, 2025

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E8 | routing_ii_oracle_operator_ORACLE | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 |
| E8 | routing_iv_learned_then_true_release_ORACLE | 0.52 | 0.77 | 0.76 | 0.50 | 1.33 |
| E3 | hybrid_reversed_d2 | 0.06 | 0.12 | 0.16 | 0.00 | 1.33 |
| E3 | hybrid_directed_d3 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_random_d2_g2 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_random_d2_g0 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E4 | hybrid_incremental_rain | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_random_d2_g4 | 0.06 | 0.11 | 0.14 | 0.00 | 1.33 |
| E3 | hybrid_random_d2_g1 | 0.06 | 0.11 | 0.14 | 0.00 | 1.33 |
| E3 | hybrid_reach_d1 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_reach_d2 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_directed_d1 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_directed_d2 | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_learned_d2 | 0.05 | 0.11 | 0.14 | 0.00 | 1.33 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | 0.05 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | pure_learned_d2 | 0.07 | 0.11 | 0.12 | 0.00 | 2.00 |
| E9 | ridge_peak_weighted | 0.07 | 0.11 | 0.17 | 0.00 | 0.67 |
| E3 | hybrid_none | 0.05 | 0.11 | 0.15 | 0.00 | 1.33 |
| E4 | hybrid_all_inputs | 0.05 | 0.11 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_random_d2_g3 | 0.06 | 0.11 | 0.14 | 0.00 | 1.33 |
| E4 | hybrid_total_catchment_rain | 0.06 | 0.11 | 0.15 | 0.00 | 1.33 |
| E6 | mc_dropout_median | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E7 | e7_autoregressive_hybrid_e2 | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E2 | hybrid_ridge_plus_residual | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E6 | deep_ensemble_mean | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E3 | hybrid_directed_d4 | 0.06 | 0.10 | 0.15 | 0.00 | 1.33 |
| E4 | hybrid_no_rain | 0.06 | 0.10 | 0.14 | 0.00 | 0.67 |
| E4 | hybrid_no_rain_no_glofas | 0.06 | 0.10 | 0.14 | 0.00 | 0.67 |
| E10 | ridge | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E11 | ridge | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E7 | e7_autoregressive_ridge | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E10 | ridge_last_all | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E1 | ridge | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E4 | ridge_no_rain | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E4 | ridge_satellite | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E9 | ridge | 0.06 | 0.10 | 0.19 | 0.00 | 0.67 |
| E2 | e2a_upstream_hidden_concat | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E4 | hybrid_plus_satellite | 0.05 | 0.10 | 0.15 | 0.00 | 1.33 |
| E4 | ridge_glofas | 0.06 | 0.10 | 0.13 | 0.00 | 0.67 |
| E11 | legal_ridge_with_glofas_lag5_6 | 0.06 | 0.10 | 0.13 | 0.00 | 0.67 |
| E10 | ridge_last3 | 0.06 | 0.10 | 0.13 | 0.00 | 1.33 |
| E2 | e2a_window_60_days | 0.05 | 0.10 | 0.14 | 0.00 | 1.33 |
| E10 | ridge_last2 | 0.06 | 0.10 | 0.13 | 0.00 | 1.67 |
| E2 | e2a_upstream_plain_inputs | 0.05 | 0.10 | 0.14 | 0.00 | 1.33 |
| E6 | cmal_median | 0.06 | 0.10 | 0.13 | 0.00 | 0.67 |
| E3 | pure_random_d2_g3 | 0.05 | 0.09 | 0.11 | 0.00 | 0.67 |
| E1 | lightgbm | 0.05 | 0.09 | 0.15 | 0.00 | 1.33 |
| E9 | lightgbm | 0.05 | 0.09 | 0.15 | 0.00 | 1.33 |
| E3 | pure_random_d2_g1 | 0.04 | 0.09 | 0.11 | 0.00 | 0.67 |
| E3 | pure_random_d2_g2 | 0.04 | 0.09 | 0.11 | 0.00 | 0.67 |
| E3 | pure_none | 0.04 | 0.09 | 0.12 | 0.00 | 2.00 |
| E3 | pure_random_d2_g4 | 0.04 | 0.09 | 0.11 | 0.00 | 0.67 |
| E3 | pure_reversed_d2 | 0.06 | 0.09 | 0.09 | 0.00 | 0.67 |
| E10 | ridge_last1 | 0.05 | 0.08 | 0.11 | 0.00 | 1.33 |
| E2 | e2b_own_history_only | 0.04 | 0.08 | 0.10 | 0.00 | 1.33 |
| E2 | e2c_hide_50pct_of_past_obs | 0.05 | 0.08 | 0.11 | 0.00 | 1.33 |
| E3 | pure_random_d2_g0 | 0.04 | 0.08 | 0.10 | 0.00 | 0.67 |
| E3 | pure_directed_d2_upstream_flows_hidden | 0.05 | 0.08 | 0.11 | 0.00 | 2.00 |
| E3 | pure_directed_d2 | 0.04 | 0.08 | 0.10 | 0.00 | 1.33 |
| E3 | pure_reach_d2 | 0.04 | 0.08 | 0.10 | 0.00 | 2.00 |
| E3 | pure_directed_d1 | 0.04 | 0.08 | 0.12 | 0.00 | 1.33 |
| E3 | pure_reach_d1_upstream_flows_hidden | 0.05 | 0.08 | 0.13 | 0.00 | 1.33 |
| E3 | pure_reach_d1 | 0.04 | 0.08 | 0.12 | 0.00 | 1.33 |
| E3 | pure_directed_d4 | 0.03 | 0.07 | 0.09 | 0.00 | 2.00 |
| E3 | pure_directed_d3 | 0.03 | 0.07 | 0.09 | 0.00 | 2.00 |
| E6 | quantile_regression_median | 0.03 | 0.06 | 0.18 | 0.00 | 0.67 |
| E8 | routing_no_error_correction | -0.07 | 0.06 | 0.07 | 0.00 | 1.33 |
| E8 | routing_no_residual | -0.01 | 0.04 | 0.10 | 0.00 | 1.33 |
| E2 | e2c_no_flow_inputs | 0.02 | 0.03 | 0.07 | 0.00 | 1.33 |
| E8 | routing_learned_operator | 0.02 | 0.03 | 0.06 | 0.00 | 1.33 |
| E8 | routing_with_lateral_inflow | 0.01 | 0.03 | 0.06 | 0.00 | 1.33 |
| E8 | routing_i_no_operator_hold | 0.03 | 0.03 | 0.03 | 0.00 | 2.00 |
| E4 | ridge_rain_ORACLE_future_rain | 0.01 | 0.01 | 0.05 | 0.00 | 1.33 |
| E4 | ridge_rain_glofas_satellite | 0.01 | 0.01 | 0.02 | 0.00 | 2.00 |
| E4 | ridge_rain | 0.01 | 0.01 | 0.02 | 0.00 | 1.33 |
| E1 | persistence | 0.00 | 0.00 | 0.00 | 0.33 | 1.33 |
| E11 | persistence | 0.00 | 0.00 | 0.00 | 0.33 | 1.33 |
| E1 | persistence_trend | 0.02 | 0.00 | 0.00 | 0.33 | 1.33 |
| E10 | persistence | 0.00 | 0.00 | 0.00 | 0.33 | 1.33 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 | 0.33 | 1.33 |
| E9 | ridge_scaled_events | 0.02 | -0.02 | 0.05 | 0.00 | 0.67 |
| E11 | glofas_anchored_not_asof | -0.04 | -0.03 | -0.03 | 1.00 | 0.67 |
| E9 | lightgbm_scaled_events | -0.01 | -0.04 | -0.01 | 0.33 | 0.67 |
| E9 | ridge_peak_weighted_scaled_events | -0.01 | -0.05 | 0.00 | 0.00 | 1.33 |
| E10 | chronos_tiny_ctx128 | -0.18 | -0.06 | -0.04 | 0.00 | 1.67 |
| E10 | chronos_small_ctx128 | -0.14 | -0.07 | -0.05 | 0.00 | 0.67 |
| E10 | chronos_tiny_ctx64 | -0.17 | -0.11 | -0.02 | 0.00 | 1.67 |
| E8 | routing_bare_physics | -0.48 | -0.12 | 0.04 | 0.00 | 1.33 |
| E10 | chronos_small_ctx64 | -0.19 | -0.13 | -0.08 | 0.00 | 1.33 |
| E7 | e7_state_gain_decay | -0.36 | -0.20 | -0.24 | 0.00 | 0.00 |
| E8 | routing_i_no_operator_passthrough | -0.98 | -0.20 | -0.05 | 0.00 | 1.67 |
| E7 | e7_state_kalman | -0.41 | -0.26 | -0.26 | 0.00 | 1.00 |
| E7 | e7_open_loop | -3.83 | -1.19 | -0.38 | 0.00 | 0.67 |
| E1 | climatology | -3.97 | -1.25 | -0.46 | 0.00 | 1.00 |
| E11 | glofas_bias_corrected_not_asof | -9.37 | -3.41 | -1.85 | 0.00 | 0.67 |
| E11 | legal_glofas_lag5_bias_corrected | -9.59 | -3.56 | -1.99 | 0.00 | 1.33 |
| E11 | glofas_raw_not_asof | -24.60 | -9.95 | -6.10 | 0.00 | 1.00 |
| E1 | muskingum |  |  |  |  |  |
| E7 | e7_graph_only |  |  |  |  |  |
| E7 | e7_state_plus_graph |  |  |  |  |  |

## boundary inflow, 2022

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E4 | ridge_rain_ORACLE_future_rain | 0.14 | 0.31 | 0.42 |  | 2.00 |
| E7 | e7_state_gain_decay | 0.07 | 0.20 | 0.22 |  | 2.00 |
| E6 | quantile_regression_median | 0.12 | 0.20 | 0.24 |  | 2.00 |
| E7 | e7_state_kalman | 0.01 | 0.20 | 0.20 |  | 2.00 |
| E9 | ridge | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E4 | ridge_no_rain | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E4 | ridge_satellite | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E7 | e7_autoregressive_ridge | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E11 | ridge | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E1 | ridge | 0.09 | 0.19 | 0.17 |  | 2.00 |
| E4 | hybrid_no_rain | 0.09 | 0.18 | 0.17 |  | 2.00 |
| E4 | hybrid_no_rain_no_glofas | 0.09 | 0.18 | 0.17 |  | 2.00 |
| E1 | lightgbm | 0.07 | 0.18 | 0.24 |  | 2.00 |
| E9 | lightgbm | 0.07 | 0.18 | 0.24 |  | 2.00 |
| E6 | cmal_median | 0.09 | 0.18 | 0.16 |  | 2.00 |
| E9 | ridge_peak_weighted | 0.12 | 0.18 | 0.18 |  | 2.00 |
| E10 | ridge_last3 | 0.07 | 0.18 | 0.19 |  | 2.00 |
| E10 | ridge_last_all | 0.08 | 0.17 | 0.18 |  | 2.00 |
| E10 | ridge | 0.08 | 0.17 | 0.18 |  | 2.00 |
| E11 | legal_ridge_with_glofas_lag5_6 | 0.10 | 0.17 | 0.19 |  | 2.00 |
| E4 | ridge_glofas | 0.10 | 0.17 | 0.19 |  | 2.00 |
| E10 | ridge_last2 | 0.09 | 0.16 | 0.18 |  | 2.00 |
| E4 | hybrid_total_catchment_rain | 0.07 | 0.15 | 0.14 |  | 2.00 |
| E3 | hybrid_random_d2_g4 | 0.07 | 0.14 | 0.12 |  | 2.00 |
| E3 | hybrid_reversed_d2 | 0.06 | 0.14 | 0.12 |  | 2.00 |
| E4 | hybrid_incremental_rain | 0.06 | 0.14 | 0.12 |  | 2.00 |
| E9 | ridge_scaled_events | 0.08 | 0.14 | 0.07 |  | 2.00 |
| E3 | hybrid_random_d2_g0 | 0.07 | 0.14 | 0.11 |  | 2.00 |
| E3 | hybrid_random_d2_g1 | 0.07 | 0.14 | 0.11 |  | 2.00 |
| E3 | hybrid_random_d2_g3 | 0.07 | 0.14 | 0.11 |  | 2.00 |
| E3 | hybrid_none | 0.06 | 0.14 | 0.11 |  | 2.00 |
| E4 | hybrid_all_inputs | 0.06 | 0.14 | 0.11 |  | 2.00 |
| E3 | hybrid_random_d2_g2 | 0.07 | 0.13 | 0.11 |  | 2.00 |
| E2 | hybrid_ridge_plus_residual | 0.06 | 0.13 | 0.11 |  | 2.00 |
| E7 | e7_autoregressive_hybrid_e2 | 0.06 | 0.13 | 0.11 |  | 2.00 |
| E6 | deep_ensemble_mean | 0.06 | 0.13 | 0.11 |  | 2.00 |
| E3 | hybrid_learned_d2 | 0.06 | 0.13 | 0.11 |  | 2.00 |
| E6 | mc_dropout_median | 0.06 | 0.13 | 0.11 |  | 2.00 |
| E4 | hybrid_plus_satellite | 0.05 | 0.13 | 0.11 |  | 2.00 |
| E3 | hybrid_directed_d2 | 0.06 | 0.13 | 0.10 |  | 2.00 |
| E3 | hybrid_reach_d2 | 0.06 | 0.13 | 0.10 |  | 2.00 |
| E3 | hybrid_directed_d4 | 0.05 | 0.12 | 0.09 |  | 2.00 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | 0.05 | 0.12 | 0.09 |  | 2.00 |
| E3 | hybrid_reach_d1 | 0.05 | 0.11 | 0.08 |  | 2.00 |
| E3 | hybrid_directed_d1 | 0.05 | 0.11 | 0.08 |  | 2.00 |
| E3 | hybrid_directed_d3 | 0.04 | 0.11 | 0.09 |  | 2.00 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | 0.04 | 0.11 | 0.08 |  | 2.00 |
| E10 | chronos_small_ctx64 | 0.08 | 0.11 | 0.07 |  | 2.00 |
| E4 | ridge_rain_glofas_satellite | 0.05 | 0.11 | 0.10 |  | 2.00 |
| E4 | ridge_rain | 0.05 | 0.10 | 0.11 |  | 2.00 |
| E10 | chronos_small_ctx128 | 0.07 | 0.09 | 0.05 |  | 2.00 |
| E8 | routing_i_no_operator_hold | 0.05 | 0.08 | 0.05 |  | 2.00 |
| E8 | routing_ii_oracle_operator_ORACLE | 0.05 | 0.08 | 0.05 |  | 2.00 |
| E10 | chronos_tiny_ctx64 | -0.02 | 0.07 | 0.09 |  | 2.00 |
| E3 | pure_reversed_d2 | 0.03 | 0.07 | 0.08 |  | 2.00 |
| E10 | ridge_last1 | 0.04 | 0.06 | 0.05 |  | 2.00 |
| E3 | pure_learned_d2 | 0.03 | 0.06 | 0.07 |  | 2.00 |
| E9 | lightgbm_scaled_events | 0.03 | 0.05 | 0.09 |  | 2.00 |
| E10 | chronos_tiny_ctx128 | -0.06 | 0.05 | 0.06 |  | 2.00 |
| E3 | pure_directed_d4 | 0.02 | 0.04 | 0.05 |  | 2.00 |
| E2 | e2b_own_history_only | 0.01 | 0.04 | 0.05 |  | 2.00 |
| E3 | pure_directed_d1 | 0.02 | 0.04 | 0.05 |  | 2.00 |
| E2 | e2a_window_60_days | 0.01 | 0.04 | 0.04 |  | 2.00 |
| E2 | e2a_upstream_plain_inputs | 0.01 | 0.04 | 0.04 |  | 2.00 |
| E3 | pure_none | 0.01 | 0.04 | 0.05 |  | 2.00 |
| E3 | pure_reach_d1 | 0.01 | 0.03 | 0.04 |  | 2.00 |
| E3 | pure_reach_d1_upstream_flows_hidden | 0.00 | 0.03 | 0.05 |  | 2.00 |
| E3 | pure_reach_d2 | -0.00 | 0.03 | 0.05 |  | 2.00 |
| E3 | pure_directed_d2 | 0.00 | 0.03 | 0.04 |  | 2.00 |
| E2 | e2a_upstream_hidden_concat | -0.00 | 0.03 | 0.02 |  | 2.00 |
| E3 | pure_directed_d2_upstream_flows_hidden | -0.00 | 0.03 | 0.04 |  | 2.00 |
| E3 | pure_directed_d3 | -0.00 | 0.02 | 0.02 |  | 2.00 |
| E1 | persistence_trend | 0.06 | 0.02 | 0.01 |  | 2.00 |
| E8 | routing_no_error_correction | -0.04 | 0.01 | -0.02 |  | 2.00 |
| E8 | routing_with_lateral_inflow | -0.07 | 0.01 | -0.02 |  | 2.00 |
| E8 | routing_learned_operator | -0.07 | 0.00 | -0.02 |  | 2.00 |
| E8 | routing_iv_learned_then_true_release_ORACLE | -0.07 | 0.00 | -0.02 |  | 2.00 |
| E3 | pure_random_d2_g1 | -0.02 | 0.00 | -0.00 |  | 2.00 |
| E1 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E11 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E10 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E2 | e2c_hide_50pct_of_past_obs | -0.01 | -0.01 | -0.02 |  | 2.00 |
| E2 | e2c_no_flow_inputs | -0.02 | -0.01 | -0.02 |  | 2.00 |
| E3 | pure_random_d2_g0 | -0.03 | -0.01 | -0.01 |  | 2.00 |
| E3 | pure_random_d2_g3 | -0.02 | -0.01 | -0.02 |  | 2.00 |
| E8 | routing_bare_physics | -0.03 | -0.01 | -0.05 |  | 2.00 |
| E3 | pure_random_d2_g2 | -0.03 | -0.02 | -0.04 |  | 2.00 |
| E9 | ridge_peak_weighted_scaled_events | 0.03 | -0.03 | -0.17 |  | 2.00 |
| E3 | pure_random_d2_g4 | -0.04 | -0.05 | -0.05 |  | 2.00 |
| E8 | routing_no_residual | -0.15 | -0.06 | -0.07 |  | 2.00 |
| E11 | glofas_anchored_not_asof | -0.12 | -0.16 | -0.20 |  | 2.00 |
| E8 | routing_i_no_operator_passthrough | -0.54 | -0.30 | -0.32 |  | 2.00 |
| E1 | climatology | -2.16 | -0.31 | 0.03 |  | 2.00 |
| E7 | e7_open_loop | -2.19 | -0.44 | -0.15 |  | 1.00 |
| E11 | glofas_raw_not_asof | -5.44 | -1.45 | -0.75 |  | 2.00 |
| E11 | glofas_bias_corrected_not_asof | -6.39 | -1.53 | -0.66 |  | 2.00 |
| E11 | legal_glofas_lag5_bias_corrected | -7.35 | -2.61 | -1.81 |  | 1.00 |
| E1 | muskingum |  |  |  |  |  |
| E7 | e7_graph_only |  |  |  |  |  |
| E7 | e7_state_plus_graph |  |  |  |  |  |

## boundary inflow, 2025

| experiment | model | pnse_lead1 | pnse_lead2 | pnse_lead3 | medium_csi_lead2 | peak_timing_abs_days |
|---|---|---|---|---|---|---|
| E4 | ridge_rain_ORACLE_future_rain | 0.15 | 0.30 | 0.27 |  | 0.50 |
| E3 | hybrid_learned_d2 | 0.12 | 0.20 | 0.18 |  | 2.00 |
| E3 | hybrid_directed_d2_upstream_flows_hidden | 0.12 | 0.19 | 0.17 |  | 2.00 |
| E3 | hybrid_reversed_d2 | 0.12 | 0.19 | 0.16 |  | 2.00 |
| E3 | hybrid_directed_d4 | 0.12 | 0.19 | 0.17 |  | 2.00 |
| E3 | hybrid_reach_d1_upstream_flows_hidden | 0.12 | 0.19 | 0.17 |  | 2.00 |
| E3 | hybrid_reach_d2 | 0.12 | 0.19 | 0.16 |  | 2.00 |
| E3 | hybrid_directed_d2 | 0.12 | 0.19 | 0.16 |  | 2.00 |
| E3 | hybrid_directed_d3 | 0.11 | 0.18 | 0.17 |  | 2.00 |
| E3 | hybrid_directed_d1 | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E3 | hybrid_reach_d1 | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E4 | hybrid_total_catchment_rain | 0.11 | 0.18 | 0.17 |  | 2.00 |
| E9 | ridge_scaled_events | 0.11 | 0.18 | 0.18 |  | 2.00 |
| E4 | hybrid_incremental_rain | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E11 | ridge | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E10 | ridge | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E10 | ridge_last_all | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E1 | ridge | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E7 | e7_autoregressive_ridge | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E4 | ridge_no_rain | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E4 | ridge_satellite | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E9 | ridge | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E7 | e7_autoregressive_hybrid_e2 | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E2 | hybrid_ridge_plus_residual | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E6 | deep_ensemble_mean | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E6 | mc_dropout_median | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E4 | hybrid_no_rain | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E4 | hybrid_no_rain_no_glofas | 0.11 | 0.18 | 0.16 |  | 2.00 |
| E3 | hybrid_none | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E4 | hybrid_all_inputs | 0.11 | 0.18 | 0.15 |  | 2.00 |
| E10 | chronos_small_ctx128 | 0.06 | 0.17 | 0.12 |  | 2.00 |
| E3 | hybrid_random_d2_g1 | 0.11 | 0.17 | 0.15 |  | 2.00 |
| E3 | hybrid_random_d2_g3 | 0.11 | 0.17 | 0.14 |  | 2.00 |
| E9 | ridge_peak_weighted | 0.12 | 0.17 | 0.19 |  | 2.00 |
| E6 | cmal_median | 0.11 | 0.17 | 0.15 |  | 2.00 |
| E4 | ridge_glofas | 0.11 | 0.17 | 0.20 |  | 2.00 |
| E11 | legal_ridge_with_glofas_lag5_6 | 0.11 | 0.17 | 0.20 |  | 2.00 |
| E3 | hybrid_random_d2_g2 | 0.11 | 0.17 | 0.14 |  | 2.00 |
| E4 | hybrid_plus_satellite | 0.11 | 0.17 | 0.14 |  | 2.00 |
| E3 | hybrid_random_d2_g4 | 0.11 | 0.17 | 0.14 |  | 2.00 |
| E3 | hybrid_random_d2_g0 | 0.11 | 0.17 | 0.14 |  | 2.00 |
| E10 | ridge_last1 | 0.12 | 0.16 | 0.16 |  | 2.00 |
| E10 | chronos_tiny_ctx128 | 0.07 | 0.16 | 0.12 |  | 2.00 |
| E10 | ridge_last2 | 0.12 | 0.16 | 0.15 |  | 2.00 |
| E10 | chronos_small_ctx64 | 0.03 | 0.15 | 0.11 |  | 2.00 |
| E10 | ridge_last3 | 0.12 | 0.15 | 0.14 |  | 2.00 |
| E7 | e7_state_kalman | -0.04 | 0.14 | 0.22 |  | 2.00 |
| E1 | lightgbm | 0.07 | 0.14 | 0.16 |  | 2.00 |
| E9 | lightgbm | 0.07 | 0.14 | 0.16 |  | 2.00 |
| E7 | e7_state_gain_decay | -0.02 | 0.13 | 0.23 |  | 2.00 |
| E10 | chronos_tiny_ctx64 | 0.03 | 0.13 | 0.08 |  | 2.00 |
| E8 | routing_ii_oracle_operator_ORACLE | 0.09 | 0.12 | 0.07 |  | 2.00 |
| E8 | routing_i_no_operator_hold | 0.09 | 0.12 | 0.07 |  | 2.00 |
| E3 | pure_learned_d2 | 0.08 | 0.11 | 0.14 |  | 2.00 |
| E9 | ridge_peak_weighted_scaled_events | 0.09 | 0.11 | 0.12 |  | 2.00 |
| E9 | lightgbm_scaled_events | 0.04 | 0.11 | 0.16 |  | 2.00 |
| E3 | pure_reversed_d2 | 0.07 | 0.10 | 0.11 |  | 2.00 |
| E2 | e2b_own_history_only | 0.07 | 0.10 | 0.11 |  | 2.00 |
| E2 | e2a_upstream_hidden_concat | 0.06 | 0.10 | 0.10 |  | 2.00 |
| E2 | e2a_upstream_plain_inputs | 0.07 | 0.10 | 0.10 |  | 2.00 |
| E2 | e2a_window_60_days | 0.06 | 0.10 | 0.10 |  | 2.00 |
| E4 | ridge_rain | 0.07 | 0.09 | 0.08 |  | 2.00 |
| E3 | pure_reach_d2 | 0.06 | 0.09 | 0.10 |  | 2.00 |
| E3 | pure_reach_d1 | 0.06 | 0.09 | 0.10 |  | 2.00 |
| E3 | pure_directed_d1 | 0.05 | 0.09 | 0.10 |  | 2.00 |
| E3 | pure_directed_d4 | 0.06 | 0.09 | 0.10 |  | 2.00 |
| E3 | pure_random_d2_g1 | 0.05 | 0.09 | 0.08 |  | 2.00 |
| E3 | pure_directed_d2 | 0.06 | 0.08 | 0.10 |  | 2.00 |
| E3 | pure_reach_d1_upstream_flows_hidden | 0.05 | 0.08 | 0.09 |  | 2.00 |
| E3 | pure_none | 0.06 | 0.08 | 0.10 |  | 2.00 |
| E3 | pure_directed_d2_upstream_flows_hidden | 0.05 | 0.08 | 0.10 |  | 2.00 |
| E3 | pure_random_d2_g3 | 0.05 | 0.08 | 0.08 |  | 2.00 |
| E3 | pure_random_d2_g2 | 0.05 | 0.08 | 0.08 |  | 2.00 |
| E4 | ridge_rain_glofas_satellite | 0.08 | 0.08 | 0.05 |  | 2.00 |
| E3 | pure_random_d2_g4 | 0.05 | 0.08 | 0.07 |  | 2.00 |
| E3 | pure_directed_d3 | 0.06 | 0.08 | 0.09 |  | 2.00 |
| E3 | pure_random_d2_g0 | 0.05 | 0.08 | 0.08 |  | 2.00 |
| E2 | e2c_hide_50pct_of_past_obs | 0.06 | 0.07 | 0.06 |  | 2.00 |
| E2 | e2c_no_flow_inputs | 0.05 | 0.07 | 0.07 |  | 2.00 |
| E6 | quantile_regression_median | 0.02 | 0.04 | 0.06 |  | 2.00 |
| E11 | glofas_anchored_not_asof | 0.01 | 0.04 | 0.05 |  | 2.00 |
| E8 | routing_bare_physics | 0.02 | 0.03 | 0.01 |  | 2.00 |
| E8 | routing_no_error_correction | -0.05 | 0.03 | 0.02 |  | 2.00 |
| E8 | routing_i_no_operator_passthrough | -0.07 | 0.03 | -0.01 |  | 2.00 |
| E8 | routing_learned_operator | -0.07 | 0.01 | 0.01 |  | 2.00 |
| E8 | routing_iv_learned_then_true_release_ORACLE | -0.07 | 0.01 | 0.01 |  | 2.00 |
| E8 | routing_with_lateral_inflow | -0.08 | 0.01 | 0.01 |  | 2.00 |
| E8 | routing_no_residual | -0.04 | 0.00 | 0.00 |  | 2.00 |
| E1 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E11 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E7 | e7_persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E10 | persistence | 0.00 | 0.00 | 0.00 |  | 2.00 |
| E1 | persistence_trend | -0.06 | -0.07 | -0.01 |  | 2.00 |
| E11 | glofas_bias_corrected_not_asof | -1.28 | -0.20 | -0.02 |  | 2.00 |
| E7 | e7_open_loop | -1.39 | -0.32 | -0.10 |  | 1.50 |
| E1 | climatology | -1.92 | -0.48 | -0.19 |  | 1.00 |
| E11 | glofas_raw_not_asof | -2.10 | -0.51 | -0.15 |  | 2.00 |
| E11 | legal_glofas_lag5_bias_corrected | -2.27 | -0.60 | -0.21 |  | 1.50 |
| E1 | muskingum |  |  |  |  |  |
| E7 | e7_graph_only |  |  |  |  |  |
| E7 | e7_state_plus_graph |  |  |  |  |  |
