"""HyperVisu: the devices of a HyperVisu server as Home Assistant entities."""

from homeassistant.const import CONF_HOST, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.loader import async_get_integration

from .client import HyperVisuClient, HyperVisuError, NotAuthorized
from .const import CONF_KEY, CONF_SERIAL, CONF_TLS_PORT, DOMAIN
from .hub import HyperVisuConfigEntry, HyperVisuHub, async_report_version

PLATFORMS = [
    Platform.ALARM_CONTROL_PANEL,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.CLIMATE,
    Platform.COVER,
    Platform.FAN,
    Platform.LIGHT,
    Platform.LOCK,
    Platform.MEDIA_PLAYER,
    Platform.NUMBER,
    Platform.SCENE,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup_entry(hass: HomeAssistant, entry: HyperVisuConfigEntry) -> None:
    """Connect to the server and add its devices."""
    integration = await async_get_integration(hass, DOMAIN)
    client = HyperVisuClient(
        async_get_clientsession(hass),
        entry.data[CONF_HOST],
        entry.data[CONF_SERIAL],
        token=entry.data[CONF_TOKEN],
        key=entry.data.get(CONF_KEY),
        tls_port=entry.data.get(CONF_TLS_PORT) or 443,
    )
    hub = HyperVisuHub(hass, entry, client, entry.data[CONF_SERIAL], str(integration.version))
    try:
        await hub.async_connect()
    except NotAuthorized as err:
        raise ConfigEntryAuthFailed(translation_domain=DOMAIN, translation_key="not_authorized") from err
    except HyperVisuError as err:
        async_report_version(hass, entry, err)
        key = "unsupported_version" if err.code == "unsupported_version" else "server_not_ready"
        raise ConfigEntryNotReady(translation_domain=DOMAIN, translation_key=key) from err

    entry.runtime_data = hub
    entry.async_on_unload(hub.async_close)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    hub.async_clean_registries()
    entry.async_create_background_task(hass, hub.async_run(), f"hypervisu {hub.serial}")


async def async_unload_entry(hass: HomeAssistant, entry: HyperVisuConfigEntry) -> None:
    """Remove the entities; the connection closes with the entry."""
    await hass.config_entries.async_unload_platforms_or_raise(entry, PLATFORMS)


async def async_remove_entry(hass: HomeAssistant, entry: HyperVisuConfigEntry) -> None:
    """Nothing to repair any more."""
    async_report_version(hass, entry)
