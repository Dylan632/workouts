import { useEffect, useRef } from 'react'
import mapboxgl from 'mapbox-gl'
import 'mapbox-gl/dist/mapbox-gl.css'
import * as polyline from '@mapbox/polyline'
import type { Activity } from '../types'
import { MAPBOX_TOKEN } from '../config'
import { useLocale } from '../hooks/useLocale'

interface RouteMapProps {
  activities: Activity[]
  selectedActivity?: Activity | null
  dark?: boolean
  onClearSelection?: () => void
}

export function RouteMap({ activities, selectedActivity, dark, onClearSelection }: RouteMapProps) {
  const { locale } = useLocale()
  const mapContainer = useRef<HTMLDivElement>(null)
  const map = useRef<mapboxgl.Map | null>(null)
  const mapReady = useRef(false)
  const activitiesRef = useRef(activities)
  const selectedRef = useRef(selectedActivity)

  activitiesRef.current = activities
  selectedRef.current = selectedActivity

  const style = dark !== false
    ? 'mapbox://styles/mapbox/dark-v11'
    : 'mapbox://styles/mapbox/light-v11'

  const updateRoutes = useRef(() => {
    const m = map.current
    if (!m || !mapReady.current) return

    if (m.getLayer('routes')) m.removeLayer('routes')
    if (m.getSource('routes')) m.removeSource('routes')
    if (m.getLayer('selected')) m.removeLayer('selected')
    if (m.getSource('selected')) m.removeSource('selected')

    const selected = selectedRef.current
    const acts = activitiesRef.current

    // If a single activity is selected, show only that route highlighted
    if (selected?.summary_polyline) {
      const coords = polyline
        .decode(selected.summary_polyline)
        .map(([lat, lng]) => [lng, lat])

      m.addSource('selected', {
        type: 'geojson',
        data: {
          type: 'Feature',
          properties: {},
          geometry: { type: 'LineString', coordinates: coords },
        },
      })

      m.addLayer({
        id: 'selected',
        type: 'line',
        source: 'selected',
        paint: {
          'line-color': selected.type === 'Run' ? '#f97316' : selected.type === 'Ride' ? '#3b82f6' : selected.type === 'Hike' ? '#22c55e' : selected.type === 'Walk' ? '#14b8a6' : '#a855f7',
          'line-width': 3,
          'line-opacity': 0.9,
        },
      })

      const bounds = new mapboxgl.LngLatBounds()
      for (const c of coords) bounds.extend(c as [number, number])
      m.fitBounds(bounds, { padding: 50, maxZoom: 14 })
      return
    }

    // Otherwise show all routes
    const features = acts
      .filter((a) => a.summary_polyline)
      .map((a) => {
        const coords = polyline
          .decode(a.summary_polyline!)
          .map(([lat, lng]) => [lng, lat])
        return {
          type: 'Feature' as const,
          properties: { type: a.type },
          geometry: {
            type: 'LineString' as const,
            coordinates: coords,
          },
        }
      })

    if (features.length === 0) return

    m.addSource('routes', {
      type: 'geojson',
      data: {
        type: 'FeatureCollection',
        features,
      },
    })

    m.addLayer({
      id: 'routes',
      type: 'line',
      source: 'routes',
      paint: {
        'line-color': [
          'match',
          ['get', 'type'],
          'Run', '#f97316',
          'Ride', '#3b82f6',
          'Hike', '#22c55e',
          'Walk', '#14b8a6',
          'Swim', '#06b6d4',
          '#a855f7',
        ],
        'line-width': 1.5,
        'line-opacity': 0.6,
      },
    })

    // Fit bounds to majority of routes (ignore outliers)
    const allCoords: [number, number][] = []
    for (const f of features) {
      if (f.geometry.coordinates.length > 0) {
        allCoords.push(f.geometry.coordinates[0] as [number, number])
      }
    }

    if (allCoords.length === 0) return

    const trimPct = 0.1
    const trimCount = Math.floor(allCoords.length * trimPct)

    const lngs = allCoords.map((c) => c[0]).sort((a, b) => a - b)
    const lats = allCoords.map((c) => c[1]).sort((a, b) => a - b)

    const bounds = new mapboxgl.LngLatBounds(
      [lngs[trimCount], lats[trimCount]],
      [lngs[lngs.length - 1 - trimCount], lats[lats.length - 1 - trimCount]]
    )

    m.fitBounds(bounds, { padding: 30, maxZoom: 13 })
  })

  useEffect(() => {
    if (!mapContainer.current || !MAPBOX_TOKEN) return

    mapboxgl.accessToken = MAPBOX_TOKEN
    mapReady.current = false
    const m = new mapboxgl.Map({
      container: mapContainer.current,
      style,
      language: locale === 'zh' ? 'zh-Hans' : 'en',
      center: [121.4, 31.2],
      zoom: 10,
    })
    map.current = m

    m.addControl(new mapboxgl.NavigationControl(), 'top-right')
    m.addControl(new mapboxgl.FullscreenControl(), 'top-right')

    m.on('style.load', () => {
      mapReady.current = true
      updateRoutes.current()
    })

    return () => {
      m.remove()
      map.current = null
      mapReady.current = false
    }
  }, [dark, locale, style])

  useEffect(() => {
    if (mapReady.current) {
      updateRoutes.current()
    }
  }, [activities, selectedActivity])

  if (!MAPBOX_TOKEN) {
    return (
      <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-xl overflow-hidden h-[280px] flex items-center justify-center p-4 text-center text-xs text-[var(--color-muted)]">
        {locale === 'zh'
          ? '未配置 Mapbox Token，请在 GitHub Secrets 中添加 MAPBOX_TOKEN 后重新部署。'
          : 'Mapbox token missing. Add MAPBOX_TOKEN in GitHub Secrets and redeploy.'}
      </div>
    )
  }

  return (
    <div className="bg-[var(--color-card)] border border-[var(--color-border)] rounded-xl overflow-hidden h-[280px] relative">
      {selectedActivity && (
        <button
          onClick={onClearSelection}
          className="absolute top-3 left-3 z-10 px-3 py-1.5 bg-[var(--color-card)] border border-[var(--color-border)] rounded-lg text-xs font-medium shadow-md hover:bg-[var(--color-bg)] transition-colors flex items-center gap-1"
        >
          <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
            <path strokeLinecap="round" strokeLinejoin="round" d="M10 19l-7-7m0 0l7-7m-7 7h18" />
          </svg>
          Overview
        </button>
      )}
      <div ref={mapContainer} className="w-full h-full" />
    </div>
  )
}
