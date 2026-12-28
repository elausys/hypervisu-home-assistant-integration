"""Connection to a HyperVisu server: identity, pairing and messages.

Knows nothing about Home Assistant, only the exchanges with the server.
"""

import asyncio
import base64
from collections.abc import Callable
from dataclasses import dataclass
import hashlib
import itertools
from typing import Any, override

import aiohttp
from cryptography import x509
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from .const import API_VERSION

REQUEST_TIMEOUT = aiohttp.ClientTimeout(total=10)
OPENING_TIMEOUT = 20
COMMAND_TIMEOUT = 15
HEARTBEAT = 30

# Node answers here itself, on servers without encryption on the local network.
DIRECT_PORT = 9000

CLOSED_BAD_TOKEN = 4001
CLOSED_REVOKED = 4003


class HyperVisuError(Exception):
    """Something went wrong. `code` is also the key of the message shown."""

    code = "cannot_connect"

    def __init__(self, code: str | None = None, **details: Any) -> None:
        """Keep the reason and what the server said about it."""
        super().__init__(code or self.code)
        self.code = code or self.code
        self.details = details


class NotAuthorized(HyperVisuError):
    """The server no longer accepts this Home Assistant."""

    code = "not_authorized"


class PinnedKey(aiohttp.Fingerprint):
    """Accept the server's own certificate, by its public key.

    The certificate is made by the server itself and made again when its address
    changes; the key stays the same.
    """

    @override
    def check(self, transport: asyncio.Transport) -> None:
        """Compare the key of the certificate with the one noted at pairing."""
        ssl_object = transport.get_extra_info("ssl_object")
        if ssl_object is None:
            return
        certificate = x509.load_der_x509_certificate(
            ssl_object.getpeercert(binary_form=True)
        )
        key = certificate.public_key().public_bytes(
            Encoding.DER, PublicFormat.SubjectPublicKeyInfo
        )
        got = hashlib.sha256(key).digest()
        if got != self.fingerprint:
            host, port, *_ = transport.get_extra_info("peername")
            raise aiohttp.ServerFingerprintMismatch(self.fingerprint, got, host, port)


@dataclass(frozen=True)
class Identity:
    """Who answers at an address."""

    host: str
    serial: str
    name: str
    version: str
    tls_port: int | None = None
    key: str | None = None


def _split(host: str) -> tuple[str, int | None]:
    """`192.168.1.5` or `192.168.1.5:9000`, with or without `http://`."""
    text = host.strip().removeprefix("http://").removeprefix("https://").split("/")[0]
    name, _, port = text.rpartition(":")
    if name and port.isdigit() and not name.endswith(":"):
        return name, int(port)
    return text, None


def _bracketed(name: str) -> str:
    return f"[{name}]" if ":" in name and not name.startswith("[") else name


async def async_identify(session: aiohttp.ClientSession, host: str) -> Identity:
    """Ask the server who it is. Needs no sign-in."""
    name, port = _split(host)
    address = f"{_bracketed(name)}:{port}" if port else _bracketed(name)
    try:
        async with session.get(
            f"http://{address}/app/api/identity",
            timeout=REQUEST_TIMEOUT,
            allow_redirects=False,
        ) as response:
            body = await response.json(content_type=None)
            data = body["data"]
            tls = data.get("tls") or {}
            identity = Identity(
                host=f"{name}:{port}" if port else name,
                serial=str(data["sn"]),
                name=str(data.get("name") or ""),
                version=str(data.get("version") or ""),
                tls_port=tls.get("port"),
                key=tls.get("spki_sha256"),
            )
            product = data.get("product")
    except (aiohttp.ClientError, TimeoutError) as err:
        raise HyperVisuError("cannot_connect") from err
    except (ValueError, KeyError, TypeError, AttributeError) as err:
        raise HyperVisuError("not_hypervisu") from err
    if product != "hypervisu" or not identity.serial:
        raise HyperVisuError("not_hypervisu")
    return identity


