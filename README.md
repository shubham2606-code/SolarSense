# ☀️ SolarSense AI

A software-only solar PV monitoring dashboard with a virtual IoT sensor (MQTT), a Flask backend, a React frontend and a machine learning model.

Built as a TE AI & DS mini project for **Solar Technology and Maintenance** (Experiment 9: IoT-Based Real-Time Solar PV Monitoring and Performance Dashboard).

> **Note:** All data is simulated. No physical hardware or real sensor is used.

## Features

- Live power, voltage, current, sunlight and panel temperature
- Energy flow between solar panel, home, battery and grid
- Fault alerts and a system health score
- Virtual IoT device that sends readings over MQTT
- Power estimation with a Random Forest model
- CSV and PDF reports
- Estimated money saved and CO₂ avoided
- Dark mode and a layout that adapts to phones

## How it works

```
Virtual sensor → MQTT broker → Flask backend → Memory / MongoDB → REST API → React dashboard
```

The simulation starts on its own with 30 days of past data. Each new reading represents 15 simulated minutes. The past data is generated directly; live readings go through MQTT, with a direct fallback if MQTT is unavailable.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | React, Chart.js |
| Backend | Python, Flask |
| IoT | MQTT (paho-mqtt, amqtt broker) |
| Machine learning | scikit-learn (Random Forest) |
| Database | MongoDB (optional) |
| Reports | CSV, ReportLab (PDF) |

## Getting started

**Requirements:** Python 3.10 or newer, and internet for the first install. Node.js is only needed if you change the frontend.

```bash
git clone https://github.com/shubham2606-code/SolarSense.git
cd SolarSense
```

**Windows:** double-click `run.bat`.

**Linux / macOS:**

```bash
sh run.sh
```

Then open http://localhost:5000.

The MQTT port is set in `backend/iot.py`. If your system blocks it, change it there (for example to `18830`).

### Editing the frontend

```bash
cd frontend
npm install
npm run build
```

### Running tests

With the virtual environment active:

```bash
cd backend
python test_app.py
```

## Project structure

```
SolarSense/
├── backend/
│   ├── app.py        # Flask API and simulation
│   ├── core.py       # Solar formulas and fault rules
│   ├── iot.py        # Virtual device and MQTT
│   └── test_app.py   # Tests
├── frontend/
│   ├── src/          # React source
│   └── build/        # Built dashboard served by Flask
├── run.bat
└── run.sh
```

## API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/dashboard/overview` | Dashboard data |
| GET | `/api/sensors/latest` | Latest reading |
| GET | `/api/sensors/history` | Past readings (`?from=&to=`) |
| GET | `/api/predictions` | Model results |
| GET | `/api/reports/csv`, `/api/reports/pdf` | Download reports |
| GET | `/api/ping`, `/api/health` | Status checks |
| POST | `/api/settings` | Change settings |
| POST | `/api/alerts/<id>/acknowledge` | Acknowledge an alert |
| POST | `/api/simulation/reset` | Restart the simulation |

## Calculations and assumptions

- Power: `P = V × I`
- Energy: trapezoidal integration of power over time
- Sunrise at 06:00 and sunset at 18:00
- Panel temperature = air temperature + 0.03 × irradiance
- Power drops 0.4% for every °C above 25 °C
- Savings use ₹8 per kWh (changeable); CO₂ uses 0.7 kg per kWh (approximate)

## Limitations

- The model is trained and tested on simulated data only, so its score is not real-world accuracy.
- It estimates power from irradiance and panel temperature; it does not forecast future weather.
- Battery, home load and grid are simulated.

## Acknowledgement

An AI assistant (Claude) was used to help improve the dashboard and add the MQTT part.

## Author

[shubham2606-code](https://github.com/shubham2606-code)
