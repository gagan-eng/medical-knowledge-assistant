from typing import Optional
from src.api.models import EffectiveModeType


def build_where_filter(mode: EffectiveModeType) -> Optional[dict]:
    if mode == "docs":
        return {"source_type": "Uploaded PDF"}
    if mode == "drug":
        return {"source_type": {"$in": ["FDA", "PubMed", "Uploaded PDF"]}}
    if mode == "symptom":
        return {"source_type": {"$in": ["MedlinePlus", "PubMed", "Uploaded PDF"]}}
    return None
