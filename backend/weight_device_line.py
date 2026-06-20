from dataclasses import dataclass, field
from enum import Enum
from collections import deque
import random
import uuid


class Quality(Enum):
    OK = "OK"
    DEFECTIVE = "DEFECTIVE"


class MachineState(Enum):
    STANDBY = "Standby"
    PRODUCTIVE = "Productive"
    FAULTED = "Faulted"
    TARGET_REACHED = "Target reached"


@dataclass
class Component:
    name: str
    serial: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    quality: Quality = Quality.OK
    defect_reason: str = ""


@dataclass
class WeightDevice:
    platform: Component
    load_cell: Component
    amplifier: Component
    controller: Component
    display: Component
    enclosure: Component
    serial: str = field(default_factory=lambda: "WD-" + str(uuid.uuid4())[:8])
    quality: Quality = Quality.OK
    defect_reason: str = ""

    def is_complete(self) -> bool:
        return all([self.platform, self.load_cell, self.amplifier, self.controller, self.display, self.enclosure])


class WeightDeviceProductionLine:
    """Backend simulation for a smart digital weight-device assembly line.

    The line creates the main product components, performs component quality
    control, stores accepted components in buffers, assembles the finished
    weight device, performs calibration and final QC, and sends accepted units
    to packaging/shipping. The model also produces values suitable for InfluxDB
    and Grafana, such as state, reject count, sensor temperature, calibration
    error, and production yield.
    """

    SAFE_SENSOR_TEMP_LIMIT = 42.0
    CALIBRATION_TOLERANCE_GRAMS = 2.0

    def __init__(self, target=None, seed=None):
        self.target = target
        self.random = random.Random(seed)
        self.running = False
        self.state = MachineState.STANDBY.value
        self.current_step = "Idle"
        self.current_step_index = -1
        self.parts_started = 0
        self.parts_produced = 0
        self.cycle_count = 0
        self.uptime_ticks = 0
        self.downtime_ticks = 0
        self.sensor_temperature = 28.0
        self.calibration_error_grams = 0.0
        self.faulted = False

        self.bins = {
            "platform": deque(),
            "load_cell": deque(),
            "amplifier": deque(),
            "controller": deque(),
            "display": deque(),
            "enclosure": deque(),
        }
        self.qc_rejected = {key: 0 for key in self.bins}
        self.final_rejected = 0
        self.rejected_reasons = {}
        self.reject_events = []
        self.last_error = ""

        self.component_defects = {
            "platform": [("Platform plate warped", 0.010), ("Mounting hole offset", 0.008)],
            "load_cell": [("Load cell sensitivity out of range", 0.012), ("Sensor cable damaged", 0.008)],
            "amplifier": [("Amplifier gain unstable", 0.012), ("Solder bridge on amplifier board", 0.008)],
            "controller": [("Controller firmware not loaded", 0.010), ("PCB connector loose", 0.008)],
            "display": [("Display segment failure", 0.010), ("Keypad response fault", 0.008)],
            "enclosure": [("Enclosure clip broken", 0.010), ("Label position out of tolerance", 0.008)],
        }

        self.steps = [
            "Make Platform", "QC Platform", "Platform Bin",
            "Make Load Cell", "QC Load Cell", "Load Cell Bin",
            "Make Amplifier", "QC Amplifier", "Amplifier Bin",
            "Make Controller", "QC Controller", "Controller Bin",
            "Make Display", "QC Display", "Display Bin",
            "Make Enclosure", "QC Enclosure", "Enclosure Bin",
            "Assembly", "Calibration", "Final QC", "Packaging", "Shipping",
        ]

    def reset(self):
        self.__init__(target=self.target, seed=None)

    def stop(self):
        self.running = False
        self.state = MachineState.STANDBY.value
        self.current_step = "Stopped by operator"
        self.current_step_index = -1

    def _component_title(self, name):
        return name.replace("_", " ").title()

    def _record_reject(self, item, station, reason):
        self.rejected_reasons[reason] = self.rejected_reasons.get(reason, 0) + 1
        self.reject_events.append({"item": f"{item.name.title()} #{item.serial}", "station": station, "reason": reason})
        self.reject_events = self.reject_events[-10:]
        self.last_error = reason

    def _make_component(self, name):
        self.parts_started += 1
        component = Component(name=name)
        for reason, probability in self.component_defects[name]:
            if self.random.random() < probability:
                component.quality = Quality.DEFECTIVE
                component.defect_reason = reason
                break
        return component

    def _qc_component(self, component):
        if component.quality == Quality.DEFECTIVE:
            self.qc_rejected[component.name] += 1
            self._record_reject(component, f"QC - {self._component_title(component.name)}", component.defect_reason)
            return False
        self.bins[component.name].append(component)
        return True

    def _all_bins_ready(self):
        return all(len(queue) > 0 for queue in self.bins.values())

    def _assemble_device(self):
        if not self._all_bins_ready():
            self.state = MachineState.STANDBY.value
            self.last_error = "Waiting for one or more component bins"
            self.downtime_ticks += 1
            return None
        return WeightDevice(
            platform=self.bins["platform"].popleft(),
            load_cell=self.bins["load_cell"].popleft(),
            amplifier=self.bins["amplifier"].popleft(),
            controller=self.bins["controller"].popleft(),
            display=self.bins["display"].popleft(),
            enclosure=self.bins["enclosure"].popleft(),
        )

    def _calibrate(self, device):
        self.current_step = "Calibration"
        self.current_step_index = self.steps.index("Calibration")
        self.calibration_error_grams = round(self.random.uniform(-2.5, 2.5), 2)
        if abs(self.calibration_error_grams) > self.CALIBRATION_TOLERANCE_GRAMS:
            device.quality = Quality.DEFECTIVE
            device.defect_reason = "Calibration outside ±2 g tolerance"
            self.final_rejected += 1
            self._record_reject(Component("Weight Device", serial=device.serial), "Calibration", device.defect_reason)
            return False
        return True

    def _final_qc(self, device):
        final_defects = [
            ("Display reading stability failed", 0.010),
            ("Zero tare function failed", 0.010),
            ("Known weight check out of tolerance", 0.008),
            ("Enclosure fit failed", 0.008),
        ]
        for reason, probability in final_defects:
            if self.random.random() < probability:
                device.quality = Quality.DEFECTIVE
                device.defect_reason = reason
                self.final_rejected += 1
                self._record_reject(Component("Weight Device", serial=device.serial), "Final QC", reason)
                return False
        return True

    def _check_safety(self):
        # A rare simulated machine fault. Normal operation stays below the limit,
        # with only occasional heat spikes from the sensor/electronics area.
        if self.sensor_temperature >= self.SAFE_SENSOR_TEMP_LIMIT:
            self.faulted = True
            self.running = False
            self.state = MachineState.FAULTED.value
            self.current_step = "Safety stop"
            self.current_step_index = -1
            self.last_error = "Sensor/electronics temperature above safe limit"
            self.downtime_ticks += 1
            return False
        return True

    def tick(self):
        if self.target is not None and self.parts_produced >= self.target:
            self.running = False
            self.state = MachineState.TARGET_REACHED.value
            self.current_step = "Target reached"
            self.current_step_index = -1
            return self.snapshot()

        self.cycle_count += 1
        self.running = True
        self.state = MachineState.PRODUCTIVE.value
        self.last_error = ""
        if self.random.random() < 0.02:
            self.sensor_temperature = round(self.random.uniform(42.2, 44.5), 2)
        else:
            self.sensor_temperature = round(self.random.uniform(26.0, 35.5), 2)
        if not self._check_safety():
            return self.snapshot()
        self.uptime_ticks += 1

        component_sequence = [
            ("platform", "Make Platform", "QC Platform", "Platform Bin"),
            ("load_cell", "Make Load Cell", "QC Load Cell", "Load Cell Bin"),
            ("amplifier", "Make Amplifier", "QC Amplifier", "Amplifier Bin"),
            ("controller", "Make Controller", "QC Controller", "Controller Bin"),
            ("display", "Make Display", "QC Display", "Display Bin"),
            ("enclosure", "Make Enclosure", "QC Enclosure", "Enclosure Bin"),
        ]

        for name, make_step, qc_step, bin_step in component_sequence:
            self.current_step = make_step
            self.current_step_index = self.steps.index(make_step)
            component = self._make_component(name)
            self.current_step = qc_step
            self.current_step_index = self.steps.index(qc_step)
            self._qc_component(component)
            self.current_step = bin_step
            self.current_step_index = self.steps.index(bin_step)

        self.current_step = "Assembly"
        self.current_step_index = self.steps.index("Assembly")
        device = self._assemble_device()
        if device is None:
            return self.snapshot()

        if not self._calibrate(device):
            return self.snapshot()

        self.current_step = "Final QC"
        self.current_step_index = self.steps.index("Final QC")
        if self._final_qc(device):
            self.current_step = "Packaging"
            self.current_step_index = self.steps.index("Packaging")
            self.current_step = "Shipping"
            self.current_step_index = self.steps.index("Shipping")
            self.parts_produced += 1
        return self.snapshot()

    def snapshot(self):
        total_rejected = sum(self.qc_rejected.values()) + self.final_rejected
        total_finished = self.parts_produced + total_rejected
        quality_yield = 100.0 if total_finished == 0 else (self.parts_produced / total_finished) * 100
        availability = 100.0 if self.cycle_count == 0 else (self.uptime_ticks / self.cycle_count) * 100
        return {
            "running": self.running,
            "target": self.target,
            "state": self.state,
            "faulted": self.faulted,
            "current_step": self.current_step,
            "current_step_index": self.current_step_index,
            "steps": list(self.steps),
            "sensor_temperature": self.sensor_temperature,
            "safe_sensor_temp_limit": self.SAFE_SENSOR_TEMP_LIMIT,
            "calibration_error_grams": self.calibration_error_grams,
            "calibration_tolerance_grams": self.CALIBRATION_TOLERANCE_GRAMS,
            "parts_started": self.parts_started,
            "parts_produced": self.parts_produced,
            "cycle_count": self.cycle_count,
            "uptime_ticks": self.uptime_ticks,
            "downtime_ticks": self.downtime_ticks,
            "availability_percent": round(availability, 2),
            "bins": {name: len(queue) for name, queue in self.bins.items()},
            "qc_rejected": dict(self.qc_rejected),
            "final_rejected": self.final_rejected,
            "total_rejected": total_rejected,
            "rejected_reasons": dict(self.rejected_reasons),
            "reject_events": list(self.reject_events),
            "last_error": self.last_error,
            "quality_yield_percent": round(quality_yield, 2),
        }


if __name__ == "__main__":
    line = WeightDeviceProductionLine(target=10)
    while line.parts_produced < 10 and line.state != MachineState.FAULTED.value:
        line.tick()
    print(line.snapshot())
