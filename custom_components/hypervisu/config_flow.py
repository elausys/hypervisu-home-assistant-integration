"""Set up a HyperVisu server: find it, then pair with the code it shows."""

from collections.abc import Awaitable, Mapping
from typing import Any, override

import probatio

from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_CODE, CONF_HOST, CONF_TOKEN
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.selector import TextSelector
from homeassistant.helpers.service_info.zeroconf import ZeroconfServiceInfo

from .client import HyperVisuClient, HyperVisuError, Identity, async_identify
from .const import CONF_KEY, CONF_SERIAL, CONF_TLS_PORT, DOMAIN, LOGGER


class HyperVisuConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of a server."""

    VERSION = 1

    _identity: Identity

    async def _identify(self, host: str) -> Identity:
        return await async_identify(async_get_clientsession(self.hass), host)

    async def _try[T](self, action: Awaitable[T], errors: dict[str, str]) -> T | None:
        """Wait for the server; what goes wrong is shown on the form."""
        try:
            return await action
        except HyperVisuError as err:
            errors["base"] = err.code
        except Exception:  # noqa: BLE001
            LOGGER.exception("Unexpected error while setting up HyperVisu")
            errors["base"] = "unknown"
        return None

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address."""
        errors: dict[str, str] = {}
        if user_input is not None:
            if identity := await self._try(
                self._identify(user_input[CONF_HOST]), errors
            ):
                self._identity = identity
                await self.async_set_unique_id(identity.serial, raise_on_progress=False)
                self._abort_if_unique_id_configured(updates={CONF_HOST: identity.host})
                return await self.async_step_pair()
        return self._host_form("user", (user_input or {}).get(CONF_HOST), errors)

    def _host_form(
        self, step_id: str, host: str | None, errors: dict[str, str]
    ) -> ConfigFlowResult:
        field = (
            probatio.Required(CONF_HOST, default=host)
            if host
            else probatio.Required(CONF_HOST)
        )
        return self.async_show_form(
            step_id=step_id,
            data_schema=probatio.Schema({field: TextSelector()}),
            errors=errors,
        )

    @override
    async def async_step_zeroconf(
        self, discovery_info: ZeroconfServiceInfo
    ) -> ConfigFlowResult:
        """A server announced itself on the network."""
        serial = discovery_info.properties.get("sn")
        if discovery_info.properties.get("product") != "hypervisu" or not serial:
            return self.async_abort(reason="not_hypervisu")
        await self.async_set_unique_id(serial)
        # On the server's own Home Assistant, the first address can be one of Docker's. A fallback
        # address (169.254…, fe80…) answers too, but it can change or stop working: only as a last resort.
        for address in sorted(
            discovery_info.ip_addresses, key=lambda ip: (ip.is_link_local, ip.version)
        ):
            try:
                identity = await self._identify(str(address))
            except HyperVisuError:
                continue
            if identity.serial == serial:
                break
        else:
            return self.async_abort(reason="cannot_connect")
        self._identity = identity
        self._abort_if_unique_id_configured(updates={CONF_HOST: identity.host})
        self.context["title_placeholders"] = {"name": identity.name or serial}
        return await self.async_step_pair()

    async def async_step_pair(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the code shown in HyperVisu."""
        errors: dict[str, str] = {}
        identity = self._identity
        if user_input is not None:
            client = HyperVisuClient(
                async_get_clientsession(self.hass),
                identity.host,
                identity.serial,
                key=identity.key,
                tls_port=identity.tls_port or 443,
            )
            pairing = client.async_pair(
                user_input[CONF_CODE], self.hass.config.location_name
            )
            if token := await self._try(pairing, errors):
                data = {
                    CONF_HOST: identity.host,
                    CONF_SERIAL: identity.serial,
                    CONF_TOKEN: token,
                    CONF_KEY: identity.key,
                    CONF_TLS_PORT: identity.tls_port,
                }
                if self.source == SOURCE_REAUTH:
                    return self.async_update_reload_and_abort(
                        self._get_reauth_entry(), data_updates=data
                    )
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=identity.name or "HyperVisu", data=data
                )
        return self.async_show_form(
            step_id="pair",
            data_schema=probatio.Schema({probatio.Required(CONF_CODE): TextSelector()}),
            description_placeholders={
                "name": identity.name or "HyperVisu",
                "serial": identity.serial,
            },
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """The server no longer accepts the token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Find the server again, then ask for a new code."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if identity := await self._try(
                self._identify(entry.data[CONF_HOST]), errors
            ):
                self._identity = identity
                await self.async_set_unique_id(identity.serial)
                self._abort_if_unique_id_mismatch(reason="wrong_server")
                return await self.async_step_pair()
        return self.async_show_form(
            step_id="reauth_confirm",
            description_placeholders={"name": entry.title},
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            if identity := await self._try(
                self._identify(user_input[CONF_HOST]), errors
            ):
                await self.async_set_unique_id(identity.serial)
                self._abort_if_unique_id_mismatch(reason="wrong_server")
                data: dict[str, Any] = {CONF_HOST: identity.host}
                # The server may have become encrypted since the pairing. A key already noted is never replaced here.
                if not entry.data.get(CONF_KEY):
                    data |= {CONF_KEY: identity.key, CONF_TLS_PORT: identity.tls_port}
                return self.async_update_reload_and_abort(entry, data_updates=data)
        return self._host_form("reconfigure", entry.data[CONF_HOST], errors)
