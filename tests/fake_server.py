"""A small HyperVisu server: the identity, the pairing and the messages of the real one."""

import asyncio
import base64
import datetime as dt
import hashlib
import json
from pathlib import Path
import ssl
from typing import Any

from aiohttp import WSCloseCode, WSMsgType, web
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import (
    Encoding,
    NoEncryption,
    PrivateFormat,
    PublicFormat,
)
from cryptography.x509.oid import NameOID

SERIAL = "aabbccddeeff"
TOKEN = "good-token"
CODE = "12345678"


def make_certificate(folder: Path) -> tuple[ssl.SSLContext, str]:
    """A certificate of its own, as each server has, and the fingerprint of its key."""
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "HyperVisu")])
    now = dt.datetime.now(dt.UTC)
    certificate = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(days=1))
        .not_valid_after(now + dt.timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    file = folder / f"{certificate.serial_number}.pem"
    file.write_bytes(
        certificate.public_bytes(Encoding.PEM)
        + key.private_bytes(Encoding.PEM, PrivateFormat.PKCS8, NoEncryption())
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(file)
    spki = key.public_key().public_bytes(
        Encoding.DER, PublicFormat.SubjectPublicKeyInfo
    )
    return context, base64.b64encode(hashlib.sha256(spki).digest()).decode()


class FakeServer:
    """Runs on 127.0.0.1, on a port of its own."""

    def __init__(self) -> None:
        self.serial = SERIAL
        self.name = "Test home"
        self.version = "5.0.0"
        self.api = 1
        self.product = "hypervisu"
        self.identity_body: str | None = None
        self.token = TOKEN
        self.pair_answer: tuple[int, str] | None = None
        self.devices: list[dict[str, Any]] = []
        self.states: dict[str, dict[str, Any]] = {}
        self.commands: list[dict[str, Any]] = []
        self.hellos: list[dict[str, Any]] = []
        self.pairings: list[dict[str, Any]] = []
        # What the next commands answer; None: nothing at all.
        self.error: dict[str, Any] | None = {}
        self.port = 0
        self.tls_port: int | None = None
        self.key: str | None = None
        self._sockets: set[web.WebSocketResponse] = set()
        self._runner: web.AppRunner | None = None

    @property
    def host(self) -> str:
        """The address to enter."""
        return f"127.0.0.1:{self.port}"

    async def start(self, tls: tuple[ssl.SSLContext, str] | None = None) -> None:
        """Listen, on the same port as before after a stop."""
        app = web.Application()
        app.router.add_get("/app/api/identity", self._identity)
        app.router.add_post("/app/ha-bridge/v1/pair", self._pair)
        app.router.add_get("/{serial}/ws-ha-bridge", self._socket)
        self._runner = web.AppRunner(app, shutdown_timeout=0.1)
        await self._runner.setup()
        await web.TCPSite(self._runner, "127.0.0.1", self.port).start()
        self.port = self._runner.addresses[0][1]
        if tls:
            context, self.key = tls
            await web.TCPSite(
                self._runner, "127.0.0.1", self.tls_port or 0, ssl_context=context
            ).start()
            self.tls_port = self._runner.addresses[1][1]

    async def stop(self) -> None:
        """Close everything, as a restart does."""
        await self.close_sockets(WSCloseCode.GOING_AWAY)
        if self._runner:
            await self._runner.cleanup()
            self._runner = None

    async def close_sockets(self, code: int) -> None:
        """Close the connections with a code."""
        for socket in list(self._sockets):
            await socket.close(code=code)

    async def send(self, message: dict[str, Any] | str) -> None:
        """Send a message to whoever is connected."""
        text = message if isinstance(message, str) else json.dumps(message)
        for socket in self._sockets:
            await socket.send_str(text)

    async def change(self, device_id: str, **state: Any) -> None:
        """A device has a new state."""
        self.states[device_id] = {"online": True, **state}
        await self.send(
            {"type": "change", "id": device_id, "state": self.states[device_id]}
        )

    async def send_devices(self) -> None:
        """The list of devices has changed."""
        await self.send({"type": "devices", "devices": self.devices})

    async def _identity(self, request: web.Request) -> web.Response:
        if self.identity_body is not None:
            return web.Response(text=self.identity_body)
        data: dict[str, Any] = {
            "product": self.product,
            "sn": self.serial,
            "name": self.name,
            "version": self.version,
        }
        if self.key:
            data["tls"] = {"port": self.tls_port, "spki_sha256": self.key}
        return web.json_response({"data": data})

    async def _pair(self, request: web.Request) -> web.Response:
        body = await request.json()
        self.pairings.append(body)
        if self.pair_answer:
            status, text = self.pair_answer
            return web.Response(status=status, text=text)
        if body["code"] != CODE:
            return web.json_response({"code": "BAD_CODE"}, status=403)
        return web.json_response({"token": self.token, "serial": self.serial})

    async def _socket(self, request: web.Request) -> web.WebSocketResponse:
        socket = web.WebSocketResponse()
        await socket.prepare(request)
        self._sockets.add(socket)
        try:
            async for message in socket:
                if message.type is WSMsgType.TEXT:
                    await self._answer(socket, message.json())
        finally:
            self._sockets.discard(socket)
        return socket

    async def _answer(
        self, socket: web.WebSocketResponse, message: dict[str, Any]
    ) -> None:
        if message["type"] == "hello":
            self.hellos.append(message)
            if message["token"] != self.token:
                await socket.close(code=4001)
                return
            await socket.send_json(
                {
                    "type": "welcome",
                    "api": self.api,
                    "version": self.version,
                    "name": self.name,
                }
            )
            await socket.send_json({"type": "devices", "devices": self.devices})
            await socket.send_json({"type": "states", "states": self.states})
            return
        self.commands.append(message)
        if self.error is not None:
            await asyncio.sleep(0)
            await socket.send_json({"type": "result", "n": message["n"], **self.error})
