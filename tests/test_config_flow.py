"""The forms: set-up by hand and by discovery, pairing again, another address."""

from collections.abc import Callable
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from custom_components.hypervisu.const import (
    CONF_KEY,
    CONF_SERIAL,
    CONF_TLS_PORT,
    DOMAIN,
)
from homeassistant.config_entries import SOURCE_USER, SOURCE_ZEROCONF, ConfigFlowResult
from homeassistant.const import CONF_CODE, CONF_HOST, CONF_TOKEN
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo
from pytest_homeassistant.common import MockConfigEntry

from .fake_server import CODE, SERIAL, TOKEN, FakeServer, make_certificate

pytestmark = pytest.mark.usefixtures("mock_setup_entry")

type MakeEntry = Callable[..., MockConfigEntry]


async def _start(hass: HomeAssistant) -> ConfigFlowResult:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}
    return result


async def _fill(
    hass: HomeAssistant, result: ConfigFlowResult, **values: str
) -> ConfigFlowResult:
    return await hass.config_entries.flow.async_configure(result["flow_id"], values)


def _announced(
    server: FakeServer, *addresses: str, **properties: Any
) -> ZeroconfServiceInfo:
    ips = [ip_address(address) for address in addresses or ("127.0.0.1",)]
    return ZeroconfServiceInfo(
        ip_address=ips[0],
        ip_addresses=ips,
        hostname="hypervisu.local.",
        name="Test home._hypervisu._tcp.local.",
        port=80,
        type="_hypervisu._tcp.local.",
        properties={"product": "hypervisu", "sn": server.serial, **properties},
    )


async def _discover(hass: HomeAssistant, info: ZeroconfServiceInfo) -> ConfigFlowResult:
    return await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_ZEROCONF}, data=info
    )


@pytest.fixture
def on_its_port(server: FakeServer) -> Any:
    """Discovery gives an address without a port; the small server has a port of its own."""
    from custom_components.hypervisu import config_flow  # noqa: PLC0415

    real = config_flow.async_identify

    async def identify(session: Any, host: str) -> Any:
        return await real(session, f"{host}:{server.port}" if ":" not in host else host)

    with patch.object(config_flow, "async_identify", identify):
        yield


async def test_user(hass: HomeAssistant, server: FakeServer) -> None:
    """Address, then code."""
    result = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "pair"
    assert result["description_placeholders"] == {"name": "Test home", "serial": SERIAL}

    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Test home"
    assert result["data"] == {
        CONF_HOST: server.host,
        CONF_SERIAL: SERIAL,
        CONF_TOKEN: TOKEN,
        CONF_KEY: None,
        CONF_TLS_PORT: None,
    }
    assert result["result"].unique_id == SERIAL
    # HyperVisu shows the name of this Home Assistant in its list.
    assert server.pairings == [{"code": CODE, "name": hass.config.location_name}]


async def test_user_encrypted(hass: HomeAssistant, tls_server: FakeServer) -> None:
    """The key of the server is noted at the pairing, which already uses it."""
    result = await _fill(hass, await _start(hass), **{CONF_HOST: tls_server.host})
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_KEY] == tls_server.key
    assert result["data"][CONF_TLS_PORT] == tls_server.tls_port


