# PulseMonitor

PulseMonitor is a cross-platform desktop system monitor built with Python and
PySide6. Linux is the primary development platform, with Windows 10/11 support
planned.

Current version: **v1.0**

## Project status

The dashboard currently displays the CPU model and live CPU, memory, storage,
and network throughput collected locally, with rolling graphs for those
metrics. Intel GPU model detection is available on Linux; live telemetry is
optional and requires `intel-gpu-tools`. Integrated graphics shares system RAM
and does not have dedicated VRAM. Other GPU vendors and Windows GPU telemetry
remain planned. A local preferences dialog saves the metric refresh interval,
theme, and window geometry using the platform settings store. Dark and light
themes are selectable in Preferences and saved locally. Basic monitoring does
not require an account or internet connection.

## Architecture

```text
src/
├── main.py
├── ui/
│   ├── dashboard.py        # Live local system dashboard
│   ├── settings.py         # Preferences dialog
│   ├── theme.py            # Dark and light styles
│   └── components/
│       └── live_graph.py   # Reusable rolling line graphs
├── monitoring/
│   ├── cpu.py
│   ├── gpu.py
│   ├── memory.py
│   ├── network.py
│   ├── storage.py
│   ├── usage.py            # Shared metric data type
│   └── platforms/          # OS-specific CPU/GPU backends
├── account/                # Future authentication and profile logic
├── services/
│   └── settings.py         # Persistent local preferences
└── core/
assets/                     # Application assets
tests/                      # Automated tests
```

UI, monitoring, account logic, and cloud services are kept in separate
packages. Platform-specific collection and packaging code can be introduced
without coupling it to the UI. Account and cloud features will be added only
after the local application foundation is established.

## Dependencies

- **PySide6** — cross-platform desktop UI.
- **psutil** — cross-platform CPU, memory, storage, and network metrics.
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

## Planned distribution

Windows builds are planned with PyInstaller and an Inno Setup installer.
Linux distribution targets include AppImage and RPM. These packaging tools
and build workflows will be introduced in a later phase.

## License

MIT License. See [LICENSE](LICENSE).
