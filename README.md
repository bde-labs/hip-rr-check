Check one saved HIP line for algorithm, HIT, public key, and rendezvous names.

![Checks](https://github.com/bde-labs/hip-rr-check/actions/workflows/checks.yml/badge.svg)
![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue)
![Zero dependencies](https://img.shields.io/badge/dependencies-zero-brightgreen)
![MIT](https://img.shields.io/badge/license-MIT-blue)

## Quickstart

```sh
uvx --from git+https://github.com/bde-labs/hip-rr-check hip-rr-check samples/clean.txt
pipx install git+https://github.com/bde-labs/hip-rr-check
python3 -B -m hip_rr_check samples/clean.txt
```

Try the bundled samples from the project directory:

```sh
python3 -B -m hip_rr_check samples/clean.txt
# Prints nothing; exits 0.
python3 -B -m hip_rr_check samples/failing.txt
# error bad-hit
```

The failing command exits 1. Usage and unreadable paths exit 2.

## What it checks

The tool checks one saved HIP line's algorithm, HIT, public key token, and rendezvous names. Unknown algorithm values produce an informational line after all other checks pass. Use `-` to read standard input.

## Scope and non-goals

The tool works offline. It does not query DNS, rank or resolve names, generate HITs, compare records, or parse public keys into cryptographic structures. It does not accept multiline records, owner names, TTLs, or classes.

## Contributing

Issues, fixtures, and pull requests are welcome. Run `bash check` before submitting changes.
