from collections import namedtuple
from shared.colors import format_blind_evaluation
import math

BlindMessage = namedtuple(
    "BlindMessage",
    [
        "evaluation",
        "coordinates_text",
        "evaluation_text",
        "probability_text",
        "chance_text",
        "improvement_text",
    ],
)

def blind_message_parts(blind_result):
    return BlindMessage(
        evaluation=blind_result.evaluation,
        coordinates_text=(
            f"Blind coords ({round(blind_result.x_in_nether)}, "
            f"{round(blind_result.z_in_nether)}) are "
        ),
        evaluation_text=format_blind_evaluation(blind_result.evaluation),
        probability_text=f"{blind_result.highroll_probability * 100:.1f}%",
        chance_text=(
            f" chance of <{int(blind_result.highroll_threshold)} block blind"
        ),
        improvement_text=(
            f"Head {math.degrees(blind_result.improve_direction):.0f}°, "
            f"{round(blind_result.improve_distance)} blocks away, "
            "for better coords."
        ),
    )

def overworld_coordinates(chunk_x, chunk_z, coordinate_format):
    if coordinate_format == "chunk":
        return chunk_x, chunk_z
    if coordinate_format == "eight_eight":
        return chunk_x * 16 + 8, chunk_z * 16 + 8
    return chunk_x * 16 + 4, chunk_z * 16 + 4

def nether_coordinates(chunk_x, chunk_z):
    return round((chunk_x * 16 + 4) / 8), round((chunk_z * 16 + 4) / 8)

def angle_to_stronghold(chunk_x, chunk_z, player_position):
    stronghold_x = chunk_x * 16 + 4
    stronghold_z = chunk_z * 16 + 4
    player_x = player_position.x_in_overworld
    player_z = player_position.z_in_overworld
    if player_position.is_in_nether:
        stronghold_x /= 8.0
        stronghold_z /= 8.0
        player_x /= 8.0
        player_z /= 8.0
    delta_x = stronghold_x - player_x
    delta_z = stronghold_z - player_z
    stronghold_direction = (math.degrees(math.atan2(delta_z, delta_x)) + 270) % 360
    signed_direction = ((stronghold_direction + 180) % 360) - 180
    turn = (
        (stronghold_direction - (player_position.horizontal_angle % 360) + 180) % 360
    ) - 180
    return signed_direction, turn

def adjustment_count_parts(eye_throw, show_raw_angle=True):
    angle_text = f"{eye_throw.angle_without_correction:.2f}" if show_raw_angle else ""
    increments = eye_throw.correction_increments
    if increments == 0:
        return angle_text, None, None
    return angle_text, f"{increments:+d}", increments
