from shared.default_customizations import DEFAULT_CUSTOMIZATIONS

BUNDLED_FONT_PATH = DEFAULT_CUSTOMIZATIONS["font_name"]
BUNDLED_FONT_LABEL = "LiberationSans-Bold (Bundled)"

COLUMN_LABELS = {
    "distance": "Distance",
    "certainty_percentage": "Certainty Percentage",
    "angle": "Angle",
    "overworld_coords": "Overworld Coords",
    "nether_coords": "Nether Coords",
}

OVERWORLD_COORDS_LABELS = {
    "four_four": "(4, 4)",
    "eight_eight": "(8, 8)",
    "chunk": "Chunk",
}

ANGLE_MODE_LABELS = {
    "angle_and_change": "Show angle and angle change",
    "angle_only": "Show only the angle (e.g. 35.53)",
    "change_only": "Show only the angle change (e.g. <- 8.4)",
}

HIDE_METHOD_LABELS = {
    "withdraw": "Withdraw (recommended)",
    "one_pixel": "1x1 px corner",
    "offscreen": "Move off-screen",
}

def key_for_label(labels, label):
    return next(key for key, text in labels.items() if text == label)
