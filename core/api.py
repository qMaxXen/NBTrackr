from dataclasses import dataclass, field, replace

@dataclass(frozen=True)
class Prediction:
    chunk_x: int
    chunk_z: int
    certainty: float
    overworld_distance: float


@dataclass(frozen=True)
class PlayerPosition:
    x_in_overworld: float | None = None
    z_in_overworld: float | None = None
    horizontal_angle: float | None = None
    is_in_nether: bool = False

    @property
    def has_position_and_angle(self):
        return None not in (
            self.x_in_overworld,
            self.z_in_overworld,
            self.horizontal_angle,
        )

@dataclass(frozen=True)
class EyeThrow:
    x_in_overworld: float
    z_in_overworld: float
    angle_without_correction: float
    correction_increments: int
    error: float | None

@dataclass(frozen=True)
class BlindResult:
    evaluation: str
    x_in_nether: float
    z_in_nether: float
    highroll_probability: float = field(default=0.0, compare=False)
    highroll_threshold: float = field(default=400, compare=False)
    improve_direction: float = field(default=0.0, compare=False)
    improve_distance: float = field(default=0.0, compare=False)

@dataclass(frozen=True)
class InformationMessage:
    type: str
    severity: str
    message: str

def parse_prediction(prediction_data):
    chunk_x = prediction_data.get("chunkX")
    chunk_z = prediction_data.get("chunkZ")
    certainty = prediction_data.get("certainty")
    overworld_distance = prediction_data.get("overworldDistance")
    if (
        chunk_x is None
        or chunk_z is None
        or certainty is None
        or overworld_distance is None
    ):
        return None
    return Prediction(
        chunk_x=chunk_x,
        chunk_z=chunk_z,
        certainty=certainty,
        overworld_distance=overworld_distance,
    )

def parse_player_position(player_position_data):
    return PlayerPosition(
        x_in_overworld=player_position_data.get("xInOverworld"),
        z_in_overworld=player_position_data.get("zInOverworld"),
        horizontal_angle=player_position_data.get("horizontalAngle"),
        is_in_nether=player_position_data.get("isInNether", False),
    )

def parse_eye_throw(eye_throw_data):
    return EyeThrow(
        x_in_overworld=eye_throw_data.get("xInOverworld") or 0.0,
        z_in_overworld=eye_throw_data.get("zInOverworld") or 0.0,
        angle_without_correction=eye_throw_data.get("angleWithoutCorrection") or 0.0,
        correction_increments=eye_throw_data.get("correctionIncrements") or 0,
        error=eye_throw_data.get("error"),
    )

def parse_blind_result(blind_result_data):
    if blind_result_data.get("evaluation") is None:
        return None
    return BlindResult(
        evaluation=blind_result_data["evaluation"],
        x_in_nether=blind_result_data.get("xInNether", 0),
        z_in_nether=blind_result_data.get("zInNether", 0),
        highroll_probability=blind_result_data.get("highrollProbability", 0),
        highroll_threshold=blind_result_data.get("highrollThreshold", 400),
        improve_direction=blind_result_data.get("improveDirection", 0),
        improve_distance=blind_result_data.get("improveDistance", 0),
    )

def parse_information_message(information_message_data):
    return InformationMessage(
        type=information_message_data.get("type", ""),
        severity=information_message_data.get("severity", "WARNING"),
        message=information_message_data.get("message", ""),
    )

@dataclass(frozen=True)
class ApiState:
    has_stronghold_response: bool = False
    result_type: str | None = None
    predictions: tuple[Prediction, ...] = ()
    eye_throws: tuple[EyeThrow, ...] = ()
    player_position: PlayerPosition = field(default_factory=PlayerPosition)
    boat_state: str | None = None
    boat_angle: float | None = None
    is_blind_mode_enabled: bool = False
    blind_result: BlindResult | None = None
    information_messages: tuple[InformationMessage, ...] = ()

    def updated_with_boat_response(self, boat_response):
        return replace(
            self,
            boat_state=boat_response.get("boatState"),
            boat_angle=boat_response.get("boatAngle"),
        )

    def updated_with_stronghold_response(self, stronghold_response):
        parsed_predictions = [
            parse_prediction(prediction_data)
            for prediction_data in stronghold_response.get("predictions") or []
        ]
        return replace(
            self,
            has_stronghold_response=bool(stronghold_response),
            result_type=stronghold_response.get("resultType"),
            predictions=tuple(
                prediction
                for prediction in parsed_predictions
                if prediction is not None
            ),
            eye_throws=tuple(
                parse_eye_throw(eye_throw_data)
                for eye_throw_data in stronghold_response.get("eyeThrows") or []
            ),
            player_position=parse_player_position(
                stronghold_response.get("playerPosition") or {}
            ),
        )

    def updated_with_blind_response(self, blind_response):
        return replace(
            self,
            is_blind_mode_enabled=blind_response.get("isBlindModeEnabled", False),
            blind_result=parse_blind_result(blind_response.get("blindResult") or {}),
        )

    def updated_with_information_messages_response(
        self, information_messages_response
    ):
        return replace(
            self,
            information_messages=tuple(
                parse_information_message(information_message_data)
                for information_message_data in information_messages_response.get(
                    "informationMessages"
                )
                or []
            ),
        )

EMPTY_API_STATE = ApiState()
