"""Small shared helpers for run event logs."""


def append_game_log(event_log: list[str], message: str) -> None:
    """Keep the most recent game events for the on-screen journal."""
    event_log.append(message)
    del event_log[:-8]
