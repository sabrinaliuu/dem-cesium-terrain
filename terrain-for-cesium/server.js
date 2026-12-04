// 靜態檔案伺服器:提供本資料夾內的頁面與 Cesium 地形圖磚
// .terrain 照原樣回應;檔頭為 gzip(1f 8b)時加上 Content-Encoding: gzip,未壓縮與壓縮版皆可使用
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = __dirname;
const PORT = Number(process.env.PORT) || 8090;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.terrain': 'application/vnd.quantized-mesh',
};

http
  .createServer((req, res) => {
    let urlPath;
    try {
      urlPath = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    } catch {
      res.writeHead(400).end();
      return;
    }
    let filePath = path.normalize(path.join(ROOT, urlPath));
    if (filePath !== ROOT && !filePath.startsWith(ROOT + path.sep)) {
      res.writeHead(403).end();
      return;
    }
    if (urlPath.endsWith('/')) filePath = path.join(filePath, 'index.html');

    fs.stat(filePath, (err, stat) => {
      if (err || !stat.isFile()) {
        res.writeHead(404, { 'Access-Control-Allow-Origin': '*' }).end();
        return;
      }
      const ext = path.extname(filePath).toLowerCase();
      const headers = {
        'Content-Type': MIME[ext] || 'application/octet-stream',
        'Content-Length': stat.size,
        'Access-Control-Allow-Origin': '*',
      };
      if (ext !== '.terrain') {
        res.writeHead(200, headers);
        fs.createReadStream(filePath).pipe(res);
        return;
      }
      fs.readFile(filePath, (readErr, data) => {
        if (readErr) {
          res.writeHead(500, { 'Access-Control-Allow-Origin': '*' }).end();
          return;
        }
        if (data[0] === 0x1f && data[1] === 0x8b) headers['Content-Encoding'] = 'gzip';
        res.writeHead(200, headers);
        res.end(data);
      });
    });
  })
  .listen(PORT, () => {
    console.log(`Serving ${ROOT} at http://localhost:${PORT}/`);
  });
