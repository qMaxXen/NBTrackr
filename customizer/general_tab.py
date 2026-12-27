import tkinter as tk
from tkinter import ttk
from customizer.text_outline_settings import open_text_outline_settings
from customizer.widgets import (
    clear_combobox_selection,
    create_checkbox_row,
    create_color_row,
    create_row,
    create_spinbox_row,
    pick_color,
)

class GeneralTab:
    def __init__(self, notebook, settings):
        self.settings = settings
        self.frame = tk.Frame(notebook)
        content = tk.Frame(self.frame)
        content.pack(padx=10, pady=10, fill="x")

        create_checkbox_row(content, "Use custom overlay", settings.use_custom_overlay)
        create_checkbox_row(
            content,
            "Automatically hide window when nothing to show",
            settings.auto_hide_window,
        )
        self.build_hide_after_row(content)
        self.build_font_row(content)
        create_spinbox_row(content, "Font size", settings.font_size, 8, 48)
        create_spinbox_row(
            content, "Background opacity", settings.background_opacity,
            0.0, 1.0, 0.1, "%.2f",
        )
        create_spinbox_row(
            content, "Text opacity", settings.text_opacity, 0.0, 1.0, 0.1, "%.2f"
        )
        self.background_entry, self.background_button = create_color_row(
            content, "Background color", settings.background_color
        )
        self.text_entry, self.text_button = create_color_row(
            content, "Text color", settings.text_color
        )
        self.build_outline_row(content)
        self.build_negative_coords_row(content)
        self.build_portal_row(content)

        settings.negative_coords_enabled.trace_add(
            "write", lambda *arguments: self.update_states()
        )
        settings.portal_color_enabled.trace_add(
            "write", lambda *arguments: self.update_states()
        )
        settings.overlay_hide_enabled.trace_add(
            "write", lambda *arguments: self.update_states()
        )

    def build_hide_after_row(self, parent):
        create_checkbox_row(
            parent, "Automatically hide window after a specified time", self.settings.overlay_hide_enabled
        )
        row = create_row(parent, (0, 5))
        tk.Label(row, text="    •", anchor="w").pack(side="left")
        self.overlay_hide_seconds_label = tk.Label(row, text="Hide after", anchor="w")
        self.overlay_hide_seconds_label.pack(side="left", padx=(4, 5))
        self.overlay_hide_spinbox = tk.Spinbox(
            row, from_=1, to=300, textvariable=self.settings.overlay_hide_seconds, width=5
        )
        self.overlay_hide_spinbox.pack(side="left", padx=5)
        tk.Label(row, text="seconds", anchor="w").pack(side="left")

    def build_font_row(self, parent):
        row = create_row(parent)
        tk.Label(row, text="Font", width=26, anchor="w").pack(side="left")
        self.font_dropdown = ttk.Combobox(
            row,
            textvariable=self.settings.font,
            state="readonly",
            values=list(self.settings.system_fonts.keys()),
        )
        self.font_dropdown.pack(side="left", fill="x", expand=True)
        self.font_dropdown.bind("<<ComboboxSelected>>", clear_combobox_selection)
        self.settings.font.trace_add("write", self.apply_font_to_dropdown)
        self.font_dropdown.after(100, self.apply_font_to_dropdown)

    def apply_font_to_dropdown(self, *arguments):
        try:
            self.font_dropdown.configure(font=(self.settings.font.get(), 10))
        except tk.TclError:
            self.font_dropdown.configure(font=("Helvetica", 10))

    def build_outline_row(self, parent):
        row = create_row(parent, (2, 5))
        tk.Label(row, text="Text outline", width=26, anchor="w").pack(side="left")
        self.outline_button = tk.Button(
            row,
            text="Customize",
            command=lambda: open_text_outline_settings(
                self.settings.text_outline_enabled,
                self.settings.text_outline_color,
                self.settings.text_outline_width,
            ),
        )
        self.outline_button.pack(side="left", padx=5)

    def build_negative_coords_row(self, parent):
        row = create_row(parent, (2, 5))
        tk.Checkbutton(
            row, variable=self.settings.negative_coords_enabled, relief="flat", bd=0
        ).pack(side="left")
        tk.Label(
            row, text="Display negative coords in a different color", anchor="w"
        ).pack(side="left", padx=(4, 0))
        self.negative_entry = tk.Entry(
            row, textvariable=self.settings.negative_coords_color, width=10
        )
        self.negative_entry.pack(side="left", padx=5)
        self.negative_button = tk.Button(
            row,
            text="Choose",
            command=lambda: pick_color(self.settings.negative_coords_color),
        )
        self.negative_button.pack(side="left")

    def build_portal_row(self, parent):
        row = create_row(parent, (2, 5))
        self.portal_checkbox = tk.Checkbutton(
            row, variable=self.settings.portal_color_enabled, relief="flat", bd=0
        )
        self.portal_checkbox.pack(side="left")
        self.portal_label = tk.Label(
            row,
            text="Display nether coords in a different color when portal link",
            anchor="w",
        )
        self.portal_label.pack(side="left", padx=(4, 0))
        self.portal_entry = tk.Entry(
            row, textvariable=self.settings.portal_color, width=10
        )
        self.portal_entry.pack(side="left", padx=5)
        self.portal_button = tk.Button(
            row,
            text="Choose",
            command=lambda: pick_color(self.settings.portal_color),
        )
        self.portal_button.pack(side="left")

    def update_states(self):
        custom_enabled = self.settings.use_custom_overlay.get()
        custom_state = "normal" if custom_enabled else "disabled"
        for widget in (
            self.background_entry,
            self.background_button,
            self.text_entry,
            self.text_button,
            self.outline_button,
        ):
            widget.config(state=custom_state)

        negative_state = (
            "normal" if self.settings.negative_coords_enabled.get() else "disabled"
        )
        self.negative_entry.config(state=negative_state)
        self.negative_button.config(state=negative_state)

        self.portal_checkbox.config(state=custom_state)
        self.portal_label.config(fg="#000000" if custom_enabled else "#777777")
        portal_enabled = self.settings.portal_color_enabled.get() and custom_enabled
        portal_state = "normal" if portal_enabled else "disabled"
        self.portal_entry.config(state=portal_state)
        self.portal_button.config(state=portal_state)
        hide_enabled = self.settings.overlay_hide_enabled.get()
        self.overlay_hide_spinbox.config(state="normal" if hide_enabled else "disabled")
        self.overlay_hide_seconds_label.config(fg="#000000" if hide_enabled else "#777777")
