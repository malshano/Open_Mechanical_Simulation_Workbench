# References of the literature benchmarks

Every source used by the literature benchmarks and by the benchmark examples (`examples/bench_*.step`), with what it was used for. The citations were taken from the benchmark documents
in this folder, from the code (`simwb/topopt/literature.py`, `benchmarks/ui/refs_thermal.py`, `benchmarks/ui/run_*.py`, `simwb/benchmark_examples.py`) and from the author's memory of the
publications. **No book or paper was opened while this list was made**, so a detail that could not be checked is marked **(not verified)**; a later pass (2026-11-30, last section "Verification pass") checked the citations against Crossref and several numbers against open copies, and says what it found; the authors, titles, journals, years and the
formulas used are the parts the benchmarks rely on, the page, table, chart and equation numbers of the books are the parts most likely to be off. Check them before quoting them.

## Static structural

1. **Cantilever beam, tip deflection with shear.** S. P. Timoshenko, *Strength of Materials, Part I: Elementary Theory and Problems*, Van Nostrand (3rd ed. 1955; the edition is **not verified**).
   Used for: the shear deflection of a short beam, `delta = P L^3 / (3 E I) + P L / (kappa G A)` with kappa = 5/6 for a rectangle, and the Euler-Bernoulli bending stress `sigma = 6 P (L - x) / (b h^2)`.
   The same results are in W. C. Young and R. G. Budynas, *Roark's Formulas for Stress and Strain*, 7th ed., McGraw-Hill, 2002, **Table 8.1 case 1a** (end-loaded cantilever; the case number is from the
   benchmark document, **not verified**; the document names the authors "W. Young and R. Budynas").
2. **Plate with a central circular hole in tension: stress concentration factor.** W. D. Pilkey and D. F. Pilkey, *Peterson's Stress Concentration Factors*, 3rd ed., Wiley, 2008, **chart 4.1**
   (**not verified**; the benchmark document also names Roark Table 17.1 case 4, **not verified**). Used for the finite-width polynomial `Kt = 3.000 - 3.140 (d/w) + 3.667 (d/w)^2 - 1.527 (d/w)^3`
   on the net section (`Kt` = 2.5065 at d/w = 0.2; 3.0 for an infinite plate). The polynomial coefficients are quoted from the benchmark script `benchmarks/ui/run_static_structural.py`; they were
   recalled, not copied from the chart, so check them against the book.

## Vibration (modal)

3. **Natural frequencies of beams.** R. D. Blevins, *Formulas for Natural Frequency and Mode Shape*, Van Nostrand Reinhold, 1979 (reprinted by Krieger, 1984 and 2001; the edition is **not verified**),
   **Table 8-1** for the Euler-Bernoulli bending of a clamped-free and a free-free beam: `f_n = lambda_n^2 / (2 pi L^2) sqrt(E I / (rho A))`, with lambda_n = 1.8751, 4.6941, 7.8548, 10.9955, 14.1372 (clamped-free)
   and 4.7300, 7.8532, 10.9956, 14.1372 (free-free). Axial modes `f = (2n - 1) / (4 L) sqrt(E / rho)` (clamped-free) and `n / (2 L) sqrt(E / rho)` (free-free), and torsion modes with
   `sqrt(G J / (rho I_p))`, from the same book and from S. S. Rao, *Mechanical Vibrations* (Pearson; the edition and the chapter are **not verified**).
4. **Torsion constant of a rectangular section.** Roark's Formulas for Stress and Strain, **Table 10.7** (as the benchmark document names it; **not verified**), `J = b h^3 (1/3 - 0.21 (h/b) (1 - h^4 / (12 b^4)))`.

## Heat conduction

5. **Steady conduction, fins and the wall.** F. P. Incropera, D. P. DeWitt, T. L. Bergman and A. S. Lavine, *Fundamentals of Heat and Mass Transfer*, 7th ed., Wiley, 2011:
   section 3.1 (the plane wall and its thermal circuit; equation numbers 3.2 and 3.12 to 3.16 are from the benchmark document, **not verified**) and **Table 3.4** (the straight fin with an adiabatic tip,
   case B, and with a convecting tip, case A; the case letters are from the benchmark document, **not verified**). Material data of aluminium 2024-T6 (k = 177 W/m K at 300 K, density 2770,
   specific heat 875): Incropera table A.1 (**not verified**).
