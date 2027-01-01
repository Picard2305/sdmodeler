# Network technical specification

Approved model; implemented for version 0.3.0.

## 3. Technical specification

### 3.1 Model

#### Mathematical notation

Vectors are columns; inequalities, minima and products with $`\odot`$ are componentwise unless otherwise stated. Station indices $`i,j\in\{0,\ldots,N-1\}`$ follow the zero-based public array convention. A subscript $`k`$ on a bold state vector denotes the time-grid index, not a station.

| Symbol | Meaning | Units |
|---|---|---|
| $`N`$, $`M`$ | Number of stations and time intervals | Counts |
| $`t`$, $`t_k`$, $`h=t_{k+1}-t_k`$ | Time, grid time and interval duration | Seconds |
| $`\mathbf{q}(t)`$, $`\mathbf{q}_k`$ | Continuous and sampled waiting-depth vectors | Jobs (job-equivalents) |
| $`\mathbf{a}(t)`$ | External arrival-rate vector | Jobs/second |
| $`\boldsymbol{\mu}(t)`$ | Service-capacity vector | Jobs/second |
| $`\mathbf{d}(t)`$ | Effective fluid-removal rate vector | Jobs/second |
| $`P`$, $`P_{ij}`$ | Static routing matrix; fraction of station $`i`$'s removals routed to $`j`$ | Dimensionless |
| $`\mathbf{e}`$ | External exit-fraction vector | Dimensionless |
| $`I`$, $`\mathbf{1}`$ | Identity matrix and all-ones vector | Dimensionless |
| $`\rho(P)`$ | Spectral radius of the routing matrix | Dimensionless |
| $`\mathbf{L}(t)`$ | Cumulative unused capacity | Jobs |
| $`\mathbf{A}`$, $`\mathbf{C}`$ | Interval external arrivals and available capacity | Jobs |
| $`\mathbf{B}`$, $`\mathbf{D}`$ | Initial depth plus external arrivals; integrated removals | Jobs |
| $`\mathbf{R}`$, $`\mathbf{X}`$, $`\mathbf{U}`$ | Interval routed arrivals, external exits and unused capacity | Jobs |
| $`S`$, $`V`$ | Capacity-constrained and underfed station sets | Index sets |

Waiting depth is a fluid approximation, not a count of requests in service; removals are not measured service completions.

#### Routing and openness

The routing matrix is nonnegative and substochastic by row. Its missing row mass is the external exit fraction:

**Equation (1) — Routing and exit fractions**

```math
\begin{aligned}
P_{ij} &\geq 0, \qquad \sum_{j=0}^{N-1}P_{ij}\leq 1,\\
\mathbf{e} &= \mathbf{1}-P\mathbf{1}.
\end{aligned}
```

The open condition (every node reaches a positive exit) is equivalent in exact arithmetic to $`\rho(P)<1`$. Use reverse graph reachability from exit nodes for validation; avoid accepting a closed graph from a numerically inaccurate eigenvalue. Compute row sums carefully; reject represented sums exceeding one, including rounding-sensitive cases; document binary float interpretation and never silently normalize. Near-closed but valid networks can be ill-conditioned: fail explicitly if verification cannot certify numerical results.

#### Governing dynamics

**Equation (2) — Governing dynamics**

```math
\frac{d\mathbf{q}}{dt}
=\mathbf{a}+P^{\mathsf{T}}\mathbf{d}-\mathbf{d}
=\mathbf{a}-(I-P^{\mathsf{T}})\mathbf{d}.
```

Nonnegativity, capacity bounds and complementarity (almost everywhere):

**Equation (3) — Nonnegativity and complementarity**

```math
\begin{aligned}
\mathbf{q}&\geq \mathbf{0},\\
\mathbf{0}&\leq \mathbf{d}\leq \boldsymbol{\mu},\\
q_i(\mu_i-d_i)&=0.
\end{aligned}
```

At an empty node, solve flows simultaneously; on a positive node, the removal rate equals capacity:

**Equation (4) — Work-conserving service rates**

```math
d_i(t)=
\begin{cases}
\mu_i(t), & q_i(t)>0,\\
\min\{\mu_i(t),\,a_i(t)+(P^{\mathsf{T}}\mathbf{d}(t))_i\}, & q_i(t)=0.
\end{cases}
```

This is work conservation, not scalar clipping applied independently to coupled ODEs.

#### Oblique reflection

Let $`\mathbf{L}(t)=\int_0^t(\boldsymbol{\mu}(s)-\mathbf{d}(s))\,ds`$ be unused cumulative capacity. Then

**Equation (5) — Oblique reflection**

```math
\begin{aligned}
\mathbf{q}(t)={}&\mathbf{q}(0)\\
&+\int_0^t\bigl(\mathbf{a}(s)-(I-P^{\mathsf{T}})\boldsymbol{\mu}(s)\bigr)\,ds\\
&+(I-P^{\mathsf{T}})\mathbf{L}(t).
\end{aligned}
```

