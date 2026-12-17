"""Local, CPU-only CanteenVision service. No account or cloud API is required."""
import argparse
import base64
import io
import json
import sys
import threading
import webbrowser
from urllib.request import urlopen

from flask import Flask, jsonify, request, send_from_directory
from PIL import Image, UnidentifiedImageError
from waitress import create_server

from vision import FOODS, ROOT, analyze, detect, estimate, open_image, review

app = Flask(__name__, static_folder=str(ROOT / "static"))
app.json.sort_keys = False
app.config.update(MAX_CONTENT_LENGTH=21 * 1024 * 1024, MAX_FORM_PARTS=4)
INFERENCE = threading.Lock()
SAMPLES = {f"{number:03}" for number in range(11, 20)}
IMAGES = ROOT / "data" / "images"
REPORT = ROOT / "report" / "figures" / "metrics.json"


@app.after_request
def response_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/api/health")
def health():
    return jsonify(app="CanteenVision", api=2)


@app.get("/api/foods")
def foods():
    return jsonify(FOODS)


@app.get("/api/samples")
def samples():
    return jsonify(sorted(key for key in SAMPLES if (IMAGES / (key + ".webp")).is_file()))


@app.get("/samples/<sample>.webp")
def sample_image(sample):
    if sample not in SAMPLES:
        return "", 404
    return send_from_directory(IMAGES, sample + ".webp")


@app.get("/api/experiment")
def experiment():
    if not REPORT.is_file():
        return jsonify(error="experiment"), 404
    # Keep the two populations separate. The overhead benchmark never adjusts a user's meal.
    results = json.loads(REPORT.read_text(encoding="utf-8"))
    external = REPORT.with_name("energy.json")
    if external.is_file():
        results["overhead"] = json.loads(external.read_text(encoding="utf-8"))
    return jsonify(results)


@app.errorhandler(413)
def too_large(_error=None):
    return jsonify(error="tooLarge"), 413


@app.post("/api/analyze")
def analyze_image():
    upload = request.files.get("photo")
    sample = request.form.get("sample")
    if upload is not None:
        if upload.stream.seek(0, 2) > 20 * 1024 * 1024:
            return too_large()
        upload.stream.seek(0)
        source = upload.stream
    elif sample in SAMPLES:
        source = IMAGES / (sample + ".webp")
    else:
        return jsonify(error="noFile"), 400
    try:
        image = open_image(source)
    except FileNotFoundError:
        return jsonify(error="missing"), 404
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError):
        return jsonify(error="invalid"), 400
    # Bound simultaneous model work on laptops. No image is added to the dataset.
    with INFERENCE:
        try:
            result = analyze(image, *detect(image))
            result["suggestions"], extra_ms = review(image, result["items"])
            result["review_ms"] = round(extra_ms)
        except FileNotFoundError:
            return jsonify(error="noModel"), 503
    # Use an oriented JPEG for the browser, including HEIC uploads on Windows.
    buf = io.BytesIO()
    image.save(buf, "JPEG", quality=94)
    result.update(original=base64.b64encode(buf.getvalue()).decode("ascii"),
                  width=image.width, height=image.height, nutrition=estimate(result["items"]))
    return jsonify(result)


def main():
    frozen = bool(getattr(sys, "frozen", False))
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", default=8501, type=int)
    parser.add_argument("--open", action=argparse.BooleanOptionalAction, default=frozen)
    args = parser.parse_args()
    url = f"http://{args.host}:{args.port}"
    try:
        server = create_server(app, host=args.host, port=args.port, threads=4,
                               max_request_body_size=23 * 1024 * 1024)
    except OSError:
        # Double-clicking twice reopens the existing instance on the same origin.
        if args.host == "127.0.0.1" and args.open:
            try:
                with urlopen(url + "/api/health", timeout=2) as page:
                    if json.load(page) == {"app": "CanteenVision", "api": 2}:
                        webbrowser.open(url)
                        return
            except (OSError, ValueError):
                pass
        print("Port unavailable. Choose a free port with --port 8502.", flush=True)
        if frozen and args.open:
            input("Press Enter to exit.")
        raise SystemExit(1)
    print(f"CanteenVision    {url}\nKeep this window open. Press Ctrl+C to stop.", flush=True)
    if args.open and args.host == "127.0.0.1":
        webbrowser.open(url)
    server.run()


if __name__ == "__main__":
    main()
