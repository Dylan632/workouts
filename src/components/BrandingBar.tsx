import siteMetadata from '../static/site-metadata'
import { REPO_URL } from '../config'

interface BrandingBarProps {
  className?: string
}

const DISPLAY_URL = (siteMetadata.siteUrl || REPO_URL)
  .replace(/^https?:\/\//, '')
  .replace(/\/$/, '')

export function BrandingBar({ className = '' }: BrandingBarProps) {
  return (
    <div className={`export-only items-center gap-2 ${className}`.trim()}>
      <span
        className="w-7 h-7 rounded-full flex items-center justify-center shrink-0 border border-[var(--color-border)] bg-[var(--color-bg)]"
        aria-hidden="true"
      >
        <svg className="w-4 h-4 text-[var(--color-run)]" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={2.2} strokeLinecap="round" strokeLinejoin="round">
          <path d="M3 12h4l2.5-6 4 12 2.5-6H21" />
        </svg>
      </span>
      <div className="flex flex-col gap-0.5 leading-tight">
        <span className="text-xs font-bold tracking-tight text-[var(--color-text)]">
          WORKOUT<span className="text-[var(--color-run)]">.</span>LOG
        </span>
        <span className="text-[10px] text-[var(--color-muted)]">{DISPLAY_URL}</span>
      </div>
    </div>
  )
}
