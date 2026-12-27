import tkinter as tk

from customizer.constants import (
    ANGLE_MODE_LABELS,
    BUNDLED_FONT_LABEL,
    BUNDLED_FONT_PATH,
    HIDE_METHOD_LABELS,
    OVERWORLD_COORDS_LABELS,
    key_for_label,
)
from shared.default_customizations import DEFAULT_CUSTOMIZATIONS

class CustomizerSettings:
    def __init__(self, customizations, system_fonts):
        self.system_fonts = system_fonts

        self.use_custom_overlay = tk.BooleanVar()
        self.auto_hide_window = tk.BooleanVar()
        self.font = tk.StringVar()
        self.font_size = tk.IntVar()
        self.background_opacity = tk.DoubleVar()
        self.text_opacity = tk.DoubleVar()
        self.background_color = tk.StringVar()
        self.text_color = tk.StringVar()
        self.text_outline_enabled = tk.BooleanVar()
        self.text_outline_color = tk.StringVar()
        self.text_outline_width = tk.IntVar()
        self.negative_coords_enabled = tk.BooleanVar()
        self.negative_coords_color = tk.StringVar()
        self.portal_color_enabled = tk.BooleanVar()
        self.portal_color = tk.StringVar()

        self.shown_measurements = tk.IntVar()
        self.overworld_coords = tk.StringVar()
        self.angle_mode = tk.StringVar()
        self.coords_by_dimension = tk.BooleanVar()
        self.boat_icon = tk.BooleanVar()
        self.boat_hide_enabled = tk.BooleanVar()
        self.boat_hide_seconds = tk.IntVar()
        self.error_message = tk.BooleanVar()
        self.information_messages = tk.BooleanVar()
        self.angle_adjustment_count = tk.BooleanVar()
        self.raw_angle = tk.BooleanVar()
        self.angle_error = tk.BooleanVar()
        self.overlay_header = tk.BooleanVar()
        self.column_order = []
        self.column_enabled = {key: tk.BooleanVar() for key in DEFAULT_CUSTOMIZATIONS["text_order"]}
        self.column_headers = {key: tk.StringVar() for key in DEFAULT_CUSTOMIZATIONS["text_order"]}
        self.blind_info = tk.BooleanVar()
        self.blind_hide_enabled = tk.BooleanVar()
        self.blind_hide_seconds = tk.IntVar()
        self.overlay_hide_enabled = tk.BooleanVar()
        self.overlay_hide_seconds = tk.IntVar()
        self.debug_mode = tk.BooleanVar()
        self.hide_method = tk.StringVar()

        self.load(customizations)

    def load(self, customizations):
        self.use_custom_overlay.set(customizations["use_custom_pinned_image"])
        self.auto_hide_window.set(customizations["auto_hide_window"])
        self.font.set(next((label for label, path in self.system_fonts.items() if path == customizations["font_name"]), BUNDLED_FONT_LABEL))
        self.font_size.set(customizations["font_size"])
        self.background_opacity.set(customizations["background_opacity"])
        self.text_opacity.set(customizations["text_opacity"])
        self.background_color.set(customizations["background_color"])
        self.text_color.set(customizations["text_color"])
        self.text_outline_enabled.set(customizations["text_outline_enabled"])
        self.text_outline_color.set(customizations["text_outline_color"])
        self.text_outline_width.set(customizations["text_outline_width"])
        self.negative_coords_enabled.set(customizations["negative_coords_color_enabled"])
        self.negative_coords_color.set(customizations["negative_coords_color"])
        self.portal_color_enabled.set(customizations["portal_nether_color_enabled"])
        self.portal_color.set(customizations["portal_nether_color"])

        self.shown_measurements.set(customizations["shown_measurements"])
        self.overworld_coords.set(
            OVERWORLD_COORDS_LABELS.get(customizations["overworld_coords_format"], "(4, 4)")
        )
        self.angle_mode.set(
            ANGLE_MODE_LABELS.get(
                customizations["angle_display_mode"], ANGLE_MODE_LABELS["angle_and_change"]
            )
        )
        self.coords_by_dimension.set(customizations["show_coords_based_on_dimension"])
        self.boat_icon.set(customizations["show_boat_icon"])
        self.boat_hide_enabled.set(customizations["boat_info_hide_after_enabled"])
        self.boat_hide_seconds.set(int(customizations["boat_info_hide_after"]))
        self.error_message.set(customizations["show_error_message"])
        self.information_messages.set(customizations["show_information_messages"])
        self.angle_adjustment_count.set(customizations["show_angle_adjustment_count"])
        self.raw_angle.set(customizations["show_raw_angle"])
        self.angle_error.set(customizations["show_angle_error"])
        self.overlay_header.set(customizations["show_overlay_header"])

        self.column_order[:] = list(customizations["text_order"])
        for key, variable in self.column_enabled.items():
            variable.set(customizations["text_enabled"].get(key, True))
        for key, variable in self.column_headers.items():
            variable.set(customizations["text_header"].get(key, "Text"))

        self.blind_info.set(customizations["show_blind_info"])
        self.blind_hide_enabled.set(customizations["blind_info_hide_after_enabled"])
        self.blind_hide_seconds.set(int(customizations["blind_info_hide_after"]))
        self.overlay_hide_enabled.set(customizations["overlay_hide_after_enabled"])
        self.overlay_hide_seconds.set(int(customizations["overlay_hide_after"]))
        self.debug_mode.set(customizations["debug_mode"])
        self.hide_method.set(HIDE_METHOD_LABELS.get(customizations["hide_method"], HIDE_METHOD_LABELS["withdraw"]))

    def collect(self):
        return {
            "use_custom_pinned_image": self.use_custom_overlay.get(),
            "shown_measurements": self.shown_measurements.get(),
            "overworld_coords_format": key_for_label(OVERWORLD_COORDS_LABELS, self.overworld_coords.get()),
            "angle_display_mode": key_for_label(ANGLE_MODE_LABELS, self.angle_mode.get()),
            "show_angle_adjustment_count": self.angle_adjustment_count.get(),
            "show_raw_angle": self.raw_angle.get(),
            "show_angle_error": self.angle_error.get(),
            "show_overlay_header": self.overlay_header.get(),
            "show_coords_based_on_dimension": self.coords_by_dimension.get(),
            "show_boat_icon": self.boat_icon.get(),
            "show_error_message": self.error_message.get(),
            "show_information_messages": self.information_messages.get(),
            "boat_info_hide_after": self.boat_hide_seconds.get(),
            "boat_info_hide_after_enabled": self.boat_hide_enabled.get(),
            "show_blind_info": self.blind_info.get(),
            "blind_info_hide_after": self.blind_hide_seconds.get(),
            "blind_info_hide_after_enabled": self.blind_hide_enabled.get(),
            "overlay_hide_after": self.overlay_hide_seconds.get(),
            "overlay_hide_after_enabled": self.overlay_hide_enabled.get(),
            "font_name": self.system_fonts.get(self.font.get(), BUNDLED_FONT_PATH),
            "font_size": self.font_size.get(),
            "background_color": self.background_color.get().strip(),
            "text_color": self.text_color.get().strip(),
            "text_outline_enabled": self.text_outline_enabled.get(),
            "text_outline_color": self.text_outline_color.get().strip(),
            "text_outline_width": self.text_outline_width.get(),
            "negative_coords_color_enabled": self.negative_coords_enabled.get(),
            "negative_coords_color": self.negative_coords_color.get().strip(),
            "portal_nether_color_enabled": self.portal_color_enabled.get(),
            "portal_nether_color": self.portal_color.get().strip(),
            "text_order": list(self.column_order),
            "text_enabled": {key: variable.get() for key, variable in self.column_enabled.items()},
            "text_header": {key: variable.get() for key, variable in self.column_headers.items()},
            "debug_mode": self.debug_mode.get(),
            "auto_hide_window": self.auto_hide_window.get(),
            "hide_method": key_for_label(HIDE_METHOD_LABELS, self.hide_method.get()),
            "background_opacity": round(self.background_opacity.get(), 2),
            "text_opacity": round(self.text_opacity.get(), 2),
        }
