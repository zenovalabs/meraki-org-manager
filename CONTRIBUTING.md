# Contributing

Thank you for contributing to `meraki-org-manager`.

This project is intended to stay small, readable, and operationally safe. Please prefer focused changes over broad refactors.

## Getting Started

1. Clone the repository.
2. Create a virtual environment.
3. Install the project in editable mode.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e .
```

If you are working with the web UI or Meraki API flows, copy the example environment file and fill in your own values:

```bash
cp .env.example .env
```

Do not commit real API keys, production serial numbers, or local log files.

## Development Guidelines

- Keep configuration-driven behavior in `config/organizations.yaml`.
- Keep secrets in `.env`, never in source code.
- Prefer small, reviewable pull requests.
- Preserve the idempotent deployment behavior.
- Follow the existing architecture: models, repository, gateway, service, web.
- Use clear names and avoid unnecessary abstraction.

## Testing

Run the unit tests before opening a pull request:

```bash
python -m unittest discover -s tests
```

If your change affects packaging or the web app, also verify that the application starts:

```bash
meraki-org-manager serve
```

## Pull Requests

When opening a pull request:

- explain the problem being solved,
- summarize the behavioral change,
- mention any Meraki API assumptions,
- include manual verification steps if applicable.

If the change modifies API behavior, configuration structure, or deployment safety, update `README.md` as part of the same pull request.

## Scope

Good contributions include:

- bug fixes,
- test coverage improvements,
- documentation improvements,
- small UX improvements,
- support for documented Meraki API workflows.

Changes that should be discussed first:

- major architecture rewrites,
- breaking configuration changes,
- changes that weaken deployment safety checks,
- changes that depend on undocumented Meraki behavior.
