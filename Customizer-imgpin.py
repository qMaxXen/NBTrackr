import os
import sys
import tkinter as tk
from dataclasses import asdict
from tkinter import messagebox, ttk
from PySide6.QtGui import QGuiApplication
from core.config import get_customizations, save_customizations
from customizer.advanced_tab import AdvancedTab
from customizer.blind_coords_tab import BlindCoordsTab
from customizer.eye_throws_tab import EyeThrowsTab
from customizer.fonts import find_system_fonts
from customizer.general_tab import GeneralTab
from customizer.settings import CustomizerSettings
from shared.colors import is_valid_hex_color
from shared.default_customizations import DEFAULT_CUSTOMIZATIONS

def main():
    os.environ["QT_QPA_PLATFORM"] = "offscreen"
    application = QGuiApplication(sys.argv)

    root = tk.Tk()
    root.title("NBTrackr Settings")
    root.resizable(True, True)

    settings = CustomizerSettings(asdict(get_customizations()), find_system_fonts())

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=10, pady=10)

    tabs = [
        ("General", GeneralTab(notebook, settings)),
        ("Eye Throws Overlay", EyeThrowsTab(notebook, settings)),
        ("Blind Coords Overlay", BlindCoordsTab(notebook, settings)),
        ("Advanced", AdvancedTab(notebook, settings)),
    ]
    for title, tab in tabs:
        notebook.add(tab.frame, text=title)

    def refresh_widget_states():
        for title, tab in tabs:
            tab.update_states()

    settings.use_custom_overlay.trace_add("write", lambda *arguments: refresh_widget_states())
    refresh_widget_states()

    def save_settings():
        if not is_valid_hex_color(settings.background_color.get().strip()):
            messagebox.showerror("Invalid Color", "Background color must be a hex code like #RRGGBB.")
            return
        if not is_valid_hex_color(settings.text_color.get().strip()):
            messagebox.showerror("Invalid Color", "Text color must be a hex code like #RRGGBB.")
            return
        save_customizations(settings.collect())
        messagebox.showinfo("Settings Saved", "Your settings have been saved successfully.")

    def reset_settings():
        if not messagebox.askyesno("Reset Settings", "Are you sure you want to reset to defaults?"):
            return
        save_customizations(DEFAULT_CUSTOMIZATIONS)
        settings.load(DEFAULT_CUSTOMIZATIONS)
        refresh_widget_states()
        messagebox.showinfo("Reset Complete", "Settings have been reset to defaults.")

    button_row = tk.Frame(root)
    button_row.pack(side="bottom", fill="x", pady=10, padx=10, before=notebook)
    tk.Button(button_row, text="Save Settings", command=save_settings).pack(side="left")
    tk.Button(button_row, text="Reset", command=reset_settings).pack(side="left", padx=5)
    tk.Button(button_row, text="Exit", command=root.destroy).pack(side="right")

    def adjust_window_height():
        root.update_idletasks()
        root.geometry("")

    root.after(150, adjust_window_height)
    root.mainloop()
    application.quit()

if __name__ == "__main__":
    main()
