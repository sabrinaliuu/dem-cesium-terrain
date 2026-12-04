# DEM 轉 Cesium 地形圖磚：詳細流程

本文件說明 [`scripts/build_terrain.py`](../scripts/build_terrain.py) 各步驟的內容與手動執行方式，以及部署、高程基準與常見問題。快速執行方式見 [README](../README.md)。

文中範例都以 **臺北市（`tpe_dem_20m_2020`）** 為例，指令皆在專案根目錄以 PowerShell 執行。

---

## 目錄

1. [流程總覽](#流程總覽)
2. [需要的資料](#需要的資料)
3. [步驟 1：依範圍裁切 DEM](#步驟-1依範圍裁切-dem)
4. [步驟 2：產生地形圖磚](#步驟-2產生地形圖磚)
5. [步驟 3：解壓縮圖磚](#步驟-3解壓縮圖磚)
6. [步驟 4：驗證圖磚](#步驟-4驗證圖磚)
7. [步驟 5：部署與載入](#步驟-5部署與載入)
8. [本機預覽頁](#本機預覽頁)
9. [座標系與高程基準](#座標系與高程基準)
10. [常見問題](#常見問題)

---

## 流程總覽

```
全區 DEM (GeoTIFF) ─┐
                    ├─ 步驟 1 gdalwarp 裁切 ─→ 範圍 DEM (GeoTIFF)
範圍邊界 (GeoJSON) ─┘                              │
                                                   ▼
                                  步驟 2 ctb-tile ─→ 地形圖磚（gzip 壓縮）+ layer.json
                                                   │
                                  步驟 3 解壓縮   ─→ 未壓縮圖磚（就地覆寫），伺服器可選擇即時 gzip
                                                   │
                                  步驟 4 驗證 → 步驟 5 部署，Cesium 以 CesiumTerrainProvider 載入
```

### 參數對照

以下用三個名稱代表每次要替換的內容：

| 參數 | 說明 | 臺北市範例 |
|---|---|---|
| `<SRC_DEM>` | 來源 DEM（GeoTIFF，需有投影與 NoData） | `data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif` |
| `<BOUNDARY>` | 裁切範圍（GeoJSON 多邊形，任意座標系） | `data/boundary/tpe_districts.geojson` |
| `<NAME>` | 成果名稱，用於檔名與資料夾名 | `tpe_dem_20m_2020` |

---

## 需要的資料

### 1. 來源 DEM

- 格式：GeoTIFF，單波段。
- 必須帶有投影資訊與 NoData 值；建議使用浮點數（Float32）以保留公分精度。
- 範圍需完整涵蓋要裁切的邊界。

臺北市範例使用內政部 2020 年版全臺 20 公尺 DEM：

| 項目 | 值 |
|---|---|
| 資料型態 | Float32 |
| 解析度 | 20 m |
| 投影 | TM2 中央經線 121°（TM2-121） |
| NoData | -32767 |
| 海面 | NoData |

### 2. 範圍邊界

- 格式：GeoJSON（Polygon 或 MultiPolygon），可包含多個要素，裁切時取聯集。
- 座標系不需與 DEM 相同，`gdalwarp` 會自動轉換。

臺北市範例使用 `data/boundary/tpe_districts.geojson`：12 個行政區，座標系為經緯度（CRS84）。

---

## 步驟 1：依範圍裁切 DEM

用 `gdalwarp` 以邊界多邊形裁切，邊界外填 NoData，輸出範圍縮到邊界外框。輸出資料夾 `output/dem` 必須先建立：

```powershell
mkdir output/dem
```

**通用指令**

```powershell
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest gdalwarp -cutline "<BOUNDARY>" -crop_to_cutline -dstnodata -32767 "<SRC_DEM>" "output/dem/<NAME>.tif"
```

**臺北市範例**

```powershell
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest gdalwarp -cutline data/boundary/tpe_districts.geojson -crop_to_cutline -dstnodata -32767 "data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif" output/dem/tpe_dem_20m_2020.tif
```

| 參數 | 說明 |
|---|---|
| `-cutline` | 裁切用的多邊形 |
| `-crop_to_cutline` | 輸出範圍縮到多邊形外框；輸出格網沿用來源格網，不重新取樣 |
| `-dstnodata -32767` | 多邊形外的像元填入 NoData |

**檢查結果**

```powershell
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest gdalinfo -stats output/dem/tpe_dem_20m_2020.tif
```

確認座標系、`Pixel Size`、`NoData Value=-32767` 與來源相同，高程範圍合理（臺北市範例約 -3.02 ～ 1116.59 m）。

> `gdalinfo -stats` 會在旁邊產生 `.aux.xml` 統計檔，不需要可直接刪除。

---

## 步驟 2：產生地形圖磚

用 `ctb-tile` 產生 quantized-mesh 圖磚。需執行兩次：第一次產生圖磚，第二次加 `-l` 產生 `layer.json`。輸出資料夾必須先建立。

**通用指令**

```powershell
mkdir "terrain-for-cesium/<NAME>"
```

```powershell
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest sh -c "ctb-tile -f Mesh -C -N -o terrain-for-cesium/<NAME> output/dem/<NAME>.tif && ctb-tile -f Mesh -C -N -l -o terrain-for-cesium/<NAME> output/dem/<NAME>.tif"
```

**臺北市範例**

```powershell
mkdir terrain-for-cesium/tpe_dem_20m_2020
```

```powershell
docker run --rm -v "${PWD}:/data" -w /data tumgis/ctb-quantized-mesh:latest sh -c "ctb-tile -f Mesh -C -N -o terrain-for-cesium/tpe_dem_20m_2020 output/dem/tpe_dem_20m_2020.tif && ctb-tile -f Mesh -C -N -l -o terrain-for-cesium/tpe_dem_20m_2020 output/dem/tpe_dem_20m_2020.tif"
```

| 參數 | 說明 |
|---|---|
| `-f Mesh` | 輸出 quantized-mesh 格式（Cesium 建議的地形格式） |
| `-C` | 補齊 CesiumJS 需要的根圖磚（第 0 級兩個圖磚），讓 Cesium 能正常載入 |
| `-N` | 加入頂點法線（`octvertexnormals`），Cesium 可做地形光影 |
| `-l` | 只產生 `layer.json` |
| `-o` | 輸出資料夾 |

**輸出結構**

```
terrain-for-cesium/<NAME>/
├── layer.json             # 圖磚描述：格式、擴充、各層級可用範圍
├── 0/0/0.terrain          # {z}/{x}/{y}.terrain，TMS 編號、EPSG:4326 切分
├── 0/1/0.terrain
├── ...
└── 14/...
```

- 最大層級由 `ctb-tile` 依來源解析度自動決定，20 m DEM 為第 14 級。
- **每個 `.terrain` 都已經過 gzip 壓縮**（檔頭為 `1f 8b`），預設會在步驟 3 解壓縮。
- 臺北市範例：第 0–14 級共 705 個圖磚，約 1.6 MB。

---

## 步驟 3：解壓縮圖磚

`build_terrain.py` 預設會就地解壓縮，輸出未壓縮圖磚；加 `--gzip` 時略過此步驟，保留 `ctb-tile` 的壓縮輸出。兩種版本的資料夾名稱都是 `<NAME>`，部署方式的差異見[步驟 5](#伺服器設定)。

把每個 `.terrain` 解開 gzip 並就地覆寫，`layer.json` 不變。指定第二個參數時改為輸出到另一個資料夾，其他檔案照原樣複製。

使用 [`scripts/decompress_terrain.py`](../scripts/decompress_terrain.py)（只用 Python 標準函式庫）。

**臺北市範例**

```powershell
python scripts/decompress_terrain.py terrain-for-cesium/tpe_dem_20m_2020
```

臺北市範例：705 個圖磚，未壓縮約 4.7 MB。

---

## 步驟 4：驗證圖磚

部署前確認三件事：

1. 圖磚的壓縮狀態符合產生時的選擇（步驟 3）。
2. 每個圖磚都能完整解析，結構長度與檔案大小相符。
3. 各層級高程範圍合理，沒有 NoData（-32767）造成的異常值。

使用 [`scripts/check_terrain.py`](../scripts/check_terrain.py)，可同時處理壓縮版與未壓縮版（只用 Python 標準函式庫）。

**臺北市範例**

```powershell
python scripts/check_terrain.py terrain-for-cesium/tpe_dem_20m_2020
```

預期結果：

- 未壓縮版顯示「gzip 壓縮 0 個」，壓縮版（`--gzip`）顯示「未壓縮 0 個」。
- 解析失敗 0 個。
- 最細層級的高程範圍接近步驟 1 的 DEM 統計值。臺北市範例第 14 級為 -2.97 ～ 1114.72 m；若出現接近 -32767 的值，表示 NoData 沒有被正確處理。

---

## 步驟 5：部署與載入

把圖磚資料夾放到網站根目錄下，對外路徑即為資料夾名稱（如 `/tpe_dem_20m_2020/`）。

### 伺服器設定

瀏覽器只會依 `Content-Encoding: gzip` 標頭解開「一層」壓縮，Cesium 需要拿到未壓縮的 quantized-mesh 資料。伺服器需依圖磚版本做對應處理，本專案兩種伺服器的做法如下：

| 部署的圖磚 | 需要的處理 | `server.js`（Node） | nginx（`nginx/default.conf`） |
|---|---|---|---|
| **未壓縮版**（預設） | 1. 不壓縮，原樣傳輸（傳輸量較大） | 不需另外設定 | 設定 1 |
| **未壓縮版**（預設） | 2. 即時 gzip：伺服器壓一層 → 瀏覽器解一層 | 不支援 | 設定 2（預設啟用） |
| 壓縮版（`--gzip`，`ctb-tile` 原始輸出） | 3. 不再壓縮，只對 `.terrain` 加 `Content-Encoding: gzip` | 不需另外設定（依檔頭自動加標頭） | 設定 3 |

### 壓縮版與未壓縮版的比較

| 項目 | 未壓縮版（預設） | 壓縮版（`--gzip`） |
|---|---|---|
| 磁碟占用 | 較大 | 較小（範例約為未壓縮的 1/3） |
| 伺服器設定 | 不需設定；要省流量可開即時 gzip | 必須只加 `Content-Encoding: gzip`，不可再壓縮 |
| 設定出錯時 | 仍可顯示，只是流量較大 | Cesium 解析失敗，載不出地形 |

**預設採用未壓縮版**：伺服器設定單純，出錯也能顯示。磁碟空間吃緊，或伺服器專門提供地形時，可加 `--gzip` 改用壓縮版。

### nginx 設定參考

未壓縮版由 nginx 即時 gzip（設定 2）：

```nginx
location /tpe_dem_20m_2020/ {
    root /usr/share/nginx/html;

    types {
        application/vnd.quantized-mesh terrain;
        application/json               json;
    }

    gzip on;
    gzip_types application/vnd.quantized-mesh application/json;
    gzip_min_length 512;
    gzip_vary on;
}
```

- `types`：nginx 不認得 `.terrain`，需指定 MIME 才能壓縮。
- 設定 1、3 見 [`default.conf`](../terrain-for-cesium/nginx/default.conf)。

### 在 Cesium 載入

```js
const terrainProvider = await Cesium.CesiumTerrainProvider.fromUrl('./tpe_dem_20m_2020');
viewer.terrainProvider = terrainProvider;
```

### 檢查回應標頭

```powershell
curl.exe -sI -H "Accept-Encoding: gzip" http://<主機>/tpe_dem_20m_2020/0/0/0.terrain
```

- 設定 2、3 應看到 `Content-Encoding: gzip`，設定 1 則沒有。
- 換版後仍看到舊地形時，是瀏覽器快取，請強制重新整理或使用無痕視窗。

---

## 本機預覽頁

`terrain-for-cesium/` 內附一個不需安裝套件的預覽頁，可在部署前確認地形。圖磚未納入 repo，預覽前需先執行 `build_terrain.py`（或[步驟 1–3](#步驟-1依範圍裁切-dem)）產生。

| 檔案 | 說明 |
|---|---|
| `index.html` | CesiumJS 頁面，以國土測繪中心正射影像為底圖，可開關地形與臺北市邊界、調整垂直誇張、點擊查高程 |
| `tpe_districts.geojson` | 預覽頁繪製的範圍邊界（CRS84），與 `data/boundary/tpe_districts.geojson` 相同 |

換成其他地形時，修改 `index.html` 內的 `TERRAIN_URL`、`BOUNDARY_URL` 與初始鏡頭位置即可。

### Node（`server.js`）

Node 靜態伺服器；壓縮版圖磚自動加 `Content-Encoding: gzip`，兩種版本皆可預覽。

```powershell
node terrain-for-cesium/server.js
```

開啟 http://localhost:8090/ 。

### nginx（Docker）

預設採設定 2（即時 gzip）；設定 1、3 見 `default.conf` 註解。啟動前 `terrain-for-cesium/tpe_dem_20m_2020/` 必須已存在，否則會掛載空資料夾，頁面載不到地形；需搭配未壓縮版圖磚，壓縮版請改用 `server.js` 或設定 3。

```powershell
docker compose -f terrain-for-cesium/nginx/docker-compose.yml up -d
docker compose -f terrain-for-cesium/nginx/docker-compose.yml down
```

開啟 http://localhost:8091/ 。

---

## 座標系與高程基準

### 平面座標：不需要先轉換

來源 DEM 可直接使用原本的投影（臺北市範例為 TM2-121）。`ctb-tile` 切圖時會自行重新投影到 EPSG:4326（即 `layer.json` 的 `"projection"`）；先用 `gdalwarp` 轉換反而會多取樣一次、精度略差。範圍邊界的座標系也不需與 DEM 相同。

只有 GDAL 讀不出來源投影時，才需以 `gdalwarp -s_srs <來源 EPSG> -t_srs EPSG:4326` 指定並轉換，可用 `gdalinfo` 確認。

### 高程基準：正高與橢球高

臺灣 DEM 的高程多為 **TWVD2001 正高**（從平均海水面起算），Cesium 則把高度視為 **WGS84 橢球高**（從橢球面起算），兩者相差一個大地起伏值。本流程不做轉換，正高原樣寫入圖磚：

```
真實世界                           Cesium 裡
──────────────────────────         ──────────────────────────
地面 ● 9.56 m（從海平面起算）
                                    地面 ● 放在橢球面往上 9.56 m
海平面 ───────────
   ↑ 大地起伏值                     （Cesium 不知道有海平面）
橢球面 ═══════════                  橢球面 ═══════════
```

- **顯示的高程正確**：存入 9.56 m，讀出也是 9.56 m，即 TWVD2001 正高。
- **地表位置有偏移**：與真實世界相差一個大地起伏值。

地形、底圖、貼地圖層與同為正高的資料會一起偏移，彼此位置一致；只有混入以橢球高定位的資料（GPS／無人機原始高程、Google 3D Tiles、Cesium OSM Buildings、Cesium World Terrain），或需要絕對高度時才會有落差。需要橢球高時，可在步驟 1 以 `gdalwarp` 加入大地起伏網格（如 EGM2008 或臺灣大地起伏模型）轉換，網格檔需另外下載。

### 讀取地面高程

建議用 `sampleTerrainMostDetailed()` 讀取最細層級。`globe.getHeight()`、`scene.pickPosition()` 讀的是畫面上的圖磚，遠處可能是粗層級，也會受垂直誇張與模型表面影響。

```js
const [sample] = await Cesium.sampleTerrainMostDetailed(viewer.terrainProvider, [cartographic]);
// sample.height 為最細層級的高程，即 DEM 的正高（經圖磚重新取樣）
```

最細層級仍有重新取樣與三角網簡化的誤差：臺北市範例平均約 2.5 m，95% 在 8.5 m 以內，最大約 32 m（見 [`-g` 實測](ctb-quantized-mesh.md#網格簡化-g)）。

---

## 常見問題

### 1. Cesium 出現 `Invalid typed array length`

```
RangeError: Invalid typed array length: 8894653434
```

**原因：** 圖磚被壓縮兩層，瀏覽器只解開一層，Cesium 把仍是 gzip 的資料當成 quantized-mesh 解析。常見於伺服器即時 gzip，卻部署了壓縮版圖磚。

**處理：** 改部署未壓縮版，或改用設定 3（見[伺服器設定](#伺服器設定)）。

### 2. 範圍外也有高度

**現象：** 邊界外為 NoData，轉成圖磚後應為 0 m，但邊界附近仍讀到高度。

**原因：** 頂點之間以直線內插，邊界內的高度會以斜坡延伸到邊界外的頂點才降到 0 m：

```
高度
500 m ●  ← 頂點 A（邊界內，山上）
        ╲
         ╲  ← 直線斜坡
250 m     ╲ ← 邊界在這裡，地表仍有 250 m
           ╲
  0 m        ● ← 頂點 B（邊界外，NoData → 0 m）
   ──────┼──────────
        邊界
```

- **層級越粗，斜坡越長**：臺北市範例中，高度 > 5 m 的斜坡最遠延伸 L8 約 3.5 km、L14 約 24 m；斜視角時遠處使用粗層級，較明顯。
- **低落差邊界會被抹平**：`ctb-tile` 會刪掉偏離小於容許誤差（L14 約 4.7 m）的頂點，邊界頂點的偏離約為高度差的一半，因此高度差小於約 9 m 的邊界（如西側淡水河、新店溪沿岸）會成為緩坡，邊界外 500 m 內仍有高度，見 [`-g` 說明](ctb-quantized-mesh.md#網格簡化-g)。

**處理：**

| 方式 | 做法 | 注意事項 |
|---|---|---|
| A. 擴大裁切範圍 | 邊界外擴 5–10 km 裁切 | 圖磚增加；提升範圍內地形正確度，但現象移到新範圍外緣沒有消失 |
| B. 前端裁掉範圍外 | Cesium 1.117+ 以 `ClippingPolygonCollection`（`inverse: true`）只顯示邊界內 | 範圍外不顯示地表 |
| C. 調小 `-g` | 以 `-g 0.5` 產生 | 圖磚約 1.9 倍；只改善低落差邊界 |

方式 B 的範例：

```js
// positions：邊界經緯度轉成的 Cesium.Cartesian3 陣列
viewer.scene.globe.clippingPolygons = new Cesium.ClippingPolygonCollection({
  polygons: [new Cesium.ClippingPolygon({ positions })],
  inverse: true, // 保留多邊形內，裁掉多邊形外
});
```

> 臺北市範例目前採用市界裁切，並沒有做任何上述處理，因此現象仍存在，但不影響展示。
