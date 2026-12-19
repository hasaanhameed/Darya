# Darya: what we found in the "novel methods" experiments

*December 2026. Branch `feat/novel-methods-experiments` (pushed to GitHub). Full write-up: `experiments/novel_methods/README.md`.*

## What Darya is (one paragraph for context)
Darya is a final-year research prototype: a "digital twin" of Pakistan's Indus river system for flood monitoring.
It collects rain-gauge readings (PMD, the Pakistan Meteorological Department, about 120 stations), river flows
(WAPDA, the national water and power authority), satellite data and GloFAS (a global flood model). It forecasts
1–3 days ahead and shows risk levels on a map. It is a support tool, not an official flood warning.

A "virtual gauge" is an estimate of what a gauge *would* read at a place where there isn't one (or where one is
broken), worked out from nearby gauges or satellites. Most of these experiments are about making virtual gauges
better, more honest about their uncertainty, and placing real gauges more wisely.

**Kriging** comes up a lot. It is a classic way to fill in a map from scattered points. It weights each nearby
gauge by how strongly rain there tends to match rain at the target, and that strength falls off with distance.
The curve that says how fast it falls off is called the **correlogram**.

---

## What worked

### 1. We measured the ceiling: the network is the limit, not the method (X1)
- Two gauges less than 5 km apart agree very closely (correlation 0.92). So the best possible daily virtual
  gauge could reach about r = 0.96.
- Our best models reach r = 0.68. The gap is not because the models are weak. It is because PMD's gauges are
  too far apart.
- **Why it matters:** it explains an old puzzle. More than 20 machine-learning and deep-learning models all tied
  with simple kriging, because none of them can create information the network doesn't have.

### 2. A better "distance curve" makes plain kriging as good as the best neural network (X1b, X8)
- Rain has two scales: thunderstorms (a few km) and big weather systems (hundreds of km). The old curve used one
  scale and treated about a third of the daily signal as random noise.
- A two-scale curve cut the error significantly (about −0.05 mm/day RMSE). It ties the best neural network on
  the leaderboard, with no training at all.
- X8 lets the network itself choose each month between the one-scale and two-scale curve, by testing both on
  gauges it can see. This "auto" version is the best kriging overall (−0.07 mm vs the old method) and avoids
  most of the two-scale curve's problem on sparse networks.

### 3. Satellite radar can act as a flow gauge on wide, braided rivers (X3)
- Sentinel-1 radar sees how much area is covered by water. Below the Jinnah and Chashma barrages, water area
  tracks the measured flow as well as GloFAS does.
- Combining water area with GloFAS raised accuracy a lot (NSE up by +0.18 and +0.24, to 0.64–0.74). Both gains
  are statistically significant.
- **Why it matters:** the reaches Darya can't gauge (Taunsa → Guddu → Sukkur → Kotri) are exactly this wide,
  braided kind. A few barrage flow readings would be enough to calibrate it there.

### 4. Honest uncertainty ranges for virtual rain gauges (X6)
- A standard "80% range" looked right on average but caught only 32% of wet days and 20% of heavy-rain days.
- Calibrating the range separately for each size of estimate ("Mondrian conformal") kept the average right and
  doubled wet-day coverage to 64%, and heavy-rain coverage to 48%.

### 5. Reliable heavy-rain probabilities (X7)
- Instead of just "we estimate 12 mm", the virtual gauge can say "there is a 30% chance of 20 mm or more here
  today".
- These probabilities are well calibrated: when it says 30%, heavy rain happens about 30% of the time. Skill is
  0.33 against the seasonal base rate at 20 mm (AUC 0.95) and 0.23 at 50 mm.
- Copying the nearest gauge's reading is actually *worse* than just using the seasonal base rate. Using the whole
  neighbourhood properly matters.

### 6. Real-world evidence that adding gauges helps, and how to place them better (X5, X2)
- PMD added about 50 gauges from 2011. At the 63 old stations, virtual-gauge error fell from 5.49 to 5.24 mm
  (significant), mostly where a new gauge landed closer than 10 km.
- By the model's measure, an optimal layout would have got the same benefit from just 12 well-placed gauges.
- Suggested new sites: Waziristan–Kurram–Zhob, Balochistan and the Thar/Cholistan deserts. Lahore's 9 gauges add
  almost nothing to the map. Dalbandin, Panjgur and Zhob are the most valuable gauges to keep.

### 7. The PMD rain data passed a quality check (X4)
- We checked whether any station books its rain against the wrong day. 89 of 91 stations line up best with
  their neighbours on the same day, and no shift is significant. The data can be trusted on this point.

---

## What did not work, and why

| Idea | What happened | Why |
|---|---|---|
| Two-scale curve on a sparse network (X1b) | Slightly worse than the old method at half density | With few close gauge pairs, there is nothing to fit the "thunderstorm" scale from. X8's auto choice fixes most of this, but on very sparse networks plain kriging is still safest. |
| Smart rules for where to add gauges (X2) | Per gauge, no rule clearly beat random placement on our test | We could only test at places where PMD already has gauges. Those are clustered in cities, so the test can't reward filling empty areas, which is what smart rules are good at. |
| Satellite water area on narrow rivers, gorges and dam ponds (X3) | No help, and it hurt at 4 of 5 such reaches | In a narrow channel, more water makes the river deeper, not wider, so the area barely changes. In a dam pond, the area follows the dam operator, not the river. |
| One shared satellite rating curve for ungauged reaches (X3) | Failed everywhere | Every reach has its own shape, so a curve from one reach doesn't transfer to another without some local flow data. |
| Indicator kriging for heavy rain (X7) | Slightly worse than simply calibrating the amount estimate | About 60% of the "did it pass 20 mm?" signal isn't shared between neighbouring gauges. There is nothing extra to borrow. (Also, the probabilities slightly under-predict heavy rain in the monsoon and should be calibrated per season.) |
| Heavy-rain uncertainty ranges (X6) | Still only 48% coverage, against a target of 80% | Heavy rain is very local (shared over only about 5–10 km), so nearby gauges often miss it. |
| Finding wrong gauge coordinates from the rain itself (X9) | Could not detect errors smaller than about 50 km | Rain patterns depend on hills and wind as well as distance, so correlations can't pin a gauge down precisely. |

**Overall limits:** the rain data is PMD 1981–2015 with one random split of stations. The satellite work has
about 100 radar scenes per reach and only 2 wide, braided reaches. Measured WAPDA flow is only from about mid-2022.

## The one-line takeaway
Darya's virtual rain gauges are now about as good as this gauge network allows. They can give honest ranges and
reliable heavy-rain chances. Satellite radar is a promising flow gauge for the wide lower Indus. The biggest
remaining gain would come from more well-placed real gauges, not from fancier models.
