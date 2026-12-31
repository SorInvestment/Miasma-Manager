"""What the Reviewer checks. Each check returns a problem in plain words, or None if it passed."""


def answering(guess, should_count):
    def check(quiz):
        counted = bool(quiz.is_correct(guess, "Paris"))
        if counted != should_count:
            typed = f'Typing "{guess}"' if guess else "Pressing Enter without typing anything"
            return f'{typed} counted as {"correct" if counted else "wrong"}. The answer was "Paris".'
    return check


def whole_game(reply, wanted, story):
    def check(quiz):
        total = len(quiz.QUESTIONS)
        if not total:
            return "The game has no questions left."
        replies = iter([reply(answer) for _, answer in quiz.QUESTIONS])
        quiz.input = lambda prompt="": next(replies, "")
        score = quiz.play()
        if score != wanted(total):
            return f"{story}, and the score was {score} out of {total}."
    return check


CHECKS = [
    ("The right answer counts", answering("Paris", True)),
    ("Capital letters and extra spaces don't matter", answering("  pARIS ", True)),
    ("A different answer is wrong", answering("London", False)),
    ("Part of the answer is wrong", answering("Par", False)),
    ("An empty answer is wrong", answering("", False)),
    ("The answer with extra words is wrong", answering("Paris Texas", False)),
    ("Every answer right gives a full score", whole_game(lambda answer: answer, lambda total: total, "Every answer was right")),
    ("Every answer blank gives a score of 0", whole_game(lambda answer: "", lambda total: 0, "Every answer was blank")),
]
