"""The integration runs in Home Assistant, against a small server over a real connection."""

import asyncio
from collections.abc import AsyncGenerator, Awaitable, Callable, Generator
from pathlib import Path
import sys
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.hypervisu.const import (
    CONF_KEY,
    CONF_SERIAL,
    CONF_TLS_PORT,
    DOMAIN,
)
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant
from pytest_homeassistant.common import MockConfigEntry

from .devices import DEVICES, STATES
from .fake_server import FakeServer, make_certificate

if sys.platform == "win32":
    # Home Assistant supports Linux only, and that is where the checks of the repository run.
    # For development the tests also run on Windows, whose event loop needs a socket of its own.
    import pytest_socket

    pytest_socket.disable_socket = lambda *args, **kwargs: None


@pytest.fixture(autouse=True)
def _allow_local_sockets(socket_enabled: None) -> None:
    """The small server is a real one, on 127.0.0.1."""


@pytest.fixture(autouse=True)
def _fast_retry() -> Generator[None]:
    """Do not wait seconds before connecting again."""
    with (
        patch("custom_components.hypervisu.hub.RETRY_FIRST", 0.01),
        patch("custom_components.hypervisu.hub.RETRY_MAX", 0.05),
        patch("custom_components.hypervisu.hub.random.uniform", return_value=0),
    ):
        yield


@pytest.fixture
async def server() -> AsyncGenerator[FakeServer]:
    """A server with one device of each kind."""
    fake = FakeServer()
    fake.devices = [dict(device) for device in DEVICES]
    fake.states = {key: dict(state) for key, state in STATES.items()}
    await fake.start()
    yield fake
    await fake.stop()


@pytest.fixture
async def tls_server(tmp_path: Path) -> AsyncGenerator[FakeServer]:
    """A server that also speaks HTTPS, with its own certificate."""
    fake = FakeServer()
    await fake.start(make_certificate(tmp_path))
    yield fake
    await fake.stop()


@pytest.fixture
def make_entry(hass: HomeAssistant) -> Callable[..., MockConfigEntry]:
    """Make an entry that is already paired."""

    def make(server: FakeServer, **data: Any) -> MockConfigEntry:
        entry = MockConfigEntry(
            domain=DOMAIN,
            title=server.name,
            unique_id=server.serial,
            data={
                CONF_HOST: server.host,
                CONF_SERIAL: server.serial,
                CONF_TOKEN: server.token,
                CONF_KEY: server.key,
                CONF_TLS_PORT: server.tls_port,
                **data,
            },
        )
        entry.add_to_hass(hass)
        return entry

    return make


@pytest.fixture
async def entry(
    hass: HomeAssistant, server: FakeServer, make_entry: Callable[..., MockConfigEntry]
) -> MockConfigEntry:
    """The server, set up in Home Assistant."""
    paired = make_entry(server)
    assert await hass.config_entries.async_setup(paired.entry_id)
    await hass.async_block_till_done()
    return paired


@pytest.fixture
def mock_setup_entry() -> Generator[None]:
    """For the forms: the entry they make does not have to run."""
    with patch("custom_components.hypervisu.async_setup_entry", return_value=True):
        yield


type Until = Callable[[Callable[[], Any]], Awaitable[None]]


@pytest.fixture
def until(hass: HomeAssistant) -> Until:
    """Wait for something that arrives over the connection."""

    async def wait(condition: Callable[[], Any]) -> None:
        async with asyncio.timeout(5):
            while not condition():
                await asyncio.sleep(0.01)
        await hass.async_block_till_done()

    return wait