6. **Transient cooling of a plane wall (the Heisler charts).** Incropera, section 5.5, the exact series solution `theta = sum C_n exp(-zeta_n^2 Fo) cos(zeta_n x / L)` with `zeta_n tan(zeta_n) = Bi`
   and `C_n = 4 sin(zeta_n) / (2 zeta_n + sin(2 zeta_n))` (equations 5.42 to 5.44 as the benchmark script says; **not verified**). The series itself is older than the book (the benchmark script also names
   H. S. Carslaw and J. C. Jaeger, *Conduction of Heat in Solids*, 2nd ed., Oxford University Press, 1959; **not verified**). The charts are by M. P. Heisler, Transactions of the ASME 69 (1947) 227-236
   (volume, pages and title agree in two bibliographies, 2026-11-30; the paper was not read).

## Topology optimisation

7. **Half MBB beam.** E. Andreassen, A. Clausen, M. Schevenels, B. S. Lazarov and O. Sigmund, "Efficient topology optimization in MATLAB using 88 lines of code", *Structural and Multidisciplinary
   Optimization* **43** (2011) 1-16, doi 10.1007/s00158-010-0594-7 (DOI confirmed with Crossref, 2026-11-30). The printed compliances of the half MBB beam (Fig. 3 for the sensitivity and density filters, Fig. 8 for
   the Heaviside filter) are in `simwb/topopt/literature.py` (`PUBLISHED_MBB`); the repository's port of the appendix code reproduces all nine to two decimals (`tests/test_topopt_literature.py`).
   The values used for the examples: 189.14 (60 x 20, Heaviside, radius 1.8), **191.49** (150 x 50, Heaviside, radius 4.5), 193.24 (300 x 100, radius 9.0).
8. **3D cantilever (engine-level check only, no example).** F. Ferrari and O. Sigmund, "A new generation 99 line Matlab code for compliance topology optimization and its extension to 3D",
   *Structural and Multidisciplinary Optimization* (2020) (volume 62, issue 4, pages 2211-2228, confirmed with Crossref, 2026-11-30). Compliance 3993.7 and 4074.3 for the 48 x 24 x 24 cantilever.

## Conjugate heat transfer (electronics cooling)

9. **Differentially heated square cavity.** G. de Vahl Davis, "Natural convection of air in a square cavity: a bench mark numerical solution", *International Journal for Numerical Methods in Fluids*
   **3** (1983) 249-264, doi 10.1002/fld.1650030305 (DOI confirmed with Crossref, 2026-11-30). Air, Pr = 0.71, hot left wall, cold right wall, the other walls insulated. Used: the average Nusselt number
   (1.118, 2.243, 4.519 for Ra = 1e3, 1e4, 1e5) and the largest vertical speed on the horizontal middle line (3.697, 19.617, 68.59 as `u L / alpha`). The Nusselt numbers for Ra = 1e4, 1e5, 1e6 are **confirmed in a later paper**; the Nusselt number at Ra = 1e3 and the speeds were
   **not read from the 1983 paper** (see "Verification pass" at the end). The values for Ra 5e4 and 2e5 in the benchmark records are interpolated between the table's points (log-log) and are not in the paper.

## External aerodynamics

10. **Laminar flat plate (Blasius).** H. Blasius, "Grenzschichten in Fluessigkeiten mit kleiner Reibung", *Zeitschrift fuer Mathematik und Physik* **56** (1908) 1-37 (the published pages are as the benchmark
    document gives them; **not verified**), and H. Schlichting and K. Gersten, *Boundary-Layer Theory*, 9th ed., Springer, 2017 (the edition is **not verified**; chapter on the laminar flat plate).
    Used: the mean friction coefficient of a plate of length L, `Cf = 1.328 / sqrt(Re_L)`.
11. **Circular cylinder at low Reynolds number.** S. C. R. Dennis and G.-Z. Chang, "Numerical solutions for steady flow past a circular cylinder at Reynolds numbers up to 100", *Journal of Fluid Mechanics*
    **42** (1970) 471-489, doi 10.1017/S0022112070001428 (DOI confirmed with Crossref, 2026-11-30). Drag coefficient 2.045 at Re = 20 and 1.522 at Re = 40 (numerical, unbounded flow); the two numbers are as the
    benchmark document gives them and were **not checked against the paper**. Fornberg (1980) gives more accurate values for unbounded flow
    (2.0001 and 1.4980); see "Verification pass" at the end.
