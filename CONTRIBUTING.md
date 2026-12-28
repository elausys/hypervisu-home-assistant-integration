# Contributing and development

Notes for people who work on the HyperVisu integration. Users start with the [README](README.md) and the
[documentation](docs/hypervisu.md).

## Layout

| Path | |
|---|---|
| `custom_components/hypervisu/client.py` | The protocol: who is there, pairing, the WebSocket. Knows nothing of Home Assistant. |
| `custom_components/hypervisu/hub.py` | One server: its connection, devices and states, and what follows from a change. |
| `custom_components/hypervisu/entity.py` | The base entities; one module per platform beside it. |
| `custom_components/hypervisu/config_flow.py` | Set-up, discovery, pairing again, another address. |
| `custom_components/hypervisu/quality_scale.yaml` | The rules of the [integration quality scale](https://contributors.home-assistant.io/core/quality-scale/rules/) and how each is met. |
| `custom_components/hypervisu/translations/` | The texts. A custom integration has no `strings.json`; `en.json` comes first. |
| `tests/` | The integration in Home Assistant, against a small server (`fake_server.py`) over a real connection. |

The server decides what a device is and what it can do. The integration shows that; it has no knowledge of
KNX or any other system.

## Development

```sh
uv venv --python 3.14
uv pip install -r requirements_test.txt
pytest --cov=custom_components.hypervisu
mypy
ruff check && ruff format --check
```

Home Assistant does not support Windows: use Linux, WSL or the checks of the repository.

The checks run the tests on the oldest Home Assistant that `hacs.json` allows and on a recent one. They also
run [hassfest](https://github.com/home-assistant/actions#hassfest) and the
[Marketplace validation](https://github.com/hacs/action). Every module must stay above 95 % coverage, and
`config_flow.py` at 100 %.

## Releases

1. Set `version` in `manifest.json` and describe the changes in `CHANGELOG.md`.
2. Wait until all checks have passed on `main`.
3. Publish a GitHub release with the tag `vX.Y.Z` and the changes as its text: Home Assistant shows it to
   the user before the update.
