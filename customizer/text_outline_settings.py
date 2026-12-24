import tkinter as tk
from customizer.widgets import create_color_row

def open_text_outline_settings(enabled_variable, color_variable, width_variable):
    window = tk.Toplevel()
    window.title("Text Outline Settings")
    window.resizable(False, False)
    window.grab_set()

    content = tk.Frame(window)
    content.pack(padx=20, pady=15, fill="x")

    toggle_row = tk.Frame(content)
    toggle_row.pack(fill="x", pady=5)
    tk.Label(toggle_row, text="Text outline", width=26, anchor="w").pack(side="left")
    tk.Checkbutton(toggle_row, variable=enabled_variable, relief="flat", bd=0).pack(side="left")

    color_entry, color_button = create_color_row(content, "Text outline color", color_variable)

    width_row = tk.Frame(content)
    width_row.pack(fill="x", pady=5)
    tk.Label(width_row, text="Text outline width", width=26, anchor="w").pack(side="left")
    width_spinbox = tk.Spinbox(width_row, from_=1, to=10, textvariable=width_variable, width=8)
    width_spinbox.pack(side="left", padx=5)

    def update_sub_states(*arguments):
        sub_state = "normal" if enabled_variable.get() else "disabled"
        color_entry.config(state=sub_state)
        color_button.config(state=sub_state)
        width_spinbox.config(state=sub_state)

    trace_identifier = enabled_variable.trace_add("write", update_sub_states)
    update_sub_states()

    def close_window():
        enabled_variable.trace_remove("write", trace_identifier)
        window.destroy()

    window.protocol("WM_DELETE_WINDOW", close_window)
    tk.Button(window, text="Close", command=close_window).pack(pady=(5, 15))
