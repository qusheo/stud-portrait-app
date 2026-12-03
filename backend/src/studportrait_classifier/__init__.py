"""StudPortrait — классификация проектов по теме, деятельности и продукту."""
from .catalog import ALL_INTERESTS, DOBRO_DIRECTIONS, INTEREST_CATEGORIES
from .core import classify_project
from .matching import interest_match, specialty_match
from .passports import PassportParsingError, parse_passport_text, parse_passport_upload
from .unified import analyze_source, classify_free_topic, classify_passport_upload

__all__ = [
    "ALL_INTERESTS", "DOBRO_DIRECTIONS", "INTEREST_CATEGORIES", "classify_project",
    "interest_match", "specialty_match", "PassportParsingError", "parse_passport_text",
    "parse_passport_upload", "analyze_source", "classify_free_topic", "classify_passport_upload",
]