Each $`L_i`$ is nondecreasing and increases only when $`q_i=0`$. This is oblique reflection, not independent coordinate reflection.

#### Network-wide conservation

Summing over nodes cancels internal routed flows:

**Equation (6) — Network-wide conservation**

```math
\sum_{i=0}^{N-1}q_i(t)-\sum_{i=0}^{N-1}q_i(0)
=\int_0^t\left(\sum_{i=0}^{N-1}a_i(s)-\mathbf{e}^{\mathsf{T}}\mathbf{d}(s)\right)\,ds.
```

A request-equivalent can visit a node repeatedly, so sum removals is not sum external exits. Positive backlog may grow indefinitely when overloaded; openness is not traffic stability.

### 3.2 Conservative interval solve

For each interval $`[t_k,t_{k+1})`$ of duration $`h>0`$, suppress the interval index on rates and gross flows. Let $`\mathbf{A}=h\mathbf{a}`$, $`\mathbf{C}=h\boldsymbol{\mu}`$, $`\mathbf{B}=\mathbf{q}_k+\mathbf{A}`$ and $`\mathbf{D}`$ be integrated removals. Define the componentwise fixed point:

**Equation (7) — Conservative interval fixed point**

```math
\mathbf{D}=\min\{\mathbf{C},\,\mathbf{B}+P^{\mathsf{T}}\mathbf{D}\}.
```

The corresponding flows and next state are

**Equation (8) — Interval flows and state update**

```math
\begin{aligned}
\mathbf{R}&=P^{\mathsf{T}}\mathbf{D},\\
\mathbf{X}&=\mathbf{e}\odot\mathbf{D},\\
\mathbf{U}&=\mathbf{C}-\mathbf{D},\\
\mathbf{q}_{k+1}&=\mathbf{q}_k+\mathbf{A}+\mathbf{R}-\mathbf{D}.
\end{aligned}
```

This enforces

**Equation (9) — Interval feasibility and complementarity**

```math
\begin{aligned}
\mathbf{0}&\leq\mathbf{D}\leq\mathbf{C},\\
\mathbf{D}&\leq\mathbf{B}+\mathbf{R},\\
\mathbf{q}_{k+1}&\geq\mathbf{0},\\
(\mathbf{q}_{k+1})_i U_i&=0.
\end{aligned}
```

Capacity $`\mathbf{C}`$ neither banks nor carries forward. The min map has a unique fixed point: because $`\rho(P)<1`$, it is contractive in an appropriate weighted sup norm. $`P=0`$ reduces exactly to the existing scalar reflected step and all gross flow identities.

For piecewise constant inputs and instantaneous open routing, the interval balance is a candidate exact grid-endpoint representation, not a claim about intermediate trajectories. Verification obligation: construct the continuous solution by solving instantaneous departure rates at empty nodes, allowing positive nodes to run at capacity and advancing to the next depletion event or interval end. As empty constraints become active, upstream instantaneous output rates cannot increase within a constant-input interval (the monotone map gives this result); an initially empty node that builds a queue already has capacity removal. A node that drains remains empty for that interval. Thus for a node that ends positive its capacity was used throughout; a node ending empty has used its available mass. This yields the integrated min equation and uniqueness. Treat this as a proof obligation for review and verify with an independent event-based oracle and subdivision tests before describing grid endpoints as exact. The event-oracle and subdivision fixtures support this endpoint representation; state sampled peaks separately from true within-interval peaks. Ramps require piecewise-constant approximation.

### 3.3 Numerical algorithm

Implemented algorithm: deterministic finite active-set solver per interval, plus scalar fast path. Start with $`\mathbf{D}=\mathbf{C}`$ and all capacity-constrained nodes $`S`$. Find nodes whose available mass $`\mathbf{B}+P^{\mathsf{T}}\mathbf{D}`$ is strictly less than $`\mathbf{C}`$; add those to underfed set $`V`$, remove them from $`S`$. With $`P_{SV}`$ denoting the submatrix of rows $`S`$ and columns $`V`$, solve

**Equation (10) — Active-set linear system**

```math
\begin{aligned}
(I-P_{VV}^{\mathsf{T}})\mathbf{D}_V
&=\mathbf{B}_V+P_{SV}^{\mathsf{T}}\mathbf{C}_S,\\
\mathbf{D}_S&=\mathbf{C}_S.
\end{aligned}
```

Repeat until no new underfed nodes. Under exact arithmetic, the inverse on any subset is nonnegative, updates cannot increase $`\mathbf{D}`$, and underfed nodes remain underfed; there are at most $`N`$ additions (up to $`N`$ solves). Document inequalities, deterministic index order and tolerance handling. Verify the complementarity/fixed-point conditions independently on termination rather than relying on active-set membership alone.

