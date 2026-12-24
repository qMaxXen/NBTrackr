import os
import logging
from core.config import ASSETS_DIR
from core.qt_render import create_font

logger = logging.getLogger(__name__)

bundled_font_missing_warned = False

def load_overlay_font(size, custom_font_path=""):
    global bundled_font_missing_warned

    if custom_font_path:
        font = create_font(size, custom_font_path)
        if font is None:
            logger.error("Failed to load custom font: %s", custom_font_path)
        else:
            return font

    font_path = os.path.join(ASSETS_DIR, "LiberationSans", "LiberationSans-Bold.ttf")
    if os.path.isfile(font_path):
        font = create_font(size, font_path)
        if font is None:
            logger.error("Failed to load bundled font: %s", font_path)
        else:
            return font

    if not bundled_font_missing_warned:
        logger.error(
            "Could not load bundled font at:\n"
            "  %s\n"
            "Please reinstall NBTrackr: https://github.com/qMaxXen/NBTrackr/releases/latest.",
            font_path,
        )
        bundled_font_missing_warned = True
    return create_font(size)
