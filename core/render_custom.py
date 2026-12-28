import logging
import os
import re
import time
from PySide6.QtGui import QPainter
from core.calculations import (
    adjustment_count_parts,
    angle_to_stronghold,
    blind_message_parts,
    nether_coordinates,
    overworld_coordinates,
)
from core.config import ASSETS_DIR, get_customizations
from core.fonts import load_overlay_font
from core.render_default import INFO_MESSAGE_SPLIT_AFTER, remove_html
from core.qt_render import (
    apply_image_opacity,
    draw_text,
    draw_text_outlined,
    load_icon,
    create_blank_image,
    text_height,
    text_width,
    font_metrics,
)
from core.state import status, status_lock
from core.window import (
    show_overlay_image,
    clear_overlay_image,
    schedule_overlay_update,
    show_blank_custom_overlay_or_hide,
    write_image_to_path,
)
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


def create_text_function(painter, customizations):
    outline_rgba = with_alpha(
        hex_to_rgb(customizations.text_outline_color, (0, 0, 0)),
        customizations.text_opacity,
    )

    def draw_custom_text(x, y, text, font, fill):
        if customizations.text_outline_enabled:
            draw_text_outlined(
                painter, x, y, text, font, fill, outline_rgba, customizations.text_outline_width
            )
        else:
            draw_text(painter, x, y, text, font, fill)

    return draw_custom_text

def wrap_text(text, font, max_width):
    lines = []
    current = ""
    for word in text.split(" "):
        test_line = f"{current} {word}" if current else word
        if current and text_width(test_line, font) > max_width:
            lines.append(current)
            current = word
        else:
            current = test_line
    if current:
        lines.append(current)
    return lines

def shorten_information_message(message):
    text = remove_html(message.message)

    if message.type == "MISMEASURE":
        return "Unusually large errors"

    if message.type == "PORTAL_LINKING":
        return "Portal linking risk"

    if message.type == "NEXT_THROW_DIRECTION":
        match = re.search(r"left (\d+) blocks, or right (\d+)", text)
        if match:
            left, right = match.groups()
            return f"<-\xa0{left} / ->\xa0{right} for ~95%"

    if message.type == "COMBINED_CERTAINTY":
        match = re.search(r"\((-?\d+), (-?\d+)\).*?(\d+(?:\.\d+)?%)", text)
        if match:
            x, z, percentage = match.groups()
            return f"{percentage} at nether coords ({x},\xa0{z})"

    return text

def append_information_messages(image, information_messages, customizations):
    if not customizations.show_information_messages:
        return image

    messages = [
        message
        for message in information_messages
        if message.type in INFO_MESSAGE_SPLIT_AFTER
    ]
    if not messages:
        return image

    font_size = max(8, int(customizations.font_size * 0.90))
    font = load_overlay_font(font_size, customizations.font_name)
    line_height = text_height(font)
    line_gap = 4
    padding = 10
    icon_size = int(line_height * 1.1)
    text_x = padding + icon_size + 8

    texts = [shorten_information_message(message) for message in messages]
    longest_piece = max(
        text_width(piece, font) for text in texts for piece in text.split(" ")
    )
    width = max(image.width(), text_x + longest_piece + padding)
    max_text_width = width - text_x - padding

    blocks = []
    for message, text in zip(messages, texts):
        lines = wrap_text(text, font, max_text_width)
        text_block_height = len(lines) * line_height + (len(lines) - 1) * line_gap
        block_height = max(text_block_height, icon_size) + 10
        blocks.append((message, lines, text_block_height, block_height))

    total_height = image.height() + sum(block[3] for block in blocks)

    background_rgba = with_alpha(
        hex_to_rgb(customizations.background_color, fallback=(255, 255, 255)),
        customizations.background_opacity,
    )
    text_rgb = hex_to_rgb(customizations.text_color, fallback=(0, 0, 0))
    text_rgba = with_alpha(text_rgb, customizations.text_opacity)

    result = create_blank_image(width, total_height, background_rgba)
    painter = QPainter(result)
    painter.setCompositionMode(QPainter.CompositionMode_Source)
    painter.drawImage(0, 0, image)
    draw_custom_text = create_text_function(painter, customizations)

    y = image.height()
    for message, lines, text_block_height, block_height in blocks:
        painter.setCompositionMode(QPainter.CompositionMode_SourceOver)

        line_y = y + (block_height - text_block_height) // 2

        icon_file = "info_icon.png" if message.severity == "INFO" else "warning_icon.png"
        icon = load_icon(os.path.join(ASSETS_DIR, icon_file), icon_size)
        if icon is not None:
            icon = apply_image_opacity(icon, customizations.text_opacity)
            metrics = font_metrics(font)
            letter = metrics.tightBoundingRect("H")
            first_line_center = line_y + metrics.ascent() + letter.top() + letter.height() / 2
            text_center = first_line_center + (text_block_height - line_height) / 2
            painter.drawImage(padding, round(text_center - icon_size / 2), icon)
        for line in lines:
            match = None
            if message.type == "COMBINED_CERTAINTY":
                match = re.search(r"\d+\.?\d*%", line)

            if match is None:
                draw_custom_text(text_x, line_y, line, font, text_rgba)
            else:
                before = line[: match.start()]
                percentage = match.group()
                after = line[match.end():]
                percentage_color = with_alpha(
                    certainty_color(float(percentage.rstrip("%"))),
                    customizations.text_opacity,
                )
                x = text_x
                draw_custom_text(x, line_y, before, font, text_rgba)
                x += text_width(before, font)
                draw_custom_text(x, line_y, percentage, font, percentage_color)
                x += text_width(percentage, font)
                draw_custom_text(x, line_y, after, font, text_rgba)
            line_y += line_height + line_gap

        y += block_height

    painter.end()
    return result

