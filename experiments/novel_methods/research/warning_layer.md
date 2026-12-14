# The warning layer: research notes and experiments (W1–W3)

Darya is a **decision-support tool**. It does not issue flood warnings: in Pakistan, the PMD Flood Forecasting Division (FFD) and NDMA/PDMAs have that job. Throughout this note, "alert" means an alert shown to the analysts who use Darya, never a public warning.

## 1. What a warning system is made of

The WMO and UN "Early Warnings for All" framework (2022) describes four pillars of a people-centred early warning system:
1. risk knowledge;
2. detection, monitoring and forecasting;
3. warning dissemination and communication;
4. preparedness and response capability.

Darya's forecasting work so far, E1–E9 and N1–N6 on the `experiments` branch, covers pillar 2. The missing link is the **decision layer**, the step that turns a forecast into "alert or not". Pillars 3 and 4 also touch Darya, in how alerts are worded, shown and logged. The domains below follow that chain.

## 2. Forecast to decision (what we tested)

**Cost and loss.** A user who acts pays a cost C. A user who does not act, when a flood comes, suffers a loss L.
- The best rule for such a user is "act when the forecast probability is above C/L" (Murphy 1977).
- The **relative economic value** (REV) of a forecast system is the share of the perfect-forecast saving that it delivers, measured against always acting or never acting (Richardson 2000; Wilks 2001).
- Probability forecasts are worth more than single-value forecasts for most users, because each user can pick their own threshold (Buizza 2008; Verkade and Werner 2011 for flood warning; Mylne 2002).
- Flood managers have used this logic to set thresholds (Dale et al. 2012).

**Persistence and consistency.**
- EFAS issues a flood alert only when the exceedance probability stays above its threshold across consecutive forecast runs. The aim is to cut false alarms from forecasts that jump around (Thielen et al. 2009; Bartholmes et al. 2009; Ramos et al. 2007).
- Hysteresis, meaning switching on at one level and off at a lower level, is a common engineering alternative with the same aim: an alert that does not flicker.

**Model-climate thresholds.**
- GloFAS and EFAS compare simulated discharge with return periods taken from the model's own long simulation, not with observed limits. Model bias then cancels out (Thielen et al. 2009; Alfieri et al. 2013).
- This matters for Darya. At most FFD sites, Darya has only GloFAS discharge and no flow sensor.

**Trigger-based action.**
- Forecast-based financing ties pre-agreed actions to forecast triggers, such as a probability of exceeding a danger level at a given lead time. The trigger is chosen by weighing hits against acting in vain (Coughlan de Perez et al. 2015, 2016).
- Darya's alert levels could later feed such triggers. Choosing the trigger is a decision for the agencies, not for Darya.

### W1 result: alert rules on WAPDA flows (2022–2026, 5 sites, FFD Low/Medium limits)

**Setup.**
- Each site has a transparent forecaster: least squares on log flow, using today's flow, its change, upstream flows and the season.
- It is fitted leave-one-year-out.
- The probability spread comes from the empirical training residuals.

**Probability skill.**
- Exceeding Low:
  - Brier skill is high.
  - On days the Low limit was exceeded, the mean forecast probability was 0.74 at 1 day ahead and 0.56 at 3 days ahead. On other days it was 0.03–0.05.
- Exceeding Medium is much harder. The mean probability on event days was only 0.13–0.34 (60 event days).

**Probability vs single value.** Acting on "probability > p" gives more economic value than acting on the median forecast, at every lead time and every cost/loss ratio tested.
- At cost/loss 0.1, 3 days ahead, Low limit: value 0.69 vs 0.40.
- At the Medium limit the gap is wider still. The single-value forecast has almost no value beyond 1 day.
- Simply using p = C/L gets most of the best value (0.55 vs 0.69 at 3 days and cost/loss 0.1). That is what theory says happens for a calibrated forecast.

**Alert rules** (66 Low-level flood events, all sites pooled):

| Rule (switch-on probability 0.1) | Events warned ≥1 day ahead | Mean lead (days, max 3) | False-alarm episodes | On/off switches |
|---|---|---|---|---|
| Single forecast above p | 52 (79%) | 2.2 | 25 of 79 (32%) | 157 |
| EFAS-style persistence (2 issue days) | 49 (74%) | 2.0 | 22 of 69 (32%) | 138 |
| **Hysteresis (on at p, off below p/2)** | **56 (85%)** | **2.4** | **7 of 48 (15%)** | **95** |

- Hysteresis keeps alerts on longer: 1,315 alert-days against 1,176. The pattern still holds at a matched alert budget. Hysteresis at p = 0.2 uses fewer alert-days (1,008) than single at p = 0.1 and still warns 71% of events with 18% false episodes.
- Two-day persistence costs a day of lead time when forecasts are daily and only 1–3 days long. EFAS uses it at 10-day leads, where there is time to spare.
- **Takeaway for the build:**
  - Show probabilities, not just a category.
  - Let the switch-on probability be a setting (it equals cost/loss).
  - Use hysteresis rather than persistence to keep alerts stable.

