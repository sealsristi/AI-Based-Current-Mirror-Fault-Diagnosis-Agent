import os, json, threading, time, re
from datetime import datetime
from flask import Flask, render_template, request, jsonify
import requests

try:
    import serial
    from serial.tools import list_ports
except Exception:
    serial = None
    list_ports = None

BASE = os.path.dirname(os.path.abspath(__file__))
CFG_PATH = os.path.join(BASE, "settings.json")
app = Flask(__name__)

DEFAULTS = {
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4o-mini",
    "api_key": "",
    "temperature": 0.2
}
settings_lock = threading.Lock()
serial_lock = threading.Lock()
state_lock = threading.Lock()
serial_state = {
    "connected": False, "port": None, "error": None, "last_seen": None,
    "telemetry": None, "button_pressed": False, "message": "Waiting for USB serial connection."
}
ser_obj = None
reader_thread = None
history = []

def load_settings():
    data = dict(DEFAULTS)
    try:
        with open(CFG_PATH, "r", encoding="utf-8") as f:
            saved = json.load(f)
        data.update({k:v for k,v in saved.items() if k in DEFAULTS})
    except Exception:
        pass
    return data

def save_settings(data):
    with settings_lock:
        with open(CFG_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)

def parse_data_line(line):
    # Exact output from current_mirror_trainer_esp32.ino:
    # DATA,T1_V,N1_V,T2_V,N2_V,Iref_mA,Iout_mA,Supply_V,Sensor_V
    parts = line.strip().split(",")
    if len(parts) != 9 or parts[0] != "DATA":
        return None
    try:
        vals = [float(x) for x in parts[1:]]
    except ValueError:
        return None
    keys = ["T1_V","N1_V","T2_V","N2_V","Iref_mA","Iout_mA","Supply_V","Sensor_V"]
    return {k: v for k, v in zip(keys, vals)}

def serial_reader():
    global ser_obj
    while True:
        with serial_lock:
            s = ser_obj
        if s is None:
            break
        try:
            line = s.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                continue
            if line == "BUTTON_PRESSED":
                with state_lock:
                    serial_state["button_pressed"] = True
                    serial_state["message"] = "Physical diagnosis button pressed on ESP32."
                continue
            if line.startswith("ERROR:"):
                with state_lock:
                    serial_state["error"] = line
                    serial_state["message"] = line
                continue
            sample = parse_data_line(line)
            if sample:
                now = datetime.now().isoformat(timespec="seconds")
                sample["timestamp"] = now
                sample["source"] = "ESP32 USB"
                with state_lock:
                    serial_state["telemetry"] = sample
                    serial_state["last_seen"] = now
                    serial_state["error"] = None
                    serial_state["message"] = "Receiving live measurements from ESP32."
                    history.append(sample)
                    del history[:-100]
        except Exception as e:
            with state_lock:
                serial_state["error"] = str(e)
                serial_state["message"] = "USB serial read failed."
            break
    with state_lock:
        serial_state["connected"] = False

@app.get("/")
def index():
    return render_template("index.html")

@app.get("/api/status")
def status():
    with state_lock:
        return jsonify({"serial": dict(serial_state), "history": history[-20:]})

@app.get("/api/ports")
def ports():
    if list_ports is None:
        return jsonify({"ports": [], "error": "pyserial is not installed. Run install.bat or pip install -r requirements.txt."})
    return jsonify({"ports": [{"device":p.device, "description":p.description} for p in list_ports.comports()]})

@app.post("/api/connect")
def connect():
    global ser_obj, reader_thread
    if serial is None:
        return jsonify({"ok":False,"error":"pyserial is not installed. Install requirements first."}), 400
    data = request.get_json(force=True)
    port = data.get("port")
    if not port:
        return jsonify({"ok":False,"error":"Select a serial port."}), 400
    try:
        with serial_lock:
            if ser_obj:
                try: ser_obj.close()
                except Exception: pass
            ser_obj = serial.Serial(port, 115200, timeout=1)
            time.sleep(1.8)  # ESP32 commonly resets when the port opens
            with state_lock:
                serial_state.update({"connected":True,"port":port,"error":None,"message":"USB connected; waiting for first DATA line."})
            reader_thread = threading.Thread(target=serial_reader, daemon=True)
            reader_thread.start()
        return jsonify({"ok":True,"message":"Connected at 115200 baud."})
    except Exception as e:
        return jsonify({"ok":False,"error":str(e)}), 400

