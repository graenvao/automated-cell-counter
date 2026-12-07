**🌐 语言：** [English](./README.md) | **中文** | [Bahasa Indonesia](./README.id.md)

# Automated Cell Counter 🧬

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://automated-cell-counter-graenvao.streamlit.app/)

本项目使用 OpenCV 和 scikit-image 对荧光显微图像中的细胞核进行分割与计数。该流程处理一张 16 位 TIFF 图像，并导出轮廓叠加图和每个细胞核的测量数据。示例图像来自 U2OS 细胞成像筛选的 DNA 通道。[BBBC039 数据集](https://bbbc.broadinstitute.org/BBBC039)

---

## 项目结构

| 路径 | 内容 |
| --- | --- |
| `scripts/` | 五个按顺序运行的编号 Python 脚本 |
| `requirements.txt` | 直接 Python 依赖，已固定为测试过的版本 |
| `data/` | 本地输入图像，包括 `sample_image.tif` |
| `output/` | 生成的图像、分割标签和测量数据 |

## 流程步骤

| 步骤 | 脚本 | 处理 | `output/` 中的输出 |
| --- | --- | --- | --- |
| 1. 探索 | `01_explore.py` | 读取 TIFF，打印其形状和数据类型，并渲染原始图像。 | `01_original.png` |
| 2. 阈值化 | `02_threshold.py` | 将灰度强度归一化为 8 位，应用 5 × 5 高斯模糊和 Otsu 阈值化，去除小于 50 像素的物体，并应用二值开运算。 | `02_threshold.png` |
| 3. 分水岭 | `03_watershed.py` | 计算前景距离变换，并将每个连通区域内间距至少 15 像素的局部极大值用作分水岭标记。 | `03_watershed.png`、`labels.npy` |
| 4. 计数 | `04_count_and_overlay.py` | 统计面积在 50 至 1,500 像素（含）范围内的区域，并在原始图像上用绿色描绘其轮廓。 | `04_final_count.png` |
| 5. 导出 | `05_export_data.py` | 应用相同的面积筛选，并导出每个保留区域的标签 ID、面积、周长和质心。 | `cell_metrics.csv` |

## 如何运行

使用 Python 3.11，并从项目根目录运行以下命令。创建并激活虚拟环境。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

将 BBBC039 TIFF 文件放在 `data/sample_image.tif`。要复现该示例，请使用数据集图像档案中的 `IXMtest_A02_s1_w1051DAA7C-7042-435F-99F0-1E847D9B42CB.tif`。然后按顺序运行脚本。

```powershell
python scripts/01_explore.py
python scripts/02_threshold.py
python scripts/03_watershed.py
python scripts/04_count_and_overlay.py
python scripts/05_export_data.py
```

### Streamlit 应用

安装依赖后，从项目根目录启动本地应用。

```powershell
python -m streamlit run app.py
```

上传 TIFF、PNG 或 JPEG，即可查看其细胞核数量和轮廓叠加图，并将测量数据下载为 CSV 文件。

## 结果

示例图像经过面积筛选后得到 **91 个保留的细胞核**。[最终叠加图](output/04_final_count.png)显示了它们的绿色轮廓。[清理后的掩码](output/02_threshold.png)和[分水岭可视化图](output/03_watershed.png)展示了中间分割结果。

[指标 CSV](output/cell_metrics.csv)中每个保留的细胞核占一行，包含 `Cell_ID`、`Area_Pixels`、`Perimeter`、`Centroid_Y` 和 `Centroid_X` 各列。面积以平方像素为单位，周长以像素为单位，质心使用基于零的行（Y）和列（X）坐标。
