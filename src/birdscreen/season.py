"""Derive the environment (season, foliage, scenery, light) for a place and
moment, using a small Gemini *text* call.

This makes the poster work anywhere on Earth — it reasons about hemisphere,
latitude, altitude and biome (boreal, temperate, Mediterranean, tropical,
arctic) rather than assuming Northern-hemisphere months. The scenery is a calm,
semi-rural neighbourhood (a few local-style houses in open countryside), since
that is where the listening station sits. In December it also names a few
understated, locally typical outdoor Christmas details (:attr:`SeasonInfo.festive`).

:class:`SeasonInfo` is a plain serializable model, so descriptions can be cached
or precomputed up front per location (lat/lon) rather than derived on every run.
"""

from __future__ import annotations

import os
from datetime import datetime

from google import genai
from google.genai import types
from pydantic import BaseModel

from birdscreen.gemini import get_client
from birdscreen.usage import Usage, usage_from_response

# Text model for the environment description — 3.8 Flash names concrete local plants
# and landmarks (richer posters) for well under a cent per call. Override via env.
SEASON_MODEL = os.environ.get("BIRDSCREEN_TEXT_MODEL", "gemini-3.8-flash")


class SeasonInfo(BaseModel):
    """A concrete, visual description of the environment at a place and time."""

    season: str  # local season / phenological phase, e.g. "early summer"
    foliage: str  # current state of trees and plants
    scenery: str  # semi-rural neighbourhood: local-style houses + surrounding landscape
    light: str  # quality and colour of daylight at this date/time/latitude
    # December only: a few understated, locally typical outdoor Christmas details;
    # empty the rest of the year, or where Christmas isn't commonly marked.
    festive: str = ""


# What the model returns. Kept separate from SeasonInfo so every response field is
# required (no schema defaults); the December variant adds the Christmas details.
class _Environment(BaseModel):
    season: str
    foliage: str
    scenery: str
    light: str


class _ChristmasEnvironment(_Environment):
    festive: str


_DECEMBER = 12


def is_christmas_season(when: datetime) -> bool:
    """True in December, when posters get a light touch of local Christmas."""
    return when.month == _DECEMBER


def _prompt(location_name: str, latitude: float, longitude: float, when: datetime) -> str:
    prompt = (
        "You are a field naturalist helping create a botanically accurate nature "
        "illustration. Describe the CURRENT environment as it would really appear "
        "outdoors at this location and moment.\n\n"
        f"Location: {location_name} (latitude {latitude:.4f}, longitude {longitude:.4f})\n"
        f"Local date and time: {when:%A %d %B %Y, %H:%M}\n\n"
        "Take hemisphere, latitude, altitude and the local climate/biome into account "
        "(e.g. boreal, temperate, Mediterranean, tropical wet/dry, arctic). Answer with "
        "concise, concrete, visual phrases — short sentence fragments, NOT full "
        "sentences. Do not begin with 'It is', 'The', 'Currently' and do not end with a "
        "period.\n"
        "- season: the local season or phenological phase right now\n"
        "- foliage: the current state of trees and plants (leaf size and colour, "
        "blossom, bare branches, snow cover, etc.)\n"
        "- scenery: a calm, semi-rural residential area on the edge of this place — what "
        "its few scattered houses look like (the local building style, materials and "
        "colours) and the gardens, fields, woodland and any water around them; open "
        "countryside with a handful of homes, not a town centre or street\n"
        "- light: the quality and colour of daylight at this date, time and latitude "
        "(consider day length, golden hour, polar day/night)."
    )
    if is_christmas_season(when):
        prompt += (
            "\n- festive: it is December, so name two or three understated outdoor "
            "Christmas details that homes here genuinely have — what locals really put in "
            "their gardens, in their windows or out for the birds (in Norway, for "
            "example: a spruce in the garden strung with warm white lights, a paper "
            "advent star glowing in a window, a julenek — a sheaf of oats tied with a red "
            "ribbon for the birds). Use what is authentic for THIS place and its climate, "
            "keep it modest and homely, and avoid commercial clichés (Santa, reindeer, "
            "inflatables, gift boxes, candy canes). If Christmas is not commonly marked "
            "here, answer 'none'."
        )
    return prompt


def _clean(text: str, *, drop_lead: bool = False) -> str:
    """Trim a model-returned phrase to splice cleanly into the prompt template."""
    cleaned = text.strip()
    if drop_lead:
        for lead in ("it is ", "it's ", "currently ", "the season is ", "the "):
            if cleaned.lower().startswith(lead):
                cleaned = cleaned[len(lead) :]
                break
    return cleaned.rstrip(" .").strip()


def describe_environment_llm(
    location_name: str,
    latitude: float,
    longitude: float,
    when: datetime,
    *,
    client: genai.Client | None = None,
    model: str = SEASON_MODEL,
    usage_sink: list[Usage] | None = None,
) -> SeasonInfo:
    """Ask Gemini for a structured environment description. Raises on failure."""
    client = client or get_client()
    schema = _ChristmasEnvironment if is_christmas_season(when) else _Environment
    response = client.models.generate_content(
        model=model,
        contents=_prompt(location_name, latitude, longitude, when),
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
        ),
    )
    if usage_sink is not None:
        usage_sink.append(usage_from_response(model, response))

    parsed = response.parsed
    if not isinstance(parsed, _Environment):
        raise TypeError("season model returned no structured data")
    festive = _clean(parsed.festive) if isinstance(parsed, _ChristmasEnvironment) else ""
    if festive.lower() in ("none", "n/a", "no"):
        festive = ""
    return SeasonInfo(
        season=_clean(parsed.season, drop_lead=True),
        foliage=_clean(parsed.foliage),
        scenery=_clean(parsed.scenery),
        light=_clean(parsed.light),
        festive=festive,
    )
