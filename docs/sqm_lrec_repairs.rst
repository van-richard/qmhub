SQM character input and LREC support
====================================

The candidate repairs described here address SQM namelist compatibility and
LREC support selection. The LREC change can alter numerical results near the
cutoff; future trajectories may differ. Validation of a backend derivative,
the complete QMHub response, and an Amber MTS trajectory are separate checks.

SQM method serialization
-------------------------

``qm_theory`` is a Fortran character namelist value. The SQM template previously
wrote the default or configured bare method directly, for example
``qm_theory = pm6``. GNU Fortran's namelist reader can reject this as an unknown
namelist object. The template now serializes that value as
``qm_theory = 'pm6'``. An INI configuration can continue to contain::

   [low]
   qm_theory = pm6

Valid single- or double-quoted Fortran character literals are retained after
trimming surrounding whitespace, including doubled quote escapes. Empty,
non-string, malformed, or trailing namelist text is rejected with ``ValueError``.
The caller's options dictionary is not modified. This change does not choose a
new method or alter numeric controls such as ``qmmm_int``, ``scfconv``,
``tight_p_conv``, or ``itrmax``.

LREC support and arithmetic
---------------------------

Let ``d`` be QMHub's effective QM-to-site distance and ``R`` its configured
cutoff. The near-field selector previously removed sites at ``d >= R - 1e-5``
(in angstrom), while the LREC switching weight generally remains nonzero there.
Removing a weighted projection column at that location can introduce a finite
energy or gradient change. The LREC selector now retains sites strictly inside
``d < R``. Selection for ``shift``, ``switch``, and the legacy private-helper
default is unchanged.

In the ordinary switching region, define ``u = 1 - d/R``. The LREC weight is
evaluated in the algebraically equivalent factored form

.. math::

   w = u^2(3-2u)(2-3u^2+2u^3), \qquad d < R.

This avoids subtracting two nearly equal numbers when the weight approaches
zero. The LREC weight and its analytic derivative are explicitly zero at and
beyond the cutoff. The existing MM1 override below 0.8 angstrom is retained.
The cutoff, pseudoinverse ``rcond=1e-8``, projection equations, link-atom
Jacobians, periodic electrostatics, units, and gradient signs are unchanged.
Inside the original support, value differences are bounded by roundoff in the
regressions; the original analytic derivative expression is retained there.

Measured local evidence
-----------------------

A controlled synthetic, nonperiodic model compares including and excluding the
same site at identical geometry. At the old 10-angstrom cutoff's trim surface
``d=9.99999``, the original maximum gradient difference was
``4.9511e-10`` hartree/bohr. This is **below** the campaign criterion of
``1e-5`` hartree/bohr. It demonstrates a finite support mismatch, not a failed
numerical gradient test at that criterion or a quantified production error.

With the candidate's automatic selector, that site is retained. At the true
support boundary, the synthetic same-geometry include/exclude gradient
difference is ``3.7405e-18`` hartree/bohr. The candidate's tested smooth-side
finite-difference error is at most ``2.2290e-12`` hartree/bohr. These synthetic
results do not validate Q-Chem, native PME, SQM, an enzyme, or an Amber run.

The local regression suite includes 22 SQM serialization cases and 12 LREC
support/projection cases. It checks immutable options, valid and invalid
quoting, old-interior roundoff parity, exact outside-support zeros, non-LREC
selection parity, zero-weight projection columns, site ordering, and complete
synthetic model derivatives across the former trim and true support surfaces.
The complete source suites passed 153 tests on the baseline candidate and 156
on the MLPUI candidate. Each had two explicit skips because its source checkout
does not contain the helPME extension; these are not installed-native PME passes.
Run the focused regressions from the candidate checkout with::

   python -m pytest qmhub/tests/test_sqm_template.py qmhub/tests/test_cutoff_support.py

Candidate integration record
----------------------------

This is the scientific candidate-qualification snapshot for Cimarron campaign
``20261209T174403Z`` under Slurm account ``sa-pi1-zyang2-1``. Selected derivative
and workflow checks, including 100-step startup in each selector, have completed.
It precedes source publication/promotion, public module activation and archive
cleanup; later deployment receipts are separate. Both selectors run Q-Chem/SQM
here, so the MLPUI-environment pass does not validate a learned potential.
The installed native Sander, SQM, Q-Chem and helPME binaries are retained from
the qualified preceding deployment.

