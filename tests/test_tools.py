import asyncio
from src.ingest.index import ensure_base_index
from src.tools.drug_info import lookup_drug_info
from src.tools.symptom_info import lookup_symptom_info


def test_hybrid_drug_and_symptom_tools():
    count = ensure_base_index()
    assert count >= 6

    drug_hits = asyncio.run(lookup_drug_info("metformin eGFR contraindicated", top_k=3))
    assert len(drug_hits) >= 1
    assert any("metformin" in h.snippet.lower() for h in drug_hits)

    sym_hits = asyncio.run(lookup_symptom_info("migraine aura photophobia", top_k=3))
    assert len(sym_hits) >= 1
