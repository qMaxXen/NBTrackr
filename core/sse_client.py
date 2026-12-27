import json
import logging
import sys
import threading
import time
import requests
import sseclient # needs "sseclient-py" package, not "sseclient"
from core.config import get_customizations
from core.overlay_threads import request_overlay_render
from core.state import (
    reset_status_disconnected,
    restart_overlay_timer,
    status,
    status_lock,
    update_boat_visibility,
)
from core.window import clear_overlay_image, schedule_overlay_update

logger = logging.getLogger(__name__)

def check_ninjabrainbot_version():
    sent_print_error = False

    while True:
        try:
            resp = requests.get("http://localhost:52533/api/v1/version", timeout=3)
            resp.raise_for_status()
            data = resp.json()
            version_str = data.get("version", "")
            parts = [int(x) for x in version_str.split(".")]
            if parts < [1, 5, 2]:
                print(
                    f"NBTrackr requires Ninjabrain Bot version 1.5.2+ to work properly.\n"
                    f"You are running version {version_str}.\n"
                    f"Please update to the latest version:\n"
                    f"https://github.com/Ninjabrain1/Ninjabrain-Bot/releases/latest"
                )
                sys.exit(1)
            return
        except SystemExit:
            raise
        except requests.exceptions.RequestException:
            if not sent_print_error:
                logger.debug("Could not connect to Ninjabrain Bot while checking version", exc_info=True)
                print("ERROR: Cannot connect to Ninjabrain Bot. Make sure it is running and API is enabled in Ninjabrain Bot > Settings > Advanced.")
                sent_print_error = True
            else:
                logger.debug("Still could not connect to Ninjabrain Bot to verify version")
            time.sleep(1)
        except Exception:
            if not sent_print_error:
                logger.exception("Unexpected error while checking Ninjabrain Bot version")
                print("ERROR: Cannot connect to Ninjabrain Bot. Make sure it is running and API is enabled in Ninjabrain Bot > Settings > Advanced.")
                sent_print_error = True
            else:
                logger.debug("Still could not connect to Ninjabrain Bot to verify version")
            time.sleep(1)

nb_subscriber_connected = threading.Event()
nb_subscriber_stop_functions = []

def sse_try_ping():
    try:
        resp = requests.get("http://localhost:52533/api/v1/ping", timeout=0.5)
        return resp.status_code == 200
    except requests.exceptions.RequestException:
        logger.debug("Cannot connect to Ninjabrain Bot. Make sure it is running and API is enabled in Ninjabrain Bot > Settings > Advanced.")
        return False

    except Exception:
        logger.exception("Unexpected error while pinging Ninjabrain Bot.")
        return False


def sse_subscribe(endpoint, on_event, on_disconnect):
    stop_flag = {"stop": False}
    resp_holder = {"resp": None}

    def run():
        try:
            resp = requests.get(
                f"http://localhost:52533/api/v1/{endpoint}/events",
                stream=True,
                headers={"Accept": "text/event-stream"},
            )
            resp_holder["resp"] = resp
            resp.raise_for_status()
            client = sseclient.SSEClient(resp)
            for event in client.events():
                if stop_flag["stop"]:
                    break
                if not event.data:
                    continue
                try:
                    data = json.loads(event.data)
                except Exception:
                    logger.exception("[SSE] Failed to parse %s event", endpoint)
                    continue
                try:
                    on_event(data)
                except Exception:
                    logger.exception("[SSE] Event handler failed on %s", endpoint)
        except requests.exceptions.RequestException:
            if not stop_flag["stop"]:
                logger.debug("[SSE] Connection to %s lost", endpoint, exc_info=True)
        except Exception:
            if not stop_flag["stop"]:
                logger.exception("[SSE] Unexpected error on %s", endpoint)
        finally:
            if not stop_flag["stop"]:
                on_disconnect()

    sse_thread = threading.Thread(target=run, daemon=True, name=f"sse-{endpoint}")
    sse_thread.start()

    def stop():
        stop_flag["stop"] = True
        resp = resp_holder["resp"]
        if resp is not None:
            try:
                resp.close()
            except Exception:
                logger.exception("Failed to close SSE response for %s", endpoint)

    return stop

disconnect_lock = threading.Lock()

