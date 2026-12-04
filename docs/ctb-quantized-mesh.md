# Docker 映像 `tumgis/ctb-quantized-mesh` 說明

`tumgis/ctb-quantized-mesh` 是把 DEM 轉成 CesiumJS 地形圖磚的工具映像（Debian 10），內含：

- **cesium-terrain-builder（ctb）0.4.1**：支援 quantized-mesh 輸出，主要指令為 `ctb-tile`。
- **GDAL 2.4.0**：裁切、重新投影、格式轉換等指令。

本專案用它執行裁切（`gdalwarp`）與產生地形圖磚（`ctb-tile`），完整流程見 [詳細流程](terrain-workflow.md)。

## 執行方式

```powershell
docker pull tumgis/ctb-quantized-mesh
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest <指令> <參數>
```

- `-v "${PWD}:/data"`：把目前資料夾掛載為容器內的 `/data`，容器只能存取掛載進去的檔案。
- `-w /data`：指令中的相對路徑以此為準。
- 連續執行多個指令時用 `sh -c "指令1 && 指令2"`。
- 在 Git Bash 執行時，於 `docker run` 前加上 `MSYS_NO_PATHCONV=1`，避免 `/data` 被轉成 Windows 路徑。

## ctb-tile：產生圖磚

```
ctb-tile [options] GDAL_DATASOURCE
```

來源可以是任何 GDAL 讀得懂的柵格（GeoTIFF、VRT 等），投影不限。

### 常用參數

| 參數 | 說明 | 預設值 |
|---|---|---|
| `-o <dir>` | 輸出資料夾，**需事先建立** | 工作目錄 |
| `-f <format>` | `Mesh`（quantized-mesh-1.0）、`Terrain`（heightmap-1.0），或 GDAL 格式 | `Terrain` |
| `-C` | 補齊 CesiumJS 需要的第 0 級根圖磚 | 不補 |
| `-N` | 寫入頂點法線，供地形光影使用（僅 `Mesh`） | 不寫入 |
| `-l` | 只產生 `layer.json` | — |
| `-s` / `-e` | 起始（最細）／結束（最粗）層級 | 自動／0 |
| `-g <factor>` | `Mesh` 網格簡化係數，越大檔案越小、精度越低 | 1.0 |
| `-R` | 不覆蓋已存在的圖磚，適合中斷後續跑 | 覆蓋 |
| `-p <profile>` | `geodetic`（EPSG:4326）或 `mercator`（EPSG:3857） | `geodetic` |

完整參數請執行 `ctb-tile --help`。

### 網格簡化（`-g`）

`-g` 是 `Mesh` 圖磚的**簡化程度**，不是解析度。

`ctb-tile` 先在每個圖磚取 65 × 65 個高度點，再刪掉不必要的頂點：頂點偏離兩側頂點連線的程度未達容許誤差就刪除。容許誤差隨層級減半，並乘上 `-g`：

```
容許誤差 ≈ 77,067 m × g ÷ 2^層級      （L14、g = 1 時約 4.7 m）
```

臺北市範例的實測（705 個圖磚）：

| `-g` | L14 容許誤差 | 總頂點數 | 未壓縮 | gzip | 市界內平均誤差 | 西側河道邊界外 200–500 m 有高度的比例 |
|---|---|---|---|---|---|---|
| 0.25 | 約 1.2 m | 496,768 | 13.3 MB | 3.9 MB | 2.28 m | 0.6% |
| 0.5 | 約 2.35 m | 329,519 | 8.7 MB | 2.8 MB | 2.34 m | 1.8% |
| 1（預設） | 約 4.7 m | 176,956 | 4.7 MB | 1.6 MB | 2.54 m | 41.9% |
| 2 | 約 9.4 m | 87,683 | 2.3 MB | 0.85 MB | 3.07 m | 44.7% |
| 4 | 約 19 m | 49,627 | 1.3 MB | 0.51 MB | 4.38 m | 47.0% |

