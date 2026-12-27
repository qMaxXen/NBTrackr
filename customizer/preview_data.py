from core.api import (
    ApiState, BlindResult, EyeThrow, InformationMessage, PlayerPosition, Prediction,
)
import math

PREVIEW_PREDICTIONS = (
    Prediction(chunk_x=-149, chunk_z=-77, certainty=0.999, overworld_distance=2992.0),
    Prediction(chunk_x=-148, chunk_z=-84, certainty=0.001, overworld_distance=2879.0),
    Prediction(chunk_x=-124, chunk_z=-254, certainty=0.000, overworld_distance=132.0),
    Prediction(chunk_x=-147, chunk_z=-91, certainty=0.000, overworld_distance=2766.0),
    Prediction(chunk_x=-146, chunk_z=-98, certainty=0.000, overworld_distance=2653.0),
)

PREVIEW_PLAYER_POSITION = PlayerPosition(
    x_in_overworld=-1957.0,
    z_in_overworld=-4190.3,
    horizontal_angle=8.05,
    is_in_nether=False,
)

PREVIEW_EYE_THROWS = (
    EyeThrow(
        x_in_overworld=-1954.0,
        z_in_overworld=-4197.0,
        angle_without_correction=10.05,
        correction_increments=2,
        error=0.0021,
    ),
    EyeThrow(
        x_in_overworld=-1955.0,
        z_in_overworld=-4190.0,
        angle_without_correction=9.01,
        correction_increments=-1,
        error=0.0034,
    ),
    EyeThrow(
        x_in_overworld=-1957.0,
        z_in_overworld=-4190.0,
        angle_without_correction=8.04,
        correction_increments=0,
        error=-0.0008,
    ),
)

PREVIEW_BLIND_RESULT = BlindResult(
    evaluation="HIGHROLL_GOOD",
    x_in_nether=312,
    z_in_nether=-87,
    highroll_probability=0.734,
    highroll_threshold=400,
    improve_direction=math.radians(47),
    improve_distance=62,
)

PREVIEW_BLIND_STATE = ApiState(
    has_stronghold_response=True,
    result_type="BLIND",
    player_position=PREVIEW_PLAYER_POSITION,
    is_blind_mode_enabled=True,
    blind_result=PREVIEW_BLIND_RESULT,
)

PREVIEW_TRIANGULATION_STATE = ApiState(
    has_stronghold_response=True,
    result_type="TRIANGULATION",
    predictions=PREVIEW_PREDICTIONS,
    eye_throws=PREVIEW_EYE_THROWS,
    player_position=PREVIEW_PLAYER_POSITION,
    information_messages=(
        InformationMessage(
            type="COMBINED_CERTAINTY",
            severity="INFO",
            message="Nether coords (300, 3) have 99.9% chance to hit the stronghold (it is between the top 2 offsets).",
        ),
    ),
)
