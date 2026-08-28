#!/usr/bin/env python3
"""Generate NativeMind application icon (ICO file) using Pillow.

Run: python generate_icon.py
Output: nativemind.ico
"""

import struct
import os

def create_png(width, height, pixels, palette=None):
    """Create a minimal PNG from raw pixel data."""
    import zlib
    
    def make_chunk(chunk_type, data):
        chunk = chunk_type + data
        crc = struct.pack(">I", zlib.crc32(chunk) & 0xFFFFFFFF)
        return struct.pack(">I", len(data)) + chunk + crc
    
    # IHDR
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    
    # IDAT
    raw_data = b""
    for y in range(height):
        raw_data += b"\x00"  # filter byte
        for x in range(width):
            idx = (y * width + x) * 3
            raw_data += pixels[idx:idx+3]
    
    compressed = zlib.compress(raw_data)
    
    # Build PNG
    png = b"\x89PNG\r\n\x1a\n"
    png += make_chunk(b"IHDR", ihdr_data)
    png += make_chunk(b"IDAT", compressed)
    png += make_chunk(b"IEND", b"")
    return png


def generate_icon():
    """Generate a NativeMind icon - a brain/AI symbol in blue tones."""
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = []
    
    for size in sizes:
        pixels = bytearray(size * size * 3)
        
        # Colors
        bg = (10, 10, 18)        # Dark background
        accent = (99, 102, 241)   # Indigo
        bright = (129, 140, 248)  # Light indigo
        white = (220, 220, 240)   # Soft white
        dark_accent = (55, 48, 163) # Dark indigo
        
        cx, cy = size / 2, size / 2
        r = size / 2 - 1
        
        for y in range(size):
            for x in range(size):
                dx = x - cx
                dy = y - cy
                dist = (dx*dx + dy*dy) ** 0.5
                
                idx = (y * size + x) * 3
                
                # Circle background
                if dist <= r:
                    # Outer ring
                    if dist > r - max(1, size * 0.08):
                        pixels[idx:idx+3] = accent
                    # Inner filled circle
                    elif dist > r * 0.15:
                        # Gradient from center
                        t = dist / r
                        if t < 0.5:
                            # Dark center with glow
                            pixels[idx] = int(bg[0] * (1-t*2) + accent[0] * t*2)
                            pixels[idx+1] = int(bg[1] * (1-t*2) + accent[1] * t*2)
                            pixels[idx+2] = int(bg[2] * (1-t*2) + accent[2] * t*2)
                        else:
                            pixels[idx] = int(accent[0] * (1-(t-0.5)*2) + dark_accent[0] * (t-0.5)*2)
                            pixels[idx+1] = int(accent[1] * (1-(t-0.5)*2) + dark_accent[1] * (t-0.5)*2)
                            pixels[idx+2] = int(accent[2] * (1-(t-0.5)*2) + dark_accent[2] * (t-0.5)*2)
                    else:
                        # Center glow
                        pixels[idx:idx+3] = bright
                    
                    # Draw "N" letter overlay for larger sizes
                    if size >= 32:
                        # N shape parameters
                        n_left = cx - r * 0.4
                        n_right = cx + r * 0.4
                        n_top = cy - r * 0.5
                        n_bottom = cy + r * 0.5
                        stroke = max(1, size * 0.06)
                        
                        # Left vertical bar
                        if (abs(x - n_left) < stroke and n_top <= y <= n_bottom):
                            pixels[idx:idx+3] = white
                        # Right vertical bar
                        elif (abs(x - n_right) < stroke and n_top <= y <= n_bottom):
                            pixels[idx:idx+3] = white
                        # Diagonal
                        elif n_top <= y <= n_bottom:
                            t_diag = (y - n_top) / (n_bottom - n_top)
                            diag_x = n_left + (n_right - n_left) * t_diag
                            if abs(x - diag_x) < stroke * 1.2:
                                pixels[idx:idx+3] = white
                else:
                    # Outside circle - transparent/dark
                    pixels[idx:idx+3] = bg
        
        images.append((size, bytes(pixels)))
    
    return images


def save_as_ico(images, output_path):
    """Save images as ICO file."""
    num_images = len(images)
    
    # ICO header
    header = struct.pack("<HHH", 0, 1, num_images)  # Reserved, Type=ICO, Count
    
    # Calculate offsets
    # Each directory entry: 16 bytes
    # Data starts after header + all directory entries
    data_offset = 6 + num_images * 16
    
    entries = b""
    all_data = b""
    
    for size, pixels in images:
        # Create PNG for this size
        png_data = create_png(size, size, pixels)
        
        # ICO directory entry
        w = size if size < 256 else 0  # 0 means 256
        h = size if size < 256 else 0
        entry = struct.pack("<BBBBHHII",
            w,           # Width
            h,           # Height
            0,           # Color palette
            0,           # Reserved
            1,           # Color planes
            32,          # Bits per pixel
            len(png_data),  # Data size
            data_offset     # Data offset
        )
        entries += entry
        all_data += png_data
        data_offset += len(png_data)
    
    with open(output_path, "wb") as f:
        f.write(header + entries + all_data)
    
    print(f"Icon saved to {output_path}")
    print(f"  Sizes: {[s for s, _ in images]}")
    print(f"  Total size: {os.path.getsize(output_path)} bytes")


if __name__ == "__main__":
    images = generate_icon()
    save_as_ico(images, os.path.join(os.path.dirname(__file__), "nativemind.ico"))
