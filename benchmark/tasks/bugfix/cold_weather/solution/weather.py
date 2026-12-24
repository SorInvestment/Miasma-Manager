def summarize(temps):
    if not temps:
        return None
    return {"high": max(temps), "low": min(temps), "average": sum(temps) / len(temps)}
