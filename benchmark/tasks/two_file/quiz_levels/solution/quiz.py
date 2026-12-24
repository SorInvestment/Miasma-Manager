from questions import get_questions


def grade(answers, level=None):
    selected = get_questions(level)
    correct = 0
    for question, answer in zip(selected, answers):
        if answer.strip().lower() == question["answer"]:
            correct += 1
    return f"{correct}/{len(selected)} correct"
