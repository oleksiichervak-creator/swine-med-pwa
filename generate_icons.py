#!/usr/bin/env python3
"""Generate simple PWA icons without external dependencies."""
import struct, zlib, os

def make_png(size, bg=(26,46,26), fg=(76,175,80)):
    """Create a minimal PNG icon programmatically."""
    img = []
    for y in range(size):
        row = []
        for x in range(size):
            cx, cy = x - size/2, y - size/2
            r = (cx**2 + cy**2) ** 0.5
            # outer circle border
            if r < size*0.48 and r > size*0.38:
                row += list(fg) + [255]
            # pig snout
            elif abs(cx) < size*0.15 and cy > size*0.05 and cy < size*0.25:
                row += [200,150,150,255]
            # pig eye left
            elif (cx+size*0.15)**2 + (cy-size*0.05)**2 < (size*0.06)**2:
                row += [20,20,20,255]
            # pig eye right
            elif (cx-size*0.15)**2 + (cy-size*0.05)**2 < (size*0.06)**2:
                row += [20,20,20,255]
            # inner background
            elif r < size*0.38:
                row += list(bg) + [255]
            else:
                row += list(bg) + [255]
        img.append(bytes(row))

    def png_chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag+data) & 0xffffffff)

    raw = b''
    for row in img:
        raw += b'\x00' + row

    ihdr = struct.pack('>IIBBBBB', size, size, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw)
    return (b'\x89PNG\r\n\x1a\n' +
            png_chunk(b'IHDR', ihdr) +
            png_chunk(b'IDAT', idat) +
            png_chunk(b'IEND', b''))

os.makedirs('static/icons', exist_ok=True)

for sz in [192, 512]:
    with open(f'static/icons/icon-{sz}.png', 'wb') as f:
        f.write(make_png(sz))
    print(f'Created icon-{sz}.png')
