import tkinter as tk
from tkinter import colorchooser, ttk
from shared.colors import is_valid_hex_color

def pick_color(variable):
    current = variable.get()
    color = colorchooser.askcolor(initialcolor=current if is_valid_hex_color(current) else "#FFFFFF")[1]
    if color:
        variable.set(color.upper())

def create_row(parent, vertical_padding=(5, 5)):
    row = tk.Frame(parent)
    row.pack(fill="x", pady=vertical_padding)
    return row

def clear_combobox_selection(event):
    event.widget.selection_clear()

def create_checkbox_row(parent, text, variable):
    row = create_row(parent)
    tk.Label(row, text=text, anchor="w").pack(side="left")
    checkbox = tk.Checkbutton(row, variable=variable)
    checkbox.pack(side="left", padx=5)
    return checkbox

def create_combobox_row(parent, text, variable, values, label_width, combobox_width):
    row = create_row(parent)
    tk.Label(row, text=text, width=label_width, anchor="w").pack(side="left")
    combobox = ttk.Combobox(row, textvariable=variable, state="readonly", width=combobox_width)
    combobox["values"] = values
    combobox.pack(side="left", padx=5)
    combobox.bind("<<ComboboxSelected>>", clear_combobox_selection)
    return combobox

def create_spinbox_row(parent, text, variable, minimum, maximum, increment=1, number_format=None):
    row = create_row(parent)
    tk.Label(row, text=text, width=26, anchor="w").pack(side="left")
    options = {}
    if number_format is not None:
        options["format"] = number_format
    spinbox = tk.Spinbox(
        row,
        from_=minimum,
        to=maximum,
        increment=increment,
        textvariable=variable,
        width=8,
        **options,
    )
    spinbox.pack(side="left", padx=5)
    return spinbox

def create_color_row(parent, text, variable):
    row = create_row(parent)
    tk.Label(row, text=text, width=26, anchor="w").pack(side="left")
    entry = tk.Entry(row, textvariable=variable, width=10)
    entry.pack(side="left", padx=5)
    button = tk.Button(row, text="Choose", command=lambda: pick_color(variable))
    button.pack(side="left")
    return entry, button

class HideAfterRow:
    def __init__(self, parent, parent_variable, enabled_variable, seconds_variable):
        self.parent = parent_variable
        self.enabled = enabled_variable

        row = tk.Frame(parent)
        row.pack(fill="x", pady=(0, 5))
        tk.Label(row, text="    •", anchor="w").pack(side="left")
        self.checkbox = tk.Checkbutton(row, variable=enabled_variable)
        self.checkbox.pack(side="left")
        self.label = tk.Label(row, text="Hide after", anchor="w")
        self.label.pack(side="left", padx=(4, 5))
        self.spinbox = tk.Spinbox(row, from_=1, to=300, textvariable=seconds_variable, width=5)
        self.spinbox.pack(side="left", padx=5)
        self.seconds_label = tk.Label(row, text="seconds", anchor="w")
        self.seconds_label.pack(side="left")

        parent_variable.trace_add("write", self.update)
        enabled_variable.trace_add("write", self.update)

    def update(self, *arguments):
        parent_enabled = self.parent.get()
        self.checkbox.config(state="normal" if parent_enabled else "disabled")
        row_enabled = parent_enabled and self.enabled.get()
        row_color = "#000000" if row_enabled else "#777777"
        self.spinbox.config(state="normal" if row_enabled else "disabled")
        self.label.config(fg=row_color)
        self.seconds_label.config(fg=row_color)

class SubCheckboxRow:
    def __init__(self, parent, text, custom_variable, parent_variable, variable):
        self.custom = custom_variable
        self.parent = parent_variable

        row = tk.Frame(parent)
        row.pack(fill="x", pady=(0, 5))
        tk.Label(row, text="    •", anchor="w").pack(side="left")
        self.checkbox = tk.Checkbutton(row, variable=variable)
        self.checkbox.pack(side="left")
        self.label = tk.Label(row, text=text, anchor="w")
        self.label.pack(side="left", padx=(4, 5))

        parent_variable.trace_add("write", self.update)

    def update(self, *arguments):
        enabled = self.custom.get() and self.parent.get()
        self.checkbox.config(state="normal" if enabled else "disabled")
        self.label.config(fg="#000000" if enabled else "#777777")
