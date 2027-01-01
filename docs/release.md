# Release procedure

Publication is a separate maintainer decision. A version in project metadata,
a release preparation branch or a passing verification workflow is not a PyPI release.

1. Set the canonical numeric MAJOR.MINOR.PATCH version in pyproject.toml; update
   CITATION.cff, docs/public-api.json, the corresponding CHANGELOG.md heading,
   and version-specific docs/examples. The workflow derives the distribution
   version, artifact name, publication URL, tag and release title from the
   project metadata. Pre-release and local version identifiers are not supported
   by this numeric-version policy.
2. Run from a checkout in a Python 3.13+ virtual environment:
   `python -m pip install build twine cffconvert`,
   `python scripts/release_checks.py metadata`, `python -m build`,
   `python -m twine check --strict dist/*`, `cffconvert --validate`,
   and `python scripts/release_checks.py artifacts`. Start with an empty dist
   directory. The checker requires both distributions, version metadata,
   required modules, and source documentation.
3. Run `python scripts/release_checks.py verify`. It creates separate fresh
   wheel and sdist environments, checks dependencies, installed versions, scalar
   and network smoke tests and CLI; it runs the full wheel suite with a minimum
   of 118 tests and no skips/failures/errors. For hosts missing ensurepip,
   `--installer uv` is an explicit alternative for local checks.
4. Open and review a release preparation PR. Pushes to release branches and
   release-file PRs run nonpublishing verification. Confirm Linux/Windows and
   Python 3.13/3.14 all pass before considering publication.
5. After separate maintainer approval, merge the release PR. Verify the
   expected main commit, the PyPI Trusted Publisher (workflow filename
   release.yml, environment pypi), and that the version/tag are unused.
   Dispatch [Release sdmodeler](https://github.com/Picard2305/sdmodeler/actions/workflows/release.yml)
   on main, set publish=true, and supply the exact package version as
   confirm_version. Both publication jobs require a manual dispatch on main
   with a matching version; verification must succeed before publish.
6. After successful PyPI publication, the workflow creates a GitHub release
   with the same verified archives and changelog notes. Check both destinations
   and install the exact new version from production PyPI in a fresh environment.
   Never attempt to reuse an already occupied PyPI version.

A verification success is software verification, not evidence of predictive
accuracy on real telemetry. No release should claim production readiness or
independent empirical validation unless separately demonstrated.