def render_custom_blind_image(blind_result, customizations):
    font = load_overlay_font(customizations.font_size, customizations.font_name)
    background_rgba = with_alpha(
        hex_to_rgb(customizations.background_color, fallback=(255, 255, 255)),
        customizations.background_opacity,
    )
    text_rgba = with_alpha(
        hex_to_rgb(customizations.text_color, fallback=(0, 0, 0)),
        customizations.text_opacity,
    )

    blind_message = blind_message_parts(blind_result)
    evaluation_color = with_alpha(
        blind_evaluation_color(blind_message.evaluation), customizations.text_opacity
    )

    blind_coords_width = text_width(blind_message.coordinates_text, font)
    evaluation_width = text_width(blind_message.evaluation_text, font)
    probability_width = text_width(blind_message.probability_text, font)
    blind_chance_width = text_width(blind_message.chance_text, font)
    improvement_direction_width = text_width(blind_message.improvement_text, font)
    max_width = max(
        blind_coords_width + evaluation_width,
        probability_width + blind_chance_width,
        improvement_direction_width,
    )

    line_height = text_height(font) + 6
    image_height = line_height * 3 + 20
    padding = 10

    image = create_blank_image(int(max_width + 2 * padding), image_height, background_rgba)
    painter = QPainter(image)
    draw_custom_text = create_text_function(painter, customizations)

    y = 10
    draw_custom_text(padding, y, blind_message.coordinates_text, font, text_rgba)
    draw_custom_text(
        padding + blind_coords_width, y, blind_message.evaluation_text, font, evaluation_color
    )
    y += line_height
    draw_custom_text(padding, y, blind_message.probability_text, font, evaluation_color)
    draw_custom_text(padding + probability_width, y, blind_message.chance_text, font, text_rgba)
    y += line_height
    draw_custom_text(padding, y, blind_message.improvement_text, font, text_rgba)
    painter.end()
    return image