Alternative mathematical reference for small cases: start $`\mathbf{D}_{\mathrm{lower}}=\mathbf{0}`$, $`\mathbf{D}_{\mathrm{upper}}=\mathbf{C}`$ and apply the same min map with simultaneous Jacobi updates; endpoints enclose the unique fixed point in exact arithmetic. For test oracle, use fractions.Fraction / high-precision Decimal or exhaustive active subsets on small matrices, and an independent continuous-depletion solver. Do not use production active-set helper as its oracle.

Numerical policy:
* Use float64, checked finite products, differences and sums; math.fsum where summing differently signed masses can preserve meaningful residuals. Use existing scalar step for $`P=0`$, including $`q=1`$, $`a=\mu=10^{16}`$ cancellation case.
* Row-sum and conditioning checks must be explicit. Use numpy.linalg.solve rather than inverse. Verify residuals; proposed guard for float64 linear solves: $`\mathrm{cond}_2\,\varepsilon\leq 10^{-8}`$, plus residual and independent bound checks. If not satisfied, use a robust higher-precision strategy with documented bounds or fail closed with NetworkNumericalError, never claim success from a small backward residual alone. This conservative guard is a proposed engineering policy, not a mathematical threshold.
* Audit uses existing $`10^{-12}`$ jobs absolute tolerance plus $`10^{-12}`$ times the maximum magnitude as a relative term, per equation. Also test absolute small-backlog accuracy independently at extreme gross flows; do not excuse lost small queues with gross-scale tolerance.
* No unconditional $`\max(0,q)`$ correction. Roundoff-only negative state within a documented representational bound may be snapped to zero if independently audited, residual retained and explicit correction recorded/diagnosed; otherwise fail. Prefer stable net-rate expressions for small backlogs, check representability (including underflow of strictly positive products if mass loss is material). If the network generalization cannot meet cancellation oracle, fail explicitly rather than silently erase mass. Numeric tolerances must not be used to treat genuinely positive routing edges or exit fractions as zero.
* Reject input failures with existing TypeError/ValueError/OverflowError patterns. Solver nonconvergence, ill-conditioning or uncertifiable arithmetic -> NetworkNumericalError (ArithmeticError subclass; interval index and reason), no partial successful result. Propagate arithmetic overflow as OverflowError with interval context. A zero horizon returns initial state and empty interval arrays. No step guesses when input has gaps.
* Complexity dense: routing $`O(N^2)`$ storage, per active solve $`O(N^3)`$, worst $`O(N^4)`$ per interval ($`N`$ additions), typical fewer; result $`O(MN+N^2)`$, no performance guarantee until benchmark. Sparse/large network algorithms later.

### 3.4 Audit equations

For every interval $`k`$ and station $`i`$, recompute $`\mathbf{A}=h\mathbf{a}`$ and $`\mathbf{C}=h\boldsymbol{\mu}`$; compare supplied routed arrivals and exits with implied $`P^{\mathsf{T}}\mathbf{D}`$ and $`\mathbf{e}\odot\mathbf{D}`$. Check nonnegative $`\mathbf{q}_k,\mathbf{q}_{k+1},\mathbf{D},\mathbf{U},\mathbf{R},\mathbf{X}`$ and

**Equation (11) — Local audit equations**

```math
\begin{aligned}
\mathbf{D}&\leq\mathbf{C},\\
\mathbf{D}&\leq\mathbf{q}_k+\mathbf{A}+\mathbf{R},\\
\mathbf{U}&=\mathbf{C}-\mathbf{D},\\
\mathbf{q}_{k+1}-\mathbf{q}_k-\mathbf{A}-\mathbf{R}+\mathbf{D}&=\mathbf{0},\\
\mathbf{D}-\min\{\mathbf{C},\,\mathbf{q}_k+\mathbf{A}+\mathbf{R}\}&=\mathbf{0}.
\end{aligned}
```

Use independently supplied flow arrays, not regenerated departures. Also check network-wide conservation on each interval:

**Equation (12) — Network-wide interval audit**

```math
\mathbf{1}^{\mathsf{T}}
(\mathbf{q}_{k+1}-\mathbf{q}_k-\mathbf{A}+\mathbf{X})=0.
```

Check full-horizon conservation with compensated sums and tolerance reflecting cumulative arithmetic; report residuals, not only Boolean. An all-zero network cannot generate internal or external mass, even with capacity and feedback. Audit rejects negative initial depth even at $`M=0`$.

## Implemented numerical policy

The solver uses exact represented rational inputs for active-set decisions, then first attempts a well-conditioned NumPy solve. A candidate must satisfy the rational equations exactly, otherwise rational pivoted elimination is used. Thus the exact complementarity and mass equations are certified before conversion back to float64; unrepresentable gross flows or endpoints fail closed. No endpoint clipping is performed in the coupled path. Roundoff adjustments are zero; arrays remain rounded floating-point representations. The scalar independent path retains its prior arithmetic. Rational arithmetic may be costly for large dense networks; no performance guarantee is made. The event reference enumerates empty-node regimes and uses Cramer's rule independently, then advances to depletion times. The convergence tests exercise constant-control common endpoints and a left-sampled ramp; they do not prove real-world predictive accuracy.