def handle_nb_disconnect():
    with disconnect_lock:
        if not nb_subscriber_connected.is_set():
            return

        nb_subscriber_connected.clear()

    print("Lost connection to Ninjabrain Bot.")
    logger.debug("[Connection] Connection lost")

    for stop_function in nb_subscriber_stop_functions:
        try:
            stop_function()
        except Exception:
            logger.exception("Failed to stop an SSE subscriber during disconnect")

    nb_subscriber_stop_functions.clear()

    reset_status_disconnected()
    schedule_overlay_update(clear_overlay_image)

def on_boat_event(boat_response):
    with status_lock:
        customizations = get_customizations()
        previous_api_state = status.api_state
        api_state = previous_api_state.updated_with_boat_response(boat_response)
        status.api_state = api_state
        if api_state != previous_api_state:
            restart_overlay_timer(customizations)

        update_boat_visibility(
            api_state.boat_state,
            api_state.boat_angle,
            api_state.result_type,
            api_state.player_position.horizontal_angle,
            customizations,
            boat_state_changed=True,
        )

    request_overlay_render()

def on_stronghold_event(stronghold_response):
    with status_lock:
        customizations = get_customizations()
        previous_api_state = status.api_state
        api_state = previous_api_state.updated_with_stronghold_response(stronghold_response)
        status.api_state = api_state
        if api_state != previous_api_state:
            restart_overlay_timer(customizations)

        if (
            not api_state.is_blind_mode_enabled
            or api_state.result_type == "TRIANGULATION"
        ):
            if status.timers.blind_show_until > 0:
                logger.debug("Clearing blind timer")
            status.timers.blind_show_until = 0

        update_boat_visibility(
            api_state.boat_state,
            api_state.boat_angle,
            api_state.result_type,
            api_state.player_position.horizontal_angle,
            customizations,
            boat_state_changed=False,
        )

    request_overlay_render()

def on_blind_event(blind_response):
    with status_lock:
        customizations = get_customizations()
        now = time.time()

        previous_api_state = status.api_state
        api_state = previous_api_state.updated_with_blind_response(blind_response)
        status.api_state = api_state
        if api_state != previous_api_state:
            restart_overlay_timer(customizations)

        blind_enabled = api_state.is_blind_mode_enabled
        blind_result = api_state.blind_result
        previous_blind_result = previous_api_state.blind_result

        blind_changed = (
            blind_result is not None and blind_result != previous_blind_result
        )
        if blind_result is None and previous_blind_result is not None:
            logger.debug("Blind result cleared")
            status.timers.blind_show_until = 0

        if blind_changed or (
            blind_enabled
            and not previous_api_state.is_blind_mode_enabled
            and blind_result is not None
        ):
            if not customizations.show_blind_info:
                status.timers.blind_show_until = 0
            elif customizations.blind_info_hide_after_enabled:
                status.timers.blind_show_until = now + customizations.blind_info_hide_after
            else:
                status.timers.blind_show_until = float("inf")

        if not blind_enabled or api_state.result_type == "TRIANGULATION":
            if status.timers.blind_show_until > 0:
                logger.debug("Clearing blind timer")
            status.timers.blind_show_until = 0

    request_overlay_render()

def on_information_messages_event(information_messages_response):
    with status_lock:
        previous_api_state = status.api_state
        api_state = previous_api_state.updated_with_information_messages_response(
            information_messages_response
        )
        status.api_state = api_state
        if api_state != previous_api_state:
            restart_overlay_timer(get_customizations())
    request_overlay_render()

def nb_connection_thread():
    logger.debug("[System] SSE connection started")
    logged_fail = False

    while True:
        if nb_subscriber_connected.is_set():
            time.sleep(2)
            continue

        if sse_try_ping():
            print("Connected to Ninjabrain Bot.")
            logger.debug("[Connection] Successfully connected to Ninjabrain Bot API")
            nb_subscriber_connected.set()
            logged_fail = False

            stop_functions = [
                sse_subscribe("boat", on_boat_event, handle_nb_disconnect),
                sse_subscribe(
                    "stronghold", on_stronghold_event, handle_nb_disconnect
                ),
                sse_subscribe("blind", on_blind_event, handle_nb_disconnect),
                sse_subscribe(
                    "information-messages",
                    on_information_messages_event,
                    handle_nb_disconnect,
                ),
            ]
            nb_subscriber_stop_functions.clear()
            nb_subscriber_stop_functions.extend(stop_functions)

        else:
            if not logged_fail:
                print("ERROR: Cannot connect to Ninjabrain Bot. Make sure it is running and API is enabled in Ninjabrain Bot > Settings > Advanced.")
                logged_fail = True

        time.sleep(2)
