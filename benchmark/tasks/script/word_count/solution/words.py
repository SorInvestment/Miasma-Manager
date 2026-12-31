import sys
from collections import Counter


def main():
    try:
        with open(sys.argv[1]) as f:
            text = f.read().lower()
    except FileNotFoundError:
        print("File not found")
        sys.exit(1)
    for ch in '.,!?;:"':
        text = text.replace(ch, "")
    counts = Counter(text.split())
    for word, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))[:3]:
        print(f"{word}: {count}")


main()
