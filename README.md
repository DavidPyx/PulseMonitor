# PulseMonitor

PulseMonitor is a cross-platform desktop system monitor built with Python and
PySide6. Linux is the primary development platform, with Windows 10/11 support
planned.

Current version: **v2.1**

## v2.1 highlights

- Added categorized preferences, custom interface and graph colors, and
  per-user Linux autostart.
- Added system uptime and improved process-list responsiveness with a
  virtualized table.
- Refined the Liquid Glass dashboard and preferences, including segmented
  category navigation.

## Project status

The dashboard currently displays the CPU model and live CPU, memory, storage,
and network throughput collected locally, with rolling graphs for those
metrics. Linux temperature sensors are displayed when exposed by the system;
temperature support on other platforms remains planned. Intel GPU model
detection is available on Linux; live telemetry is optional and requires
`intel-gpu-tools`. Integrated graphics shares system RAM and does not have
dedicated VRAM. Other GPU vendors and Windows GPU telemetry remain planned. A
local process manager displays CPU and memory usage, supports sorting by CPU,
memory, and per-process GPU use where telemetry is available, and can request a
graceful stop after confirmation. Per-process GPU usage currently requires
Intel GPU telemetry on Linux. The provided PulseMonitor logo is used in the
dashboard header and window icon. Desktop notifications alert when system CPU,
memory, or disk use reaches 90%, when a process exceeds its configurable CPU or
memory threshold, when temperature exceeds its configurable overheating
threshold (85°C by default), or when a process stop is requested. Threshold
alerts trigger again only after readings return below their threshold.
When a system tray is available, closing the dashboard hides it to the tray;
the tray menu can reopen the window, pause or resume monitoring, and quit.
Without a tray, closing the window exits the application normally.
Temperature alerts require sensors exposed by the operating system; temperature
monitoring is currently supported on Linux. Temperature readings, graphs,
exports, and alert thresholds can be displayed in Celsius or Fahrenheit; Celsius
is used internally for sensor data and threshold comparisons. The dashboard exports up to 60
recent samples per live graph as timestamped CSV rows. Startup application
management is available for the current Linux user. The dashboard also displays
system uptime. Preferences are organized into General, Notifications,
Appearance, and Startup categories. They save metric and process-list refresh
intervals, notification thresholds, theme, custom interface and graph colors,
and window geometry locally. Dark, light, ocean, forest, sunset, midnight,
aurora, rose, sand, Liquid Glass, and Custom themes are available. Custom themes
can be imported and exported as JSON files from Appearance preferences. Basic
monitoring does not require an account or internet connection.
The About preferences category displays the installed app version and project
link.

## Architecture

```text
src/
├── main.py
├── ui/
│   ├── dashboard.py        # Live local system dashboard
│   ├── settings.py         # Preferences dialog
│   ├── process_manager.py  # Virtualized process table and stop confirmation
│   ├── theme.py            # Shared palettes and widget styles
│   └── components/
│       ├── live_graph.py   # Reusable rolling line graphs
│       ├── smooth_scroll_area.py
│       ├── smooth_scroll_controller.py
│       └── smooth_scroll_table.py
├── monitoring/
│   ├── cpu.py
│   ├── gpu.py
│   ├── memory.py
│   ├── network.py
│   ├── processes.py        # Local process information and stop requests
│   ├── storage.py
│   ├── temperature.py
│   ├── usage.py            # Shared metric data type
│   ├── uptime.py           # System uptime
│   └── platforms/          # OS-specific CPU/GPU/temperature/process backends
├── account/                # Future authentication and profile logic
├── services/
│   ├── notifications.py    # Tray menu, desktop, and threshold notifications
│   ├── autostart.py        # Linux per-user startup entry
│   ├── statistics_export.py # CSV export of recent graph samples
│   └── settings.py         # Persistent local preferences
└── core/
PulseMonitor.png            # App logo and window icon
assets/                     # Application assets
tests/                      # Automated tests
```

UI, monitoring, account logic, and cloud services are kept in separate
packages. Platform-specific collection and packaging code can be introduced
without coupling it to the UI. Account and cloud features will be added only
after the local application foundation is established.
Custom colors and startup configuration are device-local; autostart is currently
supported on Linux only.

## Dependencies

- **PySide6** — cross-platform desktop UI.
- **psutil** — cross-platform CPU, memory, storage, and network metrics;
  temperature sensors are available where the operating system exposes them.
- **intel-gpu-tools** — optional Linux Intel GPU telemetry through
  `intel_gpu_top`; not installed automatically.
- On Fedora, `intel_gpu_top` may require the `CAP_PERFMON` capability to read
  GPU counters. Grant it only to that executable when needed; do not run the
  whole application as root. Package updates may reset the capability.
- **pciutils** — optional Linux package providing `lspci` for a descriptive
  Intel GPU model name; PCI identifiers are used as a fallback.
- **SQLite** — available in Python's standard library; no extra package is
  required.
- **unittest** — used for tests and included in Python.

## Run locally

Use Python 3.10 or later. From the repository root:

```sh
python -m venv .venv
```

Activate the virtual environment, then install and run:

```sh
python -m pip install -r requirements.txt
python -m src.main
```

To run the tests:

```sh
python -m unittest discover -s tests
```

## Roadmap

- **Windows support:** validate PulseMonitor on Windows 10/11 and package it
  with PyInstaller and an Inno Setup installer.
- **Custom widgets:** continue building reusable widgets for the monitoring
  interface.
- **Automatic updates:** add update checking and an explicit user-approved
  update flow.
- **Linux distribution:** provide AppImage and RPM packages with automated
  build workflows.

## License

MIT License. See [LICENSE](LICENSE).
