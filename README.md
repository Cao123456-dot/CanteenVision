# CanteenVision

**Food recognition and calorie estimation from a single canteen photo**

Computer Vision project · Macau University of Science and Technology

[中文说明](README.zh-CN.md) · [33-second demo](docs/CanteenVision_Demo.mp4) · [English report](docs/CanteenVision.pdf) · [Predictions by meal](report/figures/predictions.csv)

What did the model miss on a mixed plate? CanteenVision shows the detected regions, checks the same photo upside down for overlooked foods, and lets the user decide which suggestions to accept. Edit the portions or enter a known total weight before saving the meal. The browser tracks calories, carbohydrates, protein and fat, with a seven-day view and CSV export.

![CanteenVision showing five editable food groups and a 524 kcal estimate for rice with egg and green beans](report/figures/app.png)

## 1. Software requirements

| Component | Tested setup |
| --- | --- |
| Operating system | Windows x64 |
| Runtime | Python 3.12.10, 64-bit |
| Inference | ONNX Runtime on CPU, tested on an Intel Core i7-14700HX |
| Web interface | Microsoft Edge with JavaScript and local storage |
| Python packages | Flask, Waitress, NumPy, OpenCV, ONNX Runtime, Pillow and pillow-heif, pinned in [requirements.txt](requirements.txt) |

**Fastest way to run on Windows**