Both candidates passed 34 installed focused regressions and native PME checks
in ``60335``. Job ``60354`` passed six water cases per selector: serial and
16-rank MPI transport, communication modes 0/1/2, and serial/MPI six-step
MTS/SINR. Amber physical-force transport parity was zero. This fixture contains
192 physical atoms but exports only 3 QM and 12 selected MM entries to QMHub.
FIFO identities are inferred from native-coordinate captures and the initial
exchange because FIFO does not archive per-step text inputs. The corrected
assessment preserves both the physical and exported atom counts; it does not
change a scientific parameter or provide a new finite-difference certificate.

Both profiles passed historical I-PpoI reprocessing in ``60347`` and six-step,
16-rank MTS/SINR startup in ``60353``. All six observer/integration steps, finite
logged energies and temperatures, restraints, coordinates, velocities, updated
SINR/restart state and the implemented MTS combination were checked. The
94,853-atom initial SINR state was copied unchanged. Temperature uses SINR's
noncanonical velocity convention, with a finite-value check rather than a
requirement for an exactly 300 K reported value. These short runs do not
establish equilibration or long-trajectory stability.

The selected rebuilt periodic QMHub physical responses in ``60343`` use
``0.003/0.001 bohr`` stencils for QM385-x and MM382-x/y/z. All selected fine
errors and step-size corrections satisfy ``1e-5 hartree/bohr``. The largest
fine error is ``8.64e-8`` for PM6 and ``6.19e-8`` for B3LYP-D3(BJ), across the
two environments. However, MM382-x crosses near-field membership, so its
original ``UNVERIFIED`` verdict is retained. These are complete rebuilt QMHub
contributions with physical link Jacobians, not the full Amber classical potential or all 204
QM/link components.

Separate continuation ``60408`` reports ``PASS_ACTUAL_CUTOFF_RESPONSE`` for
each matching model/selector, using 36 identity-replayed original endpoints
and 16 new endpoints. Physical MM382-x crosses physical site 3121 (zero-based
exchange index 3154) at the true support surface while rank remains 68. Maximum
fine error is ``3.343e-8`` hartree/bohr, full physical-gradient limit gap
``9.409e-8`` hartree/bohr and extrapolated energy jump ``3.638e-11`` hartree.
The unchanged gradient and energy/noise criteria pass with only the expected
support change. This separate full energy/gradient response qualifies the
matching crossing for its gate; original component ``UNVERIFIED`` labels and
NumPy-Boolean serialization failures are preserved. Independent raw review is
complete for all 52 native endpoints. This does not overwrite the earlier
failed processes or historical crossing labels.

Four final extended reports from completed job ``60343`` pass near MM4662-x,
switching MM1019-x, far MM60028-x, reactive O409-x and Mg6229-x under both models
and selectors. Support and projection rank are unchanged in those stencils.
Maximum fine errors are ``6.88e-8`` hartree/bohr for PM6, ``8.47e-8`` for baseline
high level and ``9.56e-8`` for MLPUI-selector high level; the largest step-size
correction is ``7.91e-8`` hartree/bohr. These additional selected checks satisfy
the unchanged ``1e-5`` criteria, without resolving the separate MM382-x crossing
or qualifying the complete Amber potential.

Fresh unchanged legacy TP checks passed in ``60373`` for both selectors,
including saved energy/gradient cache and raw-scratch parity. That script uses
B3LYP/6-31G*, SCF convergence 9 and no explicit D3 request. Its historical
``forces`` arrays are positive wrapped-coordinate QM-subset gradients. They are
not negative forces or independent certification of physical input-coordinate
mapping. An independent audit accepts six actual paired WTP products and all
12 native endpoints from job ``60343``: captured energy, analytic QM gradient,
scalar ESP and signed field reproduce their caches bitwise, with frame/config,
installed-source, native-binary and runtime-trace identities bound. This is
extraction/execution coverage, not independent finite-difference accuracy. Only
three of 23,100 frames per selector are present; no production-data PMF is fit.
Actual final-MBAR job ``60359`` passed combination and explicit incomplete
inventory with zero electronic calculations: 23,097 missing frames per selector
are reported and no fit is attempted. That preserved inventory-only revision is
separate from the final uncertainty/output-gate qualification.
Separate final-MBAR job ``60376`` passed 19 synthetic numerical/join/CLI tests,
with no electronic calculations or production-data PMF.

