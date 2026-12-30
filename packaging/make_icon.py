"""Save the app's icon as a Windows .ico file. Usage: make_icon.py OUTPUT.ico"""

import sys

from autotoolkit.app.icons import draw_logo

SIZES = [16, 24, 32, 48, 64, 128, 256]
images = [draw_logo(size) for size in SIZES]
images[-1].save(sys.argv[1], sizes=[(size, size) for size in SIZES], append_images=images[:-1])
