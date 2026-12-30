"""Read optional Linux device attributes without elevated privileges."""


def read(path):
    try:
        return path.read_text().strip()
    except OSError:
        return ""
