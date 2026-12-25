import os
from customizer.constants import BUNDLED_FONT_LABEL, BUNDLED_FONT_PATH
from core.config import ASSETS_DIR

FONT_SEARCH_DIRECTORIES = [
    "/usr/share/fonts",
    "/usr/local/share/fonts",
    "/run/current-system/sw/share/fonts",
    os.path.expanduser("~/.fonts"),
    os.path.expanduser("~/.local/share/fonts"),
]

def find_system_fonts():
    fonts = {}
    for search_directory in FONT_SEARCH_DIRECTORIES:
        if not os.path.isdir(search_directory):
            continue
        for root, directory_names, file_names in os.walk(search_directory):
            for file_name in file_names:
                if file_name.lower().endswith((".ttf", ".otf")):
                    fonts[os.path.splitext(file_name)[0]] = os.path.join(root, file_name)

    sorted_fonts = dict(sorted(fonts.items(), key=lambda item: item[0].lower()))
    result = {
        BUNDLED_FONT_LABEL: BUNDLED_FONT_PATH,
        "LiberationSans-Bold (Bundled)": os.path.join(
            ASSETS_DIR, "LiberationSans", "LiberationSans-Bold.ttf"
        ),
    }
    result.update(sorted_fonts)
    return result
