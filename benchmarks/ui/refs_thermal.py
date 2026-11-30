"""Closed-form reference solutions for the heat-conduction benchmarks (Incropera, Fundamentals of Heat and Mass Transfer; Carslaw and Jaeger).

slab_fixed(k, A, L, T0, T1)                       -> q [W], T(x)   1-D wall, T fixed on both ends (Incropera eq. 3.2 / 3.5)
slab_convection(k, A, L, T0, h, Tinf)             -> q, T(L)       wall, T fixed at x = 0, convection at x = L (thermal circuit, eq. 3.12 / 3.16)
fin(k, h, w, L, Tb, Tinf, tip)                    -> q, T(L)       straight fin of square section w x w, tip 'adiabatic' or 'convective' (Table 3.4, cases A and B)
plate_cooling(Bi, Fo, x_over_L, n)                -> theta         one-term... full series: plane wall of half thickness L, initial T_i, convection at x = L, symmetry at 0
                                                                   (Incropera eq. 5.42 - 5.44; Heisler charts are this series)
"""
import math

import numpy as np
from scipy.optimize import brentq


def slab_fixed(k, A, L, T0, T1):
    q = k * A * (T0 - T1) / L
    return {"q_W": q, "T": lambda x: T0 + (T1 - T0) * x / L}


def slab_convection(k, A, L, T0, h, Tinf):
    R = L / (k * A) + 1.0 / (h * A)
    q = (T0 - Tinf) / R
    return {"q_W": q, "T_L": Tinf + q / (h * A), "Bi": h * L / k}


def fin(k, h, w, L, Tb, Tinf, tip="adiabatic"):
    P, A = 4.0 * w, w * w
    m = math.sqrt(h * P / (k * A))
    M = math.sqrt(h * P * k * A) * (Tb - Tinf)
    mL = m * L
    if tip == "adiabatic":
        q = M * math.tanh(mL)
        TL = Tinf + (Tb - Tinf) / math.cosh(mL)
    else:
        r = h / (m * k)
        q = M * (math.sinh(mL) + r * math.cosh(mL)) / (math.cosh(mL) + r * math.sinh(mL))
        TL = Tinf + (Tb - Tinf) / (math.cosh(mL) + r * math.sinh(mL))
    return {"q_W": q, "T_tip": TL, "m": m, "mL": mL}


def eigenvalues(Bi, n=40):
    """Roots of zeta tan(zeta) = Bi, one in every interval ((k-1) pi, (k-1/2) pi)."""
    out = []
    for k in range(n):
        lo, hi = k * math.pi + 1e-12, k * math.pi + math.pi / 2 - 1e-12
        out.append(brentq(lambda z: z * math.tan(z) - Bi, lo, hi))
    return np.array(out)


def plate_cooling(Bi, Fo, x_over_L=0.0, n=60):
    """theta = (T - T_inf)/(T_i - T_inf) in a plane wall of half thickness L at x/L, Fourier number Fo = alpha t / L^2."""
    z = eigenvalues(Bi, n)
    C = 4.0 * np.sin(z) / (2.0 * z + np.sin(2.0 * z))
    return float(np.sum(C * np.exp(-z ** 2 * Fo) * np.cos(z * x_over_L)))


if __name__ == "__main__":
    print(slab_fixed(167, 4e-4, 0.1, 100, 20)["q_W"])
    print(fin(201, 100, 0.005, 0.05, 100, 25, "adiabatic"), fin(201, 100, 0.005, 0.05, 100, 25, "convective"))
    print(plate_cooling(1.0, 1.0), plate_cooling(1.0, 0.2))
