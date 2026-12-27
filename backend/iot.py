"""Exp 9: virtual IoT device -> MQTT broker -> backend. Software only."""
import asyncio, json, logging, threading, time
import paho.mqtt.client as mqtt
from amqtt.broker import Broker

HOST, PORT, TOPIC, DEVICE = "127.0.0.1", 1883, "solarsense/plant1/data", "virtual-node-01"
status = {"connected": False, "messages": 0, "last_seen": None, "payload": None}
device = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="")
server = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="")

async def _broker():
    try:
        b = Broker({"listeners": {"default": {"type": "tcp", "bind": f"{HOST}:{PORT}"}},
                    "plugins": {"amqtt.plugins.authentication.AnonymousAuthPlugin": {"allow_anonymous": True}}})
        await b.start()
    except Exception:
        logging.warning("Port %s is busy: using the broker already running there", PORT)
        return
    await asyncio.Event().wait()

def start(handle):
    threading.Thread(target=lambda: asyncio.run(_broker()), daemon=True).start()
    time.sleep(1.5)
    def on_connect(c, *a):
        c.subscribe(TOPIC)
    def on_message(c, u, m):
        try:
            data = json.loads(m.payload)
            status.update(messages=status["messages"] + 1, last_seen=time.time(), payload=data)
            handle(data)
        except Exception:
            logging.exception("Rejected MQTT message")
    server.on_connect, server.on_message = on_connect, on_message
    for c in (server, device):
        c.connect_async(HOST, PORT); c.loop_start()

def publish(data):
    """Returns False if MQTT is unavailable."""
    if not (device.is_connected() and server.is_connected()): return False
    device.publish(TOPIC, json.dumps(data))
    return True
