from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from threading import RLock
from typing import Any

from ai_hub_agent.app.core.logging import logger
from ai_hub_agent.app.events.bus import EventBus
from ai_hub_agent.app.perception.interfaces import Sensor
from ai_hub_agent.app.perception.models import SensorHealth


@dataclass(slots=True)
class SensorManager:
    event_bus: EventBus
    _lock: RLock = field(default_factory=RLock, init=False, repr=False)
    _sensors: dict[str, Sensor[Any]] = field(default_factory=dict, init=False, repr=False)

    def register_sensor(self, sensor: Sensor[Any]) -> None:
        with self._lock:
            if sensor.name in self._sensors:
                raise ValueError(f"Sensor '{sensor.name}' is already registered")
            self._sensors[sensor.name] = sensor
        logger.bind(sensor=sensor.name).info("Sensor registered")

    def start_sensor(self, sensor_name: str) -> None:
        sensor = self._sensor(sensor_name)
        sensor.start()

    def stop_sensor(self, sensor_name: str) -> None:
        sensor = self._sensor(sensor_name)
        sensor.stop()

    def start_all(self) -> None:
        for sensor in self.list_sensors().values():
            sensor.start()

    def stop_all(self) -> None:
        for sensor in self.list_sensors().values():
            sensor.stop()

    def list_sensors(self) -> Mapping[str, Sensor[Any]]:
        with self._lock:
            return dict(self._sensors)

    def health_check(self, sensor_name: str | None = None) -> SensorHealth | dict[str, SensorHealth]:
        if sensor_name is not None:
            return self._sensor(sensor_name).health_check()
        return {name: sensor.health_check() for name, sensor in self.list_sensors().items()}

    def read_current(self, sensor_name: str) -> Any:
        sensor = self._sensor(sensor_name)
        logger.bind(sensor=sensor_name).info("Sensor read requested")
        return sensor.read()

    def read_all(self) -> dict[str, Any]:
        return {name: sensor.read() for name, sensor in self.list_sensors().items()}

    def _sensor(self, sensor_name: str) -> Sensor[Any]:
        with self._lock:
            try:
                return self._sensors[sensor_name]
            except KeyError as exc:
                raise KeyError(f"Sensor '{sensor_name}' is not registered") from exc
