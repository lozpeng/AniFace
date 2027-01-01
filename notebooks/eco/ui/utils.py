import io
import base64
from pathlib import Path
from PIL import Image

def to_bytes(content):
    if isinstance(content, bytes):
        return content
    if isinstance(content, memoryview):
        return content.tobytes()
    if isinstance(content, bytearray):
        return bytes(content)
    if isinstance(content, str):
        return base64.b64decode(content)
    return bytes(content)

def safe_filename(name, idx):
    base = Path(name).name
    for ch in '<>:"/\\|?*':
        base = base.replace(ch, '_')
    if not base:
        base = f"img_{idx}"
    return f"{idx:04d}_{base}"

def parse_species_path(class_str):
    if not class_str:
        return "", ""
    parts = [p.strip() for p in class_str.split(';')]
    common = ""
    for p in reversed(parts):
        if p:
            common = p
            break
    genus = parts[4] if len(parts) > 4 else ""
    species = parts[5] if len(parts) > 5 else ""
    latin = " ".join(x for x in [genus, species] if x)
    return common, latin

def format_species_display(class_str):
    common, latin = parse_species_path(class_str)
    if common and latin:
        return f"{common} ({latin})"
    return common or latin or class_str

def make_square_thumb(img, size):
    thumb = img.copy()
    thumb.thumbnail((size, size))
    canvas = Image.new('RGBA', (size, size), (255, 255, 255, 255))
    if thumb.mode != 'RGBA':
        thumb = thumb.convert('RGBA')
    offset = ((size - thumb.width) // 2, (size - thumb.height) // 2)
    canvas.paste(thumb, offset, thumb)
    return canvas

def image_to_data_uri(img):
    bio = io.BytesIO()
    img.save(bio, format='PNG')
    b64 = base64.b64encode(bio.getvalue()).decode()
    return f"data:image/png;base64,{b64}"