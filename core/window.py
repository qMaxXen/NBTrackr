import json
import logging
import os
import threading
from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget
from core.config import (
    CLICK_THROUGH,
    CONFIG_DIR,
    CONFIG_FILE,
    IMAGE_PATH,
    LOCK_OVERLAY,
    get_customizations,
)
from core.qt_render import create_blank_image
from shared.colors import hex_to_rgb, with_alpha

logger = logging.getLogger(__name__)

window = None
main_thread_queue = None

class MainThreadQueue(QObject):
    function_signal = Signal(object)

    def __init__(self):
        super().__init__()
        self.function_signal.connect(self.invoke, Qt.QueuedConnection)

    @staticmethod
    def invoke(function):
        try:
            function()
        except Exception:
            logger.exception("[Scheduler] Exception in scheduled call")

    def schedule(self, function):
        self.function_signal.emit(function)

class OverlayWindow(QWidget):
    def __init__(self):
        super().__init__()

        if CLICK_THROUGH:
            self.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.WindowStaysOnTopHint
                | Qt.Tool
                | Qt.X11BypassWindowManagerHint
                | Qt.WindowTransparentForInput
            )
        else:
            self.setWindowFlags(
                Qt.FramelessWindowHint
                | Qt.WindowStaysOnTopHint
                | Qt.Tool
                | Qt.X11BypassWindowManagerHint
            )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_NoSystemBackground)
        self.setContentsMargins(0, 0, 0, 0)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.label = QLabel(self)
        self.label.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.label)

        self.drag_position = None

    def mousePressEvent(self, event):
        if not LOCK_OVERLAY and event.button() == Qt.LeftButton:
            self.drag_position = (
                event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            )
            event.accept()

    def mouseMoveEvent(self, event):
        if (
            not LOCK_OVERLAY
            and self.drag_position is not None
            and event.buttons() & Qt.LeftButton
        ):
            self.move(event.globalPosition().toPoint() - self.drag_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        if (
            not LOCK_OVERLAY
            and event.button() == Qt.LeftButton
            and self.drag_position is not None
        ):
            self.drag_position = None
            if self.width() > 1 and self.height() > 1:
                save_config()
                logger.debug(
                    f"[Window] Manual window repositioning finished (pos: {self.x()},{self.y()})"
                )
            event.accept()

def load_config():
    try:
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR, exist_ok=True)
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r") as f:
                config = json.load(f)
            pos = config.get("position")
            if pos and isinstance(pos, dict):
                x = pos.get("x")
                y = pos.get("y")
                if isinstance(x, int) and isinstance(y, int):
                    logger.debug("[Config] Loaded window position: x=%d, y=%d", x, y)
                    return x, y
    except Exception:
        logger.exception("[Config] Failed to load settings.json")
    return None

def save_config():
    if window is None:
        return
    try:
        if not os.path.exists(CONFIG_DIR):
            os.makedirs(CONFIG_DIR, exist_ok=True)
        x = window.x()
        y = window.y()
        config = {"position": {"x": x, "y": y}}
        with open(CONFIG_FILE, "w") as f:
            json.dump(config, f, indent=2)
        logger.debug("[Config] Saved window position: x=%d, y=%d", x, y)
    except Exception:
        logger.exception("[Config] Failed to save settings.json")

def get_virtual_desktop_geometry(app):
    combined_geometry = None
    for screen in app.screens():
        screen_geometry = screen.geometry()
        combined_geometry = screen_geometry if combined_geometry is None else combined_geometry.united(screen_geometry)
    return combined_geometry

def create_overlay_window(app):
    global window, main_thread_queue

    window = OverlayWindow()

    saved_position = load_config()
    if saved_position:
        saved_x, saved_y = saved_position
        try:
            window.move(saved_x, saved_y)

            desktop_rect = get_virtual_desktop_geometry(app)
            logger.debug("[Window] Desktop rect: %s", desktop_rect)
            logger.debug("[Window] Window rect: %s", window.geometry())

            if not desktop_rect.intersects(window.geometry()):
                print(
                    f"Window at ({saved_x}, {saved_y}) is off-screen. "
                    "Resetting to (0, 0)."
                )
                window.move(0, 0)
                save_config()
        except Exception:
            logger.exception("Failed to restore saved window position (%s, %s)", saved_x, saved_y)
    else:
        logger.debug("[Window] No saved position found (first launch), placing window at (0, 0)")
        window.move(0, 0)
        save_config()

    main_thread_queue = MainThreadQueue()

