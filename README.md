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

### Trained parameters from this project

We fitted two fixed-camera energy regressions on 256 overhead photos from [Nutrition5k](https://github.com/google-research-datasets/Nutrition5k). The [learned coefficients](models/overhead_ridge.json) include centering, scaling, feature order and intercepts. The first model uses total mask area. The second keeps separate areas for each category. The browser uses the editable portion rule for handheld photos. See [data and evaluation protocol](data/README.md) for provenance, split selection and limitations.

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

### Reproduce the energy experiment

With dependencies installed, the first two commands use the [included feature table](data/nutrition5k_features.csv) and need no image download. The first tests our stored parameters. The second fits them again on the training rows and evaluates on the same held-out test IDs.

```powershell
.\.venv\Scripts\python.exe nutrition5k.py
.\.venv\Scripts\python.exe nutrition5k.py --fit
```

For a complete run from RGB images, first run `setup_model.py`, then use the command below. It fetches 384 PNGs and metadata from the original Google bucket (about 157 MB). A rerun reuses the cache. It compares image digests, reference values and dish IDs against the published manifest.

```powershell
.\.venv\Scripts\python.exe nutrition5k.py --extract --fit
```

The output folder `results/` contains `energy.json`, `energy.csv` and `energy_by_mass.csv`. Fitting also writes `overhead_ridge.json` there. To apply the published model to one fixed-camera image, use `python nutrition5k.py --image path/to/rgb.png` in the active environment. For the optional paper chart, install `matplotlib==3.11.2` and run `python report/plot_energy.py` after evaluation. This writes `results/energy.png`.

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

The half-turn found as many correct groups as combining five views and made two fewer errors. With each meal left out in turn, the other eight meals selected 180° in all nine trials among rules using at most two passes. This tests sensitivity to individual photos within a small pilot.

### How large is the calorie error?

The [five-page report](docs/CanteenVision.pdf) evaluates the unedited rule and three alternatives on **128 Nutrition5k test dishes** with reference energy. All methods use the same test split. No reference mass or ingredient list enters prediction. Five images had no surviving masks. We kept these in the test and scored the unedited rule as zero for those dishes.

| Estimator | Mean absolute error (kcal) | Median absolute error (kcal) | Mean signed error (kcal) |
| --- | ---: | ---: | ---: |
| Training median | 172.75 | 153.62 | −46.59 |
| Editable rule before corrections | 142.75 | **85.76** | −30.94 |
| Regression on total area | 131.45 | 102.13 | −8.98 |
| Regression on category areas | **119.48** | 102.06 | −9.17 |

![Reference versus predicted calories for all 128 test dishes, showing underestimation for high-energy meals](report/figures/energy.png)

The category model reduced mean absolute error by **16.3%** compared with the unedited rule. The editable rule had the lower median error. Both missed some high-energy foods. The reference for `dish_1563478751` includes beef and pasta. The model saw only vegetables and poultry, and both estimators returned less than 210 kcal for a 950 kcal dish. View [all test predictions](report/figures/energy.csv), [errors by dish mass](report/figures/energy_by_mass.csv) and [full metrics](report/figures/energy.json). These fixed-camera results cannot establish calorie accuracy for the nine phone photos.

## 5. Code, report and team

| File | Purpose |
| --- | --- |
| [app.py](app.py) | Local HTTP service, upload validation, sample and evaluation endpoints |
| [vision.py](vision.py) | Model inference, segmentation, overlap removal and portion estimates |
| [static](static) | Chinese and English interface, weight calibration, diary and CSV export |
| [nutrition5k.py](nutrition5k.py) | Overhead feature extraction, model fitting, testing and per-dish predictions |
| [compare_views.py](compare_views.py) | Rotation comparison and leave-one-meal-out selection check |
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

[Test-time augmentation](https://arxiv.org/abs/2011.11156) · [FoodSeg103 paper](https://arxiv.org/abs/2105.05409) · [YOLOv8](https://docs.ultralytics.com/models/yolov8/) · [Nutrition5k](https://github.com/google-research-datasets/Nutrition5k) · [USDA FoodData Central](https://fdc.nal.usda.gov/)

The nutrition table uses USDA records 169757 and 173423 for cooked rice and fried egg. Mixed-food values are approximate. See [model notes](models/NOTICE.md) for upstream licensing statements.
