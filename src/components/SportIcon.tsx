interface SportIconProps {
  type: string
  className?: string
}

const EMOJI_ICONS: Record<string, string> = {
  Run: '🏃',
  Ride: '🚴',
  Hike: '🥾',
  Walk: '🚶',
  Swim: '🏊',
  WeightTraining: '🏋️',
  Badminton: '🏸',
  Basketball: '🏀',
  HighIntensityIntervalTraining: '🔥',
}

export function SportIcon({ type, className = 'w-4 h-4' }: SportIconProps) {
  if (type === 'StairStepper') {
    return (
      <svg
        className={`inline-block align-[-0.18em] shrink-0 ${className}`}
        viewBox="0 0 24 24"
        fill="none"
        stroke="#3b82f6"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {/* Base + 3 rising stair steps */}
        <path d="M3 20h18" />
        <path d="M4 20v-3h4v-3h4v-3h4v9" />
        {/* Upright handrail & console */}
        <path d="M16 11V5.5L20 4" />
        <path d="M16 8h-2.5" />
      </svg>
    )
  }

  if (type === 'Elliptical') {
    return (
      <svg
        className={`inline-block align-[-0.18em] shrink-0 ${className}`}
        viewBox="0 0 24 24"
        fill="none"
        stroke="#8b5cf6"
        strokeWidth={2}
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden="true"
      >
        {/* Base rail */}
        <path d="M3 20h18" />
        {/* Flywheel */}
        <circle cx="7.5" cy="16" r="3" />
        {/* Pedal crank */}
        <path d="M10.5 16h6" />
        {/* Front console post */}
        <path d="M17.5 20L16.5 6.5L19.5 5" />
        {/* Moving swing arm */}
        <path d="M13.5 16L11.5 6" />
      </svg>
    )
  }

  return <span aria-hidden="true">{EMOJI_ICONS[type] ?? '📌'}</span>
}
