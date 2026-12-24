import tkinter as tk
from tkinter import ttk
from customizer.overlay_previews import (
    render_custom_blind_preview,
    render_default_blind_preview,
)
from customizer.preview_window import PreviewWindow
from customizer.widgets import HideAfterRow, create_checkbox_row

class BlindCoordsTab:
    def __init__(self, notebook, settings):
        self.settings = settings
        self.frame = tk.Frame(notebook)
        content = tk.Frame(self.frame)
        content.pack(padx=10, pady=10, fill="x")

        preview_row = tk.Frame(content)
        preview_row.pack(anchor="w", pady=(0, 10))
        tk.Button(
            preview_row,
            text="Preview Blind Coords Overlay (default)",
            command=self.open_default_preview,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            preview_row,
            text="Preview Blind Coords Overlay (custom)",
            command=self.open_custom_preview,
        ).pack(side="left")
        ttk.Separator(content, orient="horizontal").pack(fill="x", pady=(0, 10))

        create_checkbox_row(content, "Show blind information", settings.blind_info)
        self.hide_after_row = HideAfterRow(
            content,
            settings.blind_info,
            settings.blind_hide_enabled,
            settings.blind_hide_seconds,
        )

    def open_default_preview(self):
        PreviewWindow(
            "Default blind coords overlay", self.settings.collect, render_default_blind_preview
        )

    def open_custom_preview(self):
        PreviewWindow(
            "Custom blind coords overlay", self.settings.collect, render_custom_blind_preview
        )

    def update_states(self):
        self.hide_after_row.update()
