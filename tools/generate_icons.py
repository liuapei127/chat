"""Generate the app's small, original geometric launcher icons; no image library needed."""
import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / 'frontend' / 'public'


def pixel(x, y):
    # Coordinates expressed on a 192px artboard.
    rx = max(0, abs(x - 96) - 50)
    ry = max(0, abs(y - 96) - 50)
    if rx * rx + ry * ry > 46 * 46:
        return (0, 0, 0, 0)
    green = (71, 123, 85, 255)
    white = (247, 249, 239, 255)
    ellipse = ((x - 96) / 53) ** 2 + ((y - 87) / 45) ** 2 < 1
    tail = 41 < x < 76 and 112 < y < 149 and y < 171 - x * .55 and y > 161 - x * .8
    if ellipse or tail:
        for center in (72, 96, 120):
            if (x - center) ** 2 + (y - 87) ** 2 < 5.2 ** 2:
                return green
        return white
    return green


def png(size):
    rows = bytearray()
    for y in range(size):
        rows.append(0)
        for x in range(size):
            samples = [pixel((x + dx) * 192 / size, (y + dy) * 192 / size) for dx in (.25, .75) for dy in (.25, .75)]
            rows.extend(round(sum(p[c] for p in samples) / 4) for c in range(4))
    def chunk(kind, data):
        return struct.pack('!I', len(data)) + kind + data + struct.pack('!I', zlib.crc32(kind + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!2I5B', size, size, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes(rows), 9)) + chunk(b'IEND', b'')


if __name__ == '__main__':
    for size in (192, 512):
        (OUT / f'icon-{size}.png').write_bytes(png(size))
    print('Generated 192px and 512px app icons.')