def render_custom_eye_throws_image(api_state, customizations):
    font_name = customizations.font_name
    font_size = customizations.font_size
    text_opacity = customizations.text_opacity
    background_rgba = with_alpha(
        hex_to_rgb(customizations.background_color, fallback=(255, 255, 255)),
        customizations.background_opacity,
    )
    text_rgba = with_alpha(
        hex_to_rgb(customizations.text_color, fallback=(0, 0, 0)), text_opacity
    )
    show_adjustment_count = customizations.show_angle_adjustment_count
    show_raw_angle = customizations.show_raw_angle
    overworld_coords_format = customizations.overworld_coords_format
    negative_coords_enabled = customizations.negative_coords_color_enabled
    negative_coords_rgb = hex_to_rgb(
        customizations.negative_coords_color, fallback=(204, 110, 114)
    )
    portal_nether_color_enabled = customizations.portal_nether_color_enabled
    portal_nether_rgb = hex_to_rgb(customizations.portal_nether_color, fallback=(255, 165, 0))
    show_angle_error = customizations.show_angle_error
    angle_display_mode = customizations.angle_display_mode
    show_overlay_header = customizations.show_overlay_header
    show_coords_by_dimension = customizations.show_coords_based_on_dimension
    shown_measurements = customizations.shown_measurements
    column_order = customizations.text_order
    column_enabled = customizations.text_enabled
    column_header = customizations.text_header

    predictions = api_state.predictions
    eye_throws = api_state.eye_throws
    player_position = api_state.player_position
    in_nether = player_position.is_in_nether

    header_labels = {
        "distance": "Dist.",
        "certainty_percentage": "%",
        "angle": "Angle",
        "overworld_coords": "Chunk" if overworld_coords_format == "chunk" else "Location",
        "nether_coords": "Nether",
    }

    if show_coords_by_dimension and not in_nether:
        header_labels["nether_coords"] = header_labels["overworld_coords"]

    result_rows = []

    portal_link_per_prediction = []
    if portal_nether_color_enabled and eye_throws:
        first_eye_throw = eye_throws[0]
        player_nether_x = first_eye_throw.x_in_overworld / 8.0
        player_nether_z = first_eye_throw.z_in_overworld / 8.0
        for prediction in predictions[:shown_measurements]:
            stronghold_nether_x = prediction.chunk_x * 16 / 8.0 + 0.5
            stronghold_nether_z = prediction.chunk_z * 16 / 8.0 + 0.5
            distance = max(
                abs(player_nether_x - stronghold_nether_x),
                abs(player_nether_z - stronghold_nether_z),
            )
            portal_link_per_prediction.append(distance < 24)
    else:
        portal_link_per_prediction = [False] * shown_measurements

    for prediction_index, prediction in enumerate(predictions[:shown_measurements]):
        chunk_x, chunk_z = prediction.chunk_x, prediction.chunk_z
        certainty = prediction.certainty
        overworld_distance = prediction.overworld_distance

        cells = []
        for key in column_order:
            if not column_enabled.get(key, True):
                continue

            if key == "distance":
                overworld_or_nether_distance = overworld_distance / 8 if in_nether else overworld_distance
                cells.append(("distance", (str(int(overworld_or_nether_distance)), overworld_or_nether_distance)))

            elif key == "certainty_percentage":
                certainty_percentage = round(certainty * 100, 1)
                cells.append(("certainty", f"{certainty_percentage}%"))

            elif key == "angle" and player_position.has_position_and_angle:
                signed_direction, turn = angle_to_stronghold(chunk_x, chunk_z, player_position)
                show_angle = angle_display_mode in ("angle_and_change", "angle_only")
                show_change = angle_display_mode in ("angle_and_change", "change_only")
                if show_angle:
                    cells.append(("text", f"{signed_direction:.2f}"))
                if show_change:
                    arrow = "->" if turn > 0 else "<-"
                    cells.append(("angle_change", (arrow, f"{abs(turn):.1f}")))

            elif key == "overworld_coords":
                overworld_x, overworld_z = overworld_coordinates(
                    chunk_x, chunk_z, overworld_coords_format
                )
                if show_coords_by_dimension and in_nether:
                    if overworld_coords_format == "chunk":
                        overworld_x, overworld_z = chunk_x // 8, chunk_z // 8
                    else:
                        overworld_x, overworld_z = round(overworld_x / 8), round(overworld_z / 8)
                cells.append(("coords", (overworld_x, overworld_z)))

            elif key == "nether_coords":
                if show_coords_by_dimension and not in_nether:
                    nether_x, nether_z = overworld_coordinates(chunk_x, chunk_z, overworld_coords_format)
                else:
                    nether_x, nether_z = nether_coordinates(chunk_x, chunk_z)
                cells.append(("nether_coords_val", (nether_x, nether_z)))

        if cells:
            portal_linked = (
                portal_link_per_prediction[prediction_index]
                if prediction_index < len(portal_link_per_prediction)
                else False
            )
            result_rows.append((cells, portal_linked))

    adjustment_count_rows = []
    angle_error_rows = []
    for eye_throw in eye_throws:
        if show_adjustment_count:
            adjustment_count_rows.append(adjustment_count_parts(eye_throw, show_raw_angle))
        if show_angle_error and eye_throw.error is not None:
            angle_error_rows.append((f"{eye_throw.error:.4f}",))

    if not result_rows:
        return None

    font = load_overlay_font(font_size, font_name)
    line_height = text_height(font) + 6

    has_header = any(
        column_header.get(key, "Text") == "Text"
        for key in column_order
        if column_enabled.get(key, True)
    )
    header_height = line_height if has_header else 0

    eye_throw_row_count = max(len(adjustment_count_rows), len(angle_error_rows))
    small_font_size = max(8, int(font_size * 0.90))
    eye_throw_font = load_overlay_font(small_font_size, font_name)
    eye_throw_line_height = text_height(eye_throw_font) + 4

    overlay_header_height = (
        eye_throw_line_height if (show_overlay_header and eye_throw_row_count > 0) else 0
    )
    bottom_extra_height = (
        (overlay_header_height + (eye_throw_line_height - 2) * eye_throw_row_count + 4)
        if eye_throw_row_count > 0
        else 0
    )
    image_height = header_height + line_height * len(result_rows) + 10 + bottom_extra_height

    def cell_display_width(kind, value):
        if kind == "distance":
            text = value[0] if isinstance(value, tuple) else str(value)
        elif kind in ("coords", "nether_coords_val"):
            x_value, z_value = value
            parts = ["(", str(x_value), ", ", str(z_value), ")"]
            return sum(text_width(part, font) for part in parts) + 14
        elif kind == "angle_change":
            arrow, number = value
            return text_width(f"({arrow} {number})", font) + 14
        else:
            text = str(value)
        return text_width(text, font) + 14

    column_widths = []
    for cells, portal_linked in result_rows:
        for column_index, cell in enumerate(cells):
            cell_width = cell_display_width(cell[0], cell[1])
            if column_index >= len(column_widths):
                column_widths.append(cell_width)
            else:
                column_widths[column_index] = max(column_widths[column_index], cell_width)

    required_width = 10 + sum(column_widths) + 10
    image = create_blank_image(int(required_width + 10), image_height, background_rgba)
    painter = QPainter(image)
    draw_custom_text = create_text_function(painter, customizations)

    column_left_xs = []
    next_column_left_x = 10
    for cell_width in column_widths:
        column_left_xs.append(next_column_left_x)
        next_column_left_x += cell_width

    if has_header:
        visible_keys = [key for key in column_order if column_enabled.get(key, True)]
        column_indexes_by_key = {}
        next_column_index = 0
        for key in visible_keys:
            if key == "angle":
                column_indexes = []
                if angle_display_mode in ("angle_and_change", "angle_only"):
                    column_indexes.append(next_column_index)
                    next_column_index += 1
                if angle_display_mode in ("angle_and_change", "change_only"):
                    column_indexes.append(next_column_index)
                    next_column_index += 1
                column_indexes_by_key[key] = column_indexes
            else:
                column_indexes_by_key[key] = [next_column_index]
                next_column_index += 1
        for key in visible_keys:
            if column_header.get(key, "Text") != "Text":
                continue
            column_indexes = column_indexes_by_key.get(key, [])
            if not column_indexes:
                continue
            first_column = column_indexes[0]
            last_column = column_indexes[-1]
            if first_column >= len(column_left_xs) or last_column >= len(column_widths):
                continue
            header_text = header_labels.get(key, "")
            if not header_text:
                continue
            header_text_width = text_width(header_text, font)
            if key == "angle" and angle_display_mode == "angle_and_change":
                change_column = column_indexes[-1]
                header_left_x = (
                    column_left_xs[change_column]
                    + (column_widths[change_column] - header_text_width) // 2
                )
            else:
                span_start = column_left_xs[first_column]
                span_end = column_left_xs[last_column] + column_widths[last_column]
                header_left_x = span_start + (span_end - span_start - header_text_width) // 2
            draw_custom_text(header_left_x, 5, header_text, font, text_rgba)

    def centered_x(text, column_left_x, column_width):
        return column_left_x + (column_width - text_width(text, font)) // 2

    for row, (cells, portal_linked) in enumerate(result_rows):
        y = 5 + header_height + row * line_height

        for column_index, cell in enumerate(cells):
            cell_kind = cell[0]
            cell_value = cell[1]
            column_left_x = column_left_xs[column_index] if column_index < len(column_left_xs) else 10
            column_width = column_widths[column_index] if column_index < len(column_widths) else 0

            if cell_kind == "certainty":
                text = cell_value
                try:
                    color = with_alpha(
                        certainty_color(float(text.rstrip("%"))), text_opacity
                    )
                except Exception:
                    logger.exception("Failed to parse certainty percentage for color: %r", text)
                    color = text_rgba
                draw_custom_text(centered_x(text, column_left_x, column_width), y, text, font, color)

            elif cell_kind == "angle_change":
                arrow, turn_text = cell_value
                color = with_alpha(gradient_color(float(turn_text)), text_opacity)
                change_text = f"({arrow} {turn_text})"
                draw_custom_text(centered_x(change_text, column_left_x, column_width), y, change_text, font, color)

            elif cell_kind == "distance":
                text = cell_value[0] if isinstance(cell_value, tuple) else str(cell_value)
                draw_custom_text(centered_x(text, column_left_x, column_width), y, text, font, text_rgba)

            elif cell_kind == "coords":
                x_coordinate, z_coordinate = cell_value
                x_color = (
                    with_alpha(negative_coords_rgb, text_opacity)
                    if negative_coords_enabled and x_coordinate < 0
                    else text_rgba
                )
                z_color = (
                    with_alpha(negative_coords_rgb, text_opacity)
                    if negative_coords_enabled and z_coordinate < 0
                    else text_rgba
                )
                coordinate_text_parts = [
                    ("(", text_rgba),
                    (str(x_coordinate), x_color),
                    (", ", text_rgba),
                    (str(z_coordinate), z_color),
                    (")", text_rgba),
                ]
                coordinate_total_width = sum(
                    text_width(part, font) for part, color in coordinate_text_parts
                )
                text_x = column_left_x + (column_width - coordinate_total_width) // 2
                for part_text, part_color in coordinate_text_parts:
                    draw_custom_text(text_x, y, part_text, font, part_color)
                    text_x += text_width(part_text, font)

            elif cell_kind == "nether_coords_val":
                x_coordinate, z_coordinate = cell_value
                is_portal_linked = portal_nether_color_enabled and portal_linked
                portal_color = with_alpha(portal_nether_rgb, text_opacity)
                negative_color = with_alpha(negative_coords_rgb, text_opacity)
                punctuation_color = portal_color if is_portal_linked else text_rgba
                if is_portal_linked:
                    x_color = portal_color
                    z_color = portal_color
                else:
                    x_color = (
                        negative_color
                        if negative_coords_enabled and x_coordinate < 0
                        else text_rgba
                    )
                    z_color = (
                        negative_color
                        if negative_coords_enabled and z_coordinate < 0
                        else text_rgba
                    )
                nether_text_parts = [
                    ("(", punctuation_color),
                    (str(x_coordinate), x_color),
                    (", ", punctuation_color),
                    (str(z_coordinate), z_color),
                    (")", punctuation_color),
                ]
                nether_total_width = sum(
                    text_width(part, font) for part, color in nether_text_parts
                )
                text_x = column_left_x + (column_width - nether_total_width) // 2
                for part_text, part_color in nether_text_parts:
                    draw_custom_text(text_x, y, part_text, font, part_color)
                    text_x += text_width(part_text, font)

            else:
                text = str(cell_value)
                draw_custom_text(
                    centered_x(text, column_left_x, column_width), y, text, font, text_rgba
                )

    last_row_left_x = None
    last_row_right_x = None
    cells, portal_linked = result_rows[-1]
    for column_index, cell in enumerate(cells):
        cell_kind, cell_value = cell[0], cell[1]
        if column_index >= len(column_left_xs) or column_index >= len(column_widths):
            continue
        column_left_x = column_left_xs[column_index]
        column_width = column_widths[column_index]
        if cell_kind == "distance":
            text = cell_value[0] if isinstance(cell_value, tuple) else str(cell_value)
            measured_width = text_width(text, font)
        elif cell_kind in ("coords", "nether_coords_val"):
            x_coordinate, z_coordinate = cell_value
            measured_width = text_width(f"({x_coordinate}, {z_coordinate})", font)
        elif cell_kind == "angle_change":
            arrow, number = cell_value
            measured_width = text_width(arrow, font) + 4 + text_width(number, font)
        else:
            measured_width = text_width(str(cell_value), font)
        text_left_x = column_left_x + (column_width - measured_width) // 2
        text_right_x = text_left_x + measured_width
        last_row_left_x = text_left_x if last_row_left_x is None else min(last_row_left_x, text_left_x)
        last_row_right_x = text_right_x if last_row_right_x is None else max(last_row_right_x, text_right_x)
    if last_row_left_x is None:
        last_row_left_x = 10
    if last_row_right_x is None:
        last_row_right_x = 10

    if eye_throw_row_count > 0:
        eye_throw_top_y = header_height + line_height * len(result_rows) + 10
        first_error_x = first_error_width = first_angle_x = first_angle_width = None

        for eye_throw_index in range(eye_throw_row_count):
            text_y = (
                eye_throw_top_y
                + overlay_header_height
                + eye_throw_index * (eye_throw_line_height - 2)
                - 2
            )
            if eye_throw_index < len(adjustment_count_rows):
                angle_text, count_text, increments = adjustment_count_rows[eye_throw_index]
                angle_text_width = text_width(angle_text, eye_throw_font)
                count_text_width = text_width(count_text, eye_throw_font) if count_text else 0
                text_total_width = angle_text_width + count_text_width
                if eye_throw_index == 0:
                    first_angle_width = text_total_width
                    if not show_raw_angle:
                        first_angle_width = max(
                            text_total_width, text_width("Angle", eye_throw_font)
                        )
                    first_angle_x = last_row_right_x - first_angle_width
                angle_x = first_angle_x + (first_angle_width - text_total_width) // 2
                draw_custom_text(angle_x, text_y, angle_text, eye_throw_font, text_rgba)
                if count_text:
                    base_color = (
                        ADJ_COUNT_POSITIVE
                        if (increments is None or increments >= 0)
                        else ADJ_COUNT_NEGATIVE
                    )
                    draw_custom_text(
                        angle_x + angle_text_width,
                        text_y,
                        count_text,
                        eye_throw_font,
                        with_alpha(base_color, text_opacity),
                    )
            if eye_throw_index < len(angle_error_rows):
                error_text = angle_error_rows[eye_throw_index][0]
                error_text_width = text_width(error_text, eye_throw_font)
                error_x = (
                    last_row_left_x
                    if eye_throw_index == 0
                    else first_error_x + (first_error_width - error_text_width) // 2
                )
                if eye_throw_index == 0:
                    first_error_x = error_x
                    first_error_width = error_text_width
                draw_custom_text(error_x, text_y, error_text, eye_throw_font, text_rgba)

        if show_overlay_header:
            eye_throw_header_y = eye_throw_top_y - 2
            if angle_error_rows and first_error_x is not None:
                error_label_width = text_width("Error", eye_throw_font)
                draw_custom_text(
                    first_error_x + (first_error_width - error_label_width) // 2,
                    eye_throw_header_y,
                    "Error",
                    eye_throw_font,
                    text_rgba,
                )
            if adjustment_count_rows and first_angle_x is not None:
                angle_label_width = text_width("Angle", eye_throw_font)
                draw_custom_text(
                    first_angle_x + (first_angle_width - angle_label_width) // 2,
                    eye_throw_header_y,
                    "Angle",
                    eye_throw_font,
                    text_rgba,
                )

    painter.end()
    return append_information_messages(
        image, api_state.information_messages, customizations
    )