async def test_pair_with_another_key(
    hass: HomeAssistant, tls_server: FakeServer, tmp_path: Path
) -> None:
    """The code is not sent to a server that has not the key it announced."""
    right = tls_server.key
    _, tls_server.key = make_certificate(tmp_path)
    result = await _fill(hass, await _start(hass), **{CONF_HOST: tls_server.host})
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert not tls_server.pairings

    tls_server.key = right
    result = await _fill(hass, await _start(hass), **{CONF_HOST: tls_server.host})
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("change", "error"),
    [
        ({"product": "something else"}, "not_hypervisu"),
        ({"serial": ""}, "not_hypervisu"),
        ({"identity_body": "<html>a router</html>"}, "not_hypervisu"),
        ({"identity_body": "[]"}, "not_hypervisu"),
    ],
)
async def test_address_of_something_else(
    hass: HomeAssistant, server: FakeServer, change: dict[str, str], error: str
) -> None:
    """The form says what is wrong, and takes another address."""
    before = {name: getattr(server, name) for name in change}
    for name, value in change.items():
        setattr(server, name, value)
    result = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": error}

    for name, value in before.items():
        setattr(server, name, value)
    result = await _fill(hass, result, **{CONF_HOST: server.host})
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_server_away(hass: HomeAssistant, server: FakeServer) -> None:
    """No answer, at the address and at the pairing; each can be tried again."""
    await server.stop()
    result = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    assert result["errors"] == {"base": "cannot_connect"}
    await server.start()
    result = await _fill(hass, result, **{CONF_HOST: server.host})
    assert result["step_id"] == "pair"
    await server.stop()
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["errors"] == {"base": "cannot_connect"}
    await server.start()
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_unexpected_error(
    hass: HomeAssistant, server: FakeServer, caplog: pytest.LogCaptureFixture
) -> None:
    """Something nobody thought of: the form stays usable, and the log has the details."""
    result = await _start(hass)
    with patch(
        "custom_components.hypervisu.config_flow.async_identify",
        side_effect=RuntimeError("surprise"),
    ):
        result = await _fill(hass, result, **{CONF_HOST: server.host})
    assert result["errors"] == {"base": "unknown"}
    assert "surprise" in caplog.text
    result = await _fill(hass, result, **{CONF_HOST: server.host})
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY


@pytest.mark.parametrize(
    ("answer", "error"),
    [
        ((403, '{"code": "BAD_CODE"}'), "bad_code"),
        ((409, '{"code": "BRIDGE_OFF"}'), "bridge_off"),
        ((429, '{"code": "TOO_MANY_TRIES"}'), "too_many_tries"),
        ((426, '{"code": "HTTPS_REQUIRED"}'), "cannot_connect"),
        ((500, '{"code": "SOMETHING_NEW"}'), "unknown"),
        ((500, "[]"), "unknown"),
        ((200, "not json"), "unknown"),
        ((200, '{"token": "x", "serial": "another"}'), "wrong_server"),
        ((404, ""), "server_too_old"),
    ],
)
async def test_pairing_refused(
    hass: HomeAssistant, server: FakeServer, answer: tuple[int, str], error: str
) -> None:
    """Each refusal has its own message, and the code can be entered again."""
    result = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    server.pair_answer = answer
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "pair"
    assert result["errors"] == {"base": error}

    server.pair_answer = None
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_already_set_up(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """The same server is not added twice; its new address is noted."""
    entry = make_entry(server, **{CONF_HOST: "192.0.2.1"})
    result = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == server.host


async def test_two_forms_at_once(hass: HomeAssistant, server: FakeServer) -> None:
    """Two forms for the same server: only the first gives an entry."""
    first = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    second = await _fill(hass, await _start(hass), **{CONF_HOST: server.host})
    assert second["step_id"] == "pair"
    first = await _fill(hass, first, **{CONF_CODE: CODE})
    assert first["type"] is FlowResultType.CREATE_ENTRY
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1
    assert not hass.config_entries.flow.async_progress()


@pytest.mark.usefixtures("on_its_port")
async def test_discovery(hass: HomeAssistant, server: FakeServer) -> None:
    """Found on the network: only the code is asked."""
    result = await _discover(hass, _announced(server))
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "pair"
    flow = hass.config_entries.flow.async_progress()[0]
    assert flow["context"]["title_placeholders"] == {"name": "Test home"}
    # Announced again meanwhile.
    again = await _discover(hass, _announced(server))
    assert again["type"] is FlowResultType.ABORT
    assert again["reason"] == "already_in_progress"

    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].unique_id == SERIAL


async def test_discovery_prefers_a_lasting_address(
    hass: HomeAssistant, server: FakeServer
) -> None:
    """Fallback addresses are tried last, and an address of another server is skipped."""
    from custom_components.hypervisu.client import HyperVisuError, Identity  # noqa: PLC0415

    asked: list[str] = []

    async def identify(session: Any, host: str) -> Identity:
        asked.append(host)
        if host == "172.17.0.1":
            raise HyperVisuError("cannot_connect")
        serial = "another" if host == "192.0.2.7" else SERIAL
        return Identity(
            host=host, serial=serial, name="", version="5.0.0", tls_port=None, key=None
        )

    with patch("custom_components.hypervisu.config_flow.async_identify", identify):
        result = await _discover(
            hass,
            _announced(
                server, "169.254.3.4", "fe80::1", "172.17.0.1", "192.0.2.7", "192.0.2.8"
            ),
        )
    assert result["step_id"] == "pair"
    assert asked == ["172.17.0.1", "192.0.2.7", "192.0.2.8"]
    # A server without a name is shown with its serial number.
    assert hass.config_entries.flow.async_progress()[0]["context"][
        "title_placeholders"
    ] == {"name": SERIAL}


