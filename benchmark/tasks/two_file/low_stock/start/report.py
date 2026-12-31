def stock_report(items):
    return "\n".join(f"{item.name}: {item.quantity}" for item in items)
