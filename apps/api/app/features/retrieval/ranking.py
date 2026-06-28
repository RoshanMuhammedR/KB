def distance_to_score(distance: float) -> float:
    """Converts cosine distance to a friendlier descending relevance score."""
    return max(0.0, min(1.0, 1.0 - distance))

