"""Linux-specific monitoring helpers."""

from pathlib import Path


def get_cpu_model() -> str | None:
    """Read the processor model from Linux procfs."""
    cpuinfo = Path("/proc/cpuinfo").read_text(encoding="utf-8")
    return _model_from_cpuinfo(cpuinfo)


def _model_from_cpuinfo(cpuinfo: str) -> str | None:
    models: dict[str, str] = {}
    for line in cpuinfo.splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            continue

        normalized_key = key.strip().lower()
        normalized_value = value.strip()
        if normalized_key == "model name" and normalized_value:
            models.setdefault("model name", normalized_value)
        elif normalized_key == "hardware" and normalized_value:
            models.setdefault("hardware", normalized_value)
        elif normalized_key == "model" and normalized_value:
            if not normalized_value.isdigit():
                models.setdefault("model", normalized_value)

    return models.get("model name") or models.get("hardware") or models.get("model")
