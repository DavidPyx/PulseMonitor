"""Windows-specific monitoring helpers."""


def get_cpu_model() -> str | None:
    """Read the processor model from the Windows hardware registry."""
    import winreg

    registry_path = r"HARDWARE\DESCRIPTION\System\CentralProcessor\0"
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, registry_path) as processor_key:
        model, _ = winreg.QueryValueEx(processor_key, "ProcessorNameString")
    return model.strip() or None
