def _unwrap_kwargs(d: dict) -> dict:
    # Si nos mandan {"kwargs": {...}} y no hay nada más, devolver el {...}
    if (
        isinstance(d, dict)
        and "kwargs" in d
        and isinstance(d["kwargs"], dict)
        and len(d) == 1
    ):
        return d["kwargs"]
    return d