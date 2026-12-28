"""Constants of the HyperVisu integration."""

import logging
from typing import Final

DOMAIN: Final = "hypervisu"
LOGGER = logging.getLogger(__package__)

MANUFACTURER: Final = "Elausys"

CONF_SERIAL: Final = "serial"
CONF_KEY: Final = "spki_sha256"
CONF_TLS_PORT: Final = "tls_port"

# The version of the messages this integration understands.
API_VERSION: Final = 1
