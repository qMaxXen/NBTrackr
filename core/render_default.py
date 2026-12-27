import logging
import os
import re
import time
from types import SimpleNamespace
from PySide6.QtGui import QPainter
from core.api import EMPTY_API_STATE
from core.calculations import (
    adjustment_count_parts,
    angle_to_stronghold,
    blind_message_parts,
    nether_coordinates,
    overworld_coordinates,
)
from core.config import ASSETS_DIR, APP_VERSION, get_customizations
from core.fonts import load_overlay_font
from core.default_overlay_colors import (
    NB_EYE_THROW_TEXT,
    NB_HEADER_BG,
    NB_HEADER_SEPARATOR,
    NB_ROW_BG,
    NB_ROW_SEPARATOR,
    NB_TEXT,
    NB_TITLE_BG,
    NB_VERSION_TEXT,
)
from core.qt_render import (
    apply_image_opacity,
    draw_text,
    fill_rectangle,
    load_icon,
    font_metrics,
    create_blank_image,
    text_height,
    text_width,
)
from core.state import status, status_lock
from core.window import clear_overlay_image, save_and_apply, schedule_overlay_update
from shared.colors import (
    ADJ_COUNT_NEGATIVE,
    ADJ_COUNT_POSITIVE,
    blind_evaluation_color,
    certainty_color,
    gradient_color,
    hex_to_rgb,
    with_alpha,
)

logger = logging.getLogger(__name__)

CELL_PADDING_MAIN = 3
CELL_PADDING_EYE_THROW = 14
HEADER_SEPARATOR = 1
ROW_SEPARATOR = 1
EYE_THROW_HEADERS = ["x", "z", "Angle", "Error"]
FAILED_MESSAGE_LINES = [
    "Could not determine the stronghold chunk.",
    "",
    "You probably misread one of the eyes.",
]
INFO_MESSAGE_SPLIT_AFTER = {
    "NEXT_THROW_DIRECTION": "after next",
    "MISMEASURE": "mismeasured or",
    "PORTAL_LINKING": "due to",
    "COMBINED_CERTAINTY": "stronghold (it",
}

def remove_html(text):
    return re.sub(r"<[^>]+>", "", text)

class OverlayStyle:
    def __init__(self, font_size, user_font_path, bg_opacity, text_opacity):
        self.text_opacity = text_opacity

        def background_color(color):
            return with_alpha(color[:3], bg_opacity)

        self.row_background = background_color(NB_ROW_BG)
        self.header_background = background_color(NB_HEADER_BG)
        self.header_separator = background_color(NB_HEADER_SEPARATOR)
        self.row_separator = background_color(NB_ROW_SEPARATOR)
        self.title_background = background_color(NB_TITLE_BG)

        self.text = self.text_alpha(NB_TEXT)
        self.eye_throw_text = self.text_alpha(NB_EYE_THROW_TEXT)
        self.version_text = self.text_alpha(NB_VERSION_TEXT)
        self.info_message_text = self.text_alpha(NB_EYE_THROW_TEXT)

        def load_font_for_size(size):
            return load_overlay_font(size, user_font_path)

        small_font_size = max(8, int(font_size * 0.85))
        self.header_font = load_font_for_size(font_size)
        self.body_font = load_font_for_size(font_size)
        self.info_message_font = load_font_for_size(small_font_size)
        self.eye_throw_font = load_font_for_size(small_font_size)
        self.title_font = load_font_for_size(max(10, int(font_size * 1.05)))
        self.title_version_font = load_font_for_size(small_font_size)

        self.title_bar_height = text_height(self.title_font) + 8
        self.body_height = text_height(self.body_font) + 4
        self.eye_throw_body_height = text_height(self.body_font) + 2
        self.header_height = text_height(self.header_font) + 4
        self.eye_throw_header_height = text_height(self.eye_throw_font) + 2
        self.info_message_line_height = text_height(self.info_message_font)

    def text_alpha(self, color):
        return with_alpha(color[:3], self.text_opacity)

    def measure_text_width(self, text, font=None):
        return text_width(text, self.body_font if font is None else font)

    def measure_text_height(self, font=None):
        return text_height(self.body_font if font is None else font)

def build_prediction_rows(predictions, player_position, overworld_coords_format):
    rows = []
    for prediction in predictions[:5]:
        chunk_x, chunk_z = prediction.chunk_x, prediction.chunk_z
        overworld_x, overworld_z = overworld_coordinates(
            chunk_x, chunk_z, overworld_coords_format
        )
        nether_x, nether_z = nether_coordinates(chunk_x, chunk_z)
        overworld_distance = prediction.overworld_distance

        angle_text = None
        turn = None
        if player_position.has_position_and_angle:
            signed_direction, turn = angle_to_stronghold(
                chunk_x, chunk_z, player_position
            )
            angle_text = f"{signed_direction:.2f}"

        rows.append(
            {
                "loc": (overworld_x, overworld_z),
                "cert_pct": prediction.certainty * 100,
                "dist": (
                    int(overworld_distance / 8)
                    if player_position.is_in_nether
                    else int(overworld_distance)
                ),
                "nether": (nether_x, nether_z),
                "angle": angle_text,
                "dir": turn,
            }
        )
    return rows

