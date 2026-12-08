from http.client import HTTPException
from io import BytesIO
from urllib.request import Request, urlopen

from PIL import Image

IMAGE_SIZE = (150, 100)
IMAGE_TIMEOUT = 4
MAX_IMAGE_BYTES = 4 * 1024 * 1024


def load_thumbnail(url):
    if not url:
        return None
    try:
        request = Request(url, headers={"User-Agent": "FactOfTheDay/1.0"})
        with urlopen(request, timeout=IMAGE_TIMEOUT) as response:
            data = response.read(MAX_IMAGE_BYTES + 1)
        if len(data) > MAX_IMAGE_BYTES:
            return None
        with Image.open(BytesIO(data)) as image:
            image.thumbnail(IMAGE_SIZE)
            return image.convert("RGB")
    except (OSError, ValueError, HTTPException,
            Image.DecompressionBombError):
        return None


def load_thumbnails(articles, output, generation, stop_event):
    for index, article in enumerate(articles):
        if stop_event.is_set():
            break
        image = load_thumbnail(article["image_url"])
        if image is not None and not stop_event.is_set():
            output.put((generation, index, image))
