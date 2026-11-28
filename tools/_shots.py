"""Temporary: render the real window on a Windows runner and print JPEGs to the log."""
import base64, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from PySide6.QtCore import QBuffer, QByteArray, QIODevice, Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication
from utils import prefs

prefs._APP = "PulseScreenshots"
prefs.set_theme_mode("dark")
prefs.set_language("en")
QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
app = QApplication(sys.argv)
app.setApplicationName("Pulse")
app.setStyle("Fusion")
app.setFont(QFont("Segoe UI", 10))
from frontend.main import PulseApp
win = PulseApp()
win.show()
win.resize(1360, 860)
win.move(100, 60)

def settle(seconds):
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)

def shot(name):
    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.WriteOnly)
    image = win.grab()
    image.save(buf, "JPG", 88)
    text = base64.b64encode(bytes(data)).decode()
    print(f"SHOTSIZE {name} {image.width()}x{image.height()} {len(text)}")
    for i in range(0, len(text), 2000):
        print(f"SHOT {name} {i // 2000} {text[i:i + 2000]}")
    sys.stdout.flush()

settle(12)
for index in (1, 2, 3):
    win.open_category(index)
    settle(5)
    shot(f"category{index}")
win.resize(win.minimumWidth(), 860)
win.open_category(2)
settle(5)
shot("narrow")
os._exit(0)
