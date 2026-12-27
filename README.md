# SolarSense AI (software only, all data simulated)
Windows: double-click `run.bat`. Linux/macOS: `./run.sh`. Then open http://localhost:5000.
Needs Python 3.10+ and internet on the first run. Node is not needed to run; MongoDB is optional.

After editing the frontend: `cd frontend && npm install && npm run build`. Tests: `cd backend && python test_app.py`.

Flow: simulator (background thread) -> power and fault checks -> memory (+ MongoDB if running) -> REST -> React.
Automatic: clock (15 simulated minutes per tick), weather, air temperature, occasional faults, alert clearing, model retraining.
Model: Random Forest on irradiance and panel temperature, 80/20 time split, simulated data only.

Exp 9 (IoT): virtual device -> MQTT (built-in amqtt broker on 127.0.0.1:1883, or an existing one) -> Flask -> React. The device is simulated; no hardware.
