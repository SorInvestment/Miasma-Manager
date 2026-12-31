from todo import add_task, remove_task, show_tasks


def handle(line, tasks):
    command, _, rest = line.partition(" ")
    if command == "add":
        return f"Added: {add_task(tasks, rest)}"
    if command == "list":
        return show_tasks(tasks)
    if command == "remove":
        try:
            return f"Removed: {remove_task(tasks, int(rest))}"
        except ValueError:
            return "No such task"
    return "Unknown command"
