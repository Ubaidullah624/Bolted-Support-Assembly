# Reproduction guide

## Software and starting state

- ANSYS Workbench / Mechanical Student 2027 R1 (version used in the original runs).
- Start with one fresh Static Structural system. Import `CAD/bolted_support_assembly.step` as four separate solid bodies, without shared topology.
- Engineering Data: Structural Steel (E = 200 GPa, nu = 0.30, density = 7850 kg/m³); Bolt Steel - Elastic (E = 210 GPa, nu = 0.30, density = 7850 kg/m³).
- Mechanical scripts are for the built-in IronPython Scripting editor, not standalone Python. They are sequential and generally not safe to run twice. Save checkpoints before changes.
- Optional original CAD regeneration: run `python Scripts/generate_cad.py` in a Python environment with CadQuery installed. The unchanged script writes to `Scripts/CAD/`; the original STEP is already included under `CAD/`.

## Sequence

1. **01_scope_geometry.py**: validate four solids; create 17 face selections and four body selections. Confirm named scopes visually.
2. **02_materials_and_contacts.py**: assign materials, suppress automatically generated contacts and create nine intended frictional regions (mu = 0.20). The original run reached the final name-prefix check and raised an exception because Mechanical automatically renamed the contact regions. Do not blindly rerun. Run **02_verify_contacts.py**; in the original model there were 23 total, nine active frictional and 14 suppressed. Verify each active source/target pair, friction coefficient, formulation and zero offset.
3. **03_preload_and_mesh.py**: apply fixed end faces, +X service force, 20 kN pretension per bolt in step 1 and locked adjustment in step 2. Use 6 mm global and 3 mm bolt/bore sizing. Inspect initial contact tool: five seating contacts closed, four bore contacts near-open at approximately 0.6 mm clearance. No significant initial interference.
4. **04_baseline_solve.py**: solve the elastic-material, nonlinear-contact baseline; inspect solution status, equilibrium, contact and working loads.
5. **05_mesh_verification.py**: repeat with 6/3, 5/2.5 and 4/2 mm global/local mesh sizes. Compare global response and local peaks independently.
6. **06_local_hotspot_verification.py**: use global 4 mm, bolt/bore 2 mm, bracket root 1.5 mm and web 2.5 mm. Check peak sensitivity; do not infer convergence from the single targeted case.
7. **07_preload_friction_study.py**: restore 5/2.5 mm, compare 20 kN each and mu 0.20 baseline, 10 kN each and mu 0.20, then 20 kN each and mu 0.10 at bracket-base interface only. Other contacts retain mu 0.20. The model retains the last case at the end.
8. Add **Bracket Steel - Bilinear** in Engineering Data: density 7850 kg/m³, E 200 GPa, nu 0.30, bilinear isotropic hardening yield 250 MPa, tangent modulus type **Total**, tangent modulus 1 GPa. Refresh Mechanical.
9. **08_elastoplastic_cycle.py**: assigns the new material to bracket only, restores baseline preload/friction, retains medium mesh and runs four load steps: preload, 5 kN service, 10 kN overload, zero external force. Pretension adjustment remains locked after step 1. Time is a static load parameter, not a dynamic history. Check all four rows and contours; zero working-load probe value at the force-controlled preload step is not zero applied pretension.

The scripts enforce a conservative 120,000 node/element guard for the original Student setup. Mesh counts may change with release or meshing defaults. No license bypass is required.

## Original result exports

| Stage | Directory prefix | CSV |
|---|---|---|
| Baseline | baseline | baseline_summary.csv; base_reaction.csv |
| Mesh verification | mesh_verification | mesh_results.csv |
| Targeted refinement | hotspot_refinement | hotspot_results.csv |
| Sensitivity | preload_friction | sensitivity_results.csv |
| Overload/unload | elastoplastic_cycle | cycle_results.csv |

The exports are under `Results/`; each contains the genuine run outputs. New runs write a timestamped subfolder under the user's `CAE_BoltedSupport_Results` directory. The supplied original result files should not be overwritten. Use the report for the interpretation of contact gap, sliding and local peak limitations.
