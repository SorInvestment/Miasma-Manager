def top_scores(scores, n):
    best = {}
    for name, score in scores:
        if name not in best or score > best[name]:
            best[name] = score
    return sorted(best.items(), key=lambda item: (-item[1], item[0]))[:n]