@app.post("/api/disconnect")
def disconnect():
    global ser_obj
    with serial_lock:
        if ser_obj:
            try: ser_obj.close()
            except Exception: pass
            ser_obj = None
    with state_lock:
        serial_state.update({"connected":False,"port":None,"message":"USB disconnected."})
    return jsonify({"ok":True})

@app.get("/api/settings")
def get_settings():
    s = load_settings()
    return jsonify({
        "provider": s["provider"], "base_url": s["base_url"], "model": s["model"],
        "has_key": bool(s["api_key"]), "masked_key": ("••••••••" + s["api_key"][-4:]) if s["api_key"] else "",
        "temperature": s["temperature"]
    })

@app.post("/api/settings")
def put_settings():
    data = request.get_json(force=True)
    old = load_settings()
    provider = data.get("provider", old["provider"])
    presets = {
        "openai":"https://api.openai.com/v1",
        "openrouter":"https://openrouter.ai/api/v1",
        "gemini":"https://generativelanguage.googleapis.com/v1beta/openai",
        "custom": data.get("base_url", old["base_url"])
    }
    key = data.get("api_key", "")
    if key == "__KEEP__":
        key = old["api_key"]
    s = {
        "provider": provider,
        "base_url": (data.get("base_url") if provider == "custom" else presets.get(provider, old["base_url"])).rstrip("/"),
        "model": data.get("model", old["model"]).strip(),
        "api_key": key.strip(),
        "temperature": float(data.get("temperature", old["temperature"]))
    }
    if not s["model"]:
        return jsonify({"ok":False,"error":"Model name is required."}), 400
    save_settings(s)
    return jsonify({"ok":True,"message":"Settings saved locally. API key is kept on this computer and is not sent to the browser again."})

SYSTEM_PROMPT = """You are an AI fault-diagnosis assistant for a student-built CURRENT MIRROR circuit trainer.
The hardware is an ESP32 DevKit V1, ADS1115 and two BC547 transistors forming a current mirror. The ESP32 firmware measures four ADS1115 node voltages and calculates Iref and Iout, then reads supply and sensor voltages. It sends those readings to the laptop and displays Iref, Iout, Supply and Sensor on the physical OLED.
IMPORTANT BLIND-DIAGNOSIS RULES:
- The real injected fault is hidden from you. Never claim you know which switch or jumper the instructor changed.
- You receive only electrical measurements and nominal circuit context. Infer a likely fault from evidence.
- Do not assume the readings prove a unique fault. Give a ranked hypothesis and confidence as an estimate, not a calibrated probability.
- Separate observations from inference. Explain which measured values support the hypothesis.
- If multiple faults can produce similar signatures, say so and propose the single most useful next measurement/check.
- Never invent measurements, component states, or tests already performed.
- If values appear physically inconsistent, flag possible wiring, measurement, or calibration issues.
- Safety: advise powering down before continuity/resistance/diode tests. Never advise moving jumpers or switches while powered unless explicitly known safe.
Return ONLY valid JSON with this schema:
{"summary":"brief explanation of what the readings show",
 "hypotheses":[{"fault":"short candidate name","confidence":0-100,"evidence":["measured fact","measured fact"],"reasoning":"why this could cause the signature"}],
 "most_likely_fault":"best candidate or 'Inconclusive'",
 "next_test":{"test":"one specific next test","how":"clear safe instructions","expected_result_if_hypothesis_is_correct":"what to expect"},
 "student_explanation":"plain-language explanation",
 "limitations":"what cannot be determined from current telemetry"}"""