.. list-table:: Qualification evidence and deployment boundary
   :header-rows: 1
   :widths: 32 20 48

   * - Layer
     - Status
     - Scope
   * - Installed regressions, native PME and water transport
     - PASS, scoped
     - 60335 and 60354; native execution, reader/transport consistency and
       short serial/MPI MTS/SINR.
   * - Enzyme reprocessing and six-step MTS/SINR
     - PASS, scoped
     - 60347 and 60353; exact export and complete six-step startup.
   * - Selected high/low physical response
     - Numeric criteria pass; historical crossing UNVERIFIED retained
     - Separate same-model/profile 60408 cutoff energy/full-gradient/rank/noise
       qualification and independent raw review pass.
   * - Extended near/switching/far and reactive coordinates
     - PASS, selected
     - Five additional x components per selector/model in completed 60343;
       unchanged support/rank, excluding full Amber classical potential.
   * - Separate 100-step MTS/SINR
     - PASS, 0.1 ps per selector
     - 60411, all observer/integration steps, finite full state, raw native
       packets and implemented MTS combination; independent review passed.
   * - Production installation and publication
     - Separate subsequent deployment phase
     - Candidate checks do not themselves promote active source or release
       the 42-window production run. Deployment receipts are a separate phase.

Job ``60411`` used unchanged production MTS2/SINR, restraint and Ewald settings
with 16 MPI ranks and default communication mode 2/FIFO. Each 100-step run at
``dt=0.001 ps`` is only ``0.1 ps``. Both complete observer steps 0--99 and Amber
steps 1--100, finite full trajectory/restart/SINR state, all 100 implemented MTS
formula checks and raw-output validation. Independent review checks all 51 raw
Q-Chem sets and 98 SQM conversions per selector. The compute proof covers all
51 high-level cache comparisons; independent local reconstruction checks four
high cached vectors and six full MTS vectors, not every cached vector. The
unchanged initial SINR state and updated zero-based final header 99 are checked.
This is short startup, not equilibration, long-run stability or full Amber-force
coverage. The scientific-qualification ledger totals 17,391 node-seconds across
20 terminal allocations; later deployment costs have separate actual receipts.

Analytic derivatives and numerical checks
-----------------------------------------

Q-Chem supplies analytic QM gradients in binary ``131.0``; QMHub reads them
rather than generating them by finite difference. ``99.0`` supplies energy and
modern ``1521.0/329.0`` supply external-charge potential/field, with the reader's
field-sign conversion. Legacy ``5001.0/5002.0`` coverage is separate saved-output
replay. Extraction/cache parity, a fixed-embedding backend derivative, rebuilt
QMHub physical response, Amber mapping and a trajectory startup are different
validation layers. Finite differences independently test selected responses;
an MTS kick is assessed through its implemented high/low formula, not through
a finite difference of its instantaneous reported energy.

Preserved water PME and PLUMED limits
-------------------------------------

The original six-atom native Amber full-potential check failed numerically at
about ``2.93e-4 hartree/bohr``. Classical/dummy controls reproduced the issue.
Removing the reciprocal mean-force projection alone left a coarse-PME residual
near ``3e-5 hartree/bohr``. A separate full high-Q-Chem water diagnostic in
``60125`` passed at ``3.31e-9 hartree/bohr`` using jointly refined mesh, order and
direct-sum tolerance with ``netfrc=0``. This does not isolate a mesh-only effect,
change production Ewald settings or establish full production-enzyme accuracy.
The original coarse failure remains visible. A separate tiny-fixture MPI16
neighbor-capacity failure is also retained; the added 192-atom water fixture
provides the intended transport coverage.

The preceding deployment's approved three-literal PLUMED correction addresses
a different error: default-real unit constants were rounded before assignment
to double precision. Jobs ``60119`` and ``60123`` installed and qualified that
change without rescaling the physical oracle. All 32 required water checks
passed; observed distance/bias/charge checks now agree within their unchanged
criteria. Energy-literal precision is supported by source/build identity,
while the float32 force regression cannot independently resolve its old
roundoff. The current SQM/LREC repairs do not modify those compiled binaries.
