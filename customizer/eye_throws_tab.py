import tkinter as tk
from tkinter import ttk
from customizer.constants import (
    ANGLE_MODE_LABELS,
    COLUMN_LABELS,
    OVERWORLD_COORDS_LABELS,
)
from customizer.overlay_previews import (
    render_custom_eye_throws_preview,
    render_default_eye_throws_preview,
)
from customizer.preview_window import PreviewWindow
from customizer.widgets import (
    HideAfterRow,
    SubCheckboxRow,
    clear_combobox_selection,
    create_checkbox_row,
    create_combobox_row,
)

class EyeThrowsTab:
    def __init__(self, notebook, settings):
        self.settings = settings
        self.frame = tk.Frame(notebook)
        content = tk.Frame(self.frame)
        content.pack(padx=10, pady=10, fill="x")

        preview_row = tk.Frame(content)
        preview_row.pack(fill="x", pady=(0, 4))
        tk.Button(
            preview_row, text="Preview Default Overlay", command=self.open_default_preview
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            preview_row, text="Preview Custom Overlay", command=self.open_custom_preview
        ).pack(side="left")
        ttk.Separator(content, orient="horizontal").pack(fill="x", pady=(4, 10))

        self.shown_combobox = create_combobox_row(
            content, "Shown measurements", settings.shown_measurements,
            [1, 2, 3, 4, 5], 34, 5,
        )
        create_combobox_row(
            content, "Overworld coords format:", settings.overworld_coords,
            list(OVERWORLD_COORDS_LABELS.values()), 34, 12,
        )
        self.angle_mode_combobox = create_combobox_row(
            content, "Show angle", settings.angle_mode,
            list(ANGLE_MODE_LABELS.values()), 34, 34,
        )
        self.coords_by_dimension_checkbox = create_checkbox_row(
            content, "Show Overworld/Nether coords based on dimension",
            settings.coords_by_dimension,
        )
        create_checkbox_row(content, "Show green/red boat", settings.boat_icon)
        self.boat_hide_row = HideAfterRow(
            content,
            settings.boat_icon,
            settings.boat_hide_enabled,
            settings.boat_hide_seconds,
        )
        self.error_message_checkbox = create_checkbox_row(
            content, 'Show "Could not determine" error', settings.error_message
        )
        create_checkbox_row(
            content, "Show angle adjustment count", settings.angle_adjustment_count
        )
        self.raw_angle_row = SubCheckboxRow(
            content,
            "Show raw angle",
            settings.use_custom_overlay,
            settings.angle_adjustment_count,
            settings.raw_angle,
        )
        self.angle_error_checkbox = create_checkbox_row(
            content, "Show angle error", settings.angle_error
        )
        self.overlay_header_checkbox = create_checkbox_row(
            content,
            "Show headers for angle error and angle adjustment count",
            settings.overlay_header,
        )
        self.information_messages_checkbox = create_checkbox_row(
            content, "Show information messages", settings.information_messages
        )

        self.build_columns_section(content)

    def open_default_preview(self):
        PreviewWindow(
            "Default Overlay", self.settings.collect, render_default_eye_throws_preview
        )

    def open_custom_preview(self):
        PreviewWindow(
            "Custom overlay", self.settings.collect, render_custom_eye_throws_preview
        )

    def build_columns_section(self, parent):
        columns_frame = tk.LabelFrame(
            parent, text="Columns", font=("Helvetica", 12), bd=1, relief="solid", padx=6, pady=6
        )
        columns_frame.pack(fill="x", pady=(8, 0))
        self.columns_grid = tk.Frame(columns_frame)
        self.columns_grid.pack(fill="x")

    def move_column(self, index, direction):
        order = self.settings.column_order
        target_index = index + direction
        if 0 <= target_index < len(order):
            order[index], order[target_index] = order[target_index], order[index]
        self.rebuild_column_rows()

    def rebuild_column_rows(self):
        for widget in self.columns_grid.winfo_children():
            widget.destroy()
        custom_enabled = self.settings.use_custom_overlay.get()
        widget_state = "normal" if custom_enabled else "disabled"
        order = self.settings.column_order

        tk.Label(self.columns_grid, text="", width=20, anchor="w", pady=0).grid(
            row=0, column=0, padx=5, pady=0
        )
        for column, title in ((1, "Header"), (2, "Move left"), (3, "Move right")):
            tk.Label(self.columns_grid, text=title, width=10, anchor="center", pady=0).grid(
                row=0, column=column, padx=5, pady=0
            )

        for index, key in enumerate(order):
            row = index + 1
            tk.Checkbutton(
                self.columns_grid,
                text=COLUMN_LABELS.get(key, key),
                variable=self.settings.column_enabled[key],
                state=widget_state,
                anchor="w",
                width=18,
            ).grid(row=row, column=0, padx=5, pady=2, sticky="w")

            header_combobox = ttk.Combobox(
                self.columns_grid,
                textvariable=self.settings.column_headers[key],
                state="readonly" if custom_enabled else "disabled",
                width=10,
            )
            header_combobox["values"] = ["Nothing", "Text"]
            header_combobox.grid(row=row, column=1, padx=5, pady=2)
            header_combobox.bind("<<ComboboxSelected>>", clear_combobox_selection)

            tk.Button(
                self.columns_grid,
                text="Move left",
                width=10,
                command=lambda index=index: self.move_column(index, -1),
                state="normal" if (custom_enabled and index > 0) else "disabled",
            ).grid(row=row, column=2, padx=5, pady=2)
            tk.Button(
                self.columns_grid,
                text="Move right",
                width=10,
                command=lambda index=index: self.move_column(index, 1),
                state="normal" if (custom_enabled and index < len(order) - 1) else "disabled",
            ).grid(row=row, column=3, padx=5, pady=2)

    def update_states(self):
        custom_enabled = self.settings.use_custom_overlay.get()
        checkbox_state = "normal" if custom_enabled else "disabled"
        combobox_state = "readonly" if custom_enabled else "disabled"
        self.shown_combobox.config(state=combobox_state)
        self.angle_mode_combobox.config(state=combobox_state)
        self.coords_by_dimension_checkbox.config(state=checkbox_state)
        self.error_message_checkbox.config(state=checkbox_state)
        self.angle_error_checkbox.config(state=checkbox_state)
        self.overlay_header_checkbox.config(state=checkbox_state)
        self.information_messages_checkbox.config(state=checkbox_state)
        self.boat_hide_row.update()
        self.raw_angle_row.update()
        self.rebuild_column_rows()
