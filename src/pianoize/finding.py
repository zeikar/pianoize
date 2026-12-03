"""How the commands print a time."""


def clock(seconds: float) -> str:
    """`m:ss.ss`."""
    minutes, rest = divmod(round(seconds, 2), 60)
    return f"{int(minutes)}:{rest:05.2f}"
