"""First boot on the isolated ARM lab image. No radio or account credentials."""
import json
import os
import re
import tempfile
from pathlib import Path

STEPS = ("welcome", "name", "wifi", "portal", "services", "review", "ready")
NETWORKS = ("offline", "studio", "guest", "desktop")
PLANS = ("later", "private", "backup", "both")
CONFIG = Path("/home/pi/.cloudstick-setup.json")


def initial():
    return {"step": "welcome", "name": "CloudStick", "network": "offline", "accepted": False,
            "plan": "later", "revision": 0, "finished": False}


def validate(data):
    if (not isinstance(data, dict) or set(data) != set(initial()) or data["step"] not in STEPS
            or type(data["revision"]) is not int or data["revision"] < 0
            or data["plan"] not in PLANS
            or (data["plan"] != "later" and (data["network"] == "offline"
                or data["step"] not in ("services", "review", "ready")))
            or data["network"] not in NETWORKS or type(data["accepted"]) is not bool
            or type(data["finished"]) is not bool or not isinstance(data["name"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 _-]{0,29}", data["name"])
            or data["finished"] != (data["step"] == "ready")
            or (data["accepted"] and data["network"] != "guest")
            or (data["step"] == "portal" and data["network"] != "guest")
            or (data["network"] == "guest" and data["step"] in ("services", "review", "ready")
                and not data["accepted"])):
        raise ValueError("Invalid setup record")
    return data


def read(path=CONFIG):
    try:
        data = json.loads(path.read_text())
        if isinstance(data, dict):
            data.setdefault("plan", "later")
        return validate(data)
    except FileNotFoundError:
        return initial()


def save(data, path):
    validate(data)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        try:
            tmp.write(json.dumps(data).encode())
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, path)
            parent = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(parent)
            finally:
                os.close(parent)
        finally:
            Path(tmp.name).unlink(missing_ok=True)


def change(request, path=CONFIG):
    state = read(path)
    if not isinstance(request, dict) or set(request) != {"action", "value", "revision"}:
        raise ValueError("Invalid request")
    if type(request["revision"]) is not int or request["revision"] != state["revision"]:
        raise ValueError("Setup changed. Reload to continue.")
    step = state["step"]
    action, value = request["action"], request["value"]
    if not all(isinstance(field, str) for field in (value, action)):
        raise ValueError("Invalid selection")
    if action == "back" and step in ("name", "wifi", "portal", "services", "review"):
        state["step"] = {"name":"welcome","wifi":"name","portal":"wifi",
                         "services":"wifi","review":"services"}[step]
        if state["step"] == "wifi":
            state.update(accepted=False, network="offline", plan="later")
    elif step == "welcome" and action == "begin":
        state.update(step="name")
    elif step == "name" and action == "name":
        state.update(step="wifi", name=value.strip())
    elif step == "wifi" and action == "network" and value in NETWORKS:
        state.update(step="portal" if value == "guest" else "services", network=value, accepted=False)
    elif step == "portal" and action == "accept" and value == "demo-terms":
        state.update(step="services", accepted=True)
    elif step == "services" and action == "defer":
        state.update(step="review", plan="later")
    elif step == "services" and action == "plan" and value in PLANS and state["network"] != "offline":
        state.update(step="review", plan=value)
    elif step == "ready" and action == "edit":
        state.update(step="services", finished=False)
    elif step == "review" and action == "finish":
        state.update(step="ready", finished=True)
    elif step == "ready" and action == "repeat" and value == "repeat-demo":
        state = dict(initial(), revision=state["revision"])
    else:
        raise ValueError("That action is not available at this step.")
    state["revision"] += 1
    save(state, path)
    return state


def desktop_choices(revision, name, plan, connection, path=CONFIG):
    """Save only display preferences after the desktop checks internet access."""
    import fcntl
    if connection != 'full' or path.is_symlink():
        raise ValueError
    with path.with_suffix('.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        current = read(path)
        if current['revision'] != revision:
            raise ValueError
        data = dict(initial(), step='ready', name=name.strip(), plan=plan,
                    network='desktop', revision=revision + 1, finished=True)
        validate(data)
        # This empty directory only asks Home to reopen the UI. It grants no privileges.
        path.with_name('.cloudstick-resume').mkdir(mode=0o700, exist_ok=True)
        save(data, path)