12. **Wind-tunnel drag of a cylinder.** D. J. Tritton, "Experiments on the flow past a circular cylinder at low Reynolds numbers", *Journal of Fluid Mechanics* **6** (1959) 547-567
    (doi 10.1017/S0022112059000829, confirmed with Crossref, 2026-11-30). Named in the benchmark as the experimental comparison (about 1.5 to 1.6 at Re = 40, "a few percent above" the numerical values);
    the paper's numbers **were not re-read**, so no comparison with Tritton's values is claimed.
13. **NACA 0012 (named, not run).** I. H. Abbott and A. E. von Doenhoff, *Theory of Wing Sections*, Dover, 1959; C. L. Ladson, "Effects of independent variation of Mach and Reynolds numbers on the
    low-speed aerodynamic characteristics of the NACA 0012 airfoil section", NASA TM-4074, 1988. The benchmark of this airfoil was **not run** (`docs/benchmarks/external_aero.md`, section 4); the sources
    are listed because the script and the document name them.

## Not benchmarked against a source

Flutter (coming soon in the application: no benchmark yet; the sources the work will need are the AGARD 445.6 wing and the Goland wing, not used so far), rotating zones, the symmetry mirror and
the wall-layer view (no literature benchmark yet).


## Verification pass (2026-11-30)

What was checked after the list above was written, against what, and what is still not checked. "Crossref" is the public DOI registry (api.crossref.org): it confirms title, authors, journal, volume, issue, pages and year of a DOI, not the content. Papers behind a paywall could not be read, so their numbers are confirmed only where an open source quotes or reproduces them.

