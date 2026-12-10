"""Fetch and verify the exact ONNX checkpoint used in the experiments."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

MODEL = Path(__file__).resolve().parent / "models" / "food.onnx"
SOURCE = (
    "https://huggingface.co/magnusdtd/yolov8-foodseg103/resolve/"
    "cd5730d1f55638b304a9ec249931301e069d3f88/yolov8_foodseg103.onnx"
)
SHA256 = "d81ba2e44c45cead8c20581f2185928fa1a33fbf0e8643fbce4bdf476df201c5"


def sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def main():
    if MODEL.is_file() and sha256(MODEL) == SHA256:
        print(f"Verified {MODEL}")
        return
    MODEL.parent.mkdir(exist_ok=True)
    temp_path = None
    try:
        with urlopen(SOURCE, timeout=90) as response, NamedTemporaryFile(dir=MODEL.parent, delete=False) as temp:
            temp_path = Path(temp.name)
            while chunk := response.read(1024 * 1024):
                temp.write(chunk)
        if sha256(temp_path) != SHA256:
            raise ValueError("The downloaded model does not match the published checkpoint.")
        os.replace(temp_path, MODEL)
    finally:
        if temp_path:
            temp_path.unlink(missing_ok=True)
    print(f"Verified {MODEL}")


if __name__ == "__main__":
    main()
