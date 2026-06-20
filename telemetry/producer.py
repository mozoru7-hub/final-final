from datetime import datetime, timezone
import os
import time

try:
    from influxdb_client import InfluxDBClient, Point
    from influxdb_client.client.write_api import SYNCHRONOUS
except Exception:
    InfluxDBClient = None
    Point = None
    SYNCHRONOUS = None

from backend.weight_device_line import MachineState, WeightDeviceProductionLine

URL = os.getenv("INFLUXDB_URL", "http://localhost:8086")
TOKEN = os.getenv("INFLUXDB_TOKEN", "my-token")
ORG = os.getenv("INFLUXDB_ORG", "factory")
BUCKET = os.getenv("INFLUXDB_BUCKET", "weight_device_data")
TARGET = int(os.getenv("WEIGHT_DEVICE_TARGET", "20"))
INTERVAL = float(os.getenv("PRODUCER_INTERVAL_SECONDS", "1"))


class TelemetryClient:
    """Writes weight-device production snapshots to InfluxDB.

    When running with Docker Compose, the URL is http://influxdb:8086.
    When running locally, the URL is http://localhost:8086.
    """

    def __init__(self, retries=30, delay=2):
        self.enabled = False
        self.client = None
        self.write_api = None
        if InfluxDBClient is None:
            print("InfluxDB client package is missing. Run: pip install -r requirements.txt")
            return

        for attempt in range(1, retries + 1):
            try:
                self.client = InfluxDBClient(url=URL, token=TOKEN, org=ORG)
                self.client.ping()
                self.write_api = self.client.write_api(write_options=SYNCHRONOUS)
                self.enabled = True
                print(f"Connected to InfluxDB at {URL}")
                return
            except Exception as error:
                print(f"Waiting for InfluxDB... attempt {attempt}/{retries}: {error}")
                time.sleep(delay)

        print("Could not connect to InfluxDB. Telemetry disabled.")

    def write_snapshot(self, snapshot):
        if not self.enabled:
            return
        try:
            point = (
                Point("weight_device_factory")
                .tag("line", "A")
                .tag("state", str(snapshot["state"]))
                .field("machine_state", str(snapshot["state"]))
                .field("machine_ok", 1 if snapshot["state"] == "Productive" else 0)
                .field("machine_fault", 1 if snapshot["faulted"] else 0)
                .field("target", int(snapshot["target"] or 0))
                .field("current_step", str(snapshot["current_step"]))
                .field("step_index", int(snapshot["current_step_index"]))
                .field("parts_produced", int(snapshot["parts_produced"]))
                .field("parts_started", int(snapshot["parts_started"]))
                .field("total_rejected", int(snapshot["total_rejected"]))
                .field("final_rejected", int(snapshot["final_rejected"]))
                .field("quality_yield_percent", float(snapshot["quality_yield_percent"]))
                .field("availability_percent", float(snapshot["availability_percent"]))
                .field("sensor_temperature", float(snapshot["sensor_temperature"]))
                .field("calibration_error_grams", float(snapshot["calibration_error_grams"]))
                .time(datetime.now(timezone.utc))
            )
            self.write_api.write(bucket=BUCKET, org=ORG, record=point)
        except Exception as error:
            print(f"Telemetry write failed: {error}")


if __name__ == "__main__":
    line = WeightDeviceProductionLine(target=TARGET)
    telemetry = TelemetryClient()
    print(f"Sending weight-device telemetry to InfluxDB. Target: {TARGET} weight devices.")

    while True:
        snapshot = line.tick()
        telemetry.write_snapshot(snapshot)
        print(
            f"state={snapshot['state']} step={snapshot['current_step']} "
            f"produced={snapshot['parts_produced']} rejected={snapshot['total_rejected']} "
            f"temp={snapshot['sensor_temperature']}C calibration={snapshot['calibration_error_grams']}g"
        )

        if snapshot["state"] == MachineState.TARGET_REACHED.value:
            print("Target reached. Producer stopped.")
            break
        if snapshot["state"] == MachineState.FAULTED.value:
            print("Machine faulted. Producer stopped.")
            break

        time.sleep(INTERVAL)
