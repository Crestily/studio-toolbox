"""scenes/mountain_params.py: one strata definition shared by erosion (build) and colour (render), so ledges and bands coincide."""
STRATA = dict(thickness=(35, 120), dip_deg=16.0, dip_azimuth=0.6, fold_amp=160.0, fold_wavelength=3500.0,
              folds=((520, 3600, 0.9), (260, 1500, 0.15)), group=4, heavy_tail=0.8, seed=4)
