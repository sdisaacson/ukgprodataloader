const UNITS = ["B", "KB", "MB", "GB", "TB"];

export function formatBytes(n) {
  let size = Number(n);
  for (const unit of UNITS) {
    if (size < 1024 || unit === "TB") {
      return unit === "B" ? `${size.toFixed(0)} ${unit}` : `${size.toLocaleString(undefined, { maximumFractionDigits: 1 })} ${unit}`;
    }
    size /= 1024;
  }
}
