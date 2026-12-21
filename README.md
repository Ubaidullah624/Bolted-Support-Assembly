# Nonlinear FEA of a Preloaded Bolted Steel Support

**Ubaidullah — M.Sc. Digital Engineering, Bauhaus-Universität Weimar**

Independent CAE portfolio study | ANSYS Mechanical Student | Python / IronPython | CadQuery

## Engineering problem

A two-fastener T-bracket transfers a lateral load into a supported steel base. The study investigates how mesh resolution, installation preload, interface friction and overload affect the response. The goal is to understand load transfer, not to certify a real joint.

[Read the technical report (PDF)](Reports/Bolted_Support_Technical_Report.pdf)

![Targeted refinement: equivalent stress at 5 kN](Results/hotspot_refinement_20261218_191609/max_assembly_stress.png)

## Model and methods

- Original parametric four-solid CAD assembly; simplified smooth M12-sized fasteners with integral heads and nuts.
- Nine explicitly scoped frictional contacts, including four clearance bore interfaces; augmented Lagrange, large deflection and quadratic elements.
- Two fixed base ends, 20 kN preload per fastener, locked adjustment and 5 kN lateral service force.
- Four mesh configurations, independent preload and joint-friction variations, and a four-step elastoplastic overload/unload study.
- Automated geometry scoping, contact setup, load definition, mesh changes, solving and CSV/PNG export using Mechanical scripting.

## Selected results

| Quantity | Result |
|---|---:|
| Medium mesh maximum displacement at 5 kN | 0.20327 mm |
| Medium to fine change in maximum displacement | 0.26% |
| Targeted refinement bracket peak stress | 206.88 MPa |
| Change in bracket peak stress, fine to targeted | +16.53% |
| Baseline interface peak sliding distance | 8.40 µm |
| Halving preload: change in peak sliding distance | +67.8% |
| Halving joint friction: change in peak sliding distance | +128.3% |
| Residual mean load-face X displacement after 10 kN overload | 0.01347 mm |
| Retained peak equivalent plastic strain | 0.02727% |

The displacement is relative to the preloaded state for the residual metric only. The reported sliding is a local contact result, not evidence that the whole joint underwent gross slip. The overload uses an assumed bracket yield strength of 250 MPa and total tangent modulus of 1 GPa.

![Residual equivalent plastic strain after unloading](Results/elastoplastic_cycle_20261218_201111/step4_bracket_plastic_strain.png)

## Engineering interpretation

Global displacement and bolt working loads were relatively mesh-stable, but local peak stresses were not fully converged. Lower preload and lower joint friction increased local sliding. The 10 kN overload caused localized retained plastic strain; residual displacement also includes frictional contact effects. Global reaction equilibrium was checked against the applied load. No physical test correlation, production release, bolt-strength certification or VDI 2230 / FKM compliance is claimed.

## Repository contents

- `CAD/`: original STEP, geometric manifest and CAD preview.
- `Scripts/`: CAD generator, eight ANSYS Mechanical stages and contact diagnostic.
- `Results/`: original ANSYS CSV tables and PNG contours for all five export sets.
- `Reports/`: technical report with results, plots, analytical checks and limitations.
- [REPRODUCE.md](REPRODUCE.md): execution sequence and modeling assumptions.

Original solver exports are preserved. Report tables round values for readability. The project is intended for educational and portfolio use; native Workbench archive is distributed separately when available.
