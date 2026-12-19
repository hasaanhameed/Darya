# Rain where there are no gauges at all: research notes and experiment U1

## 1. The problem

Darya's rain virtual gauges are tested by hiding one gauge and estimating it from the rest. Even then, the nearest visible gauge is usually only 20–50 km away, because the PMD network is densest where people live.

Large parts of the Indus basin have no gauge for 100–300 km:
- Waziristan and the Sulaiman range;
- most of Balochistan;
- the Thar and Cholistan deserts;
- the high Karakoram and Hindu Kush, where nearly all gauges sit in valley floors.

A leave-one-out score says nothing about those places. This note collects what the literature does there, and U1 tests the main options on Darya's own data.

## 2. What the literature offers

**(a) Interpolate the gauges, but test it honestly.**
- Ordinary kriging and inverse-distance weighting fall back to the regional mean as the nearest gauge gets further away. Kriging also says so through its variance.
- Random leave-one-out cross-validation overstates skill whenever test points have close neighbours. The standard fix is **spatial or buffer cross-validation**: also drop every training point within a buffer around the test point (Roberts et al. 2017; Le Rest et al. 2014; Pohjankukka et al. 2017; Wang et al. 2023). U1 does this.

**(b) Use a gridded product that needs no local gauge.** There are three families.
- **Reanalysis**, such as ERA5 (Hersbach et al. 2020): a weather model constrained by observations. It is available everywhere, every day since 1940. Its daily rain is smooth and biased, but it has no holes.
- **Satellite products**: IMERG (Huffman et al. 2015) from microwave and infrared sensors, and CHIRPS (Funk et al. 2015) from infrared plus a climatology plus gauges.
- **Merged products**, such as MSWEP (Beck et al. 2019), which weight gauges, satellites and reanalysis by their local skill.

In Pakistan, evaluations show the same pattern:
- the products capture the monsoon pattern but miss daily amounts, especially heavy days;
- skill falls sharply in the mountains (Arshad et al. 2020 and 2021; Anjum et al. 2018; Nawaz et al. 2021).

**(c) Merge gauges with the gridded product.** This is the main idea in operational practice. The two sources fail in different ways:
- gauges are accurate at a point but sparse;
- grids are complete but biased.

Common ways to merge them:
- **Conditional merging or residual kriging** (Sinclair and Pegram 2005): krige the gauge-minus-grid difference and add it back. Near gauges the result follows them. Far away it falls back to the (bias-corrected) grid.
- **Kriging with external drift and regression kriging** (Goovaerts 2000): the grid or elevation acts as a trend.
- **Statistical and Bayesian merging** (Grimes et al. 1999; Li and Shao 2010; Woldemeskel et al. 2013; Verdin et al. 2015).
- **Geographically weighted regression** (Chao et al. 2018; Chen et al. 2020).
- **Comparisons across gauge densities** for radar–gauge merging, which show the gain from the grid grows as gauges thin out (Berndt et al. 2014; Jewell and Gaussiat 2015).

**(d) Machine learning with covariates.**
- Random forests and other learners can use coordinates, elevation and gridded products as inputs (Hengl et al. 2018).
- For streamflow, LSTMs trained across many basins predict ungauged basins better than regionalised conceptual models (Kratzert et al. 2019; Arsenault et al. 2023), and now do so globally (Nearing et al. 2024).
- The catch: they must be scored with spatial hold-outs, or they look better than they are.

**(e) Accept that the mountains are different.**
- In the upper Indus, glacier mass balance and runoff imply high-altitude precipitation several times the valley gauge values (Immerzeel et al. 2015).
- Most gauges sit low and under-catch snow (Dahri et al. 2016).
- No interpolation of valley gauges can recover this. Gridded products also disagree most there.

## 3. Experiment U1 (results below once run)

See `../u1_ungauged_regions.py`.

**Data:**
- PMD daily rain at 120 gauges.
- ERA5 daily rain at the same points (Open-Meteo archive, 1981–2015).
- Test days 2010–2015, five random station folds.

**The test:** For each hidden gauge, every visible gauge within R km is also removed, for R = 0, 25, 50, 100, 150, 200 and 300 km.

**Methods compared:**
- nested kriging from gauges only;
- raw ERA5;
- ERA5 scaled by a monthly gauge/ERA5 ratio, interpolated from gauges outside the buffer;
- ERA5 plus the kriged gauge-minus-ERA5 difference (residual kriging, which is conditional merging).

**Not run yet.** No U1 results exist; the method above is fixed in advance of the run.

## References (checked against OpenAlex)

