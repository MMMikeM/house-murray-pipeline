"""Runs a sheet script unchanged and records every piece of text it puts on each page.

usage: python with_text_dump.py <dump.json> <script.py> [script args]

A wrapper, not a sitecustomize.py on PYTHONPATH: that would shadow the sitecustomize some Python installs (Homebrew's) rely on.
"""
import json, os, runpy, sys
from matplotlib.figure import Figure

MM_PER_INCH = 25.4
pages = []
plain_savefig = Figure.savefig


def page_texts(fig):
    texts = []
    for t in [*fig.texts, *(t for ax in fig.axes for t in ax.texts)]:
        if not t.get_visible() or not t.get_text().strip(): continue
        x, y = t.get_transform().transform(t.get_position()) / fig.dpi * MM_PER_INCH
        texts.append({'s': t.get_text(), 'x': round(float(x), 2), 'y': round(float(y), 2), 'size': t.get_fontsize(), 'rot': t.get_rotation()})
    return texts


def largest_text(texts):
    """Names the page in a failure message: the largest text is the sheet number or the title."""
    return max(texts, key=lambda t: t['size'])['s'] if texts else None


def savefig(fig, *args, **kwargs):
    # Some scripts save one figure twice, as a PDF page and as a PNG.
    if not getattr(fig, 'texts_recorded', False):
        fig.texts_recorded = True
        texts = page_texts(fig)
        pages.append({'sheet': largest_text(texts), 'texts': texts})
    return plain_savefig(fig, *args, **kwargs)


if __name__ == '__main__':
    dump, script = sys.argv[1], os.path.abspath(sys.argv[2])
    Figure.savefig = savefig
    sys.argv = sys.argv[2:]
    sys.path[0] = os.path.dirname(script)
    runpy.run_path(script, run_name='__main__')
    json.dump(pages, open(dump, 'w'), indent=1, ensure_ascii=False)