def show_window():
    if window is None:
        return
    method = get_customizations().hide_method
    logger.debug("[Window] Showing overlay window")
    try:
        if method == "withdraw":
            window.show()
            window.raise_()
        else:
            window.show()
    except Exception:
        logger.exception("[Window] Failed to show window")

def hide_window():
    if window is None:
        return
    method = get_customizations().hide_method
    pos = window.pos()
    logger.debug(
        "[Window] Hiding overlay window (Method: %s, Pos: %s, %s)",
        method,
        pos.x(),
        pos.y(),
    )
    try:
        if method == "withdraw":
            window.hide()
        elif method == "one_pixel":
            window.label.clear()
            window.resize(1, 1)
            window.move(0, 0)
        else:
            window.move(-10000, -10000)
    except Exception:
        logger.exception("[Window] Failed to hide window")

def place_window(width, height):
    if window is None:
        return
    try:
        saved_position = load_config()
        if saved_position:
            saved_x, saved_y = saved_position
            window.setGeometry(int(saved_x), int(saved_y), int(width), int(height))
        else:
            cur_x = window.x()
            cur_y = window.y()
            if cur_x <= -9000 or cur_y <= -9000:
                cur_x, cur_y = 0, 0
            window.setGeometry(cur_x, cur_y, int(width), int(height))
    except Exception:
        logger.exception("Failed to set window geometry, falling back to resize")
        try:
            window.resize(int(width), int(height))
        except Exception:
            logger.exception("Fallback window resize failed")

def write_image_to_path(img):
    tmp = f"{IMAGE_PATH}.{threading.get_ident()}.tmp.png"
    try:
        if not img.save(tmp, "PNG"):
            raise OSError(f"QImage.save returned False for {tmp}")
        os.replace(tmp, IMAGE_PATH)
    except Exception:
        logger.exception("Failed to write overlay image to %s", IMAGE_PATH)

def save_and_apply(img):
    schedule_overlay_update(lambda im=img: show_overlay_image(im))
    write_image_to_path(img)

def schedule_overlay_update(function):
    if main_thread_queue is None:
        function()
    else:
        main_thread_queue.schedule(function)

def clear_overlay_image():
    blank_img = create_blank_image(1, 1, (0, 0, 0, 0))
    write_image_to_path(blank_img)
    if window is not None:
        customizations = get_customizations()
        if customizations.auto_hide_window:
            schedule_overlay_update(hide_window)
        elif customizations.use_custom_pinned_image:
            apply_blank_custom_overlay(customizations)
        else:
            schedule_overlay_update(lambda im=blank_img: show_overlay_image(im))

def apply_blank_custom_overlay(customizations):
    bg_rgb = hex_to_rgb(customizations.background_color, (255, 255, 255))
    blank_img = create_blank_image(500, 100, with_alpha(bg_rgb, customizations.background_opacity))
    schedule_overlay_update(lambda im=blank_img: show_overlay_image(im))
    write_image_to_path(blank_img)

def show_blank_custom_overlay_or_hide(customizations):
    if customizations.auto_hide_window:
        schedule_overlay_update(clear_overlay_image)
    else:
        apply_blank_custom_overlay(customizations)

def show_overlay_image(img, width=None, height=None):
    if window is None:
        w = int(width) if width is not None else img.width()
        h = int(height) if height is not None else img.height()
        logger.debug("[System] Headless mode: overlay written (%sx%spx)", w, h)
        return
    try:
        qpixmap = QPixmap.fromImage(img)
        window.label.setPixmap(qpixmap)

        w = int(width) if width is not None else img.width()
        h = int(height) if height is not None else img.height()

        place_window(w, h)
        show_window()

        logger.debug("[Window] Applying overlay (%dx%dpx) at (%d,%d)", w, h, window.x(), window.y())
    except Exception:
        logger.exception("[Window] Failed to apply overlay")
