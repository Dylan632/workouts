export interface Activity {
  run_id: number
  name: string
  distance: number // meters
  moving_time: string // "H:MM:SS"
  type:
    | 'Run'
    | 'Ride'
    | 'Hike'
    | 'Walk'
    | 'Swim'
    | 'WeightTraining'
    | 'Badminton'
    | 'StairStepper'
    | 'Basketball'
    | 'HighIntensityIntervalTraining'
    | 'Elliptical'
    | string
  start_date: string
  start_date_local: string
  location_country: string | null
  summary_polyline: string | null
  average_heartrate: number | null
  average_speed: number // m/s
  elevation_gain: number | null
  source: string
  streak: number
}

export type SportFilter = 'all' | 'Run' | 'Ride' | 'Hike' | 'Walk' | 'Swim' | 'Gym'
export type WorkoutType =
  | 'WeightTraining'
  | 'Badminton'
  | 'StairStepper'
  | 'Basketball'
  | 'HighIntensityIntervalTraining'
  | 'Elliptical'
export const WORKOUT_TYPES: WorkoutType[] = [
  'WeightTraining',
  'Badminton',
  'StairStepper',
  'Basketball',
  'HighIntensityIntervalTraining',
  'Elliptical',
]

export type BestEffortKey = '5K' | '10K' | 'Half Marathon' | 'Marathon'

export interface BestEffortEntry {
  label: string
  time: string
  seconds: number
  activity_id: number
}

export interface BestEffortsData {
  source: string
  updated_at: string
  efforts: Partial<Record<BestEffortKey, BestEffortEntry | null>>
}
