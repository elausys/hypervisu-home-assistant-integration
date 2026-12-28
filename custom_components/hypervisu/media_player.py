"""Audio zones."""

from typing import override

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass,
    MediaPlayerEntity,
    MediaPlayerEntityFeature,
    MediaPlayerState,
    MediaType,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import HyperVisuEntity
from .hub import Device, HyperVisuConfigEntry, HyperVisuHub

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HyperVisuConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add the audio zones."""
    entry.runtime_data.async_add_platform(
        Platform.MEDIA_PLAYER, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuMediaPlayer(hub, device)] if device.category == "audio" else []


FEATURES = {
    "power": MediaPlayerEntityFeature.TURN_ON | MediaPlayerEntityFeature.TURN_OFF,
    "volume": MediaPlayerEntityFeature.VOLUME_SET,
    "mute": MediaPlayerEntityFeature.VOLUME_MUTE,
    "play": MediaPlayerEntityFeature.PLAY
    | MediaPlayerEntityFeature.PAUSE
    | MediaPlayerEntityFeature.STOP,
    "skip": MediaPlayerEntityFeature.PREVIOUS_TRACK
    | MediaPlayerEntityFeature.NEXT_TRACK,
    "source": MediaPlayerEntityFeature.SELECT_SOURCE,
}


class HyperVisuMediaPlayer(HyperVisuEntity, MediaPlayerEntity):
    """An audio zone."""

    role = "media_player"
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER
    _attr_media_content_type = MediaType.MUSIC

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Work out what this zone can do."""
        features = MediaPlayerEntityFeature(0)
        for capability, feature in FEATURES.items():
            if capability in device.capabilities:
                features |= feature
        self._attr_supported_features = features
        self._attr_source_list = device.attributes.get("sources")
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        values = self.values
        self._attr_state = self._state()
        volume = values.get("volume")
        self._attr_volume_level = None if volume is None else volume / 100
        self._attr_is_volume_muted = values.get("muted")
        self._attr_source = values.get("source")
        self._attr_media_title = values.get("title")
        self._attr_media_artist = values.get("artist")

    def _state(self) -> MediaPlayerState | None:
        if self.values.get("power") is False:
            return MediaPlayerState.OFF
        if (playing := self.values.get("playing")) is not None:
            return MediaPlayerState.PLAYING if playing else MediaPlayerState.PAUSED
        # A zone that cannot be switched is always on.
        return (
            MediaPlayerState.ON
            if self.values.get("power") or "power" not in self.device.capabilities
            else None
        )

    @override
    async def async_turn_on(self) -> None:
        """Turn the zone on."""
        await self._command("power", True)

    @override
    async def async_turn_off(self) -> None:
        """Turn the zone off."""
        await self._command("power", False)

    @override
    async def async_set_volume_level(self, volume: float) -> None:
        """Set the volume, 0 to 1."""
        await self._command("volume", round(volume * 100))

    @override
    async def async_mute_volume(self, mute: bool) -> None:
        """Mute or not."""
        await self._command("mute", mute)

    @override
    async def async_media_play(self) -> None:
        """Play."""
        await self._command("play", True)

    @override
    async def async_media_pause(self) -> None:
        """Pause: HyperVisu has one command for both."""
        await self._command("play", False)

    @override
    async def async_media_stop(self) -> None:
        """Stop."""
        await self._command("play", False)

    @override
    async def async_media_previous_track(self) -> None:
        """Go to the previous track."""
        await self._command("skip", "previous")

    @override
    async def async_media_next_track(self) -> None:
        """Go to the next track."""
        await self._command("skip", "next")

    @override
    async def async_select_source(self, source: str) -> None:
        """Choose the source."""
        await self._command("source", source)
