"""Measurement of the wavelength ratio of anisotropic relief, with the two rules the Dec 5 validation produced.
ratio = sqrt(<kv^2>/<ku^2>) from the Hann-windowed 2-D power spectrum (rms wavenumber, no peak picking). A single
patch scatters ~15 per cent; only a mean over seeds is a number (docs/LOG_msc1.md). require_spp refuses content below
2 samples per wavelength: it is not represented (3 octaves at 1.67 spp read -8.0 per cent, back to -2.9 at 3.33)."""
import numpy as np

MIN_SPP = 2.0


class SamplingRefusal(ValueError):
    pass


def require_spp(finest_wavelength, dx, min_spp=MIN_SPP):
    spp = finest_wavelength / dx
    if spp < min_spp:
        raise SamplingRefusal('finest wavelength %.3g mm on a %.3g mm grid is %.2f samples per wavelength, below %.1f: '
                              'not represented, not a measurement' % (finest_wavelength, dx, spp, min_spp))
    return spp


def ratio_moments(h, dx):
    """lam_u / lam_v (axis 0 over axis 1) as the ratio of rms wavenumbers of the height field h."""
    n0, n1 = h.shape
    w = np.outer(np.hanning(n0), np.hanning(n1))
    P = np.abs(np.fft.fft2((h - h.mean()) * w)) ** 2
    KU, KV = np.meshgrid(np.fft.fftfreq(n0, dx), np.fft.fftfreq(n1, dx), indexing='ij')
    return float(np.sqrt((P * KV ** 2).sum() / (P * KU ** 2).sum()))
