# elco-ebus

Independent, experimental heating diagnostics and short-cycling research tools for ELCO heating systems, based on the 2026-12-17 SES360 field research snapshot. This repository does not require SES360 or modify it.

## Dashboard screenshots

Actual Chromium screenshots of the standalone dashboard, using synthetic demo data only. Click an image to open its full-size version.

| Heating overview | Heating diagnostics |
| :---: | :---: |
| [![Desktop heating overview](docs/screenshots/overview-desktop.webp)](docs/screenshots/overview-desktop.webp) | [![Desktop heating diagnostics](docs/screenshots/diagnostics-desktop.webp)](docs/screenshots/diagnostics-desktop.webp) |

**Mobile:** [Overview](docs/screenshots/overview-mobile.webp) · [Diagnostics](docs/screenshots/diagnostics-mobile.webp)

<details>
<summary>Show mobile screenshots</summary>

| Overview | Diagnostics |
| :---: | :---: |
| <img src="docs/screenshots/overview-mobile.webp" alt="Mobile heating dashboard" width="300"> | <img src="docs/screenshots/diagnostics-mobile.webp" alt="Mobile heating diagnostics" width="300"> |

</details>

All illustrated control thresholds, pressure history and burner statistics are synthetic examples. For these full-document captures, fixed navigation was placed at the bottom to avoid obscuring content; normal mobile navigation remains fixed on screen.

## Development history and AI-assisted engineering

This is an independently developed personal research project created with extensive AI assistance (ChatGPT). AI supported software design, Python and web development, debugging, test creation, analysis of boiler telemetry, and technical documentation. The author provided the original project concept, physical heating installation, experimental requirements, observed behaviour, and real-world testing and feedback. AI-generated code and interpretations are subject to review and verification; AI assistance is not a substitute for field validation or professional safety assessment.

| Date | Milestone |
|---|---|
| 12 Nov 2026 | Earliest documented work on the original ELCO control and monitoring interface that led to this project. |
| Nov–Dec 2026 | Iterative eBUS and MQTT integration, independent room measurements, burner-cycle analysis, cooling experiments and supervisory research. |
| 17 Dec 2026 | Standalone elco-ebus repository created; read-only gateway, English dashboard, diagnostics, MQTT wall-sensor integration and research documentation assembled. |

**Elapsed development period documented to this snapshot: approximately five weeks (35 calendar days, 12 Nov–17 Dec 2026).** This is the documented span of the precursor work and standalone project, not the number of hours spent working or a claim that development began exactly on 12 November. The standalone repository was created on 17 December 2026; it builds on the earlier field research.

## Anti-cycling research

The central research goal is to reduce excessive boiler short cycling through controlled cooling of the heating circuit between burner runs, coordinated with room-level heat demand and supervisory safeguards. The project investigates the interaction between native weather compensation, boiler water temperatures and smart radiator thermostats.

### Cooling-based anti-cycling concept

Rather than relying solely on a fixed restart delay, the historical research investigated whether flow and return water temperatures relative to the current heating target could indicate improved thermal readiness for the next burner cycle. During a temporary heating-request pause, the system's residual heat may continue to be delivered to the rooms where circulation and heat demand permit. Independent wall sensors provide room-comfort feedback.

The supervisory research included:
- Target-dependent cooling assessment using flow and return temperatures.
- Room-demand and comfort checks to avoid unnecessary heating and excessive cooling of occupied rooms.
- Minimum run/rest intervals, short-cycle detection and limits on supervisory blocking.
- Freshness checks for boiler and MQTT data, with conservative handling of missing or conflicting measurements.
- Separate consideration of central heating and domestic hot water, and passive observation or shadow evaluation before control experiments.

These were experimental supervisory measures, not certified safety functions. Native boiler control and manufacturer safety protections remain authoritative. The aim is longer, more useful heating cycles, not simply fewer starts or a lower water temperature. The [research history, modes and measured results](docs/anti-cycling.md) documents the observations and their limitations.

**Current release:** the independent gateway and dashboard are read-only; the historical cooling controller and its safeguards are documented but not distributed as executable control. Live approval and validation of any future controller remain separate work.

### Independent room-temperature measurement

In the reference installation, room temperature is measured using separate wall-mounted Zigbee temperature sensors reporting through Zigbee2MQTT and MQTT, rather than relying on the temperature measured by the SONOFF TRVZB radiator heads. A radiator-mounted sensor can be influenced by the local heat of the radiator, its position and surrounding airflow.

The wall sensor provides the reference ambient temperature for evaluating room comfort and heating demand against the desired room setpoint. The TRV is the radiator actuator and supplies its own state and setpoint telemetry; that telemetry does not establish actual hydraulic flow. Separating ambient temperature measurement from radiator actuation helps identify whether reduced boiler cycling comes at the expense of room comfort.

