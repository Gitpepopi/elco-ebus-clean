# SONOFF TRVZB / Zigbee2MQTT monitoring

SONOFF TRVZB radiator thermostats report their local temperature, desired temperature and operating state through their MQTT state topics. A heating request or temperature deficit is not a measured valve opening or hydraulic flow.

## Separate wall-mounted room sensors

The reference research installation measures ambient room temperature with independent wall-mounted Zigbee sensors, delivered through Zigbee2MQTT/MQTT. These measurements, rather than the temperature measured next to the radiator by a TRV, are the reference for room comfort and temperature deficit. This reduces exposure to the radiator's immediate thermal influence; sensor placement and accuracy still matter.

The web dashboard data model separates:
- Wall sensor: ambient room temperature (typically the `temperature` field), and humidity when provided.
- Radiator thermostat: desired temperature, local temperature for diagnostics, heating state and battery.
- Room mapping: a locally configured association between the two MQTT state topics, without hard-coded household names.

Compare valid wall-sensor readings with room setpoints to assess temperature deficit and comfort. Check timestamp freshness independently for each device. A missing or stale wall-sensor reading must not be silently presented as a fresh ambient measurement.

The standalone web dashboard subscribes to both exact topics from the local room mapping: `topic` (TRV) and `wall_topic` (wall sensor). It keeps the latest device report across collection windows and checks each device's own `last_seen` against its configured age limit. This timestamp indicates device report time, not necessarily the exact sampling time of each field. No wall reading means unavailable ambient temperature, even if the TRV reports fresh local temperature. The reference installation's supervisory controller is not distributed with this project. The legacy offline report still displays TRV-local diagnostic data, not paired room measurements.

This project uses a passive MQTT subscription to explicitly specified state topics. It never publishes to /get or /set. The historical research did use active MQTT polling, which is not the same mechanism as this collector.

Fields retained: temperature, humidity, local_temperature, occupied_heating_setpoint, running_state, system_mode, battery, last_seen (when available). Retained messages can be old; metadata marks retention and broker receipt time. Missing values remain missing. Without a trusted device timestamp, actual sample age is unknown.

Official field documentation: https://www.zigbee2mqtt.io/devices/TRVZB.html
Subscriber reference: https://mosquitto.org/man/mosquitto_sub-1.html

Use an existing broker configured for local access. The optional CLI uses the installed mosquitto_sub utility; authentication/TLS must be configured locally with the subscriber's standard settings. Never commit credentials or captured state.
