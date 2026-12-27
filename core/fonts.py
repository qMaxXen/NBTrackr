import os
import logging
from core.config import ASSETS_DIR
from core.qt_render import create_font

logger = logging.getLogger(__name__)

def load_overlay_font(size, custom_font_path=""):
    if custom_font_path:
        font = create_font(size, custom_font_path)
        if font is not None:
            return font
        logger.error("Failed to load custom font: %s", custom_font_path)

    font_path = os.path.join(ASSETS_DIR, "OpenSans", "OpenSans-Regular.ttf")
    font = create_font(size, font_path)
    if font is not None:
        return font

    raise RuntimeError(
        f"Could not load bundled font at:\n  {font_path}\n"
        "Please reinstall NBTrackr: https://github.com/qMaxXen/NBTrackr/releases/latest"
    )
