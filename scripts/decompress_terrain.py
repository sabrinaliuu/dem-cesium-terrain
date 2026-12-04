"""將 ctb-tile 輸出的 gzip 圖磚解壓縮;未指定輸出資料夾時就地覆寫。
用法:python scripts/decompress_terrain.py <來源資料夾> [輸出資料夾]
"""
import gzip
import os
import shutil
import sys


def decompress(src, dst=None):
    """解壓縮 src 內所有 .terrain 到 dst(預設為 src 本身),其他檔案照原樣複製,回傳圖磚數。"""
    dst = src if dst is None else dst
    count = 0
    for root, _, files in os.walk(src):
        out = os.path.join(dst, os.path.relpath(root, src))
        os.makedirs(out, exist_ok=True)
        for f in files:
            s, d = os.path.join(root, f), os.path.join(out, f)
            if f.endswith('.terrain'):
                with open(s, 'rb') as fi:
                    data = fi.read()
                if data[:2] == b'\x1f\x8b':
                    data = gzip.decompress(data)
                with open(d, 'wb') as fo:
                    fo.write(data)
                count += 1
            elif os.path.abspath(s) != os.path.abspath(d):
                shutil.copy2(s, d)
    return count


if __name__ == '__main__':
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    dst = sys.argv[2] if len(sys.argv) == 3 else sys.argv[1]
    n = decompress(sys.argv[1], dst)
    print(f'已輸出 {n} 個圖磚到 {dst}')