| Source | Citation details | Numbers used |
|---|---|---|
| de Vahl Davis 1983, IJNMF 3(3) 249-264, doi 10.1002/fld.1650030305 | **Confirmed** (Crossref: single author, issue 3, May 1983, pages 249-264) | Nu = 2.243, 4.519, 8.800 at Ra 1e4, 1e5, 1e6: **confirmed in a secondary source** (Gjesdal, Wasberg and Andreassen, arXiv:physics/0305049, Table 1; the same table gives the finer Hortmann et al. 1990 solution 2.245, 4.522, 8.825, so the benchmark is about 0.1 to 0.3 % from the finer solution). Nu = 1.118 and u,max / v,max = 3.649 (y 0.813) / 3.697 (x 0.178) at Ra 1e3, and 16.178 / 19.617 and 34.73 / 68.59 at 1e4 and 1e5: **not read from the paper**; an independent solution (E. F. Moore and R. W. Davis, NBSIR 84-2830, NIST, 1984, Table I) gives (from its scanned Table I, whose layout is partly garbled, so the column assignment is inferred) Nu 1.118, u,max 3.646, v,max 3.689 at Ra 1e3, Nu 2.244 / 4.526 at 1e4 / 1e5 and u,max 16.126, v,max 19.507 at 1e4: consistent within about 0.2 %, which supports the values but does not prove the paper's digits. One source quotes de Vahl Davis's Nu at 1e3 as 1.117, another as 1.118. |
| Hortmann, Peric and Scheuerer 1990, IJNMF 11, 189-207 (the reference list of the source above spells the third author "Scheurer") | Taken from the reference list of arXiv:physics/0305049 | Finer solution: Nu 2.245, 4.522, 8.825 at Ra 1e4, 1e5, 1e6 (as quoted by that paper). Not read. |
| Dennis and Chang 1970, JFM 42(3) 471-489, doi 10.1017/S0022112070001428 | **Confirmed** (Crossref: authors S. C. R. Dennis and Gau-Zu Chang; issue 3) | Cd = 2.045 at Re 20 and 1.522 at Re 40: **NOT confirmed**; the paper is paywalled and no open source quoting these two numbers was found. Ingham and Tang (J. Comput. Phys. 87, no. 1, March 1990) state that the drag coefficients of Dennis and Chang "are always a few percent higher than those given by Fornberg", which fits 2.045 against 2.0001 (+2.2 %) and 1.522 against 1.498 (+1.6 %) but is not a check of the digits. |
| **Fornberg 1980, JFM 98(4) 819-855 (added by this pass)** | Read in an open copy | "at Re = 20, CD = 2.0001 +- 0.0002; at Re = 40, CD = 1.4980 +- 0.0005" (unbounded flow, Richardson-extrapolated), and "Dennis (1976) ... Cd = 1.998 and 1.494" for Re 20 and 40. **These are the more accurate unbounded-flow values**: against them the application's cylinder drag (2.188 at Re 20; 1.622 to 1.644 at Re 40) is +9.4 % and +8.3 to +9.7 % high, more than the +7 % quoted against Dennis and Chang. |
| Tritton 1959, JFM 6(4) 547-567, doi 10.1017/S0022112059000829 | **Confirmed** (Crossref) | Not read; no comparison with its numbers is claimed. |
| Andreassen et al. 2011, SMO 43(1) 1-16, doi 10.1007/s00158-010-0594-7 | **Confirmed** (Crossref: Erik Andreassen, Anders Clausen, Mattias Schevenels, Boyan S. Lazarov, Ole Sigmund) | **Read in the author manuscript** (KU Leuven repository; not the typeset article): Fig. 3, sensitivity filter 216.81 / 219.52 / 222.29, density filter 233.71 / 235.73 / 238.31; Fig. 8, Heaviside filter **189.14 / 191.49 / 193.24**, for 60x20, 150x50 and 300x100 elements; volume fraction 50 %, penalisation 3; filter radius 0.04 x width (Fig. 3) and 0.03 x width (Fig. 8). The manuscript text gives the radii as "2.4, 6 and 16" for the three meshes, but 0.04 x 300 = 12 (the repository uses 12): a slip in the text, not in the values. |
| Ferrari and Sigmund 2020, SMO 62(4) 2211-2228, doi 10.1007/s00158-020-02629-w | **Confirmed** (Crossref; the volume, issue and pages are now checked) | **Read in arXiv:2005.05436** (Fig. 8): compliance 3993.7 (Neumann) and 4074.3 (Dirichlet) for the 48 x 24 x 24 cantilever. |
| Peterson / Roark polynomial for a plate with a central hole | Net-stress form quoted in lecture notes (M. E. Tuttle, University of Washington, "Stress Concentrations") **citing Roark's Formulas for Stress and Strain (2002)** | Ktn = 3.00 - 3.14 (2a/D) + 3.67 (2a/D)^2 - 1.53 (2a/D)^3 on the net stress: coefficients **confirmed to three digits** (the benchmark used 3.14, 3.667, 1.527; at d/w = 0.2 both give 2.5065 to 2.5066). Peterson chart number and Roark table and case numbers: **not verified**. |
| Blasius 1908, Z. Math. Phys. 56, 1-37 | Two bibliographies agree on volume and pages (one mirror lists the journal under the later name "Z. Angew. Math. Phys."; the 1908 journal is the Zeitschrift fuer Mathematik und Physik) | Cf = 1.328 / sqrt(Re_L) is the standard mean value (twice the local 0.664); recomputed by hand: Re_L = 197,889, Cf = 0.0029853, F = 0.016174 N. |
| Heisler 1947, Trans. ASME 69, 227-236, "Temperature charts for induction and constant temperature heating" | Two bibliographies agree | The benchmark used the exact series, not the charts. |
| Timoshenko; Roark tables; Blevins Table 8-1; Rao; Incropera (tables, equations, case letters); Carslaw and Jaeger; Abbott and von Doenhoff; Ladson (NASA TM-4074) | **Not checked** | The closed-form results that depend on them were recomputed by hand from the formulas and match: 1.5268 and 0.12610 mm; 53.44 W; 7.200 W and 60.00 C; 5.5514 W and 5.6213 W (fin); 0.016174 N; 104.4 Hz and 208.9 Hz; Kt 2.5065. |

**What this changes.** (1) The Andreassen compliances and the Ferrari and Sigmund values are now read from the papers. (2) The cavity table is confirmed for Ra 1e4 to 1e6 and supported, not proven, for Ra 1e3 and the speeds. (3) The cylinder reference was the less accurate of two: Fornberg's unbounded-flow drag is lower than Dennis and Chang's, so the application's cylinder drag error is about +8 to +10 %, not +6.5 to +8 %; the benchmark documents still quote the Dennis and Chang comparison and are not changed by this note. (4) The Dennis and Chang numbers themselves remain unconfirmed.
