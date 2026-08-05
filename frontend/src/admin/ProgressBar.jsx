export default function ProgressBar({ progress, label }) {
  const pct = Math.max(0, Math.min(100, Math.round((progress ?? 0) * 100)))
  return (
    <div className="flex flex-col gap-1.5">
      {label && <div className="text-[12.5px] text-muted">{label}</div>}
      <div className="h-2 w-full overflow-hidden rounded-full bg-border">
        <div
          className="h-full rounded-full bg-emerald-600 transition-[width] duration-300 ease-out"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
