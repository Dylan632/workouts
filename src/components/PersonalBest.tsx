import type { Activity, BestEffortKey, BestEffortsData } from '../types'
import { useLocale } from '../hooks/useLocale'
import { parseMovingTime } from '../hooks/useActivities'
import rawBestEfforts from '../static/best_efforts.json'

interface PersonalBestProps {
  activities: Activity[]
  onSelectActivity?: (a: Activity | null) => void
}

function formatTime(seconds: number): string {
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  const s = Math.floor(seconds % 60)
  if (h > 0) return `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
  return `${m}:${String(s).padStart(2, '0')}`
}

const DISTANCES: { key: BestEffortKey; min: number; max: number }[] = [
  { key: '5K', min: 4.8, max: 5.5 },
  { key: '10K', min: 9.5, max: 11 },
  { key: 'Half Marathon', min: 20, max: 22.5 },
  { key: 'Marathon', min: 41, max: 44 },
]

const bestEffortsData = rawBestEfforts as BestEffortsData

export function PersonalBest({ activities, onSelectActivity }: PersonalBestProps) {
  const { locale } = useLocale()

  const labels: Record<BestEffortKey, string> = locale === 'zh'
    ? { '5K': '5公里', '10K': '10公里', 'Half Marathon': '半程马拉松', 'Marathon': '全程马拉松' }
    : { '5K': '5K', '10K': '10K', 'Half Marathon': 'Half Marathon', 'Marathon': 'Marathon' }

  const hasOfficial =
    bestEffortsData?.source === 'strava' &&
    DISTANCES.some(({ key }) => Boolean(bestEffortsData.efforts?.[key]))

  const byId = new Map(activities.map(a => [a.run_id, a]))

  // Fallback only when Strava official Best Efforts are unavailable
  const runs = hasOfficial
    ? []
    : activities.filter(a => a.type === 'Run' && a.summary_polyline && a.summary_polyline.length > 20)

  const bests = DISTANCES.map(({ key, min, max }) => {
    if (hasOfficial) {
      const entry = bestEffortsData.efforts?.[key] ?? null
      if (!entry) return { key, activity: null as Activity | null, time: 0, display: '--' }
      const activity = byId.get(entry.activity_id) ?? null
      return { key, activity, time: entry.seconds, display: formatTime(entry.seconds) }
    }
    const matching = runs.filter(a => {
      const km = a.distance / 1000
      if (km < min || km > max) return false
      // Filter out GPS drift: pace must be reasonable (3:00/km ~ 8:00/km)
      const time = parseMovingTime(a.moving_time)
      const pacePerKm = time / km // seconds per km
      return pacePerKm >= 180 && pacePerKm <= 480 // 3min/km to 8min/km
    })
    if (matching.length === 0) return { key, activity: null as Activity | null, time: 0, display: '--' }
    const best = matching.reduce((b, a) => {
      return parseMovingTime(a.moving_time) < parseMovingTime(b.moving_time) ? a : b
    })
    const secs = parseMovingTime(best.moving_time)
    return { key, activity: best, time: secs, display: formatTime(secs) }
  })

  const hasBests = bests.some(b => b.time > 0)
  if (!hasBests) return null

  return (
    <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-xl px-4 py-3 transition-all duration-300 hover:shadow-lg hover:shadow-[var(--color-accent)]/5 hover:border-[var(--color-accent)]/30 hover:bg-[var(--color-accent)]/5">
      <h3 className="text-sm font-semibold flex items-center gap-1.5 mb-2">
        <svg className="w-4 h-4 text-[var(--color-accent)]" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M5 3v4M3 5h4M6 17v4m-2-2h4m5-16l2.286 6.857L21 12l-5.714 2.143L13 21l-2.286-6.857L5 12l5.714-2.143L13 3z" />
        </svg>
        {locale === 'zh' ? '个人最佳' : 'Personal Best'}
        {hasOfficial && (
          <span
            className="ml-auto text-[10px] font-normal text-[var(--color-muted)]"
            title={locale === 'zh' ? '同步自 Strava 官方 Best Efforts（含中途停表总用时）' : 'Synced from Strava official Best Efforts (elapsed time)'}
          >
            Strava
          </span>
        )}
      </h3>

      <div className="divide-y divide-[var(--color-border)]">
        {bests.map(({ key, activity, time, display }) => {
          const tooltip = activity
            ? `${activity.start_date_local.slice(0, 10)} · ${activity.name} (${(activity.distance / 1000).toFixed(2)} km)`
            : undefined
          return (
            <div
              key={key}
              title={tooltip}
              className={`flex items-center justify-between py-1.5 ${
                activity ? 'cursor-pointer hover:bg-[var(--color-bg)] -mx-2 px-2 rounded-lg transition-colors' : ''
              }`}
              onClick={() => activity && onSelectActivity?.(activity)}
            >
              <span className="text-xs text-[var(--color-text)]">{labels[key]}</span>
              <span className={`text-xs font-mono font-bold ${time > 0 ? 'text-[var(--color-accent)]' : 'text-[var(--color-muted)]'}`}>
                {display}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
