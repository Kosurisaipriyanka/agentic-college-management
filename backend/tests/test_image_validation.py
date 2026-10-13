from app.routes.message import IMAGE_SIGNATURES


def test_png_signature_is_checked():
    assert IMAGE_SIGNATURES[".png"](bytes.fromhex("89504e470d0a1a0a") + b"image")
    assert not IMAGE_SIGNATURES[".png"](b"not a png")


def test_jpeg_signature_is_checked():
    assert IMAGE_SIGNATURES[".jpg"](bytes.fromhex("ffd8ff") + b"image")
    assert not IMAGE_SIGNATURES[".jpeg"](b"not a jpeg")


def test_webp_signature_is_checked():
    assert IMAGE_SIGNATURES[".webp"](b"RIFF" + bytes(4) + b"WEBP")
    assert not IMAGE_SIGNATURES[".webp"](b"not webp")
