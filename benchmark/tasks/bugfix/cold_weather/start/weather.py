def summarize(temps):
    high = 0
    low = 100
    total = 0
    for temp in temps:
        if temp > high:
            high = temp
        if temp < low:
            low = temp
        total += temp
    return {"high": high, "low": low, "average": total / len(temps)}
