# CanteenVision

A Computer Vision course project for recognizing food in campus canteen meals and estimating calories from a single photo. The browser shows editable ingredient labels and gram estimates, a segmentation overlay, and totals for calories, protein, fat and carbohydrates. Inference runs on the computer that starts the app.

## Requirements

Use Python 3.12 and install the pinned packages. CPU inference uses ONNX Runtime. The Windows launcher creates an isolated environment if needed.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe setup_model.py
.venv\Scripts\python.exe app.py
```

Open [the local app](http://127.0.0.1:8501). Windows users can also double-click `start-windows.cmd`. To use a phone on the same Wi-Fi, run `python app.py --host 0.0.0.0` and open `http://<computer-LAN-IP>:8501` on the phone. The computer's existing network configuration must allow the connection. Phone browsers can use the camera upload control or select an existing picture.

## Pretrained model

We use the published **FoodSeg103 YOLOv8n-seg** ONNX checkpoint without additional training. `setup_model.py` downloads the exact revision and verifies its SHA-256. The local class-project ZIP includes the same checkpoint for offline inference after dependencies are installed. The repository fetches it from the upstream publisher.

- [Published checkpoint and model card](https://huggingface.co/magnusdtd/yolov8-foodseg103/tree/cd5730d1f55638b304a9ec249931301e069d3f88)
- [FoodSeg103 paper](https://arxiv.org/abs/2105.05409)
- [YOLOv8 segmentation implementation](https://docs.ultralytics.com/models/yolov8/)

The publisher's model card lists Apache-2.0. The ONNX file metadata contains an Ultralytics AGPL-3.0 notice. Both notices and upstream attribution are recorded in `models/NOTICE.md`.

## Preparation for testing

Run the app and upload an overhead meal photo (JPG, PNG, WebP or HEIC, up to 20 MB and 24 megapixels). The local project ZIP provides example photos. To test without the browser:

```text
python vision.py path/to/meal.jpg --overlay overlay.jpg
python evaluate.py --out results
```

For the second command, place the nine course photos in `data/images/` using the file names in `data/labels.csv`. The source repository includes the coarse annotation manifest and the recorded quantitative summary in `report/figures/metrics.json`. The private offline project ZIP contains the input images and qualitative figures. The application processes fresh uploads using image pixels, and the result does not depend on a file name or on the presence of the course photos.

The pilot uses image-level annotations in seven categories. It measures detection precision, recall, F1, exact matches and CPU inference time. The app filters small masks and avoids double-counting overlapping pixels. It uses mask area, approximate density factors and default serving sizes to propose grams. Its calorie output uses representative values in `nutrition.csv`, including FoodData Central records 169757 and 173423. Broad group values are proxies for cooked foods with variable recipes. The pilot images have no measured portion weights or calorie ground truth.

## 课程交付

解压项目包后双击 `start-windows.cmd`。等待命令窗口出现本地网址，再打开浏览器。首次运行需要联网安装依赖。带有姓名和学号的英文 IEEE PDF 由一位组员提交，组内合计最多三人。答辩选一位成员，控制在 5 分钟内。从演示文稿菜单导出 PowerPoint 后上传到课程的答辩入口。

报告源文件为 `report/main.tex`。作者、分工及 GitHub 地址集中在 `report/team.tex`。报告需要 `IEEEtran`，可运行 `tectonic main.tex` 或用 Overleaf 编译。

- [Moodle 答辩 PPT 入口](https://moodle.must.edu.mo/mod/assign/view.php?id=1022086)
- [Moodle 最终 PDF 入口](https://moodle.must.edu.mo/mod/assign/view.php?id=1022100)
