from todo import add_task, show_tasks


def handle(line, tasks):
    command, _, rest = line.partition(" ")
    if command == "add":
        return f"Added: {add_task(tasks, rest)}"
    if command == "list":
        return show_tasks(tasks)
    return "Unknown command"
