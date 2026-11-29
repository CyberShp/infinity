const express = require('express');
const path = require('path');

const app = express();
const PORT = Number(process.env.PORT) || 3000;
const HOST = '0.0.0.0';
const ROOT_DIR = __dirname;

app.disable('x-powered-by');

const STATIC_OPTS = {
  index: ['index.html'],
  extensions: ['html'],
  dotfiles: 'ignore',
  etag: true,
  lastModified: true
};

const D3_BUNDLE_PATH = path.join(ROOT_DIR, 'node_modules', 'd3', 'dist', 'd3.min.js');
app.get(['/sim/vendor/d3.min.js', '/vendor/d3.min.js'], (_req, res) => {
  res.sendFile(D3_BUNDLE_PATH);
});

// Mount ONLY explicit public asset/client directories (never ROOT_DIR, preventing
// URL-encoded traversal into assets_inbox/, tools/, or repo metadata).
for (const pubDir of ['sim', 'game', 'assets', 'src']) {
  app.use('/' + pubDir, express.static(path.join(ROOT_DIR, pubDir), STATIC_OPTS));
}

const PUBLIC_ROOT_FILES = new Set([
  '/index.html',
  '/legacy.html',
  '/atmosphere.css',
  '/atmosphere.js',
  '/menu.css',
  '/menu.js',
  '/menu-panels.css',
  '/menu-panels.js',
  '/vortex-renderer.js'
]);

app.get('/', (_req, res) => {
  res.sendFile(path.join(ROOT_DIR, 'index.html'));
});

app.get('/index', (_req, res) => {
  res.sendFile(path.join(ROOT_DIR, 'index.html'));
});

app.get('/legacy', (_req, res) => {
  res.sendFile(path.join(ROOT_DIR, 'legacy.html'));
});

app.get(Array.from(PUBLIC_ROOT_FILES), (req, res) => {
  res.sendFile(path.join(ROOT_DIR, req.path.slice(1)));
});

app.get('/health', (_req, res) => {
  res.status(200).json({ ok: true });
});

app.use((req, res) => {
  // SPA HTML fallback only for extensionless navigation routes outside private prefixes
  let decoded = req.path || '';
  try {
    decoded = decodeURIComponent(decoded);
  } catch (_) {
    return res.status(400).send('Bad Request');
  }
  const lower = decoded.toLowerCase();
  if (
    lower.startsWith('/assets_inbox') ||
    lower.startsWith('/tools') ||
    path.extname(lower) !== ''
  ) {
    return res.status(404).send('Not Found');
  }
  if (req.accepts('html')) {
    return res.sendFile(path.join(ROOT_DIR, 'index.html'));
  }
  return res.status(404).send('Not Found');
});

if (require.main === module) {
  app.listen(PORT, HOST, () => {
    console.log(`Static server listening at http://${HOST}:${PORT}`);
  });
}

module.exports = app;
