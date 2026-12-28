"""Alarm panels."""

from typing import override

from homeassistant.components.alarm_control_panel import (
    AlarmControlPanelEntity,
    AlarmControlPanelEntityFeature,
    AlarmControlPanelState,
    CodeFormat,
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
    """Add the alarm panels."""
    entry.runtime_data.async_add_platform(
        Platform.ALARM_CONTROL_PANEL, _entities, async_add_entities
    )


def _entities(hub: HyperVisuHub, device: Device) -> list[HyperVisuEntity]:
    return [HyperVisuAlarm(hub, device)] if device.category == "alarm" else []


STATES = {
    "triggered": AlarmControlPanelState.TRIGGERED,
    "armed": AlarmControlPanelState.ARMED_AWAY,
    "partial": AlarmControlPanelState.ARMED_HOME,
    "disarmed": AlarmControlPanelState.DISARMED,
}


class HyperVisuAlarm(HyperVisuEntity, AlarmControlPanelEntity):
    """An alarm. "Home" is the partial arming of HyperVisu.

    The code is checked by the server, for each action that needs it.
    """

    role = "alarm"

    def __init__(self, hub: HyperVisuHub, device: Device) -> None:
        """Work out what this alarm can do."""
        actions = device.attributes["actions"]
        code = device.attributes["code"]
        features = AlarmControlPanelEntityFeature(0)
        if "arm" in actions:
            features |= AlarmControlPanelEntityFeature.ARM_AWAY
        if "partial_arm" in actions:
            features |= AlarmControlPanelEntityFeature.ARM_HOME
        self._attr_supported_features = features
        self._attr_code_format = CodeFormat.NUMBER if any(code.values()) else None
        self._attr_code_arm_required = bool(code.get("arm") or code.get("partial_arm"))
        super().__init__(hub, device)

    @override
    def _update(self) -> None:
        super()._update()
        self._attr_alarm_state = STATES.get(self.values.get("alarm", ""))

    @override
    async def async_alarm_arm_away(self, code: str | None = None) -> None:
        """Arm completely."""
        await self._command("alarm", "arm", code)

    @override
    async def async_alarm_arm_home(self, code: str | None = None) -> None:
        """Arm partially."""
        await self._command("alarm", "partial_arm", code)

    @override
    async def async_alarm_disarm(self, code: str | None = None) -> None:
        """Disarm."""
        await self._command("alarm", "disarm", code)
