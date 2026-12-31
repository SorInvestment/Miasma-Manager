QUESTIONS = [
    ("What is the capital of France?", "Paris"),
    ("Which planet do we live on?", "Earth"),
    ("How many days are in a week?", "7"),
]


def is_correct(guess, answer):
    # Ignore capital letters and extra spaces.
    guess = guess.strip().lower()
    answer = answer.strip().lower()
    return guess in answer


def play():
    score = 0
    for question, answer in QUESTIONS:
        guess = input(question + " ")
        if is_correct(guess, answer):
            print("Correct!")
            score += 1
        else:
            print(f"Not quite. The answer is {answer}.")
    print(f"You got {score} out of {len(QUESTIONS)}.")
    return score


if __name__ == "__main__":
    play()
