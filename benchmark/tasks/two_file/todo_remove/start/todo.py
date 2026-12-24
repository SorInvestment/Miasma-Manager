def add_task(tasks, text):
    tasks.append(text)
    return text


def show_tasks(tasks):
    return "\n".join(f"{i}. {text}" for i, text in enumerate(tasks, start=1))
