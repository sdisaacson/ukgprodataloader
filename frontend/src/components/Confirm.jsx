import { useEffect, useRef } from "react";

// Modal confirmation dialog (native <dialog>). Esc and backdrop clicks close
// without acting; the filled button is the confirming action.
export default function Confirm({ open, onClose, onConfirm, confirmLabel, busy, children }) {
  const ref = useRef(null);

  useEffect(() => {
    if (open && ref.current && !ref.current.open) ref.current.showModal();
    if (!open && ref.current?.open) ref.current.close();
  }, [open]);

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      onClick={(e) => { if (e.target === ref.current) onClose(); }}
    >
      <div style={{ maxWidth: "28rem" }}>
        {children}
        <div style={{ display: "flex", gap: "0.75rem", justifyContent: "flex-end", marginTop: "1rem" }}>
          <button type="button" onClick={onConfirm} disabled={busy}>{confirmLabel}</button>
          {/* autofocus: reflexive Enter must mean Back, never the destructive action */}
          <button type="button" className="secondary" onClick={onClose} autoFocus>Back</button>
        </div>
      </div>
    </dialog>
  );
}