def build_eye_throw_rows(eye_throws, show_adj_count):
    adj_count_per_eye_throw = {}
    eye_throw_rows_data = []
    for eye_throw_index, eye_throw in enumerate(eye_throws):
        if show_adj_count:
            adjustment = adjustment_count_parts(eye_throw)
            adj_count_per_eye_throw[eye_throw_index] = adjustment
            angle_cell = adjustment[0] + (adjustment[1] or "")
        else:
            angle_cell = f"{eye_throw.angle_without_correction:.2f}"
        eye_throw_rows_data.append(
            (
                f"{eye_throw.x_in_overworld:.2f}",
                f"{eye_throw.z_in_overworld:.2f}",
                angle_cell,
                f"{eye_throw.error or 0.0:.4f}",
            )
        )
    return eye_throw_rows_data, adj_count_per_eye_throw

def info_message_height(style):
    return style.info_message_line_height * 2 + 4 + 6

def get_message_lines(message_type, text):
    split_phrase = INFO_MESSAGE_SPLIT_AFTER.get(message_type)
    if split_phrase is None:
        return text, None
    phrase_position = text.find(split_phrase)
    if phrase_position == -1:
        return text, None
    split_position = phrase_position + len(split_phrase)
    line1 = text[:split_position].rstrip()
    line2 = text[split_position:].lstrip()
    if line2:
        return line1, line2
    return text, None

