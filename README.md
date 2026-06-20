# Weight Device Production Line Project

Final Advanced Programming project for Adam: a smart factory simulation for assembling and testing a digital weight device.

## Product
The product is a digital weight device built from six main component groups:

1. Platform plate
2. Load cell sensor
3. Amplifier board
4. Controller PCB
5. Display and keypad module
6. Enclosure and label set

## Production Flow
1. Make platform -> QC platform -> platform bin
2. Make load cell -> QC load cell -> load cell bin
3. Make amplifier -> QC amplifier -> amplifier bin
4. Make controller -> QC controller -> controller bin
5. Make display -> QC display -> display bin
6. Make enclosure -> QC enclosure -> enclosure bin
7. Assembly
8. Calibration
9. Final quality control
10. Packaging
11. Shipping

## Main Features
- Python backend using classes, dataclasses, enums, queues, and random defect simulation
- Clear defective-product logic with reject reasons
- Tkinter HMI with Start, Stop, and Reset buttons
- Animated weight-device production pipeline
- Component buffer display
- Error/reject log
- Machine states: Standby, Productive, Faulted, and Target reached
- Calibration tolerance simulation for a known-weight check
- InfluxDB time-series database integration
- Grafana dashboard provisioning through Docker Compose
- Tests for the backend logic
- Solid State portfolio website in the `website` folder

## Run the HMI
```bash
pip install -r requirements.txt
python hmi.py
```

## Run InfluxDB and Grafana
```bash
docker compose up -d
```

InfluxDB: http://localhost:8086

Grafana: http://localhost:3000

Grafana login:
- username: `admin`
- password: `admin`

## Send Telemetry Without Opening the HMI
```bash
python telemetry/producer.py
```

## Run Tests
```bash
pytest
```

## Website
Open `website/index.html` locally or publish the `website` folder to GitHub Pages.

## Grafana dashboard

The project includes a factory dashboard in `grafana/dashboards/weight_device_dashboard.json`.
It shows panels for shipped weight devices, rejects, yield, availability, machine faults, and sensor temperature.

Start InfluxDB and Grafana:

```bash
docker compose up -d
```

Then open Grafana at `http://localhost:3000` and log in with:

- Username: `admin`
- Password: `admin`

Run telemetry from the project root so the dashboard receives live data:

```bash
python -m telemetry.producer
```

The dashboard uses these main values: weight devices shipped, rejects, quality yield, availability, sensor temperature, machine OK, and machine fault.

## Full Docker Mode: InfluxDB + Grafana + Live Producer

This version can run the database, dashboard, and telemetry producer in Docker.
The HMI is still a normal desktop Tkinter app, but the Docker producer sends live data to InfluxDB automatically.

Start everything:

```bash
docker compose up --build
```

Or run it in the background:

```bash
docker compose up --build -d
```

Open Grafana:

```text
http://localhost:3000
```

Login:

```text
username: admin
password: admin
```

Open InfluxDB:

```text
http://localhost:8086
```

Login:

```text
username: admin
password: admin12345
```

The Docker producer stops automatically at 20 shipped weight devices. To run it again:

```bash
docker compose up producer
```

To reset all stored dashboard data:

```bash
docker compose down -v
```

Then start again:

```bash
docker compose up --build
```
