"""Render original CloudStick artwork at the Pi pix theme's native size."""
import sys
from pathlib import Path

import gi

gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf


def render(target):
    icon = (Path(__file__).resolve().parents[1] / 'firstboot/cloud.svg').read_text()
    emblem = icon[icon.index('>')+1:icon.index('</svg>')]
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="768">
    <defs><radialGradient id="night"><stop stop-color="#104546"/>
    <stop offset="1" stop-color="#000"/></radialGradient></defs>
    <rect width="1024" height="768" fill="black"/>
    <ellipse cx="512" cy="384" rx="510" ry="383" fill="url(#night)"/>
    <g transform="translate(439.5 246) scale(1.25)">{emblem}</g>
    <text x="512" y="432" font-family="DejaVu Sans" font-weight="bold" font-size="54"
      fill="white" text-anchor="middle" letter-spacing="-2">CloudStick</text>
    <text x="515" y="476" font-family="DejaVu Sans" font-size="17" fill="#a0e7d7"
      text-anchor="middle" letter-spacing="3">STARTING UP</text>
    </svg>'''
    loader = GdkPixbuf.PixbufLoader.new_with_type('svg')
    loader.write(svg.encode())
    loader.close()
    loader.get_pixbuf().savev(str(target), 'png', [], [])


if __name__ == '__main__':
    render(sys.argv[1])