Install Python 3.12. Download and extract the [source ZIP](https://github.com/Cao123456-dot/CanteenVision/archive/refs/heads/main.zip) or clone the repository. Double-click [start-windows.cmd](start-windows.cmd). On the first run, the launcher installs the dependencies and downloads the model. Keep the console open while using the [local app](http://127.0.0.1:8501/). Select **English** in the header to change the interface language. Stop the server with Ctrl+C.

For manual setup, run these commands in PowerShell. If you downloaded the ZIP, open PowerShell in the extracted folder and skip the first two commands.

```powershell
git clone https://github.com/Cao123456-dot/CanteenVision.git
cd CanteenVision
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 2. Pretrained model

We use the published **YOLOv8n-seg FoodSeg103** ONNX checkpoint by [magnusdtd](https://huggingface.co/magnusdtd/yolov8-foodseg103). We used the pretrained weights unchanged. The nine canteen images are evaluation examples. The model runs locally without a GPU or API key.

```powershell
.\.venv\Scripts\python.exe setup_model.py
```

[setup_model.py](setup_model.py) retrieves the [exact checkpoint from its publisher](https://huggingface.co/magnusdtd/yolov8-foodseg103/resolve/cd5730d1f55638b304a9ec249931301e069d3f88/yolov8_foodseg103.onnx), verifies the SHA-256 digest and stores it at `models/food.onnx`. The public repository contains the download script and [attribution](models/NOTICE.md). The weights stay on the machine running the script. For an offline setup, place a verified copy at that path before starting the app.

| Check | Expected value |
| --- | --- |
| Revision | `cd5730d1f55638b304a9ec249931301e069d3f88` |
| File size | 14,707,923 bytes |
| SHA-256 | `d81ba2e44c45cead8c20581f2185928fa1a33fbf0e8643fbce4bdf476df201c5` |

## 3. Preparation for testing

The [nine meal photos](data/images) and their [visual labels](data/labels.csv) are included. No dataset preparation or training is needed. Run the following commands from the repository root after setup.

### Interactive test

```powershell
.\.venv\Scripts\python.exe app.py --open
```

| Try this | Expected behavior |
| --- | --- |
| Select **Beans & rice** (011) and choose **Masks**. | The colored overlay identifies the regions used for the initial 524 kcal estimate. |
| Change cooked rice from 142 g to 100 g. | Energy falls to 470 kcal. Save the edited meal for lunch. |
| Select **Bibimbap** (014) and review the proposed egg. | The initial 464 kcal stays unchanged until you accept the 50 g serving. It then becomes 562 kcal. Save it for dinner. |
| Open the meal log for the date of both entries. | The meal log totals 1,032 kcal. Export the CSV to inspect individual portions. |

For personal photos, choose **Upload photo** or **Camera**. Accepted formats include JPEG, PNG, WebP, HEIC and AVIF up to 20 MiB and 24 megapixels. Inference runs on the host computer. The app saves food names, masses, dates and meal types in the browser. Photos are excluded from the log. Export before clearing browser data.

### Single image, full evaluation and tests

```powershell
.\.venv\Scripts\python.exe vision.py data/images/016.webp --overlay overlay.jpg
.\.venv\Scripts\python.exe evaluate.py --out results
.\.venv\Scripts\python.exe compare_views.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The single-image command writes a mask overlay and prints the first-pass food list and nutrition totals. Sample 016 should return rice, meat and vegetables, about **564 kcal**. The evaluation script runs both orientations, compares four detection rules and writes the following files.

| Output | Contents |
| --- | --- |
| `results/metrics.json` | Precision, recall, micro-F1, exact matches, per-group counts, area sweep and CPU timings |
| `results/predictions.csv` | Reference and predicted groups, review suggestions, inference times and unedited kcal for each meal |
| `results/views.json` | Predictions and scores for the upright image, mirror, rotations and five-view union |
| `results/*.jpg` | Original/mask pairs and previews of possible omissions |

The app's **Evaluation** page reads [the saved metrics](report/figures/metrics.json). To replace these with a local run, use `.\.venv\Scripts\python.exe evaluate.py --out report/figures` and reload the page.

## 4. Method and results

[The vision pipeline](vision.py) pads each photo to 768 × 768, applies a 0.18 score threshold and suppresses duplicate boxes within a class at IoU 0.50. Higher-scoring masks get priority on overlapping pixels. The area filter removes regions below 0.8% of the photo before and after overlap removal.

The first pass blends each food's density-weighted share of a 380 g reference meal with a typical serving size. The user can replace any value. Meal energy is the sum of each portion in grams multiplied by its [kcal per 100 g](nutrition.csv) and divided by 100. A second pass rotates the photo by 180° and proposes additional food groups. Its regions are mapped back to the original photo for inspection.

| First-pass masks | Second-pass suggestion |
| --- | --- |
| <img src="report/figures/014.jpg" width="480" alt="Bibimbap alongside the first-pass masks"> | <img src="report/figures/014-egg.jpg" width="185" alt="The egg highlighted by the rotation check"> |
| In meal 014 the first pass missed rice and egg. | Rotation recovered the egg. Rice still needs manual entry. |

We scored 36 positive image–group pairs across nine meals. The seven groups are rice, noodles, egg, vegetables, protein foods, tofu and sauce. Protein foods pool meat, poultry, fried meat and seafood. Each group counts at most once per image.

| Detection rule | Precision | Recall | Micro-F1 | Exact meals |
| --- | ---: | ---: | ---: | ---: |
| Highest supported detection | 100.0% | 22.2% | 36.4% | 0/9 |
| All nonempty masks | 86.2% | 69.4% | 76.9% | 1/9 |
| Area-filtered masks | 92.3% | 66.7% | 77.4% | 2/9 |
| Area filter plus all review candidates | 87.9% | 80.6% | **84.1%** | 2/9 |

The highest-scoring detection hit a reference group in 8 of 9 meals. The blueberry prediction on 011 fell outside the seven groups and contributed nothing to the precision denominator. The rotation check added five correct groups and two false positives, both sauce. The last row counts every suggestion before user review. The application adds calories only for accepted suggestions.

Median CPU inference took 63.39 ms for one pass and 125.97 ms for two. Timings exclude decoding, masking and browser rendering. The rotation was selected on this small collection, so the comparison is exploratory.

**What these numbers mean.** F1 measures image-level food recognition. The photos lack weighed servings and energy references. A single view cannot reveal food depth or all cooking oil. To evaluate calories separately, copy [the measurement template](data/measured.example.csv) to `data/measured.csv` and fill only independently measured values. Run `.\.venv\Scripts\python.exe evaluate.py --out results --truth data/measured.csv` for MAE and MAPE.

### Why rotate by 180°?

We reran the same model after mirroring the photo or turning it in 90° increments. Each two-view rule keeps the original prediction and adds all new groups from the second image. [The comparison script](compare_views.py) reproduces [these results](report/figures/views.json).

| Views | Correct groups | False positives | Micro-F1 |
| --- | ---: | ---: | ---: |
| Original only | 24 | 2 | 77.4% |
| Original plus horizontal mirror | 25 | 4 | 76.9% |
| Original plus 90° | 27 | 4 | 80.6% |
| Original plus 180° | 29 | 4 | **84.1%** |
| Original plus 270° | 26 | 3 | 80.0% |
| All five views | 29 | 6 | 81.7% |

On this sample, the half-turn found as many correct groups as combining five views and made two fewer errors. The [four-page report](docs/CanteenVision.pdf) also gives a breakdown by meal, an analysis of missed ingredients and instructions for running the local app.

## 5. Code, report and team

| File | Purpose |
| --- | --- |
| [app.py](app.py) | Local HTTP service, upload validation, sample and evaluation endpoints |
| [vision.py](vision.py) | Model inference, segmentation, overlap removal and portion estimates |
| [static](static) | Chinese and English interface, weight calibration, diary and CSV export |
| [evaluate.py](evaluate.py) | Reproduction of the four rules and optional energy-error calculations |
| [tests](tests) | Inference, image decoding, mask logic, portions and browser workflows |
| [report/main.tex](report/main.tex) | IEEEtran paper source. Run `tectonic main.tex` inside `report` to rebuild the [PDF](docs/CanteenVision.pdf). |

For optional frontend tests, use Node.js 22 or later and run `node tests/nutrition.mjs`. For the browser workflow, install Playwright with `npm install --no-save playwright`, start the app on port 8501 and run `node tests/browser.cjs`. The browser test uses Edge and a simulated camera. A local Windows executable can be built with [build-windows.cmd](build-windows.cmd) after installing `pyinstaller==6.22.3` in the active Python environment.

| Member | Responsibilities |
| --- | --- |
| Cao Hengrui | Research question, meal photos and visual annotations |
| Jiang Qianyi | Model evaluation, error analysis and oral presentation |
| Zhang Yibo | Browser interface, portion controls and integration testing |

### References

[FoodSeg103 paper](https://arxiv.org/abs/2105.05409) · [YOLOv8](https://docs.ultralytics.com/models/yolov8/) · [Nutrition5k](https://github.com/google-research-datasets/Nutrition5k) · [USDA FoodData Central](https://fdc.nal.usda.gov/)

The nutrition table uses USDA records 169757 and 173423 for cooked rice and fried egg. Mixed-food values are approximate. See [model notes](models/NOTICE.md) for upstream licensing statements.
