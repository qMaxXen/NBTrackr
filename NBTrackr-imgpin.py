import logging
import os
import signal
import sys
import threading
import time
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication
from core.updater import check_and_update, check_for_update
from core.config import (
    APP_VERSION,
    HEADLESS,
    IMAGE_PATH,
    configure_logging,
    get_customizations,
)
from core.window import create_overlay_window
from core.overlay_threads import (
    blind_timer_monitor_thread,
    boat_timer_monitor_thread,
    overlay_render_thread,
    overlay_timer_monitor_thread,
)
from core.sse_client import check_ninjabrainbot_version, nb_connection_thread

logger = logging.getLogger(__name__)
configure_logging()

if __name__ == "__main__":
    signal.signal(signal.SIGINT, signal.SIG_DFL)
    print(f"NBTrackr version: {APP_VERSION}")
    print('To configure NBTrackr, run "nbtrackr --settings"\n')

    if os.environ.get("XDG_SESSION_TYPE", "").lower() == "x11":
        print("On X11, you need a compositor (e.g. picom) running to make opacity settings work.")

    check_ninjabrainbot_version()

    new_release = check_for_update(APP_VERSION)
    if new_release:
        print("=== New Release Available! ===")
        print(f"Version: {new_release}")
        print("You should update to the latest version!")
        print("1) Continue with the current version")
        print("2) Automatically update to the latest version")
        choice = input("Enter choice [1/2]: ").strip()
        print()
        if choice == "2":
            check_and_update(APP_VERSION, os.path.dirname(os.path.abspath(__file__)))
        else:
            print("Skipping update. Continuing with current version", APP_VERSION, "\n")

if HEADLESS:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QGuiApplication(sys.argv)
else:
    os.environ["QT_QPA_PLATFORM"] = "xcb"
    logger.debug("[System] QT_QPA_PLATFORM set to: %s", os.environ.get("QT_QPA_PLATFORM"))
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    create_overlay_window(app)

USE_CUSTOM_PINNED_IMAGE = get_customizations().use_custom_pinned_image

threading.Thread(target=nb_connection_thread, daemon=True).start()
threading.Thread(target=blind_timer_monitor_thread, daemon=True).start()
threading.Thread(target=boat_timer_monitor_thread, daemon=True).start()
threading.Thread(target=overlay_timer_monitor_thread, daemon=True).start()
threading.Thread(target=overlay_render_thread, args=(USE_CUSTOM_PINNED_IMAGE,), daemon=True).start()

if HEADLESS:
    print("Running in headless mode. The overlay is always written to", IMAGE_PATH)
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
else:
    sys.exit(app.exec())