### W3 result: adding satellite rain over the catchment

The W1 forecaster was refitted with IMERG Late catchment rainfall, on the day and as a 3-day total. The rain data is published the next day, so it is used only up to the latest flow day.

**What improved:**
- Brier skill for exceeding Low: 0.72 → 0.75 at 1 day ahead, 0.60 → 0.64 at 2 days, 0.51 → 0.53 at 3 days.
- Economic value at cost/loss 0.1, 1 day ahead: 0.78 → 0.83.
- Events warned by hysteresis alerts at p = 0.2: 47 → 51 of 66.

**The cost:** alerts become jumpier.
- At p = 0.2, on/off switches rose from 119 to 155.
- False-alarm episodes rose from 11 to 25.

**What it means:**
- Rain makes the probabilities better but noisier day to day.
- In the build, pair rain inputs with a wider hysteresis gap, or smooth the probability over issue days.
- That pairing was not tested here.

### W2 result: GloFAS as a stand-in where there is no sensor

At the five WAPDA sites, Darya used GloFAS discharge to flag days above the FFD Low limit and scored it against observed inflow:

| Method | Event days caught | Flood events caught | Critical success index |
|---|---|---|---|
| Raw (GloFAS ≥ FFD limit) | 37% | 31% | 0.28 |
| Model-climate limit (leave-one-year-out quantile match) | 51% | 46% | 0.33 |
| Model-climate limit, monsoon only | 52% | 47% | 0.34 |

