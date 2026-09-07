# Contributing

## Before an increment

- Read `docs/prd.md` and `docs/implementation-ledger.md`.
- Identify the exact product requirement IDs being implemented.
- Confirm that later-phase features remain out of scope.

## Definition of done

- The change has focused automated tests.
- Frontend type checking and linting pass.
- Rust and Python checks pass when those layers are touched.
- Failures remain isolated from the desktop interface.
- The implementation ledger records the requirement IDs, status, evidence, and any decision record.

## Pull requests

Use `.github/pull_request_template.md`. A change without PRD references or verification evidence is not ready to merge.

## Releases

Version bumps, release gates, tagging and how a build reaches the client are documented in [`RELEASING.md`](RELEASING.md). Do not tag a version until every blocking gate listed there is met.

## License

This project is licensed under the Apache License 2.0. By contributing, you agree that your contributions are licensed under the same terms (Apache-2.0 §5).