- Anjum M.N. et al. (2018) Performance evaluation of latest integrated multi-satellite retrievals for GPM (IMERG) over the northern highlands of Pakistan. *Atmos. Res.* 205. doi:10.1016/j.atmosres.2018.02.010
- Arsenault R. et al. (2023) Continuous streamflow prediction in ungauged basins: LSTM neural networks clearly outperform traditional hydrological models. *HESS* 27. doi:10.5194/hess-27-139-2023
- Arshad M. et al. (2020) Evaluation of GPM-IMERG and TRMM-3B42 precipitation products over Pakistan. *Atmos. Res.* 249. doi:10.1016/j.atmosres.2020.105341
- Arshad M. et al. (2021) Performance evaluation of ERA-5, JRA-55, MERRA-2, and CFS-2 reanalysis datasets over diverse climate regions of Pakistan. *Weather Clim. Extremes* 33. doi:10.1016/j.wace.2021.100373
- Beck H.E. et al. (2019) MSWEP V2 global 3-hourly 0.1° precipitation: methodology and quantitative assessment. *BAMS* 100. doi:10.1175/BAMS-D-17-0138.1
- Berndt C., Rabiei E., Haberlandt U. (2014) Geostatistical merging of rain gauge and radar data for high temporal resolutions and various station density scenarios. *J. Hydrol.* 508. doi:10.1016/j.jhydrol.2013.10.028
- Chao L. et al. (2018) Geographically weighted regression based methods for merging satellite and gauge precipitation. *J. Hydrol.* 558. doi:10.1016/j.jhydrol.2018.01.042
- Chen S. et al. (2020) Improving daily spatial precipitation estimates by merging gauge observation with multiple satellite-based precipitation products based on the geographically weighted ridge regression method. *J. Hydrol.* 589. doi:10.1016/j.jhydrol.2020.125156
- Dahri Z.H. et al. (2016) An appraisal of precipitation distribution in the high-altitude catchments of the Indus basin. *Sci. Total Environ.* 548–549. doi:10.1016/j.scitotenv.2016.01.001
- Funk C. et al. (2015) The climate hazards infrared precipitation with stations. *Sci. Data* 2. doi:10.1038/sdata.2015.66
- Goovaerts P. (2000) Geostatistical approaches for incorporating elevation into the spatial interpolation of rainfall. *J. Hydrol.* 228. doi:10.1016/S0022-1694(00)00144-X
- Grimes D.I.F., Pardo-Igúzquiza E., Bonifacio R. (1999) Optimal areal rainfall estimation using raingauges and satellite data. *J. Hydrol.* 222. doi:10.1016/S0022-1694(99)00092-X
- Hengl T. et al. (2018) Random forest as a generic framework for predictive modeling of spatial and spatio-temporal variables. *PeerJ* 6. doi:10.7717/peerj.5518
- Hersbach H. et al. (2020) The ERA5 global reanalysis. *QJRMS* 146. doi:10.1002/qj.3803
- Hrachowitz M. et al. (2013) A decade of Predictions in Ungauged Basins (PUB) — a review. *Hydrol. Sci. J.* 58. doi:10.1080/02626667.2013.803183
- Huffman G.J., Bolvin D.T., Nelkin E.J. (2015) IMERG technical documentation. NASA GSFC.
- Immerzeel W.W. et al. (2015) Reconciling high-altitude precipitation in the upper Indus basin with glacier mass balances and runoff. *HESS* 19. doi:10.5194/hess-19-4673-2015
- Jewell S.A., Gaussiat N. (2015) An assessment of kriging-based rain-gauge–radar merging techniques. *QJRMS* 141. doi:10.1002/qj.2522
- Kratzert F. et al. (2019) Toward improved predictions in ungauged basins: exploiting the power of machine learning. *WRR* 55. doi:10.1029/2019WR026065
- Le Rest K. et al. (2014) Spatial leave-one-out cross-validation for variable selection in the presence of spatial autocorrelation. *Glob. Ecol. Biogeogr.* 23. doi:10.1111/geb.12161
- Li M., Shao Q. (2010) An improved statistical approach to merge satellite rainfall estimates and raingauge data. *J. Hydrol.* 385. doi:10.1016/j.jhydrol.2010.01.023
- Nawaz M.S., Iqbal M.F., Mahmood I. (2021) Validation of CHIRPS satellite-based precipitation dataset over Pakistan. *Atmos. Res.* 248. doi:10.1016/j.atmosres.2020.105289
- Nearing G. et al. (2024) Global prediction of extreme floods in ungauged watersheds. *Nature* 627. doi:10.1038/s41586-024-07145-1
- Pohjankukka J. et al. (2017) Estimating the prediction performance of spatial models via spatial k-fold cross validation. *IJGIS* 31. doi:10.1080/13658816.2017.1346255
- Roberts D.R. et al. (2017) Cross-validation strategies for data with temporal, spatial, hierarchical, or phylogenetic structure. *Ecography* 40. doi:10.1111/ecog.02881
- Sinclair S., Pegram G. (2005) Combining radar and rain gauge rainfall estimates using conditional merging. *Atmos. Sci. Lett.* 6. doi:10.1002/asl.85
- Verdin A. et al. (2015) A Bayesian kriging approach for blending satellite and ground precipitation observations. *WRR* 51. doi:10.1002/2014WR015963
- Wang Y., Khodadadzadeh M., Zurita-Milla R. (2023) Spatial+: a new cross-validation method to evaluate geospatial machine learning models. *Int. J. Appl. Earth Obs.* 121. doi:10.1016/j.jag.2023.103364
- Woldemeskel F.M., Sivakumar B., Sharma A. (2013) Merging gauge and satellite rainfall with specification of associated uncertainty across Australia. *J. Hydrol.* 499. doi:10.1016/j.jhydrol.2013.06.039
