# Queue network requirements and staged implementation

## 4. Requirements traceability matrix

Stable approved requirements. Test files below provide the executable mapping; see verification notes for run evidence. Several property/feedback checks share test functions rather than one test per ID.

| ID | Acceptance criterion / measurable oracle | Proposed test(s) | Implementation | Stage |
|---|---|---|---|---|
| QN-001 | Public simulator imports; one-node P=0 matches scalar queue_depth, arrivals, capacity, removal, unused; irregular and zero horizon; cancellation at 1e16 | test_single_node_matches_scalar; test_independent_nodes_match_scalar | network.py, reflected.py | 1 |
| QN-002 | Strict finite nonnegative inputs and shapes; reject N=0, ragged, bool/str/complex, nonfinite, negative, nonincreasing time, misaligned controls | test_invalid_inputs [parametrized]; unit/test_queueing_network_inputs.py | _inputs.py, routing.py | 1 |
| QN-003 | Immutable arrays/provenance, no input mutation, exact replay for same inputs on same environment | test_immutable_deterministic_result | network.py, _inputs.py | 1 |
| QN-004 | Half-open irregular grids; zero-duration forecast; no banking; constant/scheduled capacities and sources retained | test_left_interval_capacity_change; test_zero_horizon; test_no_capacity_banking | network.py | 1 |
| QN-005 | Static row-origin routing, row sums <=1, exits; accept positive-exit path through intermediate nodes; reject closed class, negative or superunit fractions | test_routing_contract; unit/test_queueing_routing.py | routing.py | 2 |
| QN-006 | Tandem from zero, a=[20,0], mu=[15,10], P01=1 gives q(10)=[50,50], removals [150,100], exits [0,100] | test_tandem_analytical | network.py, _network_solver.py | 2 |
| QN-007 | Split 10 into 6/4, downstream capacities 5/3 -> after 2s q=[0,2,2]; merge 4+6 into capacity 7 -> backlog 3/s; orientation invariant under relabeling | test_branching; test_merging; property/test_queueing_network_invariants.py::test_permutation_equivariance | network.py | 2 |
| QN-008 | Nodes never negative; each interval departure <= capacity and available work, unused >=0; complementarity/fixed point residual within declared tolerance | test_nonnegative_work_conserving; property/test_queueing_network_invariants.py::test_event_oracle_and_network_invariants | _network_solver.py | 2 |
| QN-009 | Local and global mass; audit independently detects one-field corruption (depth, removal, unused, routed, exits), negatives, zero horizon negative initial depth | test_network_audit_and_corruption; property/test_queueing_network_invariants.py::test_event_oracle_and_network_invariants | network_validation.py | 2 |
| QN-010 | Feedback P01=1,P10=.5; a=[4,0], mu=[10,10], q0=0,h=1 -> D=[8,8], q=[0,0], exit=[0,4]; self-loop .5 with a=4,mu=10 -> D=8, exit=4 | test_feedback_analytical; test_self_loop | routing.py, _network_solver.py | 3 |
| QN-011 | Empty with no arrivals yields D=0 even feedback; recirculation return not double-counted; closed cycle rejected | test_no_phantom_circulation; test_routing_contract; unit/test_queueing_routing.py | _network_solver.py, routing.py | 3 |
| QN-012 | Near-closed open topology: correct within tolerance or explicit numerical failure; imbalanced gross/net, tiny positive edges, overflow, active-set degeneracy tested | test_near_closed_and_precision; test_numeric_fail_closed; unit/test_queueing_network_solver.py | _network_solver.py | 3 |
| QN-013 | Constant controls agree at common grids h,h/2,h/4 within tolerance, including depletion and feedback; compare independent event oracle (not self-comparison alone) | test_constant_control_subdivision; property/test_queueing_network_invariants.py::test_event_oracle_and_network_invariants | _network_solver.py | 4 |
| QN-014 | Ramp benchmark converges to analytical q(t); errors halve under grid refinement; do not promise order on arbitrary discontinuous input or hide grid misalignment | test_ramp_convergence | network.py | 4 |
| QN-015 | Installed API, source/wheel packaging, docs and __all__ agree; keep legacy scalar and RK4 tests, no new runtime dependency | integration/test_queueing_network_installation.py; integration/test_queueing_compatibility.py; integration/test_queueing_network_public_api.py | __init__.py, docs, workflows | 5 |
| QN-016 | No claim of empirical validation; provenance/arrival label and sampled-peak semantics documented; synthetic examples runnable | test_provenance_labels; integration/test_queueing_network_public_api.py::test_example | examples/, docs/ | 5 |