The standalone web dashboard now supports independently configured wall-sensor MQTT topics and TRV topics, with separate report freshness checks. It displays no ambient temperature if the wall sensor is missing or stale.

## Scope

- One queued worker for eBUS requests; bounded queue, priorities and deadlines.
- Configurable TCP connection to an already-running ebusd instance.
- Local UNIX socket with a private, user-owned directory.
- One-second cache for identical display-only find requests; named reads are not cached by this gateway.
- Gateway statistics and a diagnostic snapshot of named boiler and energy-manager messages.
- Strict allowlist of named read/find commands and info. Raw HEX, write commands and arbitrary definitions are disabled.

## Community projects and CSV configuration sources

This project builds on the work of the open-source eBUS community. The original ELCO research installation used externally sourced ebusd CSV message definitions as a starting point, alongside installation-specific adaptations and measurements. We gratefully acknowledge the community's protocol research and configuration work.

Relevant upstream configuration projects and resources:

- [ebusd](https://github.com/john30/ebusd) — the underlying eBUS communication daemon.
- [ysard/ebusd_configuration_chaffoteaux_bridgenet](https://github.com/ysard/ebusd_configuration_chaffoteaux_bridgenet) — BridgeNet protocol research and CSV message definitions for Chaffoteaux and related systems.
- [wrongisthenewright/ebusd-configuration-ariston-bridgenet](https://github.com/wrongisthenewright/ebusd-configuration-ariston-bridgenet) — Ariston BridgeNet CSV definitions and configuration research relevant to ELCO and Chaffoteaux.

The exact source files, upstream revisions and local modifications used in the original installation have not yet been individually catalogued. These links acknowledge relevant community work; they do not imply that every original CSV file came from both repositories or that all definitions are compatible with ELCO.

Third-party CSV files are not included in this repository. Obtain them from their original repositories and consult their respective license terms. The MIT license of this project applies to its own distributed code, not to externally sourced configurations.

Our aim is to complement these community projects through ELCO-specific field observations, standalone diagnostics, MQTT room-temperature integration and research into boiler short cycling, rather than compete with or replace them.

## Quick start (Linux, Python 3.10+)

Run only on a trusted host. A configured ebusd instance with its TCP command interface available is required. This project is not ebusd or an ebusd configuration distribution.

Terminal 1:

```sh
export ELCO_EBUSD_HOST=127.0.0.1
export ELCO_EBUSD_PORT=8888
python3 -m elco_ebus.gateway
```

Terminal 2 (same Unix user):

```sh
python3 -m elco_ebus info
python3 -m elco_ebus stats
python3 -m elco_ebus snapshot
```

An optional ELCO_EBUS_SOCKET environment variable overrides the default socket at ~/.cache/elco-ebus/gateway.sock. Both processes must use the same path; its parent must be privately accessible by the same user. Do not expose the ebusd TCP interface to untrusted networks.

The snapshot preserves raw ebusd replies and receipt timestamps; it does not assert sensor sampling timestamps, units, instantaneous freshness or valid measurements. Circuit and message names are installation-dependent and may require custom ebusd definitions. An individual missing point is returned as an error rather than fabricated.

## Original responsive ELCO web dashboard

The original author-owned dark responsive dashboard has been adapted into a standalone English UI. All room names in the demo are synthetic and all real room/topic mappings are local configuration. The browser only requests relative local API endpoints. No connection to the author's server is required.

### Demo without hardware

```sh
python3 -m elco_ebus.server --demo
```

Open http://127.0.0.1:5081 on the same host. For a remote Linux host use an SSH local port forward to that host; the HTTP server intentionally listens only on loopback and has no authentication. The demo displays clearly marked simulated data; MQTT and eBUS indicators are disconnected.

### Local monitoring

Copy config.example.json to config.local.json and enter the names and exact Zigbee2MQTT state topics of your own devices. Each room uses `topic` for the radiator head and `wall_topic` for its separate room sensor. For example:

```json
{"name":"Living Room","topic":"zigbee2mqtt/Living Room TRV","wall_topic":"zigbee2mqtt/Living Room Wall Sensor"}
```

The wall sensor must report numeric `temperature` and a trusted `last_seen` timestamp; `humidity` is optional. Configure `max_wall_age_seconds` and `max_room_age_seconds` independently (default 900 seconds). Existing TRV-only configurations keep their actuator telemetry but display unavailable ambient temperature until a wall topic is configured. The temperature deficit is reported only when both the ambient temperature and setpoint are fresh. This is diagnostic information, not a control command.  Install mosquitto_sub for MQTT, and enable trusted last_seen timestamps in Zigbee2MQTT; reports without a verifiable age are not considered fresh. For live monitoring start the existing gateway and the separate web server:

```sh
# Terminal 1 — configure your own ebusd host using ELCO_EBUSD_HOST if needed
python3 -m elco_ebus.gateway
# Terminal 2 — same Unix user
python3 -m elco_ebus.server --config config.local.json
```

The backend polls the gateway at a configurable interval (minimum 30 seconds; default 60) and receives passive MQTT state. Do not run competing continuous pollers against the same ebusd instance. Fields without verified message definitions (currently burner power, DHW, REMOCON temperature and zone setpoint) stay blank in live mode; the demo illustrates the layout only. Room temperature and humidity come from the separate wall sensor; TRV telemetry supplies local temperature, target and operating state. Scheduling and write controls are not integrated. HTTP POST requests are rejected. No prior SES360 backend or private server is required.

The Diagnostics link opens the compact diagnostics dashboard.

## Diagnostic panel and MQTT integration

Generate a local, offline HTML dashboard with live-captured boiler snapshots, SONOFF TRVZB state and historical research comparisons. It does not poll the boiler or publish MQTT commands.

With the read-only gateway already running:

```sh
umask 077
mkdir -p data
python3 -m elco_ebus snapshot > data/boiler.json
# Optional: use actual, exact Zigbee2MQTT state topics for your own installation.
python3 -m elco_ebus.mqtt --host 127.0.0.1 --seconds 20 \
  --topic 'zigbee2mqtt/Room A' > data/trv.json
python3 -m elco_ebus.dashboard --boiler data/boiler.json \
  --mqtt data/trv.json --output data/dashboard.html
```

Open data/dashboard.html in a browser. Omit --mqtt or --boiler when snapshots are unavailable; missing data is explicitly displayed. See [MQTT integration](docs/mqtt.md) for limitations and state fields. Generated reports and JSON are local and git-ignored; do not share them without review. The dashboard is a snapshot, not an automatic live monitoring service.

## Validation

```sh
python3 -m unittest discover -s tests -v
```

Tests cover command allowlisting, cache behavior, error propagation and a simulated TCP/Unix-socket workflow. ### ELCO Thision Mini — field validation, 2026-12-17

The standalone gateway was tested on a real ELCO Thision Mini installation using the existing ebusd 26.1.26.1 instance and installation-specific message definitions. The original heating system remained in operation.

| Test | Result |
| --- | --- |
| Python tests, including TCP/Unix-socket simulator | 8/8 passed (0.591 s) |
| ebusd info and six named diagnostic reads | 7/7 successful |
| Gateway errors / expired / busy | 0 / 0 / 0 |
| Pending requests at test end | 0 |
| Gateway writes | Disabled |

The six successful diagnostic reads were flame status, boiler state, combined flow/return, separate return temperature, pump modulation and zone heat request. A representative reading reported heating active, flow 39.6 °C, paired return 30.6 °C and pump modulation 20%. The separate return reading was 29.3 °C.

This confirms standalone read-only interoperability on the tested installation, not general model compatibility, synchronized sensor timestamps, forced physical-bus reads, or long-term reliability. The approximately 6.4 ms snapshot completion is consistent with cached ebusd data; the cache counter measures only this gateway's own cache. Existing ebusd message definitions are required and are not yet distributed with this project. The new gateway does not share the original SES360 queue, so avoid running competing continuous pollers.

Compatibility with other ELCO models, ELCO bsmart and Ariston is not yet verified.

## Independence and roadmap

The original SES360 Thermal Core and supervisory heating control remain separate. This first version intentionally excludes closed-loop heating control, private configurations, raw register dumps, room data, and production history.

Potential next steps: verified message catalog with provenance, read-only history ingestion and automatic burner-cycle analysis, MQTT/Home Assistant export, continuous monitoring and model-specific compatibility testing. No energy savings are claimed.

## Safety and affiliation

Unofficial independent research software, not affiliated with or endorsed by ELCO or Ariston. Do not rely on it for safety functions or replace manufacturer controls. All real hardware tests and new capabilities should be validated separately. The project is distributed under the [MIT License](LICENSE).

### Compact diagnostics dashboard

Open `/diagnostics` for the dark, responsive diagnostics panel: current boiler
telemetry, illustrative dynamic cooling thresholds, pressure chart, error log,
burner statistics and completed cycle history. Demo values are synthetic.
Live mode reports only available gateway telemetry; error registers, pressure,
cycle history and a cooling controller are not implemented in the live backend.
Missing measurements display as unavailable rather than zero. Snapshot polling
does not reliably detect short cycles.

For a demo on another device on a trusted local network, explicitly bind the
synthetic server to your own LAN interface:

```bash
python3 -m elco_ebus.server --demo --demo-bind YOUR_LAN_IP --port 5082
```

Open `http://YOUR_LAN_IP:5082/diagnostics` on that device. The demo has no
connection to the boiler or MQTT. Live mode remains bound to loopback.
