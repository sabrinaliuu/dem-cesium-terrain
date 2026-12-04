"""檢查 quantized-mesh 圖磚資料夾的壓縮狀態、結構完整性與各層級高程範圍。
用法:python scripts/check_terrain.py <圖磚資料夾>
"""
import gzip
import os
import struct
import sys


def _parse(b):
    """解析一個未壓縮的 quantized-mesh 圖磚,回傳 (最低高程, 最高高程);結構不符時拋出例外。"""
    min_h, max_h = struct.unpack_from('<2f', b, 24)
    pos = 88
    vc = struct.unpack_from('<I', b, pos)[0]
    pos += 4 + vc * 6
    isz = 4 if vc > 65536 else 2
    if pos % isz:
        pos += isz - pos % isz
    tc = struct.unpack_from('<I', b, pos)[0]
    pos += 4 + tc * 3 * isz
    for _ in range(4):  # 西、南、東、北邊緣頂點
        c = struct.unpack_from('<I', b, pos)[0]
        pos += 4 + c * isz
    while pos < len(b):  # 擴充區塊
        pos += 5 + struct.unpack_from('<I', b, pos + 1)[0]
    if pos != len(b):
        raise ValueError(f'結構長度 {pos} 與檔案大小 {len(b)} 不符')
    return min_h, max_h


def check(root):
    """檢查 root 內所有 .terrain。

    回傳 dict:
      gzip   gzip 壓縮的圖磚數
      raw    未壓縮的圖磚數
      bad    解析失敗的 (路徑, 原因) 清單
      levels {層級: (最低高程, 最高高程, 圖磚數)}
    """
    levels, gz, raw, bad = {}, 0, 0, []
    for dirpath, _, files in os.walk(root):
        for f in files:
            if not f.endswith('.terrain'):
                continue
            p = os.path.join(dirpath, f)
            with open(p, 'rb') as fi:
                b = fi.read()
            is_gzip = b[:2] == b'\x1f\x8b'
            if is_gzip:
                gz += 1
            else:
                raw += 1
            try:
                if is_gzip:
                    b = gzip.decompress(b)
                min_h, max_h = _parse(b)
            except Exception as e:
                bad.append((p, str(e)))
                continue
            z = int(os.path.relpath(p, root).split(os.sep)[0])
            lo, hi, n = levels.get(z, (min_h, max_h, 0))
            levels[z] = (min(lo, min_h), max(hi, max_h), n + 1)
    return {'gzip': gz, 'raw': raw, 'bad': bad, 'levels': levels}


def report(result):
    """把 check() 的結果印出來。"""
    print(f"gzip 壓縮 {result['gzip']} 個,未壓縮 {result['raw']} 個,解析失敗 {len(result['bad'])} 個")
    for p, e in result['bad'][:10]:
        print('  失敗:', p, e)
    for z in sorted(result['levels']):
        lo, hi, n = result['levels'][z]
        print(f'L{z:2d}: {n:5d} 個  高程 {lo:9.2f} ~ {hi:9.2f} m')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    report(check(sys.argv[1]))