Suggested additional properties: seeded random rational P with openness guaranteed by each row's positive exit for most draws; explicit graph fixtures with zero exit on some rows. Generate both sparse and dense, zero capacities, empty and nonempty initial queues, irregular h, one-node and n>1, fractional input. Check permutation equivariance, P=0 equivalence, no phantom flows, local and total mass, bounds and independent tiny-network rational oracle. Avoid unjustified monotonicity of an individual downstream queue under increased upstream capacity or changing routing; a bottleneck can migrate.

## 5. Approved staged acceptance-test-driven implementation plan (historical design)

### Stage 0 — approval and baseline (no work until approved)
Recheck main SHA; if changed, reconcile paths/API; create isolated working branch only after approval. Inspect repository instructions. Use Python 3.13/3.14. Install editable or wheel in isolated venv; record OS, dependencies, commit, commands and errors. Run full baseline suite with -q -rs, also record installed-wheel test status. If failure, establish whether baseline or regression; don't waive failing tests silently. Create docs/queueing_network_functional_specification.md, docs/queueing_network_technical_specification.md, docs/requirements_traceability.md from this approved proposal (distinct network section/file if needed).

### Stage 1 — minimal public contract and independent nodes (QN-001..004)
RED: failing scalar equivalence, invalid inputs, shape/immutability/provenance, capacity changes and empty horizon acceptance tests. GREEN: add only matrix inputs, capacity normalization, result, simulator export and P=0 scalar delegation; no network coupling yet. REFACTOR: reuse validators, do not alter legacy contracts. Gate: focused tests and applicable existing suite pass. Commit stage only if authorized.

### Stage 2 — routing, DAG flows and conservation (QN-005..009)
RED: analytical tandem/merge/branch, local/global balance, bad routing and corrupted audit tests. GREEN: add static routing validation, active-set solver (initially verify acyclic fixtures), independently implemented audit. REFACTOR: separate graph validation, private solver and result assembly. Gate: analytical fixtures match, both audits and property checks pass; no clipping or banking.

### Stage 3 — open feedback and numerical robustness (QN-010..012)
RED: feedback analytical and pure no-input loop, self-loop, closed communicating class, near-closed numerics, high dynamic range. GREEN: enable validated feedback and solve coupled constraints simultaneously; fail closed if ill-conditioned; independent rational reference small cases. Gate: correct exit mass, no phantom circulation, inspect residuals and error context, old tests unchanged.

### Stage 4 — mathematical verification (QN-013..014)
RED: independent continuous depletion-event reference and grid tests before optimization. Fixtures: tandem q0=[1,0], a=[0,0], mu=[2,1], P01=1. At t=.5 q=[0,.5], at t=1 q=[0,0]; coarse grid [0,1] must match endpoints but cannot report true intermediate peak. Multi-node constant-input examples must include simultaneous depletion, circulation, capacity changes aligned at grid knots. For ramp, on [0,1] tandem P01=1, q0=0, external a=[4,0], mu1=1+t, mu2=1: exact q1=3t-t^2/2, q2=t^2/2. Left-sampled mu on h=1/8,1/16,1/32,1/64 gives max endpoint component error h/2 at t=1, observed p=log2(E_h/E_(h/2)) approximately 1 (proposed 0.95..1.05); test analytic errors within tolerance. Constant schedules should have grid-invariant endpoints up to rounding if proof passes; do not infer convergence order from near-zero errors. Gate: document mathematical argument, independent oracle, subdivision and ramp results. If exactness proof fails, revise solver/claim and seek approval for changed semantics.