- **解析度不受 `-g` 影響**：取樣間距由來源 DEM（20 m）與最細層級決定，L14 約 17 m。`-g` 再小也只是保留全部 65 × 65 個點，不會比來源 DEM 更細。
- **檔案大小約與 `-g` 成反比**：`-g` 減半，頂點數與檔案大小接近加倍；頂點變多也會增加 Cesium 的下載、解碼與繪製負擔。
- **市界內精度在 `-g` ≤ 1 時幾乎不變**：誤差主要來自重新取樣到約 17 m 格點，簡化的影響很小；`-g` ≥ 2 時誤差才明顯變大。
- **低落差邊界的緩坡在 `-g` ≤ 0.5 時大幅縮短**，見[詳細流程：常見問題 2](terrain-workflow.md#2-範圍外也有高度)。
- 在意平原、河道邊界外的緩坡時用 `-g 0.5`；只在意範圍內的地形時，預設 `-g 1` 即可。

實測方式：以 `-f Mesh -C -N` 產生各組圖磚，在每個 L14 圖磚取 33 × 33 個點，由三角網內插高度。市界內誤差為與所在 DEM 格點的差（不含邊界旁的格點）；邊界外比例為市界內側高度 < 5 m 的西側邊界外，|高度| > 0.5 m 的取樣點比例。

依據：ctb quantized-mesh 分支的 [MeshTiler.cpp](https://github.com/ahuarte47/cesium-terrain-builder/blob/master-quantized-mesh/src/MeshTiler.cpp)（容許誤差計算）、[HeightFieldChunker.hpp](https://github.com/ahuarte47/cesium-terrain-builder/blob/master-quantized-mesh/src/HeightFieldChunker.hpp)（頂點保留條件，Chunked LOD），L0 估計公式移植自 Cesium [TerrainProvider.js](https://github.com/CesiumGS/cesium/blob/main/packages/engine/Source/Core/TerrainProvider.js)。

### 本專案用法

需執行兩次：第一次產生圖磚，第二次加 `-l` 產生 `layer.json`。

```powershell
mkdir terrain-for-cesium/tpe_dem_20m_2020
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest sh -c "ctb-tile -f Mesh -C -N -o terrain-for-cesium/tpe_dem_20m_2020 output/dem/tpe_dem_20m_2020.tif && ctb-tile -f Mesh -C -N -l -o terrain-for-cesium/tpe_dem_20m_2020 output/dem/tpe_dem_20m_2020.tif"
```

## 其他工具

| 指令 | 用途 |
|---|---|
| `ctb-extents` | 輸出各層級圖磚涵蓋範圍（GeoJSON），可預估圖磚數量 |
| `ctb-info`、`ctb-export` | 檢視／匯出單一 heightmap（`Terrain`）圖磚；Mesh 圖磚請改用 [`check_terrain.py`](../scripts/check_terrain.py) |
| `gdalinfo` | 查看投影、範圍、解析度、NoData（`-mm` 計算最小最大值） |
| `gdalwarp` | 裁切（`-cutline`）、重新投影（`-t_srs`） |
| `gdal_translate` | 格式轉換、切出子範圍、修改 NoData |
| `gdalbuildvrt` | 把多個分幅 DEM 組成 VRT，可直接交給 `ctb-tile` |
| `ogr2ogr` | 向量資料轉換，例如轉換邊界檔座標系 |

## 注意事項

1. **圖磚為 gzip 壓縮**（副檔名 `.terrain`）：`build_terrain.py` 預設會再解壓縮（加 `--gzip` 時保留壓縮）；壓縮版部署到會即時 gzip 的伺服器時，Cesium 會出現 `Invalid typed array length`，詳見[詳細流程：常見問題 1](terrain-workflow.md#1-cesium-出現-invalid-typed-array-length)。
2. **NoData 區域會變成 0 m**：邊界外附近仍會因三角網內插而有高度，詳見 [詳細流程：常見問題 2](terrain-workflow.md#2-範圍外也有高度)。
3. **高程不做基準轉換**：來源為 TWVD2001 正高，圖磚中也是正高，詳見 [詳細流程：座標系與高程基準](terrain-workflow.md#座標系與高程基準)。
4. **GDAL 版本較舊（2.4）**：需要新功能時可在本機用新版 GDAL 做前處理。

## 參考資料

- [Docker Hub：tumgis/ctb-quantized-mesh](https://hub.docker.com/r/tumgis/ctb-quantized-mesh)
- [cesium-terrain-builder-docker（TUM GIS）](https://github.com/tum-gis/cesium-terrain-builder-docker)
- [cesium-terrain-builder](https://github.com/geo-data/cesium-terrain-builder)
- [quantized-mesh 格式規格](https://github.com/CesiumGS/quantized-mesh)
- [GDAL 官方文件](https://gdal.org/)
