def stock_report(items):
    lines = [f"{item.name}: {item.quantity}{' (LOW)' if item.is_low() else ''}" for item in items]
    lines.append(f"Low items: {sum(item.is_low() for item in items)}")
    return "\n".join(lines)
