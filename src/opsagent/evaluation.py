import re


def normalize(service_name: str) -> str:
    """Reduces a service name to the bare name: no .service suffix, instance or version."""
    name = service_name.lower().strip().removesuffix(".service")
    name = name.split("@")[0]
    return re.sub(r"[-\s]v?\d+(\.\d+)*(-main)?$", "", name)
