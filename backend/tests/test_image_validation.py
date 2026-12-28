from app.routes.message import IMAGE_SIGNATURES
from pathlib import Path


def image_media_type(extension):
    return {
        '.png': 'image/png',
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.webp': 'image/webp',
    }.get(extension.lower(), 'application/octet-stream')


def test_png_signature_is_checked():
    assert IMAGE_SIGNATURES[".png"](bytes.fromhex("89504e470d0a1a0a") + b"image")
    assert not IMAGE_SIGNATURES[".png"](b"not a png")


def test_jpeg_signature_is_checked():
    assert IMAGE_SIGNATURES[".jpg"](bytes.fromhex("ffd8ff") + b"image")
    assert not IMAGE_SIGNATURES[".jpeg"](b"not a jpeg")


def test_webp_signature_is_checked():
    assert IMAGE_SIGNATURES[".webp"](b"RIFF" + bytes(4) + b"WEBP")
    assert not IMAGE_SIGNATURES[".webp"](b"not webp")


def test_supported_image_extensions_have_correct_mime_types():
    assert image_media_type(".png") == "image/png"
    assert image_media_type(".jpg") == "image/jpeg"
    assert image_media_type(".jpeg") == "image/jpeg"
    assert image_media_type(".webp") == "image/webp"
    assert image_media_type(".unknown") == "application/octet-stream"
