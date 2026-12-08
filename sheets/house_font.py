"""Pins the drawing font to Inter, bundled in fonts/, so the sheets look the same on every machine.

Stock matplotlib falls back to DejaVu Sans, which is wider and breaks the title blocks and notes.
"""
import os
from matplotlib import font_manager, rcParams

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
for f in sorted(os.listdir(FONTS)):
    if f.endswith(('.otf', '.ttf')):
        font_manager.fontManager.addfont(os.path.join(FONTS, f))
rcParams['font.family'] = ['Inter']
assert 'Inter' in font_manager.findfont('Inter', fallback_to_default=False), 'Inter not found in sheets/fonts'
# Hinted glyphs come out at different widths on different machines, which shifts every line of lettering.
rcParams['text.hinting'] = 'none'