- The biggest gains come where GloFAS runs low. At Warsak the share of events caught rises from 0% to 39–43%, and at Tarbela from 31% to 63%.
- No method caught a single Medium-level event day: GloFAS flattens and shifts peaks.
- **Takeaway:**
  - At barrages without sensors, a GloFAS-based flag should be a "watch" signal on a model-climate limit, clearly labelled as modelled.
  - It is not a substitute for barrage readings (FFC/IRSA reports, which are on Darya's data list).

## 3. Communication and trust (research only)

- **The cry-wolf effect.** False alarms lower compliance with later warnings, though less than often assumed. People tolerate false alarms better when they are told the uncertainty (LeClerc and Joslyn 2015).
- Agent-based modelling of a flood warning system found that a warning chain can be most efficient with a moderate false-alarm rate (Sawada et al. 2022).
- **Effective flood warnings** are specific, consistent, timely, actionable and come from a trusted source (Kuller et al. 2021).
- **Warning chains break at hand-offs** (Parker and Priest 2012). Communities often know the risk but lack the means to act (Handmer 2002; Molinari and Handmer 2011).
- **In Pakistan**, studies of urban and Indus-basin communities found that warnings reached people. But low trust, unclear messages and a lack of evacuation means limited the response (Rana et al. 2020; Jamal and Rahman 2026).
- **Probabilistic flood information** is used by professionals when it comes with training and clear decision rules (Demeritt et al. 2013).
- **Impact-based forecasting** says what a flood will *do* (villages, roads, crops), not only the water level. Bangladesh's local pilots show both the gain and the data it needs (Sai et al. 2018).

**What this means for Darya's UI:**
- Show the probability and the lead time next to the category.
- Say plainly that it is modelled and not an official warning.
- Keep alerts from flickering.
- Link to the official FFD/NDMA source.
- Log every alert with its inputs and time, so it can be audited.

## 4. Dissemination standards (research only)

- **Common Alerting Protocol (CAP 1.2, OASIS).** The international XML format for warnings. It has fields for urgency, severity, certainty, area and instructions. If Darya ever exports alerts for agencies, CAP is the format they expect. It should carry `msgType=Alert` from the official issuer only, and Darya's outputs would be `status=Exercise` or "system" messages, not public alerts.
- **Multi-channel delivery** (SMS, radio, mosque loudspeakers in rural Pakistan) belongs to the agencies, not to Darya.

## 5. Evidence that forecasts were there

- The 2010 Indus flood was predictable 6–8 days ahead from ECMWF ensemble rainfall (Webster et al. 2011).
- Much of that flood's damage came from barrage and embankment failures and from how the river was managed, not from rainfall alone (Syvitski and Brakenridge 2013).
- Machine-learning flood forecasting now reaches ungauged basins at global scale, with skill at 5-day lead in ungauged sites comparable to GloFAS at same-day (Nearing et al. 2024; Nevo et al. 2022).

## 6. What was not tested, and why

- **Impact-based alerts.** These need exposure data (population, crops, roads) per reach, which Darya does not hold yet.
- **Human response.** Measuring compliance or fatigue needs user studies, not backtests.
- **Very High and Exceptional categories.** The 2022–2026 WAPDA record has no or almost no such days at these sites, so they can't be scored.
- **The W1 forecaster is deliberately simple.** The decision rules are the subject. The N6 forecaster from the `experiments` branch should replace it in the build.

## References (checked against OpenAlex)

- Alfieri L. et al. (2013) GloFAS – global ensemble streamflow forecasting and flood early warning. *HESS* 17, 1161–1175. doi:10.5194/hess-17-1161-2013
- Bartholmes J.C., Thielen J., Ramos M.-H., Gentilini S. (2009) The European Flood Alert System EFAS – Part 2: statistical skill assessment. *HESS* 13, 141–153. doi:10.5194/hess-13-141-2009
- Buizza R. (2008) The value of probabilistic prediction. *Atmos. Sci. Lett.* 9, 36–42. doi:10.1002/asl.170
- Coughlan de Perez E. et al. (2015) Forecast-based financing. *NHESS* 15, 895–904. doi:10.5194/nhess-15-895-2015
- Coughlan de Perez E. et al. (2016) Action-based flood forecasting for triggering humanitarian action. *HESS* 20, 3549–3560. doi:10.5194/hess-20-3549-2016
- Dale M. et al. (2012) Probabilistic flood forecasting and decision-making: an innovative risk-based approach. *Natural Hazards* 70. doi:10.1007/s11069-012-0483-z
- Demeritt D., Nobert S., Cloke H., Pappenberger F. (2013) The European Flood Alert System and the communication, perception, and use of ensemble predictions. *Hydrol. Process.* 27. doi:10.1002/hyp.9419
- Handmer J. (2002) Are flood warnings futile? Risk communication in emergencies. *Australas. J. Disaster Trauma Stud.*
- Jamal N., Rahman A. (2026) Effectiveness of flood forecasting and early warning system in the affected communities of Indus River Basin, Pakistan. *J. Water Clim. Change*. doi:10.2166/wcc.2026.173
- Kuller M., Schoenholzer K., Lienert J. (2021) Creating effective flood warnings: a framework from a critical review. *J. Hydrol.* 602. doi:10.1016/j.jhydrol.2021.126708
- LeClerc J., Joslyn S. (2015) The cry wolf effect and weather-related decision making. *Risk Analysis* 35. doi:10.1111/risa.12336
- Molinari D., Handmer J. (2011) A behavioural model for quantifying flood warning effectiveness. *J. Flood Risk Manag.* 4. doi:10.1111/j.1753-318X.2010.01086.x
- Murphy A.H. (1977) The value of climatological, categorical and probabilistic forecasts in the cost-loss ratio situation. *Mon. Weather Rev.* 105. doi:10.1175/1520-0493(1977)105<0803:TVOCCA>2.0.CO;2
- Mylne K. (2002) Decision-making from probability forecasts based on forecast value. *Meteorol. Appl.* 9. doi:10.1017/S1350482702003043
- Nearing G. et al. (2024) Global prediction of extreme floods in ungauged watersheds. *Nature* 627. doi:10.1038/s41586-024-07145-1
- Nevo S. et al. (2022) Flood forecasting with machine learning models in an operational framework. *HESS* 26. doi:10.5194/hess-26-4013-2022
- OASIS (2010) Common Alerting Protocol Version 1.2.
- Parker D.J., Priest S.J. (2012) The fallibility of flood warning chains. *Water Resour. Manag.* 26. doi:10.1007/s11269-012-0057-6
- Ramos M.-H., Bartholmes J., Thielen-del Pozo J. (2007) Development of decision support products based on ensemble forecasts in EFAS. *Atmos. Sci. Lett.* 8. doi:10.1002/asl.161
- Rana I.A., Bhatti S.S., Jamshed A. (2020) Effectiveness of flood early warning system from the perspective of experts and three affected communities in urban areas of Pakistan. *Environ. Hazards* 20. doi:10.1080/17477891.2020.1751031
- Richardson D.S. (2000) Skill and relative economic value of the ECMWF ensemble prediction system. *QJRMS* 126. doi:10.1002/qj.49712656313
- Sai F. et al. (2018) Towards impact-based flood forecasting and warning in Bangladesh. *NHESS Discuss.* doi:10.5194/nhess-2018-26
- Sawada Y., Kanai R., Kotani H. (2022) Impact of cry wolf effects on social preparedness and the efficiency of flood early warning systems. *HESS* 26. doi:10.5194/hess-26-4265-2022
- Syvitski J.P.M., Brakenridge G.R. (2013) Causation and avoidance of catastrophic flooding along the Indus River, Pakistan. *GSA Today* 23. doi:10.1130/GSATG165A.1
- Thielen J., Bartholmes J., Ramos M.-H., de Roo A. (2009) The European Flood Alert System – Part 1: concept and development. *HESS* 13. doi:10.5194/hess-13-125-2009
- Verkade J.S., Werner M.G.F. (2011) Estimating the benefits of single value and probability forecasting for flood warning. *HESS* 15. doi:10.5194/hess-15-3751-2011
- Webster P.J., Toma V.E., Kim H. (2011) Were the 2010 Pakistan floods predictable? *GRL* 38. doi:10.1029/2010GL046346
- Wilks D.S. (2001) A skill score based on economic value for probability forecasts. *Meteorol. Appl.* 8. doi:10.1017/S1350482701002092
- WMO / UN (2022) Early Warnings for All: Executive Action Plan 2023–2027.
