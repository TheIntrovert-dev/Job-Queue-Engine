"""Built-in example job handlers."""

import time


def uppercase(payload):
    return str(payload).upper()


def reverse(payload):
    return str(payload)[::-1]


def word_count(payload):
    return len(str(payload).split())


def sleep_job(payload):
    if not isinstance(payload, dict):
        raise ValueError("sleep payload must be a JSON object.")
    seconds = float(payload.get("seconds", 1))
    if seconds < 0 or seconds > 300:
        raise ValueError("seconds must be between 0 and 300.")
    time.sleep(seconds)
    return payload.get("text", "finished")


def fail_once(payload):
    """Demo handler: fails on first attempt and succeeds on a retry."""
    # The worker passes attempt metadata in a private wrapper.
    if isinstance(payload, dict) and payload.get("_attempt", 1) == 1:
        raise RuntimeError("Intentional first-attempt failure for retry demonstration.")
    return f"Recovered successfully: {payload.get('value', payload)}"


HANDLERS = {
    "uppercase": uppercase,
    "reverse": reverse,
    "word_count": word_count,
    "sleep": sleep_job,
    "fail_once": fail_once,
}
