# Network technical specification

Approved model; implemented for version 0.3.0.

## 3. Technical specification

### 3.1 Model

Use column vectors q(t), a(t), d(t), mu(t) and P[i,j] = fraction of node i's removals sent to node j. P nonnegative and substochastic by row; e=1-P*1 gives exit fractions. The open condition (every node reaches a positive exit) is equivalent in exact arithmetic to spectral radius rho(P)<1. Use reverse graph reachability from exit nodes for validation; avoid accepting a closed graph from a numerically inaccurate eigenvalue. Compute row sums carefully; reject represented sums exceeding one, including rounding-sensitive cases; document binary float interpretation and never silently normalize. Near-closed but valid networks can be ill-conditioned: fail explicitly if verification cannot certify numerical results.

dq/dt = a + P^T d - d = a - (I-P^T)d.
0 <= d <= mu, q >= 0, q_i*(mu_i-d_i)=0 (a.e.).
At an empty node, solve flows simultaneously: d_i=min(mu_i, a_i+(P^T d)_i); on a positive node d_i=mu_i. This is work conservation, not scalar clipping applied independently to coupled ODEs.

Let unused cumulative capacity L(t)=integral(mu-d) ds. Then q(t)=q(0)+integral(a-(I-P^T)mu) ds+(I-P^T)L(t), L nondecreasing, increases only at q_i=0. This is oblique reflection, not independent coordinate reflection.

Summing over nodes cancels internal routed flows:
sum(q(t))-sum(q(0)) = integral sum(a) ds - integral e^T d ds.
A request-equivalent can visit a node repeatedly, so sum removals is not sum external exits. Positive backlog may grow indefinitely when overloaded; openness is not traffic stability.

### 3.2 Conservative interval solve

For each interval h>0 let A=h*a, C=h*mu, B=q_k+A, D=integrated removals. Define:
D = min(C, B+P^T D) componentwise;
R=P^T D, X=e elementwise D, U=C-D;
q_(k+1)=q_k+A+R-D.

This enforces 0<=D<=C, D<=B+R, q>=0 and q_(k+1,i)*U_i=0. C neither banks nor carries forward. The min map has a unique fixed point: because rho(P)<1, it is contractive in an appropriate weighted sup norm. P=0 reduces exactly to the existing scalar reflected step and all gross flow identities.

For piecewise constant inputs and instantaneous open routing, the interval balance is a candidate exact grid-endpoint representation, not a claim about intermediate trajectories. Verification obligation: construct the continuous solution by solving instantaneous departure rates at empty nodes, allowing positive nodes to run at capacity and advancing to the next depletion event or interval end. As empty constraints become active, upstream instantaneous output rates cannot increase within a constant-input interval (the monotone map gives this result); an initially empty node that builds a queue already has capacity removal. A node that drains remains empty for that interval. Thus for a node that ends positive its capacity was used throughout; a node ending empty has used its available mass. This yields the integrated min equation and uniqueness. Treat this as a proof obligation for review and verify with an independent event-based oracle and subdivision tests before describing grid endpoints as exact. The event-oracle and subdivision fixtures support this endpoint representation; state sampled peaks separately from true within-interval peaks. Ramps require piecewise-constant approximation.

### 3.3 Numerical algorithm

Implemented algorithm: deterministic finite active-set solver per interval, plus scalar fast path. Start with D=C and all capacity-constrained nodes S. Find nodes whose available mass B+P^T D is strictly less than C; add those to underfed set V, remove them from S. Solve for D_V using (I-P_VV^T) D_V = B_V + P_SV^T C_S, keep D_S=C_S. Repeat until no new underfed nodes. Under exact arithmetic, the inverse on any subset is nonnegative, updates cannot increase D, and underfed nodes remain underfed; there are at most N additions (up to N solves). Document inequalities, deterministic index order and tolerance handling. Verify the complementarity/fixed-point conditions independently on termination rather than relying on active-set membership alone.

Alternative mathematical reference for small cases: start D_lower=0, D_upper=C and apply the same min map with simultaneous Jacobi updates; endpoints enclose the unique fixed point in exact arithmetic. For test oracle, use fractions.Fraction / high-precision Decimal or exhaustive active subsets on small matrices, and an independent continuous-depletion solver. Do not use production active-set helper as its oracle.

Numerical policy:
* Use float64, checked finite products, differences and sums; math.fsum where summing differently signed masses can preserve meaningful residuals. Use existing scalar step for P=0, including q=1, a=mu=1e16 cancellation case.
* Row-sum and conditioning checks must be explicit. Use numpy.linalg.solve rather than inverse. Verify residuals; proposed guard for float64 linear solves: cond_2 * eps <= 1e-8, plus residual and independent bound checks. If not satisfied, use a robust higher-precision strategy with documented bounds or fail closed with NetworkNumericalError, never claim success from a small backward residual alone. This conservative guard is a proposed engineering policy, not a mathematical threshold.
* Audit uses existing 1e-12 jobs + 1e-12 relative*max magnitude baseline per equation. Also test absolute small-backlog accuracy independently at extreme gross flows; do not excuse lost small queues with gross-scale tolerance.
* No unconditional max(0,q) correction. Roundoff-only negative state within a documented representational bound may be snapped to zero if independently audited, residual retained and explicit correction recorded/diagnosed; otherwise fail. Prefer stable net-rate expressions for small backlogs, check representability (including underflow of strictly positive products if mass loss is material). If the network generalization cannot meet cancellation oracle, fail explicitly rather than silently erase mass. Numeric tolerances must not be used to treat genuinely positive routing edges or exit fractions as zero.
* Reject input failures with existing TypeError/ValueError/OverflowError patterns. Solver nonconvergence, ill-conditioning or uncertifiable arithmetic -> NetworkNumericalError (ArithmeticError subclass; interval index and reason), no partial successful result. Propagate arithmetic overflow as OverflowError with interval context. A zero horizon returns initial state and empty interval arrays. No step guesses when input has gaps.
* Complexity dense: routing O(N^2) storage, per active solve O(N^3), worst O(N^4) per interval (N additions), typical fewer; result O(MN+N^2), no performance guarantee until benchmark. Sparse/large network algorithms later.

### 3.4 Audit equations

For every k,i recompute A=h*a, C=h*mu, implied R=P^T D, X=e*D; compare supplied R and X to implied values. Check nonnegative q,D,U,R,X; D<=C and D<=q+A+R; U=C-D; q_next-q-A-R+D=0; D-min(C,q+A+R)=0. Use independently supplied flow arrays, not regenerated departures. Also check sum(q_next)-sum(q)-sum(A)+sum(X)=0 each interval; check full-horizon conservation with compensated sums and tolerance reflecting cumulative arithmetic; report residuals, not only Boolean. An all-zero network cannot generate internal or external mass, even with capacity and feedback. Audit rejects negative initial depth even at M=0.


## Implemented numerical policy

The solver uses exact represented rational inputs for active-set decisions, then first attempts a well-conditioned NumPy solve. A candidate must satisfy the rational equations exactly, otherwise rational pivoted elimination is used. Thus the exact complementarity and mass equations are certified before conversion back to float64; unrepresentable gross flows or endpoints fail closed. No endpoint clipping is performed in the coupled path. Roundoff adjustments are zero; arrays remain rounded floating-point representations. The scalar independent path retains its prior arithmetic. Rational arithmetic may be costly for large dense networks; no performance guarantee is made. The event reference enumerates empty-node regimes and uses Cramer's rule independently, then advances to depletion times. The convergence tests exercise constant-control common endpoints and a left-sampled ramp; they do not prove real-world predictive accuracy.