def measure_layout(
    style,
    rows,
    eye_throw_rows_data,
    blind_message,
    failed,
    force_empty,
    show_angle,
    overworld_coords_format,
    shown_info_messages,
    num_display_rows,
    hide_row_dividers,
):
    measure_text_width = style.measure_text_width
    header_font = style.header_font
    eye_throw_font = style.eye_throw_font
    title_bar_height = style.title_bar_height
    header_height = style.header_height
    body_height = style.body_height
    eye_throw_header_height = style.eye_throw_header_height
    eye_throw_body_height = style.eye_throw_body_height

    location_label = "Chunk" if overworld_coords_format == "chunk" else "Location"
    column_keys = ["loc", "cert", "dist", "nether"]
    header_labels = {
        "loc": location_label,
        "cert": "%",
        "dist": "Dist.",
        "nether": "Nether",
    }
    if show_angle or force_empty:
        column_keys.append("angle")
        header_labels["angle"] = "Angle"

    column_widths = {}
    if overworld_coords_format == "chunk":
        column_dummy_location = f"({-999}, {-999})"
    else:
        column_dummy_location = f"({12345}, {12345})"
    column_dummies = {
        "loc": column_dummy_location,
        "cert": "100.0%",
        "dist": "10000",
        "nether": f"({12345}, {12345})",
        "angle": "180.0 (-> 180.0)",
    }
    for key in column_keys:
        column_widths[key] = max(
            measure_text_width(header_labels[key], header_font) + CELL_PADDING_MAIN * 2,
            measure_text_width(column_dummies.get(key, ""), header_font)
            + CELL_PADDING_MAIN * 2,
        )

    for row in rows:
        column_widths["loc"] = max(
            column_widths["loc"],
            measure_text_width(f"({row['loc'][0]}, {row['loc'][1]})")
            + CELL_PADDING_MAIN * 2,
        )
        column_widths["cert"] = max(
            column_widths["cert"],
            measure_text_width(f"{row['cert_pct']:.1f}%") + CELL_PADDING_MAIN * 2,
        )
        column_widths["dist"] = max(
            column_widths["dist"],
            measure_text_width(str(row["dist"])) + CELL_PADDING_MAIN * 2,
        )
        column_widths["nether"] = max(
            column_widths["nether"],
            measure_text_width(f"({row['nether'][0]}, {row['nether'][1]})")
            + CELL_PADDING_MAIN * 2,
        )
        if show_angle and row["angle"] is not None:
            full_a = row["angle"]
            if row["dir"] is not None:
                arrow = "->" if row["dir"] > 0 else "<-"
                full_a = full_a + f" ({arrow} {abs(row['dir']):.1f})"
            column_widths["angle"] = max(
                column_widths.get("angle", 0),
                measure_text_width(full_a) + CELL_PADDING_MAIN * 2,
            )

    eye_throw_width = [
        measure_text_width(h, eye_throw_font) + CELL_PADDING_EYE_THROW * 2
        for h in EYE_THROW_HEADERS
    ]
    for eye_throw in eye_throw_rows_data:
        for column, cell in enumerate(eye_throw):
            eye_throw_width[column] = max(
                eye_throw_width[column],
                measure_text_width(cell, eye_throw_font) + CELL_PADDING_EYE_THROW * 2,
            )

    main_table_width = sum(column_widths[k] for k in column_keys)

    minimal_message_width = 0
    if blind_message is not None:
        minimal_message_width = (
            max(
                measure_text_width(blind_message.coordinates_text)
                + measure_text_width(blind_message.evaluation_text),
                measure_text_width(blind_message.probability_text)
                + measure_text_width(blind_message.chance_text),
                measure_text_width(blind_message.improvement_text),
            )
            + CELL_PADDING_MAIN * 2
        )
    elif failed:
        minimal_message_width = (
            max(measure_text_width(line) for line in FAILED_MESSAGE_LINES if line)
            + CELL_PADDING_MAIN * 2
        )

    dummy_location = f"({12345}, {12345})"
    dummy_certainty = "100.0%"
    dummy_distance = "10000"
    dummy_nether = dummy_location
    dummy_angle = "180.0 (-> 180.0)"

    minimal_column_width = {}
    for key in column_keys:
        if key == "loc":
            dummy_value = dummy_location
        elif key == "cert":
            dummy_value = dummy_certainty
        elif key == "dist":
            dummy_value = dummy_distance
        elif key == "nether":
            dummy_value = dummy_nether
        elif key == "angle":
            dummy_value = dummy_angle
        else:
            dummy_value = header_labels.get(key, "")
        minimal_column_width[key] = max(
            column_widths.get(key, 0),
            measure_text_width(dummy_value, header_font) + CELL_PADDING_MAIN * 2,
        )

    minimal_main_table_width = sum(minimal_column_width[k] for k in column_keys)

    dummy_eye_throws = ["12345.67", "12345.67", "180.0", "0.0000"]
    minimal_eye_throw_width = [
        measure_text_width(h, eye_throw_font) + CELL_PADDING_EYE_THROW * 2
        for h in EYE_THROW_HEADERS
    ]
    for column, dummy_value in enumerate(dummy_eye_throws):
        minimal_eye_throw_width[column] = max(
            minimal_eye_throw_width[column],
            measure_text_width(dummy_value, eye_throw_font)
            + CELL_PADDING_EYE_THROW * 2,
        )

    img_width = max(
        main_table_width,
        sum(eye_throw_width),
        minimal_message_width,
        minimal_main_table_width,
        sum(minimal_eye_throw_width),
    )

    if main_table_width < img_width:
        extra = img_width - main_table_width
        expand_keys = [k for k in column_keys if k != "angle"]
        if not expand_keys:
            expand_keys = column_keys
        per_column = extra // len(expand_keys)
        for k in expand_keys:
            column_widths[k] += per_column

        column_widths[expand_keys[-1]] += img_width - sum(
            column_widths[k] for k in column_keys
        )

    extra_width = img_width - sum(eye_throw_width)
    extra_width = max(extra_width, 0)

    outer_extra = int(extra_width * 0.20)
    inner_extra = int(extra_width * 0.30)
    eye_throw_column_widths = list(eye_throw_width)
    eye_throw_column_widths[0] += outer_extra
    eye_throw_column_widths[1] += inner_extra
    eye_throw_column_widths[2] += inner_extra
    eye_throw_column_widths[3] += outer_extra
    eye_throw_width_total = sum(eye_throw_column_widths)
    if eye_throw_width_total < img_width:
        diff = img_width - eye_throw_width_total
        eye_throw_column_widths[0] += diff // 4
        eye_throw_column_widths[1] += diff // 4
        eye_throw_column_widths[2] += diff // 4
        eye_throw_column_widths[3] += (
            img_width - eye_throw_width_total - 3 * (diff // 4)
        )

    row_height = body_height + (ROW_SEPARATOR if not hide_row_dividers else 0)
    main_height = (
        title_bar_height
        + HEADER_SEPARATOR
        + HEADER_SEPARATOR
        + header_height
        + HEADER_SEPARATOR
        + num_display_rows * row_height
    )

    total_info_height = sum(info_message_height(style) for message in shown_info_messages)
    if shown_info_messages:
        total_info_height += ROW_SEPARATOR
    if len(shown_info_messages) > 1:
        total_info_height += ROW_SEPARATOR * (len(shown_info_messages) - 1)
    main_height += total_info_height

    num_throw_rows = max(len(eye_throw_rows_data), 3)
    eye_throw_height = 0
    if num_throw_rows:
        eye_throw_height = (
            HEADER_SEPARATOR
            + header_height
            + eye_throw_header_height
            + HEADER_SEPARATOR
            + num_throw_rows * (eye_throw_body_height + ROW_SEPARATOR)
        )

    img_height = main_height + eye_throw_height

    return SimpleNamespace(
        img_width=img_width,
        img_height=img_height,
        main_height=main_height,
        title_bar_bottom=title_bar_height + HEADER_SEPARATOR,
        row_area_y=(
            title_bar_height + HEADER_SEPARATOR + HEADER_SEPARATOR
            + header_height + HEADER_SEPARATOR
        ),
        row_height=row_height,
        column_keys=column_keys,
        header_labels=header_labels,
        column_widths=column_widths,
        eye_throw_column_widths=eye_throw_column_widths,
        num_throw_rows=num_throw_rows,
        num_display_rows=num_display_rows,
    )

def draw_title_bar(painter, style, layout, boat_state):
    img_width = layout.img_width
    title_bar_height = style.title_bar_height
    title_font = style.title_font
    title_version_font = style.title_version_font
    nb_title_bg = style.title_background
    nb_text = style.text
    nb_version_text = style.version_text
    text_opacity = style.text_opacity
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    fill_rectangle(painter, 0, 0, img_width - 1, title_bar_height - 1, nb_title_bg)
    title_text_x = CELL_PADDING_MAIN + 4
    title_text_y = (title_bar_height - measure_text_height(title_font)) // 2
    draw_text(painter, title_text_x, title_text_y, "NBTrackr", title_font, nb_text)
    version_x = title_text_x + measure_text_width("NBTrackr", title_font) + 8
    title_metrics = font_metrics(title_font)
    version_metrics = font_metrics(title_version_font)
    title_baseline = title_text_y + title_metrics.ascent()
    version_y = title_baseline - version_metrics.ascent()
    draw_text(
        painter, version_x, version_y, APP_VERSION, title_version_font, nb_version_text
    )

    boat_icons = {
        "VALID": "boat_green_icon.png",
        "ERROR": "boat_red_icon.png",
        "MEASURING": "boat_blue_icon.png",
        "NONE": "boat_gray_icon.png",
    }
    boat_icon_file = boat_icons.get(boat_state)
    if boat_icon_file:
        boat_icon_path = os.path.join(ASSETS_DIR, boat_icon_file)
        try:
            icon_size = title_bar_height - 8
            boat_icon_image = load_icon(boat_icon_path, icon_size)
            if boat_icon_image is not None:
                boat_icon_image = apply_image_opacity(boat_icon_image, text_opacity)
                icon_x = img_width - icon_size - 20
                icon_y = (title_bar_height - icon_size) // 2
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
                painter.drawImage(icon_x, icon_y, boat_icon_image)
        except Exception:
            logger.exception("Failed to load boat icon: %s", boat_icon_path)

def draw_table_header(painter, style, layout, show_angle):
    img_width = layout.img_width
    column_keys = layout.column_keys
    column_widths = layout.column_widths
    header_labels = layout.header_labels
    header_font = style.header_font
    header_height = style.header_height
    nb_text = style.text
    nb_header_bg = style.header_background
    nb_header_separator = style.header_separator
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    table_header_top_y = layout.title_bar_bottom
    table_header_bottom_y = table_header_top_y + header_height - 1

    fill_rectangle(
        painter,
        0,
        table_header_top_y,
        img_width - 1,
        table_header_top_y + HEADER_SEPARATOR - 1,
        nb_header_separator,
    )
    fill_rectangle(
        painter,
        0,
        table_header_top_y + HEADER_SEPARATOR,
        img_width - 1,
        table_header_bottom_y + HEADER_SEPARATOR,
        nb_header_bg,
    )
    x = 0
    for key in column_keys:
        column_width = column_widths[key]
        label = header_labels[key]
        label_width = measure_text_width(label, header_font)
        if key == "angle" and show_angle:
            dummy_base_width = measure_text_width("000.00", header_font)
            dummy_direction_width = measure_text_width(" (-> 000.0)", header_font)
            dummy_full_width = dummy_base_width + dummy_direction_width
            cell_left_x = x + (column_width - dummy_full_width) // 2
            direction_start_x = cell_left_x + dummy_base_width
            text_x_pos = direction_start_x + (dummy_direction_width - label_width) // 2
            text_x_pos = max(x, min(text_x_pos, x + column_width - label_width))
        else:
            text_x_pos = x + (column_width - label_width) // 2
        draw_text(
            painter,
            text_x_pos,
            table_header_top_y
            + HEADER_SEPARATOR
            + (header_height - measure_text_height(header_font)) // 2,
            label,
            header_font,
            nb_text,
        )
        x += column_width
    fill_rectangle(
        painter,
        0,
        table_header_bottom_y + HEADER_SEPARATOR + 1,
        img_width - 1,
        table_header_bottom_y + HEADER_SEPARATOR + 1 + HEADER_SEPARATOR - 1,
        nb_header_separator,
    )

def draw_prediction_rows(
    painter,
    style,
    layout,
    rows,
    show_angle,
    hide_row_dividers,
    show_portal_warning,
    negative_coords_enabled,
    negative_coords_rgb,
):
    img_width = layout.img_width
    row_area_y = layout.row_area_y
    row_height = layout.row_height
    num_display_rows = layout.num_display_rows
    column_widths = layout.column_widths
    body_font = style.body_font
    body_height = style.body_height
    nb_text = style.text
    nb_row_separator = style.row_separator
    text_alpha = style.text_alpha
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    column_left_x = {}
    next_left_x = 0
    for key in layout.column_keys:
        column_left_x[key] = next_left_x
        next_left_x += column_widths[key]

    def draw_cell_centered(key, row_y, text, color=nb_text):
        text_x = column_left_x[key] + (column_widths[key] - measure_text_width(text)) // 2
        draw_text(painter, text_x, row_y, text, body_font, color)

    def draw_coordinate_cell(key, row_y, coordinates):
        x_value, z_value = coordinates
        parts = [
            ("(", nb_text),
            (str(x_value), text_alpha(negative_coords_rgb) if negative_coords_enabled and x_value < 0 else nb_text),
            (", ", nb_text),
            (str(z_value), text_alpha(negative_coords_rgb) if negative_coords_enabled and z_value < 0 else nb_text),
            (")", nb_text),
        ]
        full_width = sum(measure_text_width(part_text) for part_text, _ in parts)
        text_x = column_left_x[key] + (column_widths[key] - full_width) // 2
        for part_text, part_color in parts:
            draw_text(painter, text_x, row_y, part_text, body_font, part_color)
            text_x += measure_text_width(part_text)

    for row_number in range(num_display_rows):
        y = row_area_y + row_number * row_height
        if (not hide_row_dividers and row_number < num_display_rows - 1) or (
            show_portal_warning and row_number == num_display_rows - 1
        ):
            fill_rectangle(
                painter,
                0,
                y + body_height,
                img_width - 1,
                y + body_height + ROW_SEPARATOR - 1,
                nb_row_separator,
            )

        if row_number >= len(rows):
            continue

        row = rows[row_number]
        row_y = y + (body_height - measure_text_height(body_font)) // 2

        draw_coordinate_cell("loc", row_y, row["loc"])
        draw_cell_centered("cert", row_y, f"{row['cert_pct']:.1f}%", text_alpha(certainty_color(row["cert_pct"])))
        draw_cell_centered("dist", row_y, str(row["dist"]))
        draw_coordinate_cell("nether", row_y, row["nether"])

        if show_angle and row["angle"] is not None:
            column_width = column_widths["angle"]
            base_text = row["angle"]
            direction_text = ""
            direction_color = nb_text
            if row["dir"] is not None:
                arrow = "->" if row["dir"] > 0 else "<-"
                direction_text = f" ({arrow} {abs(row['dir']):.1f})"
                direction_color = text_alpha(gradient_color(abs(row["dir"])))
            full_width = measure_text_width(base_text) + measure_text_width(
                direction_text
            )
            text_x = column_left_x["angle"] + (column_width - full_width) // 2
            draw_text(painter, text_x, row_y, base_text, body_font, nb_text)
            if direction_text:
                draw_text(
                    painter,
                    text_x + measure_text_width(base_text),
                    row_y,
                    direction_text,
                    body_font,
                    direction_color,
                )


def draw_information_messages(painter, style, layout, shown_info_messages):
    img_width = layout.img_width
    info_message_font = style.info_message_font
    nb_row_separator = style.row_separator
    nb_info_message_text = style.info_message_text
    text_opacity = style.text_opacity
    text_alpha = style.text_alpha
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    current_info_y = layout.row_area_y + layout.num_display_rows * layout.row_height
    fill_rectangle(
        painter,
        0,
        current_info_y,
        img_width - 1,
        current_info_y + ROW_SEPARATOR - 1,
        nb_row_separator,
    )
    current_info_y += ROW_SEPARATOR

    for info_message_index, info_message in enumerate(shown_info_messages):
        text = remove_html(info_message.message)
        info_text_height = measure_text_height(info_message_font)
        icon_size = int(info_text_height * 1.1)
        message_height = info_message_height(style)
        message_top_y = current_info_y

        icon_file = "info_icon.png" if info_message.severity == "INFO" else "warning_icon.png"
        icon_path = os.path.join(ASSETS_DIR, icon_file)
        try:
            icon_image = load_icon(icon_path, icon_size)
            if icon_image is not None:
                icon_image = apply_image_opacity(icon_image, text_opacity)
                icon_y = message_top_y + (message_height - icon_size) // 2
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
                painter.drawImage(CELL_PADDING_MAIN, icon_y, icon_image)
            text_start_x = CELL_PADDING_MAIN + icon_size + 8
        except Exception:
            logger.exception("Failed to load info message icon: %s", icon_path)
            text_start_x = CELL_PADDING_MAIN

        first_line, second_line = get_message_lines(info_message.type, text)
        if second_line is None:
            single_line_y = message_top_y + (message_height - info_text_height) // 2
            draw_text(
                painter,
                text_start_x,
                single_line_y,
                first_line,
                info_message_font,
                nb_info_message_text,
            )
        else:
            line_gap = 4
            total_text_height = info_text_height * 2 + line_gap
            first_line_y = message_top_y + (message_height - total_text_height) // 2
            second_line_y = first_line_y + info_text_height + line_gap

            percentage_match = None
            if info_message.type == "COMBINED_CERTAINTY":
                percentage_match = re.search(r"(\d+\.?\d*%)", first_line)

            if percentage_match is None:
                draw_text(
                    painter,
                    text_start_x,
                    first_line_y,
                    first_line,
                    info_message_font,
                    nb_info_message_text,
                )
            else:
                before = first_line[: percentage_match.start()]
                percentage_text = percentage_match.group(1)
                after = first_line[percentage_match.end() :]
                try:
                    percentage_color = text_alpha(
                        certainty_color(float(percentage_text.rstrip("%")))
                    )
                except Exception:
                    logger.exception(
                        "Failed to parse percentage from COMBINED_CERTAINTY message: %r",
                        percentage_text,
                    )
                    percentage_color = nb_info_message_text
                text_x = text_start_x
                draw_text(
                    painter,
                    text_x,
                    first_line_y,
                    before,
                    info_message_font,
                    nb_info_message_text,
                )
                text_x += measure_text_width(before, info_message_font)
                draw_text(
                    painter,
                    text_x,
                    first_line_y,
                    percentage_text,
                    info_message_font,
                    percentage_color,
                )
                text_x += measure_text_width(percentage_text, info_message_font)
                draw_text(
                    painter,
                    text_x,
                    first_line_y,
                    after,
                    info_message_font,
                    nb_info_message_text,
                )
            draw_text(
                painter,
                text_start_x,
                second_line_y,
                second_line,
                info_message_font,
                nb_info_message_text,
            )

        current_info_y += message_height
        if info_message_index < len(shown_info_messages) - 1:
            fill_rectangle(
                painter,
                0,
                current_info_y,
                img_width - 1,
                current_info_y + ROW_SEPARATOR - 1,
                nb_row_separator,
            )
            current_info_y += ROW_SEPARATOR

def draw_blind_message(painter, style, layout, blind_message):
    nb_text = style.text
    body_font = style.body_font
    body_height = style.body_height
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    evaluation_color = style.text_alpha(
        blind_evaluation_color(blind_message.evaluation)
    )
    text_x = CELL_PADDING_MAIN
    first_line_y = (
        layout.title_bar_bottom + (body_height - measure_text_height(body_font)) // 2
    )
    second_line_y = first_line_y + body_height
    third_line_y = first_line_y + body_height * 2

    draw_text(
        painter, text_x, first_line_y, blind_message.coordinates_text, body_font, nb_text
    )
    draw_text(
        painter,
        text_x + measure_text_width(blind_message.coordinates_text),
        first_line_y,
        blind_message.evaluation_text,
        body_font,
        evaluation_color,
    )
    draw_text(
        painter,
        text_x,
        second_line_y,
        blind_message.probability_text,
        body_font,
        evaluation_color,
    )
    draw_text(
        painter,
        text_x + measure_text_width(blind_message.probability_text),
        second_line_y,
        blind_message.chance_text,
        body_font,
        nb_text,
    )
    draw_text(
        painter,
        text_x,
        third_line_y,
        blind_message.improvement_text,
        body_font,
        nb_text,
    )


def draw_failed_message(painter, style, layout):
    body_font = style.body_font
    body_height = style.body_height
    measure_text_height = style.measure_text_height

    for line_index, line in enumerate(FAILED_MESSAGE_LINES):
        if not line:
            continue
        line_y = (
            layout.title_bar_bottom
            + line_index * body_height
            + (body_height - measure_text_height(body_font)) // 2
        )
        draw_text(painter, CELL_PADDING_MAIN, line_y, line, body_font, style.text)


def draw_eye_throws(
    painter,
    style,
    layout,
    eye_throw_rows_data,
    adj_count_per_eye_throw,
    show_adj_count,
    failed,
):
    img_width = layout.img_width
    num_throw_rows = layout.num_throw_rows
    column_widths = layout.eye_throw_column_widths
    header_font = style.header_font
    header_height = style.header_height
    eye_throw_font = style.eye_throw_font
    eye_throw_header_height = style.eye_throw_header_height
    eye_throw_body_height = style.eye_throw_body_height
    nb_text = style.text
    nb_eye_throw_text = style.eye_throw_text
    nb_header_bg = style.header_background
    nb_header_separator = style.header_separator
    nb_row_separator = style.row_separator
    text_alpha = style.text_alpha
    measure_text_width = style.measure_text_width
    measure_text_height = style.measure_text_height

    top_separator_y = layout.main_height
    fill_rectangle(
        painter,
        0,
        top_separator_y,
        img_width - 1,
        top_separator_y + HEADER_SEPARATOR - 1,
        nb_header_separator,
    )

    title_y = top_separator_y + HEADER_SEPARATOR
    fill_rectangle(
        painter, 0, title_y, img_width - 1, title_y + header_height - 1, nb_header_bg
    )
    title_text_y = title_y + (header_height - measure_text_height(header_font)) // 2
    draw_text(
        painter,
        CELL_PADDING_MAIN + 6,
        title_text_y,
        "Ender eye throws",
        header_font,
        nb_text,
    )

    column_header_y = title_y + header_height
    fill_rectangle(
        painter,
        0,
        column_header_y,
        img_width - 1,
        column_header_y + eye_throw_header_height - 1,
        nb_header_bg,
    )
    label_y = (
        column_header_y
        + (eye_throw_header_height - measure_text_height(eye_throw_font)) // 2
    )
    x = 0
    for column_index, column_label in enumerate(EYE_THROW_HEADERS):
        column_width = column_widths[column_index]
        label_width = measure_text_width(column_label, eye_throw_font)
        draw_text(
            painter,
            x + (column_width - label_width) // 2,
            label_y,
            column_label,
            eye_throw_font,
            nb_text,
        )
        x += column_width

    column_header_separator_y = column_header_y + eye_throw_header_height
    fill_rectangle(
        painter,
        0,
        column_header_separator_y,
        img_width - 1,
        column_header_separator_y + HEADER_SEPARATOR - 1,
        nb_header_separator,
    )

    for eye_throw_index in range(num_throw_rows):
        row_top_y = (
            column_header_separator_y
            + HEADER_SEPARATOR
            + eye_throw_index * (eye_throw_body_height + ROW_SEPARATOR)
        )
        if eye_throw_index < num_throw_rows - 1:
            fill_rectangle(
                painter,
                0,
                row_top_y + eye_throw_body_height,
                img_width - 1,
                row_top_y + eye_throw_body_height + ROW_SEPARATOR - 1,
                nb_row_separator,
            )
        if eye_throw_index >= len(eye_throw_rows_data):
            continue

        text_y = (
            row_top_y
            + (eye_throw_body_height - measure_text_height(eye_throw_font)) // 2
        )
        x = 0
        for column_index, cell in enumerate(eye_throw_rows_data[eye_throw_index]):
            column_width = column_widths[column_index]
            if failed and column_index == 3:
                x += column_width
                continue

            if (
                column_index == 2
                and show_adj_count
                and eye_throw_index in adj_count_per_eye_throw
            ):
                angle_text, count_text, increments = adj_count_per_eye_throw[
                    eye_throw_index
                ]
                if count_text:
                    count_color = text_alpha(
                        ADJ_COUNT_POSITIVE if increments >= 0 else ADJ_COUNT_NEGATIVE
                    )
                    angle_width = measure_text_width(angle_text, eye_throw_font)
                    full_width = angle_width + measure_text_width(
                        count_text, eye_throw_font
                    )
                    text_x = x + (column_width - full_width) // 2
                    draw_text(
                        painter,
                        text_x,
                        text_y,
                        angle_text,
                        eye_throw_font,
                        nb_eye_throw_text,
                    )
                    draw_text(
                        painter,
                        text_x + angle_width,
                        text_y,
                        count_text,
                        eye_throw_font,
                        count_color,
                    )
                else:
                    cell_width = measure_text_width(angle_text, eye_throw_font)
                    draw_text(
                        painter,
                        x + (column_width - cell_width) // 2,
                        text_y,
                        angle_text,
                        eye_throw_font,
                        nb_eye_throw_text,
                    )
            else:
                cell_width = measure_text_width(cell, eye_throw_font)
                draw_text(
                    painter,
                    x + (column_width - cell_width) // 2,
                    text_y,
                    cell,
                    eye_throw_font,
                    nb_eye_throw_text,
                )
            x += column_width


def render_default_overlay(
    api_state,
    font_size,
    negative_coords_enabled,
    negative_coords_rgb,
    overworld_coords_format,
    show_adj_count,
    blind_result=None,
    failed=False,
    boat_state=None,
    force_empty=False,
    user_font_path="",
    bg_opacity=1.0,
    text_opacity=1.0,
):
    style = OverlayStyle(font_size, user_font_path, bg_opacity, text_opacity)
    player_position = api_state.player_position
    show_angle = player_position.has_position_and_angle

    rows = build_prediction_rows(
        api_state.predictions, player_position, overworld_coords_format
    )
    hide_row_dividers = blind_result is not None or failed
    num_display_rows = max(len(rows), 5) if hide_row_dividers else len(rows)
    if not rows and not hide_row_dividers and not force_empty:
        return None
    if force_empty:
        num_display_rows = 5

    eye_throw_rows_data, adj_count_per_eye_throw = build_eye_throw_rows(
        api_state.eye_throws, show_adj_count
    )
    blind_message = (
        None if blind_result is None else blind_message_parts(blind_result)
    )
    shown_info_messages = [
        message
        for message in api_state.information_messages
        if message.type in INFO_MESSAGE_SPLIT_AFTER
    ]
    show_portal_warning = any(
        message.type == "PORTAL_LINKING" for message in api_state.information_messages
    )

    layout = measure_layout(
        style,
        rows,
        eye_throw_rows_data,
        blind_message,
        failed,
        force_empty,
        show_angle,
        overworld_coords_format,
        shown_info_messages,
        num_display_rows,
        hide_row_dividers,
    )

    img = create_blank_image(layout.img_width, layout.img_height, style.row_background)
    painter = QPainter(img)
    draw_title_bar(painter, style, layout, boat_state)
    if not hide_row_dividers:
        draw_table_header(painter, style, layout, show_angle)
    draw_prediction_rows(
        painter,
        style,
        layout,
        rows,
        show_angle,
        hide_row_dividers,
        show_portal_warning,
        negative_coords_enabled,
        negative_coords_rgb,
    )
    if shown_info_messages:
        draw_information_messages(painter, style, layout, shown_info_messages)
    if blind_message is not None:
        draw_blind_message(painter, style, layout, blind_message)
    elif failed:
        draw_failed_message(painter, style, layout)
    draw_eye_throws(
        painter,
        style,
        layout,
        eye_throw_rows_data,
        adj_count_per_eye_throw,
        show_adj_count,
        failed,
    )
    painter.end()
    return img

def generate_default_overlay():
    with status_lock:
        api_state = status.api_state
        now = time.time()

    result_type = api_state.result_type
    boat_state = api_state.boat_state
    boat_angle = api_state.boat_angle
    blind_enabled = api_state.is_blind_mode_enabled
    blind_result = api_state.blind_result

    customizations = get_customizations()
    font_size = customizations.font_size
    user_font_path = customizations.font_name
    show_boat_icon_setting = customizations.show_boat_icon
    show_blind_info_setting = customizations.show_blind_info
    negative_coords_enabled = customizations.negative_coords_color_enabled
    negative_coords_rgb = hex_to_rgb(customizations.negative_coords_color, (186, 102, 105))
    overworld_coords_format = customizations.overworld_coords_format
    show_adj_count = customizations.show_angle_adjustment_count
    auto_hide_window = customizations.auto_hide_window
    bg_opacity = customizations.background_opacity
    text_opacity = customizations.text_opacity

    def render(state, **options):
        return render_default_overlay(
            state,
            font_size,
            negative_coords_enabled,
            negative_coords_rgb,
            overworld_coords_format,
            show_adj_count,
            user_font_path=user_font_path,
            bg_opacity=bg_opacity,
            text_opacity=text_opacity,
            **options,
        )

    def show_empty_overlay_or_hide(state, displayed_boat_state):
        if auto_hide_window:
            schedule_overlay_update(clear_overlay_image)
        else:
            save_and_apply(
                render(state, boat_state=displayed_boat_state, force_empty=True)
            )

    with status_lock:
        overlay_timed_out = status.timers.overlay_timed_out

    if overlay_timed_out:
        show_empty_overlay_or_hide(EMPTY_API_STATE, boat_state or "NONE")
        return

    if not api_state.has_stronghold_response:
        show_empty_overlay_or_hide(EMPTY_API_STATE, "NONE")
        return

    if result_type == "BLIND" and blind_enabled and blind_result is not None:
        if not show_blind_info_setting:
            with status_lock:
                status.timers.blind_show_until = 0
                status.timers.blind_currently_showing = False
            schedule_overlay_update(clear_overlay_image)
            return

        with status_lock:
            current_blind_show_until = status.timers.blind_show_until
            blind_currently_showing = status.timers.blind_currently_showing

        if current_blind_show_until == -1:
            schedule_overlay_update(clear_overlay_image)
            return

        if not blind_currently_showing:
            with status_lock:
                if customizations.blind_info_hide_after_enabled:
                    status.timers.blind_show_until = now + customizations.blind_info_hide_after
                else:
                    status.timers.blind_show_until = float("inf")
                status.timers.blind_currently_showing = True
                current_blind_show_until = status.timers.blind_show_until

        if current_blind_show_until == float("inf") or now < current_blind_show_until:
            save_and_apply(render(api_state, blind_result=blind_result, boat_state=boat_state))
            return

        show_empty_overlay_or_hide(api_state, boat_state)
        return

    if result_type != "BLIND" or not blind_enabled or blind_result is None:
        with status_lock:
            if status.timers.blind_currently_showing:
                status.timers.blind_currently_showing = False
                status.timers.blind_show_until = 0

    if result_type == "FAILED":
        save_and_apply(render(api_state, failed=True, boat_state=boat_state))
        return

    if result_type == "NONE" and boat_state in ("VALID", "ERROR"):
        if not show_boat_icon_setting:
            schedule_overlay_update(clear_overlay_image)
            return

        with status_lock:
            now = time.time()
            show_until = status.timers.boat_show_until

        shows_boat_icon = now < show_until and (
            boat_state == "ERROR"
            or (boat_state == "VALID" and boat_angle is not None and boat_angle != 0)
        )
        if shows_boat_icon:
            save_and_apply(
                render(EMPTY_API_STATE, boat_state=boat_state, force_empty=True)
            )
        else:
            show_empty_overlay_or_hide(EMPTY_API_STATE, boat_state)
        return

    if result_type in ("TRIANGULATION", "BLIND") and api_state.predictions:
        save_and_apply(render(api_state, boat_state=boat_state))
        return

    show_empty_overlay_or_hide(api_state, boat_state)
