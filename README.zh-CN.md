# CanteenVision 食堂菜品识别与热量估算

[English README](README.md) · [33 秒操作视频](docs/CanteenVision_Demo.mp4) · [英文报告](docs/CanteenVision.pdf) · [逐图结果](report/figures/predictions.csv)

上传一张餐食照片，程序会标出食物区域并估算份量。它还会将照片旋转 180° 再检查一遍，找出可能漏掉的食物。只有你确认的候选项才会加入这餐。可以改食物类别、调克数、按实际总重校准，再保存当天记录或导出 CSV。

![餐食照片、识别结果与可修改的份量](report/figures/app.png)

## 一、软件环境

使用 Windows 64 位和 Python 3.12，测试环境为 Python 3.12.10、Microsoft Edge 和 Intel Core i7-14700HX。识别在本机 CPU 上完成，无需独立显卡或 API 密钥。[requirements.txt](requirements.txt) 固定了 Python 依赖版本。

**Windows 快速启动**　安装 Python 3.12，下载并解压[项目源码](https://github.com/Cao123456-dot/CanteenVision/archive/refs/heads/main.zip)，双击 `start-windows.cmd`。第一次运行需要联网安装依赖并从原作者处获取模型。程序会自动在浏览器打开[本机页面](http://127.0.0.1:8501/)。使用时保留命令窗口，结束时按 Ctrl+C。

## 二、预训练模型

使用 [magnusdtd 发布的 YOLOv8n-seg FoodSeg103 模型](https://huggingface.co/magnusdtd/yolov8-foodseg103)。小组没有用这 9 张图训练模型。仓库中的 [setup_model.py](setup_model.py) 从原作者指定版本下载权重，核对 SHA-256 后保存到 `models/food.onnx`。具体版本和哈希见[模型来源说明](models/NOTICE.md)。

手动安装时在 PowerShell 运行下列命令。已下载 ZIP 的用户可进入解压后的项目目录，跳过前两行。

```powershell
git clone https://github.com/Cao123456-dot/CanteenVision.git
cd CanteenVision
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_model.py
.\.venv\Scripts\python.exe app.py --open
```

## 三、测试准备与复现

仓库已附上 [9 张示例餐食](data/images) 和 [36 个图像级正标签](data/labels.csv)。也可以使用自己的照片，文件上限为 20 MiB、2400 万像素。支持 JPEG、PNG、WebP、HEIC 和 AVIF。

1. 打开豆角肉末饭，查看识别区域。把米饭从 142 克改为 100 克，整餐估算由 524 变为 470 千卡。保存为午餐。
2. 选择石锅拌饭，打开复查建议。确认补上 50 克鸡蛋后，估算由 464 变为 562 千卡。米饭仍需人工补充。为复核示例数字，可先只补鸡蛋，保存到同一天。
3. 打开饮食记录，这两餐合计 1,032 千卡。可查看七天趋势或导出全部明细。记录只保存在当前浏览器对应地址下，上传的照片不写入饮食记录。

在项目根目录运行以下命令，依次执行单图推理、四组主实验、不同旋转角度对比和自动测试。

```powershell
.\.venv\Scripts\python.exe vision.py data/images/016.webp --overlay overlay.jpg
.\.venv\Scripts\python.exe evaluate.py --out results
.\.venv\Scripts\python.exe compare_views.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

第一条命令会输出青椒牛肉饭的识别结果和掩膜图，初始估算约 564 千卡。第二条在 `results` 下生成 `metrics.json`、`predictions.csv` 和可视化图片。耗时随电脑负载变化。

## 四、实验结论

| 方法 | 精确率 | 召回率 | 微平均 F1 |
| --- | ---: | ---: | ---: |
| 仅最高分 | 100.0% | 22.2% | 36.4% |
| 全部非空掩膜 | 86.2% | 69.4% | 76.9% |
| 面积过滤 | 92.3% | 66.7% | 77.4% |
| 面积过滤加全部复查候选 | 87.9% | 80.6% | **84.1%** |

最高分方法命中 8/9 张图片。图 011 的最高分标签为蓝莓，超出七类评价范围，未计入精确率分母。旋转复查新增 5 个正确类别，也多报了 2 次酱汁。最后一行计入所有复查候选，实际使用时需要自己核对。

**指标反映食物类别识别表现。** 测试集只有 9 张照片，旋转方式也在这组照片上探索过。照片没有实测热量，不能据此计算热量误差。若另有独立测量值，可参照[测量模板](data/measured.example.csv)填写 `data/measured.csv`，执行 `.\.venv\Scripts\python.exe evaluate.py --out results --truth data/measured.csv` 计算热量绝对误差与相对误差。

**为什么选 180°？** [视图对照实验](report/figures/views.json)比较了原图、水平翻转和三种旋转角度。在这 9 张图上，原图加 180° 复查和五种视图全部合并都找对了 29 个类别，前者只产生 4 个误报，后者有 6 个。执行 [compare_views.py](compare_views.py) 可复现该结果。

更多算法细节、组内分工与参考文献见 [英文项目页](README.md)和[报告源文件](report/main.tex)。
