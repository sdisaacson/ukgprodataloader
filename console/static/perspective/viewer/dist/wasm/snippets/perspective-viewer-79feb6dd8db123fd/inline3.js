
export function clipboard_write(mimetype, data) {
    if (!globalThis.ClipboardItem || !globalThis.navigator?.clipboard?.write) {
        throw new Error("Clipboard API unavailable");
    }

    return navigator.clipboard.write([new ClipboardItem({ [mimetype]: data })]);
}
