def add_line_numbers(content):
    lines = content.splitlines()

    numbered = [f"{i+1:4} | {line}" for i, line in enumerate(lines)]
    return "\n".join(numbered)