# Changelog

## [Unreleased]

- Enrich the public API discovery index with source-derived signatures,
  curated usage constraints and runnable synthetic examples; add drift checks.
  No change to runtime exports, signatures or model behavior.

## [0.3.0]

### Added

- Add deterministic open reflected fluid networks, static routing and feedback,
  per-node time-dependent capacity, immutable forecasts and independent network audits.
- Add analytical, continuous-event reference, convergence and packaging tests.
- Version-aware release workflow with explicit version confirmation for production publication.

### Verification and limitations
- Network implementation passed 118 installed-wheel tests with no skips on
  Linux and Windows, Python 3.13 and 3.14 ([network verification run](https://github.com/Picard2305/sdmodeler/actions/runs/53081295580)).
- Alpha research software: network predictions remain unvalidated on held-out
  real software telemetry. Large dense-network performance is unbenchmarked.
- Existing scalar and general-model APIs are unchanged.
- Publication status is recorded by the GitHub release and PyPI; the version
  heading alone does not indicate publication.

## [0.2.0] - 2026-12-30

### Added
- Deterministic reflected fluid waiting-depth forecasting for a single station.
- Configured and training/calibration service capacity with explicit provenance.
- Training-only run-balanced normalization, fixed-grid trajectory evaluation,
  and independent fluid conservation diagnostics.
- Synthetic acceptance, unit, property, compatibility, and installation tests.

### Verification and limitations
- The underlying development implementation passed 73 tests with no skips on
  Linux and Windows using Python 3.13 and 3.14; the release workflow verifies
  the final distributions independently.
- Alpha research software: historical replay, research-project integration,
  and independent held-out empirical predictive validation remain unverified.
  The maintainer explicitly approved release with these limitations.
- No stochastic or network queues, waiting-time distributions, or production-
  readiness claims. Existing general-model API remains unchanged.

## [0.1.0] - 2026-12-30

### Added
- Installable Python distribution and command-line entry point.
- Provisional top-level scientific API with 20 exports.
- Installation instructions and numerical differentiation example.
- Apache-2.0 licensing and scientific citation metadata.

### Verification
- Windows Python 3.14 installation, public API imports, numerical differentiation,
  CLI help, and dependency checks passed at commit
  `7238fc70106ddb271dc80354d771c28cc90f22ad`.
- Final distributions built from `e34ccf0d214648fe479f82b869c60869a9e987e4`.
- Both wheel and source archive passed strict Twine checks; citation metadata
  passed CFF schema validation and the source archive contains the citation,
  changelog, and license files.
- The maintainer reported successful TestPyPI and production PyPI installation
  and public API smoke tests on Windows with Python 3.14.
- Full scientific regression verification and release smoke testing under
  Python 3.13 remain deferred.
- Published on [PyPI](https://pypi.org/project/sdmodeler/0.1.0/).

### Versioning
The project follows semantic versioning. During the 0.x series, the public
API is provisional and breaking changes may occur in minor releases.
After 1.0, incompatible public API changes require a major version increment.
Published releases must not be overwritten.
