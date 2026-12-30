# Contributing to Agent Hub

Thank you for contributing to Agent Hub! By submitting a pull request, you agree that your contribution will be licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE) (inbound = outbound).

## Developer Certificate of Origin (DCO)

Please sign off your commits with:

```bash
git commit -s -m "feat: describe your change"
```

## Development Principles

1. **Zero external dependencies**: scripts must rely solely on the Python 3 standard library (`Python >= 3.9`).
2. **Deterministic outputs**: generated files (such as `DIGEST.md`) must stay reproducible across runs by default.
3. **SPDX header required**: every executable script and test file must include `# SPDX-License-Identifier: LicenseRef-MITNC-1.0`.
4. **No private or internal data**: never commit company names, internal repository URLs, tokens, or proprietary identifiers.

## Local Verification

Run the full verification suite before opening a PR:

```bash
python3 -m unittest discover -s tests -v
python3 scripts/run_demo.py
python3 -B scripts/check_hub_integrity.py --hub examples/modular-service
```
