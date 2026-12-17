<div align="center">

# ⚡ Current Mirror Lab

### ESP32 + AI Fault Diagnosis Agent

**A hands-on electronics trainer that measures a BC547 current mirror, streams live data to your laptop, and lets an AI agent diagnose hidden faults, blind.**

![ESP32](https://img.shields.io/badge/Hardware-ESP32%20DevKit%20V1-E7352C?logo=espressif&logoColor=white)
![ADC](https://img.shields.io/badge/ADC-ADS1115%2016--bit-blue)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Backend-Flask-000000?logo=flask&logoColor=white)
![Arduino](https://img.shields.io/badge/Firmware-Arduino%20C%2B%2B-00979D?logo=arduino&logoColor=white)
![AI](https://img.shields.io/badge/AI-OpenAI--compatible%20LLMs-8A2BE2)
![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey)

[Overview](#-overview) · [How it works](#-how-it-works) · [Hardware](#-hardware) · [Quick start](#-quick-start) · [Fault catalogue](#-the-10-injectable-faults) · [AI configuration](#-ai-provider-configuration) · [Safety](#-safety-and-limitations)

</div>

---

## 📖 Overview

**Current Mirror Lab** is a teaching and demonstration platform for analog fault diagnosis. A physical current mirror circuit is built on a breadboard with **8 slide switches and 2 jumper wires** that inject faults. An **ESP32** measures the circuit through an **ADS1115** ADC, shows the results on an OLED display, and streams them over USB to a local **Flask** web app. The app mirrors the OLED in your browser and asks an **AI agent** to work out what is wrong.

The key idea is the **blind diagnosis challenge**. The AI never sees which switch was flipped. It receives only the electrical evidence, the same numbers a student would read from a multimeter, and must reason its way to the likely fault.

### ✨ Features

| | Feature | Details |
|---|---|---|
| 📡 | **Live telemetry** | One reading per second, plus an instant reading on button press |
| 🖥️ | **OLED mirror** | The browser shows exactly what the physical OLED shows, with no recalculation |
| 🧠 | **Blind AI diagnosis** | No fault labels, switch states or answer keys are ever sent to the model |
| 📊 | **Ranked hypotheses** | Evidence-backed fault candidates, each with a confidence estimate |
| 🔬 | **Next-test suggestions** | The agent proposes a safe, discriminating bench measurement |
| 🔌 | **Provider-agnostic** | OpenAI, Google Gemini, OpenRouter or any OpenAI-compatible endpoint |
| 🔒 | **Key stays local** | The API key lives only in the Python backend and is never sent to the browser |
| 🪟 | **One-click Windows setup** | `install_windows.bat` and `run_windows.bat` |

---

## 🧩 How it works

### System architecture

```mermaid
flowchart LR
    subgraph HW["🔧 Hardware"]
        direction TB
        CM["BC547 Current Mirror<br/>+ fault switches"]
        ADC["ADS1115<br/>16-bit ADC"]
        ESP["ESP32 DevKit V1"]
        OLED["0.96 in OLED"]
        CM -->|"A0 - A3<br/>node voltages"| ADC
        ADC -->|"I2C"| ESP
        ESP --> OLED
    end

    subgraph PC["💻 Laptop - 127.0.0.1:5000"]
        direction TB
        SER["Serial reader<br/>parses DATA lines"]
        API["Flask server<br/>app.py"]
        UI["Browser dashboard<br/>index.html"]
        SER --> API
        API <--> UI
    end

    LLM["☁️ AI provider<br/>OpenAI / Gemini /<br/>OpenRouter / custom"]

    ESP ==>|"USB serial<br/>115200 baud"| SER
    API <-->|"HTTPS<br/>chat completions"| LLM
```

### Data flow of one diagnosis

```mermaid
sequenceDiagram
    autonumber
    participant C as Current Mirror
    participant E as ESP32 + ADS1115
    participant F as Flask Backend
    participant B as Browser
    participant A as AI Model

    loop Every 1 second
        C->>E: Node voltages (A0..A3, supply, sensor)
        E->>E: Compute Iref and Iout
        E->>E: Update OLED
        E->>F: DATA,T1_V,N1_V,T2_V,N2_V,Iref,Iout,Supply,Sensor
        F->>B: Live telemetry (polling)
    end

    B->>F: Click "Diagnose current readings"
    F->>A: 8 telemetry values + circuit context<br/>(no fault labels, no switch states)
    A-->>F: Ranked hypotheses, evidence, next test
    F-->>B: Render diagnosis
```

### The serial protocol

The firmware prints one CSV line per reading. The web app parses exactly these fields and does **not** recalculate or simulate them.

```
DATA,T1_V,N1_V,T2_V,N2_V,Iref_mA,Iout_mA,Supply_V,Sensor_V
DATA,3.291,2.104,3.288,1.987,0.540,1.301,3.296,1.652
```

| Field | Meaning | ADS1115 channel / source |
|---|---|---|
| `T1_V` | Top of the 2.2 kΩ reference resistor | A0 |
| `N1_V` | Collector of Q1 (reference transistor) | A1 |
| `T2_V` | Top of the 1 kΩ load resistor | A2 |
| `N2_V` | Collector of Q2 (output transistor) | A3 |
| `Iref_mA` | Reference current = (T1 − N1) / 2.2 kΩ | calculated on ESP32 |
| `Iout_mA` | Output current = (T2 − N2) / 1 kΩ | calculated on ESP32 |
| `Supply_V` | Supply voltage via 100k/100k divider (× 2) | GPIO34 |
| `Sensor_V` | Potentiometer sensor voltage | GPIO32 |

> The sample line above is illustrative only. Real values depend on your build.

> [!IMPORTANT]
> **The ESP32 firmware does not perform diagnosis.** It only measures and reports. All fault reasoning is done by the AI agent running through the laptop application.

---

## 🔧 Hardware

### Block diagram of the trainer

```mermaid
flowchart TB
    VCC(["3V3 rail"]) --> D["1N4007 diode<br/>SW6 bypass: low-supply fault"]
    D --> RAIL(["Mirror supply rail"])

    RAIL --> SW1["SW1"] --> RREF["R_ref 2.2k<br/>A0 top / A1 bottom"]
    RAIL --> SW2["SW2"] --> RLOAD["R_load 1k<br/>A2 top / A3 bottom"]
    SW1 -. "SW4 adds 6.8k<br/>wrong Rref fault" .-> RREF

    RREF --> Q1["Q1 BC547<br/>diode-connected<br/>collector to base via Jumper 1"]
    RLOAD --> Q2["Q2 BC547<br/>output transistor"]

    Q1 -- "bases tied together" --- Q2
    Q1 --> GND(["GND"])
    Q2 --> RE["47 ohm emitter R<br/>SW5 shorts it out<br/>SW3 shorts C-E"]
    RE --> GND
```

### Bill of materials

| Qty | Component | Role |
|:---:|---|---|
| 1 | ESP32 DevKit V1 | Main controller |
| 1 | ADS1115 ADC module | 4-channel 16-bit voltage measurement |
| 3 | BC547 NPN transistor | 2 for the current mirror, 1 for the buzzer driver |
| 1 | 0.96″ OLED (SSD1306, I²C) | Local status display |
| 1 | 1N4007 diode | Low-supply-voltage fault |
| 10 | Resistors | 2.2k, 1k, 47Ω, 6.8k, 10k ×2, 330Ω, 100k ×2, 1M |
| 1 | 10 kΩ potentiometer | Analog sensor simulation |
| 8 | SPST slide switches | Fault injection |
| 2 | Male-to-male jumper wires | Fault injection (base-collector link and LED GPIO selector) |
| 1 | Red LED, push button, active 3.3 V buzzer | Indication and trigger |
| 1 | Breadboard, jumper wires, USB data cable | Assembly and power |

### ESP32 pin map

```
                  ┌──────────────────────┐
                  │     ESP32 DevKit V1   │
                  │                       │
   OLED + ADS SDA ┤ GPIO21        GPIO34 ├ Supply sense (100k/100k divider)
   OLED + ADS SCL ┤ GPIO22        GPIO32 ├ Sensor (potentiometer via SW7)
   Red LED path   ┤ GPIO25        GPIO27 ├ Push button (to GND)
   Wrong-LED pin  ┤ GPIO26        GPIO18 ├ Buzzer driver (via 10k to Q3)
                  │                       │
   ADS1115 VDD    ┤ 3V3            GND   ├ Common ground
                  └──────────────────────┘
                         │ USB (115200 baud)
                         ▼
                      Laptop
```

| GPIO | Function | GPIO | Function |
|:---:|---|:---:|---|
| 21 | I²C SDA (ADS1115 + OLED) | 32 | Sensor voltage input |
| 22 | I²C SCL (ADS1115 + OLED) | 34 | Supply voltage sense |
| 25 | LED output (healthy position) | 27 | Push button (internal pull-up) |
| 26 | LED output (fault position, unconnected when healthy) | 18 | Buzzer driver |

### What the OLED shows

```
┌────────────────────────┐
│ Current Mirror Trainer │
│                        │
│ Iref  : 1.15 mA        │
│ Iout  : 1.14 mA        │
│ Supply: 3.29 V         │
│ Sensor: 1.65 V         │
└────────────────────────┘
```

> 📄 The full component-by-component wiring list is in [`hardware/Current_Mirror_Trainer_Components_and_Connections.txt`](hardware/Current_Mirror_Trainer_Components_and_Connections.txt).

---

## 🧪 The 10 injectable faults

Set the healthy baseline before powering on:

| Item | Healthy position |
|---|---|
| Slide switches **1, 2, 5, 6, 7, 8** | **ON** |
| Slide switches **3, 4** | **OFF** |
| Jumper wire 1 | Plugged in at both ends |
| Jumper wire 2 (end 2) | On **GPIO25** |

| # | Fault | How to inject it |
|:---:|---|---|
| 1 | Reference resistor open | Slide switch 1 → **OFF** |
| 2 | Output load open | Slide switch 2 → **OFF** |
| 3 | Collector-emitter short | Slide switch 3 → **ON** |
| 4 | Wrong reference resistance | Slide switch 4 → **ON** |
| 5 | Emitter resistor introduced | Slide switch 5 → **OFF** |
| 6 | Low supply voltage | Slide switch 6 → **OFF** |
| 7 | Sensor disconnected | Slide switch 7 → **OFF** |
| 8 | LED path open | Slide switch 8 → **OFF** |
| 9 | Base-collector open | Pull out one end of Jumper wire 1 |
| 10 | Wrong LED GPIO | Move Jumper wire 2 (end 2) to **GPIO26** |

> [!NOTE]
> Some faults cannot be told apart from the four OLED values alone. For example, an LED-path fault may not change the mirror currents at all. The agent is instructed to **state its uncertainty and propose a discriminating test** instead of guessing.

---

## 🖥️ The dashboard

```
┌───────────────────────────────────────────────────────────────────────────┐
│ ⚡ CURRENT MIRROR LAB     Telemetry │ AI diagnosis │ History   ● USB LIVE ⚙ │
├───────────────────────────────────────────────────────────────────────────┤
│  01 / ESP32 TELEMETRY                                                      │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────┐                       │
│  │ Iref     │ │ Iout     │ │ Supply   │ │ Sensor   │                       │
│  │ 1.15 mA  │ │ 1.14 mA  │ │ 3.29 V   │ │ 1.65 V   │                       │
│  └──────────┘ └──────────┘ └──────────┘ └──────────┘                       │
│  ┌─ OLED display mirror ───────┐  ┌─ ADS1115 node voltages ──────────────┐ │
│  │ Iref  : 1.15 mA             │  │ T1 ███████████░░  3.29 V             │ │
│  │ Iout  : 1.14 mA             │  │ N1 ██████░░░░░░░  2.10 V             │ │
│  │ Supply: 3.29 V              │  │ T2 ███████████░░  3.29 V             │ │
│  │ Sensor: 1.65 V              │  │ N2 ██████░░░░░░░  2.15 V             │ │
│  └─────────────────────────────┘  └──────────────────────────────────────┘ │
│                                                                            │
│  02 / AI DIAGNOSIS AGENT                                                   │
│  [ Diagnose current readings ↗ ]   [ Configure AI model ]                  │
│  ┌─ What the AI thinks ──────────┐  ┌─ Next test to perform ─────────────┐ │
│  │ 1. Hypothesis A    (conf. 0.7)│  │ Measure ... with a multimeter      │ │
│  │ 2. Hypothesis B    (conf. 0.2)│  │ Expected result: ...               │ │
│  └───────────────────────────────┘  └────────────────────────────────────┘ │
│                                                                            │
│  03 / EVIDENCE TRAIL  - recent timestamped ESP32 samples                   │
└───────────────────────────────────────────────────────────────────────────┘
```

<!--
📸 Optional: add real screenshots. Create a docs/images folder, upload your PNGs, then uncomment:

<p align="center">
  <img src="docs/images/dashboard.png" width="85%" alt="Live telemetry dashboard">
</p>
<p align="center">
  <img src="docs/images/diagnosis.png" width="85%" alt="AI diagnosis result">
</p>
-->

---

## 🚀 Quick start

### Requirements

- Windows 10/11, macOS or Linux
- **Python 3.10+**
- ESP32 connected with a **USB data cable** (not a charge-only cable)
- The USB-to-UART driver for your board, if needed (CP210x or CH340)
- An API key for one supported AI provider

### Step 1: Flash the ESP32

1. Install the **Arduino IDE** with ESP32 board support.
2. In *Library Manager*, install:
   - **Adafruit ADS1X15** (accept its dependencies)
   - **U8g2** by oliver
3. Open [`firmware/current_mirror_trainer_esp32.ino`](firmware/current_mirror_trainer_esp32.ino).
4. Select **ESP32 Dev Module** and your COM port, then click **Upload**.

> If your OLED is a 1.3″ SH1106 instead of a 0.96″ SSD1306, change `SSD1306` to `SH1106` in the `U8G2_...` line of the firmware.

### Step 2: Install the app

<details open>
<summary><b>🪟 Windows</b></summary>

1. Install Python 3.10+ and tick **Add Python to PATH**.
2. Double-click **`install_windows.bat`** (creates a virtual environment and installs dependencies).
3. Double-click **`run_windows.bat`**. The dashboard opens at `http://127.0.0.1:5000`.

</details>

<details>
<summary><b>🍎 macOS / 🐧 Linux</b></summary>

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Then open <http://127.0.0.1:5000>.

</details>

### Step 3: Connect and diagnose

```mermaid
flowchart LR
    A["1. Open<br/>dashboard"] --> B["2. Click ⚙<br/>AI settings"]
    B --> C["3. Pick provider,<br/>model, API key"]
    C --> D["4. Connect ESP32<br/>choose COM port"]
    D --> E["5. Inject a fault<br/>with the switches"]
    E --> F["6. Click Diagnose<br/>current readings"]
    F --> G["7. Verify with the<br/>suggested test"]
```

> [!TIP]
> Close the Arduino Serial Monitor (and any other serial tool) before connecting. Only one program can own the COM port at a time.

---

## 🤖 AI provider configuration

Open **⚙ AI settings** in the dashboard and choose a provider.

| Provider | Base URL | Notes |
|---|---|---|
| **OpenAI** | `https://api.openai.com/v1` | Preset |
| **Google Gemini** | `https://generativelanguage.googleapis.com/v1beta/openai` | OpenAI-compatible endpoint, preset |
| **OpenRouter** | `https://openrouter.ai/api/v1` | Preset |
| **Custom** | Your own URL | Any OpenAI-compatible `/chat/completions` API (NVIDIA NIM, local servers, etc.) |

Enter a **model ID your account can access** and your **API key**, then save.

### 🔐 Key handling

- The key is stored in `settings.json` next to `app.py` on **your computer only**.
- It is used only by the Python backend and is **never** embedded in HTML/JS or returned to the browser.
- `settings.json` is listed in `.gitignore`, so **never commit it**. Use [`settings.example.json`](settings.example.json) as a template.
- The server binds to `127.0.0.1`, not a public network interface.

```json
{
  "provider": "custom",
  "base_url": "https://integrate.api.nvidia.com/v1",
  "model": "your-model-id",
  "api_key": "YOUR_API_KEY_HERE",
  "temperature": 0.2
}
```

---

## 🧠 What the AI sees (and does not see)

```mermaid
flowchart LR
    subgraph SENT["✅ Sent to the model"]
        direction TB
        S1["8 telemetry values"]
        S2["Board context + resistor values"]
        S3["ADS1115 channel mapping"]
    end
    subgraph HIDDEN["🚫 Never sent"]
        direction TB
        H1["Which fault is active"]
        H2["Switch and jumper states"]
        H3["Instructor answer / scenario label"]
    end
    SENT --> M["🧠 LLM"]
    M --> O["Ranked hypotheses<br/>+ evidence<br/>+ safe next test<br/>+ stated uncertainty"]
```

The reported **confidence is a model-estimated ranking, not a calibrated probability.** To improve accuracy, bench-measure the healthy and faulty signatures of your own build and add only validated information to the agent's fault context and prompt.

---

## 📁 Project structure

```
current-mirror-ai-agent/
├── app.py                      # Flask server, serial reader, settings API, AI call
├── templates/
│   └── index.html              # Responsive dashboard and diagnosis workspace
├── firmware/
│   └── current_mirror_trainer_esp32.ino   # ESP32 measurement + OLED + serial sender
├── hardware/
│   └── Current_Mirror_Trainer_Components_and_Connections.txt   # BOM + wiring
├── requirements.txt            # Flask, pyserial, requests
├── install_windows.bat         # One-click Windows setup
├── run_windows.bat             # One-click Windows launcher
├── settings.example.json       # Config template (copy to settings.json)
├── .gitignore
└── README.md
```

> `settings.json` is created locally after you save your AI settings. It is intentionally not part of the repository.

---

## 🛠️ Troubleshooting

| Symptom | Likely cause and fix |
|---|---|
| No COM port listed | Use a data USB cable. Install the CP210x or CH340 driver. Re-plug the board. |
| *Port busy / access denied* | Close the Arduino Serial Monitor or any other serial terminal. |
| OLED shows **"ADS1115 not found"** | Check SDA (GPIO21), SCL (GPIO22), VDD, GND and **ADDR → GND**. |
| Dashboard stays on "USB DISCONNECTED" | Click **Connect ESP32**, choose the right port, and confirm the baud rate is 115200. |
| Diagnosis returns an error | Check the API key, model ID and base URL in ⚙ settings. Make sure your account has access to that model. |
| Wrong-looking Iref/Iout | Verify the BC547 pin order (flat face toward you: C-B-E), the diode stripe, and the switch baseline. |

---

## ⚠️ Safety and limitations

- 🧑‍🔬 **The AI is advisory.** Verify every proposed fault with a multimeter and visual inspection.
- 🔌 **Power off** before continuity, resistance or diode-mode tests, and before moving jumpers, unless the procedure explicitly says otherwise.
- ⛔ Do **not** deliberately short the supply or ADC pins. Respect your circuit's current limits.
- 🎯 A diagnosis is only as good as the telemetry, the circuit model and the measured reference signatures.
- 🧪 Before a public demo, **bench-test all ten fault injections** and record their real signatures.
- 📡 The firmware does **not** transmit a diagnosis. If you add an ESP32-side rule-based diagnosis later, define a separate serial message format for it.

---

## 🗺️ Ideas for extension

- [ ] Record healthy and faulty signature libraries and feed validated examples to the agent
- [ ] Export the evidence trail to CSV
- [ ] Add an ESP32-side rule-based diagnosis as a baseline to compare against the AI
- [ ] Live plotting of Iref and Iout over time
- [ ] Support a locally hosted model for offline classroom use

---

## Team
- **Debjit Biswas** - [@DebjitXD](https://github.com/DebjitXD)
- **Sristi Seal** - [@sealsristi](https://github.com/sealsristi)

<div align="center">

**Built for learning analog electronics, one fault at a time.** ⚡

If this project helps you, consider giving it a ⭐

</div>
