QUESTIONS = [
    {"question": "What is the capital of France?", "answer": "paris", "level": "easy"},
    {"question": "What is 2 + 2?", "answer": "4", "level": "easy"},
    {"question": "What is the capital of Australia?", "answer": "canberra", "level": "hard"},
]


def get_questions(level=None):
    return [q for q in QUESTIONS if level is None or q["level"] == level]
