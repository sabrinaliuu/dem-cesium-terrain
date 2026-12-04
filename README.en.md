# DEM to Cesium Terrain Tiles

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE) [![CesiumJS](https://img.shields.io/badge/CesiumJS-1.123-6caddf.svg)](https://cesium.com/platform/cesiumjs/) [![Format: quantized-mesh](https://img.shields.io/badge/format-quantized--mesh--1.0-blue.svg)](https://github.com/CesiumGS/quantized-mesh) [![Python 3](https://img.shields.io/badge/Python-3-3776ab.svg?logo=python&logoColor=white)](https://www.python.org/) [![Docker](https://img.shields.io/badge/Docker-ctb--quantized--mesh-2496ed.svg?logo=docker&logoColor=white)](https://hub.docker.com/r/tumgis/ctb-quantized-mesh)

[繁體中文](README.md) | **English**

Clip a GeoTIFF Digital Elevation Model (DEM) to any boundary and convert it into [quantized-mesh](https://github.com/CesiumGS/quantized-mesh) terrain tiles that [CesiumJS](https://cesium.com/platform/cesiumjs/) can load directly. **No Cesium ion required — fully self-hosted and offline-capable.**

One command runs clip → tile → decompress → validate. Swap the input DEM and boundary to build terrain for any region. The example uses Taiwan's 2020 nationwide 20 m DEM from the Ministry of the Interior (MOI), clipped to **Taipei City (`tpe_dem_20m_2020`)**.

> The detailed docs in [`docs/`](docs/) are written in Traditional Chinese.

## Data sources

| Data | Provider | Specification |
|---|---|---|
| [2020 20 m grid Digital Terrain Model (DTM) of Taiwan and outlying islands](https://data.gov.tw/dataset/138563) | Department of Land Administration, Ministry of the Interior (MOI), Taiwan | Aerial photogrammetry; 20 m grid, Float32; horizontal TWD97 TM2-121, vertical TWVD2001 orthometric height |
| [Taipei City district boundaries](https://data.gov.tw/dataset/121199) (`data/boundary/tpe_districts.geojson`) | Taipei City Government | 12 district polygons; source CRS TWD97, converted to CRS84 GeoJSON |
| Preview basemap: orthophoto (PHOTO2) | National Land Surveying and Mapping Center (NLSC), MOI | WMTS (`wmts.nlsc.gov.tw`) |

All data above are released under the [Open Government Data License, version 1.0](https://data.gov.tw/license). Terrain tiles produced by this workflow are derived from this DEM; credit the Ministry of the Interior, Taiwan when using them.

## Workflow

```mermaid
flowchart LR
    A[Source DEM<br/>GeoTIFF] --> C[gdalwarp<br/>clip to boundary]
    B[Boundary<br/>GeoJSON] --> C
    C --> D[ctb-tile<br/>quantized-mesh + layer.json]
    D --> E[Decompress<br/>skipped with --gzip]
    E --> F[check_terrain<br/>validate]
    F --> G[Deploy<br/>load with CesiumTerrainProvider]
```

## Quick start

### 1. Requirements

| Tool | Purpose |
|---|---|
| Docker Desktop + image `tumgis/ctb-quantized-mesh` | Provides GDAL 2.4 and `ctb-tile` (`docker pull tumgis/ctb-quantized-mesh`) |
| Python 3 | Runs the scripts (standard library only) |
| Node.js | Local preview (optional) |

Start Docker Desktop before running `docker` commands or `build_terrain.py`.

```powershell
git clone https://github.com/sabrinaliuu/dem-cesium-terrain.git
cd dem-cesium-terrain
docker pull tumgis/ctb-quantized-mesh
```

### 2. Download the source DEM

Source DEMs are large and not included in the repo. Download the MOI 20 m DEM from the [Taiwan Government Open Data Platform](https://data.gov.tw/dataset/138563) and place it under `data/dem/`. See [`data/dem/README.md`](data/dem/README.md) (Chinese) for the file to download and the expected folder layout.

The Taipei example uses `data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif`.

### 3. Build tiles

```powershell
python scripts/build_terrain.py <SRC_DEM> <BOUNDARY> <NAME> [--gzip] [--force]
```

Taipei example:

```powershell
python scripts/build_terrain.py "data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif" data/boundary/tpe_districts.geojson tpe_dem_20m_2020
```

Run all commands from the project root. Deployment is manual.

| Argument | Description |
|---|---|
| `<SRC_DEM>` | Source DEM (GeoTIFF with CRS and NoData) |
| `<BOUNDARY>` | Clip boundary (GeoJSON polygon, any CRS) |
| `<NAME>` | Output name; letters, digits, underscore, dot and hyphen only |
| `--gzip` | Keep gzip-compressed tiles (for servers that only add `Content-Encoding: gzip`); tiles are uncompressed by default |
| `--dem-dir DIR` | Output folder for the clipped DEM, default `output/dem` |
| `--out-dir DIR` | Parent folder for tile output, default `terrain-for-cesium` |
| `--workdir DIR` | Working directory mounted into the container, default current directory; all inputs and outputs must be under it |
| `--image IMAGE` | Docker image, default `tumgis/ctb-quantized-mesh:latest` |
| `--force` | Overwrite existing output; without it the script stops when output exists |

Output:

| Path | Content |
|---|---|
| `output/dem/<NAME>.tif` | Clipped DEM |
| `terrain-for-cesium/<NAME>/` | Tiles and `layer.json` (uncompressed by default; gzip-compressed with `--gzip`) |

Taipei example: 705 tiles across levels 0–14, about 4.7 MB uncompressed.

### 4. Preview

Tiles are not included in the repo. Build them with step 3 before previewing:

| Method | Command | URL |
|---|---|---|
| Node static server | `node terrain-for-cesium/server.js` | http://localhost:8090/ |
| Docker nginx (on-the-fly gzip) | `docker compose -f terrain-for-cesium/nginx/docker-compose.yml up -d` | http://localhost:8091/ |

### 5. Load in Cesium

```js
const terrainProvider = await Cesium.CesiumTerrainProvider.fromUrl('./tpe_dem_20m_2020');
viewer.terrainProvider = terrainProvider;
```

For nginx configuration and choosing between compressed and uncompressed tiles, see [the workflow docs](docs/terrain-workflow.md#步驟-5部署與載入) (Chinese).

## Project structure

```
dem-cesium-terrain/
├── README.md, README.en.md, LICENSE
├── scripts/
│   ├── build_terrain.py        # Steps 1–4 in one command
│   ├── check_terrain.py        # Validate tiles
│   └── decompress_terrain.py   # Decompress tiles
├── docs/                       # Detailed docs (Chinese)
├── terrain-for-cesium/         # Tile output and preview page
│   ├── index.html, server.js
│   ├── nginx/                  # Docker nginx preview (docker-compose.yml, default.conf)
│   ├── tpe_districts.geojson   # Taipei boundary shown on the preview page
│   └── tpe_dem_20m_2020/       # Taipei terrain tiles (generated, not in repo)
├── data/
│   ├── dem/                    # Source DEMs (download separately, not in repo)
│   └── boundary/               # Clip boundaries
│       └── tpe_districts.geojson       # Taipei's 12 districts
└── output/                     # Clipped DEMs (generated, not in repo)
```

## Documentation

- [Workflow](docs/terrain-workflow.md): running each step manually, deployment and loading in Cesium, coordinate systems and height datums, troubleshooting (including boundary limitations)
- [Docker image `tumgis/ctb-quantized-mesh`](docs/ctb-quantized-mesh.md)

## Troubleshooting

| Problem | Explanation |
|---|---|
| Cesium reports `Invalid typed array length` | Tiles are gzip-compressed twice; see [FAQ 1](docs/terrain-workflow.md#1-cesium-出現-invalid-typed-array-length) |
| Terrain outside the boundary is raised | A result of triangle interpolation and simplification; see [FAQ 2](docs/terrain-workflow.md#2-範圍外也有高度) |
| Heights are offset from GPS or Google 3D Tiles | The DEM stores TWVD2001 orthometric heights, while Cesium treats them as WGS84 ellipsoidal heights; see [Coordinate systems and height datums](docs/terrain-workflow.md#座標系與高程基準) |
| Git Bash cannot find files under `/data` | Prefix the command with `MSYS_NO_PATHCONV=1`, or use PowerShell |

## License

Code and documentation are released under the [MIT License](LICENSE). For data licenses, see [Data sources](#data-sources).

Developed by the author together with [Claude](https://www.anthropic.com/claude).
