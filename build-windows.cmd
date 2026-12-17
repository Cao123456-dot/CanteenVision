@echo off
setlocal
cd /d "%~dp0"
python setup_model.py || exit /b 1
python -m PyInstaller --onefile --noconfirm --name CanteenVision --icon static\app.ico ^
 --add-data "static;static" --add-data "nutrition.csv;." ^
 --add-data "models\food.onnx;models" --add-data "models\NOTICE.md;models" ^
 --add-data "data\images;data\images" --add-data "report\figures\metrics.json;report\figures" ^
 --add-data "report\figures\energy.json;report\figures" ^
 --hidden-import _pillow_heif --collect-binaries onnxruntime ^
 --exclude-module sympy --exclude-module tkinter --exclude-module matplotlib app.py
exit /b %errorlevel%
