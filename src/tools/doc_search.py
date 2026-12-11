from src.api.models import CitationSource
from src.retrieval.hybrid import hybrid_search


async def search_documents(query: str, top_k: int = 5) -> list[CitationSource]:
    return hybrid_search(query=query, mode="docs", top_k=top_k)
