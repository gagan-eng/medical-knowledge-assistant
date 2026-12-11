from src.api.models import CitationSource
from src.retrieval.hybrid import hybrid_search


async def lookup_drug_info(query: str, top_k: int = 5) -> list[CitationSource]:
    return hybrid_search(query=query, mode="drug", top_k=top_k)
