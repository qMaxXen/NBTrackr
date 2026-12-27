import json
import logging
import os
import sys
from dataclasses import dataclass
from shared.default_customizations import DEFAULT_CUSTOMIZATIONS

# Program version
APP_VERSION = "v2.7.1"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BASE_DIR, "assets")

CONFIG_DIR = os.path.expanduser("~/.config/NBTrackr")
CONFIG_FILE = os.path.join(CONFIG_DIR, "settings.json")
CUSTOMIZATIONS_FILE = os.path.join(CONFIG_DIR, "customizations.json")
IMAGE_PATH = "/tmp/imgpin-overlay.png"

HEADLESS = "--headless" in sys.argv
LOCK_OVERLAY = "--lock-overlay" in sys.argv
CLICK_THROUGH = "--click-through" in sys.argv
DEBUG_MODE_FLAG = "--debug" in sys.argv

logger = logging.getLogger(__name__)

@dataclass(frozen=True)
class Customizations:
    use_custom_pinned_image: bool
    shown_measurements: int
    overworld_coords_format: str
    angle_display_mode: str
    show_angle_adjustment_count: bool
    show_raw_angle: bool
    show_angle_error: bool
    show_overlay_header: bool
    show_coords_based_on_dimension: bool
    show_boat_icon: bool
    show_error_message: bool
    show_information_messages: bool
    boat_info_hide_after: float
    boat_info_hide_after_enabled: bool
    show_blind_info: bool
    blind_info_hide_after: float
    blind_info_hide_after_enabled: bool
    overlay_hide_after: float
    overlay_hide_after_enabled: bool
    font_name: str
    font_size: int
    background_color: str
    text_color: str
    text_outline_enabled: bool
    text_outline_color: str
    text_outline_width: int
    negative_coords_color_enabled: bool
    negative_coords_color: str
    portal_nether_color_enabled: bool
    portal_nether_color: str
    text_order: list[str]
    text_enabled: dict[str, bool]
    text_header: dict[str, str]
    debug_mode: bool
    auto_hide_window: bool
    hide_method: str
    background_opacity: float
    text_opacity: float

    @classmethod
    def from_dict(cls, data):
        return cls(
            use_custom_pinned_image=bool(data["use_custom_pinned_image"]),
            shown_measurements=int(data["shown_measurements"]),
            overworld_coords_format=data["overworld_coords_format"],
            angle_display_mode=data["angle_display_mode"],
            show_angle_adjustment_count=bool(data["show_angle_adjustment_count"]),
            show_raw_angle=bool(data["show_raw_angle"]),
            show_angle_error=bool(data["show_angle_error"]),
            show_overlay_header=bool(data["show_overlay_header"]),
            show_coords_based_on_dimension=bool(data["show_coords_based_on_dimension"]),
            show_boat_icon=bool(data["show_boat_icon"]),
            show_error_message=bool(data["show_error_message"]),
            show_information_messages=bool(data["show_information_messages"]),
            boat_info_hide_after=float(data["boat_info_hide_after"]),
            boat_info_hide_after_enabled=bool(data["boat_info_hide_after_enabled"]),
            show_blind_info=bool(data["show_blind_info"]),
            blind_info_hide_after=float(data["blind_info_hide_after"]),
            blind_info_hide_after_enabled=bool(data["blind_info_hide_after_enabled"]),
            overlay_hide_after=float(data["overlay_hide_after"]),
            overlay_hide_after_enabled=bool(data["overlay_hide_after_enabled"]),
            font_name=data["font_name"],
            font_size=int(data["font_size"]),
            background_color=data["background_color"],
            text_color=data["text_color"],
            text_outline_enabled=bool(data["text_outline_enabled"]),
            text_outline_color=data["text_outline_color"],
            text_outline_width=max(1, min(10, int(data["text_outline_width"]))),
            negative_coords_color_enabled=bool(data["negative_coords_color_enabled"]),
            negative_coords_color=data["negative_coords_color"],
            portal_nether_color_enabled=bool(data["portal_nether_color_enabled"]),
            portal_nether_color=data["portal_nether_color"],
            text_order=list(data["text_order"]),
            text_enabled=dict(data["text_enabled"]),
            text_header=dict(data["text_header"]),
            debug_mode=bool(data["debug_mode"]),
            auto_hide_window=bool(data["auto_hide_window"]),
            hide_method=data["hide_method"],
            background_opacity=max(0.0, min(1.0, float(data["background_opacity"]))),
            text_opacity=max(0.0, min(1.0, float(data["text_opacity"]))),
        )

customizations: Customizations | None = None

def get_debug_mode():
    try:
        with open(CUSTOMIZATIONS_FILE, "r") as f:
            data = json.load(f)
        return bool(data.get("debug_mode", False))
    except (FileNotFoundError, json.JSONDecodeError, PermissionError):
        return False

def configure_logging():
    if get_debug_mode() or DEBUG_MODE_FLAG:
        logging.basicConfig(
            level=logging.DEBUG,
            format="[%(asctime)s] %(levelname)s %(filename)s:%(lineno)d - %(message)s",
            datefmt="%H:%M:%S",
        )
    else:
        logging.basicConfig(
            level=logging.INFO,
            format="[%(asctime)s] %(levelname)s: %(message)s",
            datefmt="%H:%M:%S",
        )

def get_customizations():
    global customizations
    if customizations is None:
        data = dict(DEFAULT_CUSTOMIZATIONS)
        try:
            with open(CUSTOMIZATIONS_FILE, "r") as f:
                data.update(json.load(f))
        except FileNotFoundError:
            logger.debug("[Config] Customizations file not found, using defaults")
        except Exception:
            logger.exception("[Config] Failed to load customizations")

        for font in ("LiberationSans/LiberationSans-Bold.ttf", "OpenSans/OpenSans-Regular.ttf"):
            if str(data["font_name"]).endswith("/assets/" + font):
                data["font_name"] = os.path.join(ASSETS_DIR, font)

        try:
            customizations = Customizations.from_dict(data)
        except Exception:
            logger.exception("[Config] Invalid customization value, using defaults")
            customizations = Customizations.from_dict(DEFAULT_CUSTOMIZATIONS)
        logger.debug("[Config] Customizations loaded")

    return customizations

def save_customizations(data):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(CUSTOMIZATIONS_FILE, "w") as file:
        json.dump(data, file, indent=4)
