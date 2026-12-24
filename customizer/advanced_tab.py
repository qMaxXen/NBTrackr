import tkinter as tk
from tkinter import ttk
from customizer.constants import HIDE_METHOD_LABELS
from customizer.widgets import clear_combobox_selection, create_checkbox_row, create_row

class AdvancedTab:
    def __init__(self, notebook, settings):
        self.frame = tk.Frame(notebook)
        content = tk.Frame(self.frame)
        content.pack(padx=10, pady=10, fill="x")

        create_checkbox_row(content, "Debug mode", settings.debug_mode)

        row = create_row(content)
        tk.Label(row, text="Window hide method", width=26, anchor="w").pack(side="left")
        combobox = ttk.Combobox(
            row, textvariable=settings.hide_method, state="readonly", width=28
        )
        combobox["values"] = list(HIDE_METHOD_LABELS.values())
        combobox.pack(side="left", padx=5)
        combobox.bind("<<ComboboxSelected>>", clear_combobox_selection)

        tk.Label(
            content,
            text="  Withdraw: fully hides the window. Use this unless the window steals focus whenever shown.\n"
            "  1x1 px corner / Move off-screen: keeps the window mapped to prevent it from\n"
            "  stealing focus on some DEs / WMs.",
            anchor="w",
            justify="left",
            fg="#666666",
            font=("Helvetica", 9, "italic"),
        ).pack(fill="x", pady=(0, 5))

    def update_states(self):
        pass
