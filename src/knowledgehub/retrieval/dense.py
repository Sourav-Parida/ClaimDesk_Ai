"""Dense and dense-variant retrieval backed by the Chroma vector store."""


def build_dense_retriever(
    store,
    access_levels: list[str],
    *,
    top_k: int = 8,
    strategy: str = "dense",
    score_threshold: float | None = None,
):
    """Build a role-filtered dense retriever (or its MMR/threshold variant)."""
    metadata_filter = {"access_level": {"$in": access_levels}}

    if strategy == "mmr":
        search_kwargs = {
            "k": top_k,
            "fetch_k": max(top_k * 4, 20),
            "lambda_mult": 0.35,
            "filter": metadata_filter,
        }
        return store.as_retriever(search_type="mmr", search_kwargs=search_kwargs)

    if strategy not in {"dense", "threshold"}:
        raise ValueError("Dense strategy must be 'dense', 'mmr' or 'threshold'")

    search_kwargs = {"k": top_k, "filter": metadata_filter}
    search_type = "similarity"
    if strategy == "threshold":
        if score_threshold is None:
            raise ValueError("score_threshold is required for threshold retrieval")
        search_type = "similarity_score_threshold"
        search_kwargs["score_threshold"] = score_threshold

    return store.as_retriever(search_type=search_type, search_kwargs=search_kwargs)