def generate_custom_overlay():
    customizations = get_customizations()

    font_name = customizations.font_name
    font_size = customizations.font_size
    text_opacity = customizations.text_opacity
    background_rgba = with_alpha(
        hex_to_rgb(customizations.background_color, fallback=(255, 255, 255)),
        customizations.background_opacity,
    )
    text_rgba = with_alpha(
        hex_to_rgb(customizations.text_color, fallback=(0, 0, 0)), text_opacity
    )
    show_boat_icon = customizations.show_boat_icon
    show_error_message = customizations.show_error_message
    show_blind_info = customizations.show_blind_info

    with status_lock:
        api_state = status.api_state
        overlay_timed_out = status.timers.overlay_timed_out

    if overlay_timed_out:
        show_blank_custom_overlay_or_hide(customizations)
        return

    if not api_state.has_stronghold_response:
        schedule_overlay_update(clear_overlay_image)
        return

    boat_state = api_state.boat_state
    boat_angle = api_state.boat_angle
    result_type = api_state.result_type
    blind_enabled = api_state.is_blind_mode_enabled
    blind_result = api_state.blind_result

    now = time.time()

    with status_lock:
        blind_was_showing = status.timers.blind_currently_showing

    should_show_blind = (
        show_blind_info
        and blind_enabled
        and blind_result is not None
        and result_type in ("NONE", "BLIND")
    )

    if blind_was_showing:
        should_hide = (
            not show_blind_info
            or not blind_enabled
            or blind_result is None
            or result_type not in ("NONE", "BLIND")
        )
        if should_hide:
            logger.debug("[Render] Hiding blind info")
            with status_lock:
                status.timers.blind_currently_showing = False

    if should_show_blind:
        with status_lock:
            blind_show_until = status.timers.blind_show_until

        if now < blind_show_until:
            image = render_custom_blind_image(blind_result, customizations)
            schedule_overlay_update(lambda shown=image: show_overlay_image(shown))
            write_image_to_path(image)
            logger.debug("[Render] Saved blind overlay image (expires: %.2f)", blind_show_until)

            with status_lock:
                status.timers.blind_currently_showing = True
            return

    if show_error_message and result_type == "FAILED":
        text = "Could not determine the stronghold chunk."
        font = load_overlay_font(font_size, font_name)
        padding = 10
        image = create_blank_image(
            text_width(text, font) + 2 * padding,
            text_height(font) + 2 * padding,
            background_rgba,
        )
        painter = QPainter(image)
        draw_custom_text = create_text_function(painter, customizations)
        draw_custom_text(padding, padding, text, font, text_rgba)
        painter.end()
        schedule_overlay_update(lambda shown=image: show_overlay_image(shown))
        write_image_to_path(image)
        return

    with status_lock:
        last_shown = status.timers.boat_last_shown_state
        show_until = status.timers.boat_show_until

    if show_boat_icon and result_type == "NONE":
        if boat_state == "VALID" and boat_angle == 0:
            show_blank_custom_overlay_or_hide(customizations)
            return

        if boat_state == last_shown and now < show_until:
            icon_file = "boat_green_icon.png" if boat_state == "VALID" else "boat_red_icon.png"
            icon_path = os.path.join(ASSETS_DIR, icon_file)
            try:
                icon = load_icon(icon_path, 64)
                if icon is not None:
                    icon = apply_image_opacity(icon, text_opacity)
            except Exception:
                logger.exception("[Render] Failed to load icon")
            else:
                if icon is not None:
                    schedule_overlay_update(lambda shown=icon: show_overlay_image(shown, 64, 64))
                    write_image_to_path(icon)
                else:
                    logger.error("[Render] Failed to load boat icon: %s", icon_path)
        else:
            show_blank_custom_overlay_or_hide(customizations)
        return

    image = render_custom_eye_throws_image(api_state, customizations)
    if image is None:
        show_blank_custom_overlay_or_hide(customizations)
        return

    schedule_overlay_update(lambda shown=image: show_overlay_image(shown))
    write_image_to_path(image)