class HyperVisuClient:
    """One HyperVisu server."""

    def __init__(
        self,
        session: aiohttp.ClientSession,
        host: str,
        serial: str,
        *,
        token: str | None = None,
        key: str | None = None,
        tls_port: int = 443,
    ) -> None:
        """With a key the connection is encrypted and only that key is accepted."""
        self._session = session
        self._serial = serial
        self._token = token
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._numbers = itertools.count(1)
        self._answers: dict[int, asyncio.Future[dict[str, Any]]] = {}
        name, port = _split(host)
        if key:
            self._ssl: aiohttp.Fingerprint | bool = PinnedKey(base64.b64decode(key))
            self._address = f"s://{_bracketed(name)}:{tls_port}"
        else:
            self._ssl = True
            self._address = f"://{_bracketed(name)}:{port or DIRECT_PORT}"

    async def async_pair(self, code: str, name: str) -> str:
        """Trade the code shown by HyperVisu for a token."""
        try:
            async with self._session.post(
                f"http{self._address}/app/ha-bridge/v1/pair",
                json={"code": code, "name": name},
                timeout=REQUEST_TIMEOUT,
                ssl=self._ssl,
            ) as response:
                if response.status == 404:
                    raise HyperVisuError("server_too_old")
                body = await response.json(content_type=None)
        except (aiohttp.ClientError, TimeoutError) as err:
            raise HyperVisuError("cannot_connect") from err
        except ValueError as err:
            raise HyperVisuError("unknown") from err
        if response.status == 200 and isinstance(body, dict) and body.get("token"):
            if body.get("serial") != self._serial:
                raise HyperVisuError("wrong_server")
            return str(body["token"])
        reason = body.get("code") if isinstance(body, dict) else None
        raise HyperVisuError(
            {
                "BAD_CODE": "bad_code",
                "BRIDGE_OFF": "bridge_off",
                "TOO_MANY_TRIES": "too_many_tries",
                "HTTPS_REQUIRED": "cannot_connect",
            }.get(str(reason), "unknown")
        )

    async def async_open(
        self, version: str
    ) -> tuple[dict[str, Any], list[dict[str, Any]], dict[str, dict[str, Any]]]:
        """Connect and return the welcome, the devices and their states."""
        try:
            async with asyncio.timeout(OPENING_TIMEOUT):
                self._ws = await self._session.ws_connect(
                    f"ws{self._address}/{self._serial}/ws-ha-bridge",
                    heartbeat=HEARTBEAT,
                    ssl=self._ssl,
                    max_msg_size=16 * 1024 * 1024,
                )
                await self._ws.send_json(
                    {"type": "hello", "token": self._token, "version": version}
                )
                welcome = await self._expect("welcome")
                if welcome.get("api") != API_VERSION:
                    raise HyperVisuError(
                        "unsupported_version", server=welcome.get("version")
                    )
                devices = (await self._expect("devices"))["devices"]
                states = (await self._expect("states"))["states"]
        except aiohttp.ServerFingerprintMismatch as err:
            raise NotAuthorized("other_key") from err
        except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as err:
            await self.async_close()
            raise HyperVisuError("cannot_connect") from err
        except HyperVisuError:
            await self.async_close()
            raise
        return welcome, devices, states

    async def _expect(self, wanted: str) -> dict[str, Any]:
        assert self._ws is not None
        while True:
            message = await self._ws.receive()
            if message.type is not aiohttp.WSMsgType.TEXT:
                self._raise_closed()
            data: dict[str, Any] = message.json()
            if data.get("type") == wanted:
                return data

    def _raise_closed(self) -> None:
        code = self._ws.close_code if self._ws else None
        if code in (CLOSED_BAD_TOKEN, CLOSED_REVOKED):
            raise NotAuthorized
        raise HyperVisuError("cannot_connect")

    async def async_listen(self, on_message: Callable[[dict[str, Any]], None]) -> None:
        """Pass on messages until the connection ends, which always raises."""
        assert self._ws is not None
        try:
            async for message in self._ws:
                if message.type is not aiohttp.WSMsgType.TEXT:
                    break
                data = message.json()
                if data.get("type") == "result":
                    if (
                        answer := self._answers.pop(data.get("n"), None)
                    ) and not answer.done():
                        answer.set_result(data)
                else:
                    on_message(data)
            self._raise_closed()
        finally:
            for answer in self._answers.values():
                if not answer.done():
                    answer.set_exception(HyperVisuError("cannot_connect"))
            self._answers.clear()

    async def async_command(
        self, device_id: str, capability: str, value: Any, code: str | None = None
    ) -> None:
        """Send a command and wait until the server has carried it out."""
        if self._ws is None or self._ws.closed:
            raise HyperVisuError("cannot_connect")
        number = next(self._numbers)
        answer: asyncio.Future[dict[str, Any]] = (
            asyncio.get_running_loop().create_future()
        )
        self._answers[number] = answer
        message: dict[str, Any] = {
            "type": "command",
            "n": number,
            "id": device_id,
            "capability": capability,
            "op": "set",
            "value": value,
        }
        if code is not None:
            message["code"] = code
        try:
            async with asyncio.timeout(COMMAND_TIMEOUT):
                await self._ws.send_json(message)
                result = await answer
        except (TimeoutError, aiohttp.ClientError, ConnectionError) as err:
            raise HyperVisuError("no_answer") from err
        finally:
            self._answers.pop(number, None)
        if error := result.get("error"):
            raise HyperVisuError(str(error), **(result.get("range") or {}))

    async def async_close(self) -> None:
        """Close the connection."""
        if self._ws is not None:
            await self._ws.close()
