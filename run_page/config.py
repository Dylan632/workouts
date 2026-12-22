import os
from collections import namedtuple
import yaml

# getting content root directory
current = os.path.dirname(os.path.realpath(__file__))
parent = os.path.dirname(current)

OUTPUT_DIR = os.path.join(parent, "activities")
GPX_FOLDER = os.path.join(parent, "GPX_OUT")
TCX_FOLDER = os.path.join(parent, "TCX_OUT")
FIT_FOLDER = os.path.join(parent, "FIT_OUT")
ENDOMONDO_FILE_DIR = os.path.join(parent, "Workouts")
FOLDER_DICT = {
    "gpx": GPX_FOLDER,
    "tcx": TCX_FOLDER,
    "fit": FIT_FOLDER,
}
SQL_FILE = os.path.join(parent, "run_page", "data.db")
JSON_FILE = os.path.join(parent, "src", "static", "activities.json")
BEST_EFFORTS_FILE = os.path.join(parent, "src", "static", "best_efforts.json")
SYNCED_FILE = os.path.join(parent, "imported.json")
SYNCED_ACTIVITY_FILE = os.path.join(parent, "synced_activity.json")
NAME_MAPPING_FILE = os.path.join(FIT_FOLDER, "name_mapping.json")

# TODO: Move into nike_sync NRC THINGS


BASE_TIMEZONE = "Asia/Shanghai"
UTC_TIMEZONE = "UTC"

start_point = namedtuple("start_point", "lat lon")
run_map = namedtuple("polyline", "summary_polyline")

TYPE_DICT = {
    "running": "Run",
    "RUN": "Run",
    "Run": "Run",
    "cycling": "Ride",
    "CYCLING": "Ride",
    "Ride": "Ride",
    "indoor_cycling": "Indoor Ride",
    "walking": "Walk",
    "hiking": "Hike",
    "Walk": "Walk",
    "Hike": "Hike",
    "Swim": "Swim",
    "rowing": "Rowing",
    "RoadTrip": "RoadTrip",
    "flight": "Flight",
}

MAPPING_TYPE = ["Hike", "Walk", "Ride", "Rowing", "Run", "Swim", "RoadTrip"]


try:
    with open("config.yaml") as f:
        _config = yaml.safe_load(f)
except:
    _config = {}


def config(*keys):
    def safeget(dct, *keys):
        for key in keys:
            try:
                dct = dct[key]
            except KeyError:
                return None
        return dct

    return safeget(_config, *keys)


# add more type here
WORKOUT_RAW_TYPES = (
    "WeightTraining",
    "Badminton",
    "StairStepper",
    "Basketball",
    "HighIntensityIntervalTraining",
    "Elliptical",
)

TYPE_DICT = {
    "running": "Run",
    "RUN": "Run",
    "Run": "Run",
    "VirtualRun": "VirtualRun",
    "track_running": "Run",
    "trail_running": "Trail Run",
    "TrailRun": "Trail Run",
    "cycling": "Ride",
    "CYCLING": "Ride",
    "Ride": "Ride",
    "EBikeRide": "Ride",
    "GravelRide": "Ride",
    "MountainBikeRide": "Ride",
    "E-Bike": "Ride",
    "road_biking": "Ride",
    "Road Bike": "Ride",
    "Mountain Bike": "Ride",
    "VirtualRide": "VirtualRide",
    "indoor_cycling": "Indoor Ride",
    "Indoor Bike ": "Indoor Ride",
    "walking": "Walk",
    "Walk": "Walk",
    "hiking": "Hike",
    "Hike": "Hike",
    "Swim": "Swim",
    "swimming": "Swim",
    "Pool Swim": "Swim",
    "Open Water": "Swim",
    "WeightTraining": "WeightTraining",
    "Badminton": "Badminton",
    "StairStepper": "StairStepper",
    "Basketball": "Basketball",
    "HighIntensityIntervalTraining": "HighIntensityIntervalTraining",
    "Elliptical": "Elliptical",
}

MAPPING_TYPE = [
    "Run",
    "VirtualRun",
    "Trail Run",
    "Ride",
    "VirtualRide",
    "Indoor Ride",
    "Walk",
    "Hike",
    "Swim",
    "WeightTraining",
    "Badminton",
    "StairStepper",
    "Basketball",
    "HighIntensityIntervalTraining",
    "Elliptical",
]

MIN_RUN_DISTANCE_METERS = 1500
MIN_WALK_DISTANCE_METERS = 3000
MIN_RIDE_DISTANCE_METERS = 10000
MIN_WEIGHT_TRAINING_SECONDS = 1200
MIN_OTHER_WORKOUT_SECONDS = 600

STRAVA_GARMIN_TYPE_DICT = {
    "Hike": "hiking",
    "Run": "running",
    "EBikeRide": "cycling",
    "VirtualRide": "VirtualRide",
    "Walk": "walking",
    "Swim": "swimming",
}
