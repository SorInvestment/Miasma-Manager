from questions import QUESTIONS


def grade(answers):
    correct = 0
    for question, answer in zip(QUESTIONS, answers):
        if answer.strip().lower() == question["answer"]:
            correct += 1
    return f"{correct}/{len(QUESTIONS)} correct"