@app.post("/api/diagnose")
def diagnose():
    payload = request.get_json(force=True)
    telemetry = payload.get("telemetry")
    if not isinstance(telemetry, dict):
        return jsonify({"ok":False,"error":"No ESP32 telemetry received yet."}), 400
    required = ["T1_V","N1_V","T2_V","N2_V","Iref_mA","Iout_mA","Supply_V","Sensor_V"]
    try:
        clean = {k: round(float(telemetry[k]), 4) for k in required}
    except Exception:
        return jsonify({"ok":False,"error":"Telemetry is missing one or more expected numeric fields."}), 400
    s = load_settings()
    if not s["api_key"]:
        return jsonify({"ok":False,"error":"Add your model API key in AI Settings first."}), 400
    if not s["model"]:
        return jsonify({"ok":False,"error":"Set a model name in AI Settings."}), 400
    # Do not forward client-side fault labels, switch states, or scenario metadata.
    derived = {
        "delta_current_mA": round(clean["Iref_mA"]-clean["Iout_mA"],4),
        "reference_drop_V": round(clean["T1_V"]-clean["N1_V"],4),
        "output_drop_V": round(clean["T2_V"]-clean["N2_V"],4),
        "current_ratio": round(clean["Iout_mA"]/clean["Iref_mA"],4) if abs(clean["Iref_mA"])>1e-6 else None
    }
    user_prompt = {
        "board_context": {
            "reference_resistor": "2.2 kΩ; Iref_mA = (T1_V - N1_V) / 2.2",
            "output_load": "1.0 kΩ; Iout_mA = (T2_V - N2_V) / 1.0",
            "supply_sense": "GPIO34 through 100 kΩ / 100 kΩ divider; firmware doubles the ADC pin voltage",
            "sensor": "GPIO32 potentiometer wiper voltage",
            "ads1115_channels": {"A0":"T1_V","A1":"N1_V","A2":"T2_V","A3":"N2_V"},
            "nominal_logic_supply":"3.3 V",
            "fault_catalogue_context": [
                "reference branch open / wrong reference resistance",
                "output load open",
                "collector-emitter short or transistor path fault",
                "emitter resistor unintentionally introduced",
                "low supply rail",
                "sensor disconnected or sensor input fault",
                "base-collector link open",
                "LED indicator path open or wrong LED GPIO (these may not affect current-mirror readings)"
            ]
        },
        "measurements_from_esp32": clean,
        "derived_values_calculated_by_laptop_from_esp32_measurements": derived,
        "instruction": "Diagnose blind. The fault label and physical switch/jumper state are intentionally not provided."
    }
    try:
        url = s["base_url"].rstrip("/") + "/chat/completions"
        headers = {"Authorization":"Bearer "+s["api_key"],"Content-Type":"application/json"}
        if s["provider"] == "openrouter":
            headers["HTTP-Referer"] = "http://127.0.0.1:5000"
            headers["X-Title"] = "Current Mirror Fault Diagnosis Trainer"
        response = requests.post(url, headers=headers, timeout=90, json={
            "model":s["model"], "temperature":s["temperature"],
            "response_format":{"type":"json_object"},
            "messages":[{"role":"system","content":SYSTEM_PROMPT},
                       {"role":"user","content":json.dumps(user_prompt)}]
        })
        if response.status_code >= 400:
            return jsonify({"ok":False,"error":f"Model API returned HTTP {response.status_code}: {response.text[:500]}"}), 502
        content = response.json()["choices"][0]["message"]["content"]
        content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content.strip(), flags=re.I)
        result = json.loads(content)
        if not isinstance(result, dict):
            raise ValueError("Model response is not a JSON object.")
        return jsonify({"ok":True,"diagnosis":result,"measurements_used":clean,"model":s["model"],"timestamp":datetime.now().isoformat(timespec="seconds")})
    except requests.exceptions.Timeout:
        return jsonify({"ok":False,"error":"The model request timed out. Try a faster model or retry."}), 504
    except requests.exceptions.RequestException as e:
        return jsonify({"ok":False,"error":"Could not reach the model API: "+str(e)}), 502
    except (ValueError, KeyError, TypeError) as e:
        return jsonify({"ok":False,"error":"The model returned an unreadable response: "+str(e)}), 502

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
