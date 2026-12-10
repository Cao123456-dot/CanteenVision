"""Local HTTP interface. Uploaded photos stay in memory."""
import argparse
import threading

from flask import Flask, jsonify, request, send_from_directory
from PIL import Image, UnidentifiedImageError
from waitress import serve

from vision import FOODS, ROOT, analyze, detect, open_image

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
INFERENCE = threading.Lock()
SAMPLES = {"011", "014", "018"}


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/foods")
def foods():
    return jsonify(FOODS)


@app.get("/api/samples")
def samples():
    return jsonify(sorted(key for key in SAMPLES if (ROOT / "data" / "images" / (key + ".webp")).is_file()))


@app.get("/samples/<sample>.webp")
def sample_image(sample):
    if sample not in SAMPLES:
        return "", 404
    return send_from_directory(ROOT / "data" / "images", sample + ".webp")


@app.errorhandler(413)
def too_large(_error):
    return jsonify(error="照片太大，请选择 20 MB 以下的照片。"), 413


@app.post("/api/analyze")
def analyze_image():
    upload = request.files.get("photo")
    sample = request.form.get("sample")
    if upload:
        source = upload.stream
    elif sample in SAMPLES:
        source = ROOT / "data" / "images" / (sample + ".webp")
    else:
        return jsonify(error="请先选择一张餐食照片。"), 400
    try:
        image = open_image(source)
    except FileNotFoundError:
        return jsonify(error="这张示例照片不可用，请上传自己的餐食照片。"), 404
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError):
        return jsonify(error="无法读取照片，请选择 2400 万像素以下的 JPG、PNG、WebP 或 HEIC。"), 400
    with INFERENCE:
        try:
            return jsonify(analyze(image, *detect(image)))
        except FileNotFoundError as error:
            return jsonify(error=str(error)), 503


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8501, type=int)
    args = parser.parse_args()
    print(f"CanteenVision: http://{args.host}:{args.port}", flush=True)
    serve(app, host=args.host, port=args.port, threads=4)
