import threading
import time
from core.api import EMPTY_API_STATE

status_lock = threading.Lock()

class OverlayTimers:
    __slots__ = (
        "blind_currently_showing",
        "blind_show_until",
        "boat_last_angle",
        "boat_last_shown_state",
        "boat_show_until",
        "overlay_hide_at",
        "overlay_timed_out",
    )

    def __init__(self):
        self.reset()

    def reset(self):
        self.boat_last_shown_state = None
        self.boat_show_until = 0.0
        self.boat_last_angle = None
        self.blind_show_until = 0.0
        self.blind_currently_showing = False
        self.overlay_hide_at = float("inf")
        self.overlay_timed_out = False

class Status:
    __slots__ = ("api_state", "timers")

    def __init__(self):
        self.api_state = EMPTY_API_STATE
        self.timers = OverlayTimers()

    def reset(self):
        self.api_state = EMPTY_API_STATE
        self.timers.reset()

status = Status()

def reset_status_disconnected():
    with status_lock:
        status.reset()

def restart_overlay_timer(customizations):
    status.timers.overlay_timed_out = False
    if customizations.overlay_hide_after_enabled:
        status.timers.overlay_hide_at = time.time() + customizations.overlay_hide_after
    else:
        status.timers.overlay_hide_at = float("inf")

def update_boat_visibility(
    boat_state,
    boat_angle,
    result_type,
    player_angle,
    customizations,
    boat_state_changed,
):
    prev_state = status.timers.boat_last_shown_state
    prev_angle = status.timers.boat_last_angle
    now = time.time()
    expired = now >= status.timers.boat_show_until

    boat_hide_duration = (
        customizations.boat_info_hide_after
        if customizations.boat_info_hide_after_enabled
        else float("inf")
    )

    if result_type not in ("NONE", "BLIND") or boat_state not in ("VALID", "ERROR"):
        status.timers.boat_last_shown_state = None
        status.timers.boat_show_until = 0
        status.timers.boat_last_angle = None
        return

    if not customizations.show_boat_icon:
        status.timers.boat_last_shown_state = None
        status.timers.boat_show_until = 0
        status.timers.boat_last_angle = None
        return

    if boat_state == "VALID":
        if boat_angle == 0:
            status.timers.boat_last_shown_state = None
            status.timers.boat_show_until = 0
            status.timers.boat_last_angle = None
        elif boat_state_changed and boat_state != prev_state:
            status.timers.boat_last_shown_state = boat_state
            status.timers.boat_show_until = now + boat_hide_duration
            status.timers.boat_last_angle = None
        elif expired:
            status.timers.boat_show_until = 0
    elif boat_state == "ERROR":
        if boat_state_changed and boat_state != prev_state:
            status.timers.boat_last_shown_state = boat_state
            status.timers.boat_show_until = now + boat_hide_duration
            status.timers.boat_last_angle = player_angle
        elif expired:
            if player_angle != prev_angle:
                status.timers.boat_last_shown_state = boat_state
                status.timers.boat_show_until = now + boat_hide_duration
                status.timers.boat_last_angle = player_angle
            else:
                status.timers.boat_show_until = 0
