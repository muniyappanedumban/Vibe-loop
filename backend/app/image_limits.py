"""Audit 12 Dec: one limit on how many pixels a picture may hold before the server opens it. A small file can unpack to
billions of pixels (a "decompression bomb") and fill the memory. Importing this module sets the limit for every Pillow open in the process."""
import warnings

MAX_PIXELS = 50_000_000      # 50 megapixels: above any phone photo; an admin-free safety limit, not a product setting

try:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = MAX_PIXELS
    warnings.simplefilter("error", Image.DecompressionBombWarning)     # Pillow only warns up to twice the limit: refuse there too
except ImportError:  # no Pillow on this server: nothing opens pictures
    Image = None


def too_big(path: str) -> bool:
    """True when the picture at path holds more pixels than the limit (reads the header only). False when it cannot be read as a picture."""
    if not Image: return False
    try:
        with Image.open(path) as im: return im.size[0] * im.size[1] > MAX_PIXELS
    except (Image.DecompressionBombError, Image.DecompressionBombWarning): return True
    except Exception: return False
