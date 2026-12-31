def password_problems(password):
    problems = []
    if len(password) < 8:
        problems.append("too short")
    if not any(ch.isdigit() for ch in password):
        problems.append("no digit")
    if not any(ch.isupper() for ch in password):
        problems.append("no uppercase letter")
    if " " in password:
        problems.append("contains a space")
    return problems