### Stage 5 — documentation, integration and packaging (QN-015..016)
Finalize queueing exports and synchronize the machine-readable index; add example and scientific limitation notes to README, agent-guide, llms.txt, AGENTS.md, changelog. No nested sdmodeler directory. Build and inspect wheel/sdist (includes all queueing modules), twine check --strict, cffconvert --validate, pip check. Verify fresh installed distributions out of checkout, test imports and run synthetic example. Run full installed-wheel matrix Linux/Windows x Python 3.13/3.14; no skips; baseline 73 is a floor, compare actual collected count to expected baseline plus new tests and retain JUnit evidence. Verify sdist install separately. Do not invoke old version release publication; nonpublishing verification only. Present commands/results, limitations and draft PR only if approved. Separate approval for merging, version selection and publishing.

### Stage 6 — separate empirical research (not a release gate for software-verified alpha)
Instrument a two-stage then three-stage software application. Record accepted/enqueued arrivals, waiting depth, service starts/completions, route transitions, worker capacities, clocks and event loss separately. First compare against synthetic analytic and independent discrete-event reference, then held-out workload experiments with ramp, bursts, feedback and capacity changes. Predeclare model inputs: known future offered/admitted schedule vs retrospective; align clocks and samples; fit capacities on training/independent calibration only; freeze run identities and training scales; score fixed uniform evaluation grid and report undefined normalization/failures. Per-node errors and aggregate equal-node/equal-run summaries must be defined in advance (don't pool heterogeneous queue units). Compare independent single stations, conservation-constrained network, and later constrained SINDy/NARX only with equal forecast information. No actual workload experiments, predictive claims or production certification in this proposal.


## Implementation verification — 2026-12-31

Environment: Linux, Python 3.13.5, NumPy 2.6.0, pytest 9.2.0, PySINDy 2.1.0.
Audit baseline source files were pinned to commit 9eff6210 and all 49 retrieved
text blob hashes matched the GitHub tree. No empirical observations were used.

| Gate | Actual result |
|---|---|
| Baseline editable full suite | 72 passed, 1 expected installed-wheel skip |
| Independent network acceptance RED/GREEN | 18 failed before implementation; 18 passed after |
| Routing and audit RED | 6 failed (18 passed) |
| Feedback/numerics RED | 5 failed (24 deselected) |
| Coupled acceptance GREEN | 29 passed |
| Analytical and property/unit verification | 42 passed, including 105 independently enumerated continuous-event fixtures for 1–3 nodes |
| Full editable suite | 116 passed, 2 expected installed-wheel skips |
| Build | Wheel and sdist succeeded using --no-isolation after the host's ensurepip absence blocked isolated build |
| Distribution metadata | Both strict Twine checks and CFF validation passed |
| Fresh wheel suite with SDMODELER_WHEEL_PYTHON | 118 passed, zero skips; dependency check passed |
| Fresh sdist reinstall | Dependency check and synthetic tandem example passed |

Commands included uv venv --python /usr/bin/python3.13, uv pip install -e
'.[dev]', python -m pytest -q -rs (focused and full), python -m build
--no-isolation, python -m twine check --strict, cffconvert --validate, uv pip
check, and python examples/queue_network.py from outside the source checkout.
PySINDy emitted four NumPy typing deprecation warnings; no test failure.
Windows/3.14 coverage is pending the nonpublishing workflow. Version remains
0.2.0 in development metadata; no release publication or real software
predictive validation has been performed. Exact rational fallback may cost
substantial time for large dense networks; benchmarking remains deferred.
