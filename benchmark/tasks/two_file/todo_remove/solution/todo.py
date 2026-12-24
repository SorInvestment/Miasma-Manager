def add_task(tasks, text):
    tasks.append(text)
    return text


def show_tasks(tasks):
    return "\n".join(f"{i}. {text}" for i, text in enumerate(tasks, start=1))


def remove_task(tasks, number):
    if not 1 <= number <= len(tasks):
        raise ValueError("no such task")
    return tasks.pop(number - 1)
