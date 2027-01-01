# Public API index format

[public-api.json](public-api.json) describes the public exports of sdmodeler and
sdmodeler.queueing for the checkout's declared package version. The index is
a discovery and documentation aid, not a new runtime API or a guarantee that
the corresponding documentation revision was included in a published distribution.

The existing schema version 1, module lists, source paths and ordered
`exports` arrays remain intact. Each module now has an additive `symbols`
object keyed by exported name. A consumer that only reads `exports` need
not change.

| Field | Meaning |
| --- | --- |
| `kind` | Function, configuration, dataclass, enum, exception or type alias |
| `signature` | Display signature derived from Python introspection, or null when not applicable |
| `parameters` | Ordered parameter records: name, Python parameter kind, annotation, printable default and required flag |
| `return_annotation` | Declared return annotation, or null when absent |
| `implementation` | Source path relative to the docs directory |
| `enum_values`, `alias`, `base_classes` | Kind-specific metadata when applicable |
| `category`, `summary`, `constraints` | Curated discovery and scientific usage context |
| `examples` | Related runnable examples (not necessarily direct calls to every symbol) |

Annotation and default strings are descriptive Python representations, not
executable expressions or a full type schema. A null annotation means the
callable provided none; it does not imply an unrestricted input. A null
default denotes no declared default, whereas the string `"None"` represents
an explicit Python None. Constructors for enums, type aliases and exceptions
are deliberately not synthesized; consult their kind-specific metadata and source.
Pydantic configuration schemas can be obtained using `model_json_schema()`.

## Maintaining the index

Use an environment with the current checkout installed, rather than an
unrelated released wheel. From the repository root:

```sh
python -m pip install -e ".[dev]"
python scripts/generate_public_api.py
python scripts/generate_public_api.py --check
python -m pytest -q tests/integration/test_public_api_index.py
```

The generator derives all names, signatures, parameter metadata, enum values,
and implementation locations from the imported package. Human-reviewed
scientific notes live in [public-api-notes.json](public-api-notes.json);
a missing or extra entry is an error. Review the generated diff, including
semantic changes, before committing. CI runs the check against installed
distributions via the integration suite. Signature introspection does not
prove numerical correctness or capture every runtime validator.

## Synthetic offline examples

- [General identification and simulation](../examples/public_api_quickstart.py)
- [Reflected scalar forecast](../examples/queue_forecast.py)
- [Training capacity, normalization, held-out evaluation and conservation](../examples/queue_evaluation.py)
- [Reflected network and conservation audit](../examples/queue_network.py)

All are self-contained synthetic examples. They test software usage and
specified behavior; none is evidence of empirical predictive accuracy.
