"""Pins the drawing font to Inter, bundled in fonts/, so the sheets look the same on every machine.

Stock matplotlib falls back to DejaVu Sans, which is wider and breaks the title blocks and notes.
"""
import os
from matplotlib import font_manager, rcParams
from matplotlib.font_manager import FontProperties

FONTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'fonts')
manager = font_manager.fontManager
# An Inter installed on the machine is listed before anything added here and would win the lookup.
manager.ttflist = [font for font in manager.ttflist if font.name != 'Inter']
for f in sorted(os.listdir(FONTS)):
    if f.endswith(('.otf', '.ttf')):
        manager.addfont(os.path.join(FONTS, f))
rcParams['font.family'] = ['Inter']
for weight in ('normal', 'bold'):
    for style in ('normal', 'italic'):
        found = font_manager.findfont(FontProperties(family='Inter', weight=weight, style=style), fallback_to_default=False)
        assert os.path.dirname(found) == FONTS, f'Inter {weight} {style} resolved to {found}, not to sheets/fonts'
# Hinted glyphs come out at different widths on different machines, which shifts every line of lettering.
rcParams['text.hinting'] = 'none'
