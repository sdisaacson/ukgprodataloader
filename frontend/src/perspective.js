// Shared loader for the self-hosted perspective 5.12 assets served by the
// backend at /files-static (the no-bundler stack). Module scripts execute
// once per URL; the client import is cached in a promise.

let clientPromise = null;

export function loadScript(src) {
  return new Promise((resolve, reject) => {
    const existing = document.querySelector(`script[src="${src}"]`);
    if (existing) {
      if (existing.dataset.loaded === "true") resolve();
      else existing.addEventListener("load", () => resolve());
      existing.addEventListener("error", () => reject(new Error(`failed to load ${src}`)));
      return;
    }
    const s = document.createElement("script");
    s.type = "module";
    s.src = src;
    s.onload = () => { s.dataset.loaded = "true"; resolve(); };
    s.onerror = () => reject(new Error(`failed to load ${src}`));
    document.head.appendChild(s);
  });
}

export function loadStylesheet(href) {
  if (document.querySelector(`link[href="${href}"]`)) return;
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = href;
  document.head.appendChild(link);
}

export function loadClient() {
  clientPromise ??= (async () => {
    loadStylesheet("/files-static/viewer/dist/css/themes.css");
    await loadScript("/files-static/viewer/dist/cdn/perspective-viewer.js");
    await loadScript("/files-static/viewer-datagrid/dist/cdn/perspective-viewer-datagrid.js");
    // charts plugin: registering it adds the chart views to the viewer's
    // plugin bar alongside the grid
    await loadScript("/files-static/viewer-charts/dist/cdn/perspective-viewer-charts.js");
    // variable specifier: the bundler must leave this runtime import alone
    const url = "/files-static/client/dist/cdn/perspective.js";
    return await import(/* @vite-ignore */ url);
  })();
  return clientPromise;
}