@pytest.mark.usefixtures("on_its_port")
async def test_discovery_of_a_known_server(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """The address follows the server."""
    entry = make_entry(server, **{CONF_HOST: "192.0.2.1"})
    result = await _discover(hass, _announced(server))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_HOST] == server.host


@pytest.mark.usefixtures("on_its_port")
async def test_discovery_of_something_else(
    hass: HomeAssistant, server: FakeServer
) -> None:
    """Not a HyperVisu server, or one that does not answer."""
    result = await _discover(hass, _announced(server, product="other"))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "not_hypervisu")
    result = await _discover(hass, _announced(server, sn=None))
    assert (result["type"], result["reason"]) == (FlowResultType.ABORT, "not_hypervisu")
    await server.stop()
    result = await _discover(hass, _announced(server))
    assert (result["type"], result["reason"]) == (
        FlowResultType.ABORT,
        "cannot_connect",
    )


async def test_pair_again(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """The token is no longer accepted: a new code gives a new one."""
    entry = make_entry(server, **{CONF_TOKEN: "old"})
    result = await entry.start_reauth_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["description_placeholders"]["name"] == "Test home"

    await server.stop()
    result = await _fill(hass, result)
    assert result["errors"] == {"base": "cannot_connect"}
    await server.start()
    result = await _fill(hass, result)
    assert result["step_id"] == "pair"
    result = await _fill(hass, result, **{CONF_CODE: "00000000"})
    assert result["errors"] == {"base": "bad_code"}
    result = await _fill(hass, result, **{CONF_CODE: CODE})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_TOKEN] == TOKEN
    assert len(hass.config_entries.async_entries(DOMAIN)) == 1


async def test_pair_again_with_another_server(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """Another server has taken the address."""
    entry = make_entry(server)
    server.serial = "112233445566"
    result = await _fill(hass, await entry.start_reauth_flow(hass))
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_server"


async def test_other_address(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """The address can be changed; the pairing stays."""
    entry = make_entry(server, **{CONF_HOST: "192.0.2.1"})
    result = await entry.start_reconfigure_flow(hass)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    # The form starts from the present address.
    assert next(iter(result["data_schema"].schema)).default() == "192.0.2.1"

    await server.stop()
    result = await _fill(hass, result, **{CONF_HOST: server.host})
    assert result["errors"] == {"base": "cannot_connect"}
    await server.start()
    result = await _fill(hass, result, **{CONF_HOST: server.host})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_HOST] == server.host
    assert entry.data[CONF_TOKEN] == TOKEN


async def test_other_address_takes_the_key(
    hass: HomeAssistant, tls_server: FakeServer, make_entry: MakeEntry
) -> None:
    """A server that has become encrypted: its key is noted, but a known key is never replaced."""
    entry = make_entry(tls_server, **{CONF_KEY: None, CONF_TLS_PORT: None})
    result = await _fill(
        hass, await entry.start_reconfigure_flow(hass), **{CONF_HOST: tls_server.host}
    )
    assert result["reason"] == "reconfigure_successful"
    noted = tls_server.key
    assert entry.data[CONF_KEY] == noted
    assert entry.data[CONF_TLS_PORT] == tls_server.tls_port

    tls_server.key = "another"
    result = await _fill(
        hass, await entry.start_reconfigure_flow(hass), **{CONF_HOST: tls_server.host}
    )
    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_KEY] == noted


async def test_address_of_another_server(
    hass: HomeAssistant, server: FakeServer, make_entry: MakeEntry
) -> None:
    """An entry stays with its server."""
    entry = make_entry(server)
    server.serial = "112233445566"
    result = await _fill(
        hass, await entry.start_reconfigure_flow(hass), **{CONF_HOST: server.host}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "wrong_server"
    assert entry.data[CONF_SERIAL] == SERIAL
