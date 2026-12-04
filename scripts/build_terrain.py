"""由 DEM 與範圍邊界產生 Cesium quantized-mesh 地形圖磚。

流程:gdalwarp 依邊界裁切 → ctb-tile 產生圖磚與 layer.json → 就地解壓縮圖磚(加 --gzip 時略過)→ 驗證。
gdalwarp 與 ctb-tile 在 Docker 映像 tumgis/ctb-quantized-mesh 內執行。

用法:
  python scripts/build_terrain.py <SRC_DEM> <BOUNDARY> <NAME> [--gzip] [--dem-dir DIR] [--out-dir DIR] [--workdir DIR] [--image IMAGE] [--force]

範例:
  python scripts/build_terrain.py "data/dem/不分幅_台灣20MDEM(2020)/全台不分幅121分帶_含4離島(龜山島_綠島_蘭嶼_小琉球).tif" data/boundary/tpe_districts.geojson tpe_dem_20m_2020

輸出(路徑相對於 --workdir):
  <dem-dir>/<NAME>.tif       裁切後的 DEM
  <out-dir>/<NAME>/          圖磚與 layer.json(預設未壓縮;加 --gzip 時為 gzip 壓縮)
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

from check_terrain import check, report
from decompress_terrain import decompress

DEFAULT_IMAGE = 'tumgis/ctb-quantized-mesh:latest'
NODATA = '-32767'


def fail(msg):
    sys.exit(f'錯誤:{msg}')


def to_container(path, workdir):
    """把 workdir 底下的本機路徑轉成容器內 /data 底下的路徑。"""
    rel = os.path.relpath(os.path.abspath(path), workdir)
    if rel.startswith('..') or os.path.isabs(rel):
        fail(f'{path} 不在工作目錄 {workdir} 底下,容器無法存取')
    return '/data/' + rel.replace(os.sep, '/')


def docker(image, workdir, args):
    """在容器內執行指令,工作目錄掛載為 /data;失敗時結束程式。"""
    cmd = ['docker', 'run', '--rm', '-v', f'{workdir}:/data', '-w', '/data', image] + args
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    result = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr, file=sys.stderr)
        fail(f'容器指令失敗:{" ".join(args[:1])}')
    return result.stdout


def prepare_dir(path):
    """建立空的輸出資料夾;已存在時先清空。"""
    if os.path.isdir(path):
        shutil.rmtree(path)
    os.makedirs(path, exist_ok=True)


def verify(path, expect_gzip):
    """驗證圖磚資料夾,印出結果;壓縮狀態不符或有解析失敗時結束程式。"""
    result = check(path)
    report(result)
    total = result['gzip'] + result['raw']
    if total == 0:
        fail(f'{path} 內沒有圖磚')
    if result['bad']:
        fail(f'{path} 有 {len(result["bad"])} 個圖磚解析失敗')
    expected = result['gzip'] if expect_gzip else result['raw']
    if expected != total:
        fail(f'{path} 的壓縮狀態不一致(gzip {result["gzip"]} 個、未壓縮 {result["raw"]} 個)')
    lowest = min(lo for lo, _, _ in result['levels'].values())
    if lowest < -1000:
        print(f'警告:最低高程 {lowest:.2f} m,可能有 NoData 未被正確處理')
    return total


def main():
    parser = argparse.ArgumentParser(
        description='由 DEM 與範圍邊界產生 Cesium quantized-mesh 地形圖磚。',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split('用法:')[1],
    )
    parser.add_argument('src_dem', help='來源 DEM(GeoTIFF,需有投影與 NoData)')
    parser.add_argument('boundary', help='裁切範圍(GeoJSON 多邊形,任意座標系)')
    parser.add_argument('name', help='成果名稱,用於輸出檔名與資料夾名')
    parser.add_argument('--gzip', action='store_true', help='保留 ctb-tile 的 gzip 壓縮圖磚,不解壓縮(伺服器只加 Content-Encoding: gzip 時使用)')
    parser.add_argument('--dem-dir', default='output/dem', help='裁切後 DEM 的輸出資料夾(預設 output/dem)')
    parser.add_argument('--out-dir', default='terrain-for-cesium', help='圖磚輸出的上層資料夾(預設 terrain-for-cesium)')
    parser.add_argument('--workdir', default='.', help='掛載進容器的工作目錄,所有輸入輸出都必須在其底下(預設目前目錄)')
    parser.add_argument('--image', default=DEFAULT_IMAGE, help=f'Docker 映像(預設 {DEFAULT_IMAGE})')
    parser.add_argument('--force', action='store_true', help='輸出已存在時覆蓋')
    args = parser.parse_args()

    if not re.fullmatch(r'[A-Za-z0-9_.-]+', args.name):
        fail('NAME 只能包含英數字、底線、句點與連字號')

    workdir = os.path.abspath(args.workdir)
    src = os.path.abspath(os.path.join(workdir, args.src_dem))
    boundary = os.path.abspath(os.path.join(workdir, args.boundary))
    dem_out = os.path.abspath(os.path.join(workdir, args.dem_dir, f'{args.name}.tif'))
    tiles = os.path.abspath(os.path.join(workdir, args.out_dir, args.name))

    for p in (src, boundary):
        if not os.path.isfile(p):
            fail(f'找不到 {p}')
    src_c, boundary_c, dem_c, tiles_c = (to_container(p, workdir) for p in (src, boundary, dem_out, tiles))
    if os.path.exists(dem_out) and not args.force:
        fail(f'{dem_out} 已存在,加上 --force 才會覆蓋')
    if os.path.isdir(tiles) and os.listdir(tiles) and not args.force:
        fail(f'{tiles} 已存在且有內容,加上 --force 才會清空重建')

    if shutil.which('docker') is None:
        fail('找不到 docker 指令')
    if subprocess.run(['docker', 'info'], capture_output=True).returncode != 0:
        fail('無法連線到 Docker,請先啟動 Docker Desktop')
    if subprocess.run(['docker', 'image', 'inspect', args.image], capture_output=True).returncode != 0:
        fail(f'找不到 Docker 映像 {args.image},請先執行 docker pull {args.image}')

    print(f'[1/4] 依範圍裁切 DEM → {dem_out}')
    os.makedirs(os.path.dirname(dem_out), exist_ok=True)
    docker(args.image, workdir, [
        'gdalwarp', '-q', '-overwrite',
        '-cutline', boundary_c, '-crop_to_cutline',
        '-dstnodata', NODATA,
        src_c, dem_c,
    ])
    info = docker(args.image, workdir, ['gdalinfo', '-mm', dem_c])
    size = re.search(r'Size is (\d+), (\d+)', info)
    minmax = re.search(r'Computed Min/Max=([-\d.]+),([-\d.]+)', info)
    if size:
        print(f'      尺寸 {size.group(1)} x {size.group(2)}')
    if minmax:
        print(f'      高程 {float(minmax.group(1)):.2f} ~ {float(minmax.group(2)):.2f} m')

    print(f'[2/4] 產生地形圖磚 → {tiles}')
    prepare_dir(tiles)
    docker(args.image, workdir, ['ctb-tile', '-f', 'Mesh', '-C', '-N', '-o', tiles_c, dem_c])
    docker(args.image, workdir, ['ctb-tile', '-f', 'Mesh', '-C', '-N', '-l', '-o', tiles_c, dem_c])

    if args.gzip:
        print('[3/4] 略過解壓縮(指定 --gzip)')
    else:
        print(f'[3/4] 就地解壓縮圖磚 → {tiles}')
        decompress(tiles)

    print('[4/4] 驗證圖磚')
    total = verify(tiles, expect_gzip=args.gzip)

    kind = 'gzip 壓縮' if args.gzip else '未壓縮'
    print(f'完成:共 {total} 個{kind}圖磚 → {tiles}')


if __name__ == '__main__':
    main()
