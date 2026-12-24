from core.render_custom import render_custom_blind_image, render_custom_eye_throws_image
from core.render_default import render_default_overlay
from customizer.preview_data import (
    PREVIEW_BLIND_RESULT,
    PREVIEW_BLIND_STATE,
    PREVIEW_TRIANGULATION_STATE,
)
from shared.colors import hex_to_rgb

def render_default_preview(customizations, api_state, **options):
    return render_default_overlay(
        api_state,
        customizations.font_size,
        customizations.negative_coords_color_enabled,
        hex_to_rgb(customizations.negative_coords_color, (186, 102, 105)),
        customizations.overworld_coords_format,
        customizations.show_angle_adjustment_count,
        user_font_path=customizations.font_name,
        bg_opacity=customizations.background_opacity,
        text_opacity=customizations.text_opacity,
        **options,
    )

def render_default_eye_throws_preview(customizations):
    return render_default_preview(
        customizations, PREVIEW_TRIANGULATION_STATE, boat_state="VALID"
    )

def render_default_blind_preview(customizations):
    return render_default_preview(
        customizations,
        PREVIEW_BLIND_STATE,
        blind_result=PREVIEW_BLIND_RESULT,
        boat_state="NONE",
    )

def render_custom_eye_throws_preview(customizations):
    return render_custom_eye_throws_image(PREVIEW_TRIANGULATION_STATE, customizations)

def render_custom_blind_preview(customizations):
    return render_custom_blind_image(PREVIEW_BLIND_RESULT, customizations)
