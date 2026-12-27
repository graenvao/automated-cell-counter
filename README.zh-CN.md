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

应用启动时加载原始 BBBC039 参考视野，并提供两个附加视野。可上传 TIFF、PNG 或 JPEG（单平面、8/16 位整数、最大 400 万像素或 20 MiB）。

- 可调前景极性、形态学开运算、标记间距、面积阈值和可选边缘排除。
- 五种图层：原图、阈值掩码、标签、轮廓叠加和质控叠加（青色为保留，橙色为拒绝）。
- 单个对象检查：局部图、分水岭 ID、质心、面积、原生灰度强度、偏心率以及拒绝原因。
- 面积分布图、面积与强度散点图、候选对象表格和 CSV。
- 可选各向同性像素尺寸校准；未输入校准值时不推定物理单位。
- ZIP 导出：CSV、质控图、阈值掩码、int32 标签 NPY 和 JSON 清单（参数、源 SHA-256、尺寸、数据类型、计数和校准）。

使用 `python -m unittest discover -s tests -v` 运行测试。测试比较整个参考分水岭标签数组及 91 个保留细胞核的五项原始指标，并检查无效输入、校准、筛选、导出及应用交互。固定的直接依赖已在 Python 3.12 上测试。

这是基于传统计算机视觉的探索性科研演示工具，不是临床诊断或经过验证的细胞计数方法。计数依赖图像条件和参数，细胞核可能合并、过度分割或位于边缘。使用测量结果前应检查质控图；数据集计数不是与人工标注比较的准确率。物理单位需要提供各向同性像素尺寸，灰度强度未进行校准。上传图像由应用服务器在当前会话处理，勿向公开演示上传敏感或可识别样本。

## 结果

示例图像经过面积筛选后得到 **91 个保留的细胞核**。[最终叠加图](output/04_final_count.png)显示了它们的绿色轮廓。[清理后的掩码](output/02_threshold.png)和[分水岭可视化图](output/03_watershed.png)展示了中间分割结果。

[指标 CSV](output/cell_metrics.csv)中每个保留的细胞核占一行，包含 `Cell_ID`、`Area_Pixels`、`Perimeter`、`Centroid_Y` 和 `Centroid_X` 各列。面积以平方像素为单位，周长以像素为单位，质心使用基于零的行（Y）和列（X）坐标。
