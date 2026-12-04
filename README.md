# DEM 轉 Cesium 地形圖磚（DEM to Cesium Terrain）

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![CesiumJS](https://img.shields.io/badge/CesiumJS-1.123-6caddf.svg)](https://cesium.com/platform/cesiumjs/) [![Format: quantized-mesh](https://img.shields.io/badge/format-quantized--mesh--1.0-blue.svg)](https://github.com/CesiumGS/quantized-mesh) [![Python 3](https://img.shields.io/badge/Python-3-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/) [![Docker](https://img.shields.io/badge/Docker-ctb--quantized--mesh-2496ed.svg?logo=docker&logoColor=white)](https://hub.docker.com/r/tumgis/ctb-quantized-mesh)

**繁體中文** | [English](README.en.md)

把 GeoTIFF 格式的數值高程模型（DEM）依指定範圍裁切，轉成 [CesiumJS](https://cesium.com/platform/cesiumjs/) 可直接載入的 [quantized-mesh](https://github.com/CesiumGS/quantized-mesh) 地形圖磚，**不需 Cesium ion、可完全離線自架**。

一行指令完成「裁切 → 切圖 → 解壓縮 → 驗證」，換掉「輸入 DEM」和「範圍邊界」即可套用到任何區域。範例使用內政部 2020 年版全臺 20 m DEM，以 **臺北市（`tpe_dem_20m_2020`）** 示範。

## 資料來源

| 資料 | 提供單位 | 規格 | 
|---|---|---|
| [2020年版全臺灣及部分離島20公尺網格數值地形模型DTM資料](https://data.gov.tw/dataset/138563) | 內政部地政司 | 航空攝影測量製作；20 m 網格、Float32；平面 TWD97 TM2-121，高程 TWVD2001 正高 | 
| [臺北市行政區界圖](https://data.gov.tw/dataset/121199)（`data/boundary/tpe_districts.geojson`） | 臺北市政府 | 12 個行政區多邊形；原始座標系 TWD97，已轉為 CRS84 經緯度 GeoJSON | 
| 預覽頁底圖：正射影像（PHOTO2） | 內政部國土測繪中心 | WMTS（`wmts.nlsc.gov.tw`） | 

上述資料皆採用[政府資料開放授權條款－第 1 版](https://data.gov.tw/license)。本流程產生的地形圖磚為上述 DEM 的衍生資料，使用時請標示資料來源為內政部。

## 流程

```mermaid
flowchart LR
    A[來源 DEM<br/>GeoTIFF] --> C[gdalwarp<br/>依邊界裁切]
    B[範圍邊界<br/>GeoJSON] --> C
    C --> D[ctb-tile<br/>quantized-mesh + layer.json]
    D --> E[解壓縮<br/>加 --gzip 時略過]
    E --> F[check_terrain<br/>驗證]
    F --> G[部署<br/>CesiumTerrainProvider 載入]
```

## 快速開始

### 1. 準備工具

| 工具 | 用途 |
|---|---|
| Docker Desktop + 映像 `tumgis/ctb-quantized-mesh` | 內含 GDAL 2.4 與 `ctb-tile`，以 `docker pull tumgis/ctb-quantized-mesh` 取得 |
| Python 3 | 執行腳本（只用標準函式庫） |
| Node.js | 本機預覽頁（選用） |

執行 `docker` 指令與 `build_terrain.py` 前，請先啟動 Docker Desktop。

```powershell
git clone https://github.com/sabrinaliuu/dem-cesium-terrain.git
cd dem-cesium-terrain
docker pull tumgis/ctb-quantized-mesh
```

### 2. 下載來源 DEM

來源 DEM 檔案較大，未放入 repo。請從[政府資料開放平臺](https://data.gov.tw/dataset/138563)下載內政部 20 m DEM，放到 `data/dem/` 底下，檔案與資料夾結構見 [`data/dem/README.md`](data/dem/README.md)。

臺北市範例使用 `data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif`。

### 3. 產生圖磚

```powershell
python scripts/build_terrain.py <SRC_DEM> <BOUNDARY> <NAME> [--gzip] [--force]
```

臺北市範例：

```powershell
python scripts/build_terrain.py "data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif" data/boundary/tpe_districts.geojson tpe_dem_20m_2020
```

指令皆在專案根目錄執行，部署需手動進行。

| 參數 | 說明 |
|---|---|
| `<SRC_DEM>` | 來源 DEM（GeoTIFF，需有投影與 NoData） |
| `<BOUNDARY>` | 裁切範圍（GeoJSON 多邊形，任意座標系） |
| `<NAME>` | 成果名稱，只能包含英數字、底線、句點與連字號 |
| `--gzip` | 保留 gzip 壓縮圖磚、不解壓縮（伺服器只加 `Content-Encoding: gzip` 時使用）；預設輸出未壓縮圖磚 |
| `--dem-dir DIR` | 裁切後 DEM 的輸出資料夾，預設 `output/dem` |
| `--out-dir DIR` | 圖磚輸出的上層資料夾，預設 `terrain-for-cesium` |
| `--workdir DIR` | 掛載進容器的工作目錄，預設目前目錄；所有輸入輸出都必須在其底下 |
| `--image IMAGE` | Docker 映像，預設 `tumgis/ctb-quantized-mesh:latest` |
| `--force` | 輸出已存在時覆蓋；未指定時遇到既有輸出會停止 |

輸出：

| 路徑 | 內容 |
|---|---|
| `output/dem/<NAME>.tif` | 裁切後的 DEM |
| `terrain-for-cesium/<NAME>/` | 圖磚與 `layer.json`（預設未壓縮；加 `--gzip` 時為 gzip 壓縮） |

臺北市範例：第 0–14 級共 705 個圖磚，未壓縮約 4.7 MB。

### 4. 預覽

圖磚未納入 repo，請先依步驟 3 產生圖磚再預覽：

| 方式 | 指令 | 網址 |
|---|---|---|
| Node 靜態伺服器 | `node terrain-for-cesium/server.js` | http://localhost:8090/ |
| Docker nginx（即時 gzip） | `docker compose -f terrain-for-cesium/nginx/docker-compose.yml up -d` | http://localhost:8091/ |

### 5. 在 Cesium 載入

```js
const terrainProvider = await Cesium.CesiumTerrainProvider.fromUrl('./tpe_dem_20m_2020');
viewer.terrainProvider = terrainProvider;
```

nginx 設定、壓縮版與未壓縮版的選擇，見[詳細流程：部署與載入](docs/terrain-workflow.md#步驟-5部署與載入)。

## 資料夾結構

```
dem-cesium-terrain/
├── README.md、README.en.md、LICENSE
├── scripts/
│   ├── build_terrain.py        # 步驟 1–4 一鍵執行
│   ├── check_terrain.py        # 驗證圖磚
│   └── decompress_terrain.py   # 解壓縮圖磚
├── docs/                       # 詳細說明文件
├── terrain-for-cesium/         # 圖磚成果與本機預覽頁
│   ├── index.html、server.js
│   ├── nginx/                  # Docker nginx 預覽（docker-compose.yml、default.conf）
│   ├── tpe_districts.geojson   # 預覽頁顯示的臺北市邊界
│   └── tpe_dem_20m_2020/       # 臺北市地形圖磚（執行後產生，未納入 repo）
├── data/
│   ├── dem/                    # 來源 DEM（需自行下載，未納入 repo）
│   └── boundary/               # 裁切範圍
│       └── tpe_districts.geojson       # 臺北市 12 行政區
└── output/                     # 裁切後的 DEM（執行後產生，未納入 repo）
```

## 文件

- [詳細流程](docs/terrain-workflow.md)：各步驟手動執行、部署與 Cesium 載入、座標系與高程基準、常見問題（含範圍邊界的限制）
- [Docker 映像 `tumgis/ctb-quantized-mesh` 說明](docs/ctb-quantized-mesh.md)

## 常見問題

| 問題 | 說明 |
|---|---|
| Cesium 出現 `Invalid typed array length` | 圖磚被壓縮兩層，見[常見問題 1](docs/terrain-workflow.md#1-cesium-出現-invalid-typed-array-length) |
| 範圍外也有高度 | 三角網內插與簡化的特性，見[常見問題 2](docs/terrain-workflow.md#2-範圍外也有高度) |
| 與 GPS 高程、Google 3D Tiles 等資料有高度落差 | DEM 為 TWVD2001 正高，Cesium 會當成橢球高，見[座標系與高程基準](docs/terrain-workflow.md#座標系與高程基準) |
| Git Bash 找不到 `/data` 下的檔案 | 在指令前加 `MSYS_NO_PATHCONV=1`，或改用 PowerShell |

## 授權

程式碼與文件採用 [MIT License](LICENSE)。資料的授權見[資料來源](#資料來源)。

本專案由作者與 [Claude](https://www.anthropic.com/claude) 協作開發。
