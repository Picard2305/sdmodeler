# Changelog

## [0.2.0.dev0] — Unreleased development increment

- Add deterministic reflected fluid waiting-depth forecasting, service-capacity
  provenance, training-only normalization and fixed-grid validation.
- Add independent fluid conservation diagnostics and synthetic acceptance tests.
- Historical reproduction and confirmatory scientific evaluation are not included;
  no new published release or production-readiness claim.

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
