export default function StatusChip({ state }) {
  return <span className={`chip ${state}`}>{state}</span>;
}
