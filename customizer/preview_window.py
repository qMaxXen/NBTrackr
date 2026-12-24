import base64
import logging
import tkinter as tk
from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from core.config import Customizations

logger = logging.getLogger(__name__)

def convert_qimage_to_photo_image(qimage):
    byte_array = QByteArray()
    buffer = QBuffer(byte_array)
    buffer.open(QIODevice.WriteOnly)
    qimage.save(buffer, "PNG")
    buffer.close()
    encoded_png = base64.b64encode(byte_array.data()).decode("ascii")
    return tk.PhotoImage(data=encoded_png)

class PreviewWindow:
    def __init__(self, title, collect_settings, render_preview):
        self.collect_settings = collect_settings
        self.render_preview = render_preview
        self.photo_image = None
        self.running = True
        self.first_frame = True

        self.window = tk.Toplevel()
        self.window.title(title)
        self.window.resizable(False, False)

        self.label = tk.Label(self.window, bd=0, highlightthickness=0)
        self.label.pack(padx=20, pady=20)
        tk.Button(self.window, text="Exit", command=self.close).pack(pady=(0, 10))

        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.refresh()

    def close(self):
        self.running = False
        self.window.destroy()

    def refresh(self):
        if not self.running or not self.window.winfo_exists():
            return
        try:
            customizations = Customizations.from_dict(self.collect_settings())
            qimage = self.render_preview(customizations)
            if qimage is None:
                self.photo_image = None
                self.label.config(image="", text="(nothing to show)")
            else:
                self.photo_image = convert_qimage_to_photo_image(qimage)
                self.label.config(image=self.photo_image, text="")
            if self.first_frame:
                self.window.geometry("")
                self.first_frame = False
        except Exception:
            logger.debug("[Customizer] Preview refresh failed", exc_info=True)
        self.window.after(300, self.refresh)
