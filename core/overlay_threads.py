import logging
import threading
import time
from core.render_custom import generate_custom_overlay
from core.render_default import generate_default_overlay
from core.state import status, status_lock
from core.window import hide_window, schedule_overlay_update

logger = logging.getLogger(__name__)

overlay_render_requested = threading.Event()
overlay_render_lock = threading.Lock()

def overlay_render_thread(use_custom_overlay):
    while True:
        overlay_render_requested.wait()
        time.sleep(0.005)
        overlay_render_requested.clear()
        with overlay_render_lock:
            if use_custom_overlay:
                generate_custom_overlay()
            else:
                generate_default_overlay()

def request_overlay_render():
    overlay_render_requested.set()

def blind_timer_monitor_thread():
    logger.debug("[System] Timer monitor thread started")
    while True:
        with status_lock:
            blind_show_until = status.timers.blind_show_until
            blind_currently_showing = status.timers.blind_currently_showing

        if blind_currently_showing and blind_show_until > 0:
            now = time.time()
            time_remaining = blind_show_until - now

            if time_remaining <= 0:
                logger.debug("[Timer Monitor] Blind timer expired, hiding")
                with status_lock:
                    status.timers.blind_currently_showing = False
                    status.timers.blind_show_until = -1
                    overlay_timed_out = status.timers.overlay_timed_out
                if not overlay_timed_out:
                    try:
                        schedule_overlay_update(hide_window)
                    except Exception:
                        logger.exception("Failed to schedule hide_window from blind timer monitor")
                time.sleep(1)
            else:
                time.sleep(min(time_remaining, 1.0))
        else:
            time.sleep(1)


def boat_timer_monitor_thread():
    logger.debug("[System] Boat timer monitor thread started")
    while True:
        with status_lock:
            show_until = status.timers.boat_show_until
            last_shown = status.timers.boat_last_shown_state

        if last_shown is not None and show_until not in (0, float("inf")):
            now = time.time()
            time_remaining = show_until - now

            if time_remaining <= 0:
                logger.debug("[Timer Monitor] Boat icon timer expired, hiding")
                with status_lock:
                    status.timers.boat_last_shown_state = None
                    status.timers.boat_show_until = 0
                request_overlay_render()
                time.sleep(1)
            else:
                time.sleep(min(time_remaining, 1.0))
        else:
            time.sleep(1)

def overlay_timer_monitor_thread():
    logger.debug("[System] Overlay timer monitor thread started")
    while True:
        with status_lock:
            expired = (
                not status.timers.overlay_timed_out
                and time.time() >= status.timers.overlay_hide_at
            )
            if expired:
                status.timers.overlay_timed_out = True

        if expired:
            logger.debug("[Timer Monitor] Overlay timer expired")
            request_overlay_render()

        time.sleep(0.2)
