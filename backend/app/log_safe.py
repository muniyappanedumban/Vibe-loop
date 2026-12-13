"""CodeQL log-injection: a value from outside goes into a log line as one short line (no CR/LF, no control characters)."""


def one_line(v, n: int = 200) -> str:
    return "".join(c if c.isprintable() else " " for c in str(v).replace("\r\n", " ").replace("\n", " "))[:n]
