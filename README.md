# Current Mirror Lab — ESP32 + AI Fault Diagnosis Agent

This package is a local web application for the **Current Mirror Fault-Diagnosis Trainer**. It is based on the uploaded `current_mirror_trainer_esp32.ino` and `Current_Mirror_Trainer_Components_and_Connections.txt`.

## Important architecture clarification

The supplied ESP32 firmware measures the circuit, calculates Iref and Iout, displays four values on the OLED, and streams a CSV data packet over USB. **The supplied firmware does not itself perform fault diagnosis or send a diagnosis string.** In this project, the AI agent running through the laptop's local web application performs the diagnosis using the live measurements received from the ESP32. The website's OLED mirror displays the exact same four values from that ESP32 packet.

The application does not use the earlier generic FaultTrainerAI engine because that engine models a different four-circuit board (LED, diode, transistor switch and NTC divider), not this current-mirror circuit.

## Data path

ESP32 + ADS1115 -> USB Serial at 115200 baud -> local Flask/Python server -> live dashboard and OLED mirror -> AI API request -> AI diagnosis shown in the browser.

The exact firmware CSV format is:

`DATA,T1_V,N1_V,T2_V,N2_V,Iref_mA,Iout_mA,Supply_V,Sensor_V`

The web application parses these exact fields. It does not fabricate, simulate, or recalculate the OLED values in the browser. The ESP32 remains responsible for the measurement and current calculations.

## Blind diagnosis

The AI receives the eight numeric telemetry fields, board context, resistor values and channel mapping. It is **not** sent a hidden-fault selector, physical switch state, jumper state, instructor answer, or scenario label. The AI must infer plausible faults from the electrical signature, rank hypotheses, state evidence, and propose a safe next test.

The AI cannot always uniquely identify a fault from the four OLED values alone. For example, an LED indicator path fault may not alter current-mirror measurements; similar current deviations can have more than one physical cause. The agent is instructed to state uncertainty and request a discriminating test. Its confidence is a model-estimated ranking, not a calibrated probability. Bench-measured healthy and faulty signatures should be collected to validate and improve diagnosis quality.

## Requirements

- Windows 10/11, macOS or Linux
- Python 3.10+
- ESP32 connected by a USB data cable
- Correct USB-to-UART driver (if required by your ESP32 board)
- API key and model access for one supported provider

## Windows setup

1. Extract the ZIP to a normal folder (not inside the ZIP preview).
2. Install Python 3.10 or newer and select **Add Python to PATH** during installation.
3. Double-click `install_windows.bat`.
4. Double-click `run_windows.bat`. The local page opens at `http://127.0.0.1:5000`.
5. In the website, open AI Settings, choose provider, enter model ID and API key, then save.
6. Connect the ESP32 with a USB data cable. Select its COM port when prompted.
7. Keep Arduino IDE Serial Monitor and other serial terminal applications closed while the website is connected. Only one application can own the COM port.
8. Click **Diagnose current readings** after live data appears.

## macOS / Linux

From this directory run:

`python3 -m venv .venv`

Activate the environment, then:

`pip install -r requirements.txt`

Run:

`python app.py`

Open `http://127.0.0.1:5000` in your browser.

## AI provider configuration

The application supports OpenAI, Google Gemini's OpenAI-compatible endpoint, OpenRouter, and custom OpenAI-compatible APIs. Select the provider and enter a model ID that your account can access. The custom provider field accepts the provider's OpenAI-compatible base URL.

The API key is stored in `settings.json` beside `app.py` on the local computer and is only used by the Python backend. It is not embedded in HTML/JavaScript or returned to the browser. Do not share the folder or settings file with anyone. This local app binds to `127.0.0.1`, not a public network interface. Keep your API key private.

## Firmware

The ZIP includes the uploaded firmware as `firmware/current_mirror_trainer_esp32.ino`. It uses:
- ESP32 DevKit V1
- ADS1115 with Adafruit ADS1X15 library
- U8g2 OLED library
- I2C SDA GPIO21, SCL GPIO22
- Supply sense GPIO34, sensor GPIO32
- Button GPIO27, LED GPIO25, buzzer GPIO18
- 115200 baud USB serial

The firmware prints a CSV header at startup, then one `DATA,...` line every second and an additional reading when the physical button is pressed. The website ignores startup text and parses valid DATA lines.

## Safety and limitations

- The AI is advisory. Verify every proposed fault with a multimeter and visual inspection.
- Turn power off before continuity, resistance, diode-mode tests, or moving fault-injection jumpers/switches unless the circuit procedure explicitly establishes that operation as safe.
- Do not deliberately short the supply or ADC pins. Follow your circuit's current limits.
- The model is not given the answer key. A diagnosis is only as good as the telemetry, circuit model and measured reference signatures.
- The uploaded connection list and firmware define the board. Before a public demonstration, bench-test each of the ten fault injections and record its real signature. Update the AI's fault context and prompt with only validated information.
- The current firmware does not transmit a diagnosis. If you later add an ESP32-side rule-based diagnosis, define a separate serial message format for it; do not confuse it with the cloud AI agent's diagnosis.

## Files

- `app.py` — local Flask server, USB serial reader, API settings and server-side AI call
- `templates/index.html` — redesigned responsive dashboard and diagnosis workspace
- `requirements.txt` — Python dependencies
- `firmware/current_mirror_trainer_esp32.ino` — your supplied ESP32 firmware
- `hardware/Current_Mirror_Trainer_Components_and_Connections.txt` — your supplied wiring document
- `settings.json` — created locally after saving settings; contains your API key
