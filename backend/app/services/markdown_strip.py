"""
Strip markdown formatting from text before sending to TTS.

Converts markdown to plain, natural-sounding French text suitable
for speech synthesis (Piper TTS).
"""

import re


def strip_markdown_for_tts(text: str) -> str:
    """
    Remove markdown syntax and convert structured content to
    readable speech-friendly text.
    """
    # Remove [PROGRAM_ID:X] markers
    text = re.sub(r"\[PROGRAM_ID:\d+\]", "", text)

    # Remove horizontal rules
    text = re.sub(r"^-{3,}$", "", text, flags=re.MULTILINE)
    text = re.sub(r"^\*{3,}$", "", text, flags=re.MULTILINE)

    # Convert markdown tables to readable phrases
    text = _convert_tables(text)

    # Remove headers (##, ###, etc.) but keep the text
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)

    # Remove bold/italic markers
    text = re.sub(r"\*{1,3}([^*]+)\*{1,3}", r"\1", text)
    text = re.sub(r"_{1,3}([^_]+)_{1,3}", r"\1", text)

    # Remove inline code backticks
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Remove markdown links [text](url) -> text
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)

    # Remove image syntax ![alt](url)
    text = re.sub(r"!\[([^\]]*)\]\([^)]+\)", r"\1", text)

    # Remove bullet points but keep text (-, *, numbered lists)
    text = re.sub(r"^[\s]*[-*+]\s+", "", text, flags=re.MULTILINE)
    text = re.sub(r"^[\s]*\d+\.\s+", "", text, flags=re.MULTILINE)

    # Remove blockquotes
    text = re.sub(r"^>\s*", "", text, flags=re.MULTILINE)

    # Collapse multiple blank lines into one
    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def _convert_tables(text: str) -> str:
    """
    Convert markdown tables to natural speech-friendly text.

    Example input:
        | Jour | Type | Distance |
        |------|------|----------|
        | Lundi | Footing | 5 km |
        | Mercredi | Tempo | 8 km |

    Example output:
        Lundi : Footing, 5 km.
        Mercredi : Tempo, 8 km.
    """
    lines = text.split("\n")
    result = []
    table_lines: list[list[str]] = []
    headers: list[str] = []
    in_table = False

    for line in lines:
        stripped = line.strip()

        # Detect table rows (lines with pipes)
        if re.match(r"^\|.*\|$", stripped):
            # Skip separator rows (|---|---|)
            if re.match(r"^\|[\s\-:|]+\|$", stripped):
                continue

            cells = [c.strip() for c in stripped.strip("|").split("|")]

            if not in_table:
                # First row = headers
                headers = cells
                in_table = True
            else:
                table_lines.append(cells)
        else:
            # Flush accumulated table
            if in_table:
                result.append(_table_to_speech(headers, table_lines))
                headers = []
                table_lines = []
                in_table = False
            result.append(line)

    # Flush final table if text ends with one
    if in_table:
        result.append(_table_to_speech(headers, table_lines))

    return "\n".join(result)


def _table_to_speech(headers: list[str], rows: list[list[str]]) -> str:
    """Convert table headers + rows to speech-friendly sentences."""
    phrases = []
    for row in rows:
        parts = []
        for i, cell in enumerate(row):
            if not cell or cell == "-":
                continue
            if i == 0:
                # First column is the key (e.g. day name)
                parts.insert(0, cell)
            elif i < len(headers) and headers[i]:
                parts.append(f"{cell}")
            else:
                parts.append(cell)
        if parts:
            first = parts[0]
            rest = ", ".join(parts[1:]) if len(parts) > 1 else ""
            phrases.append(f"{first} : {rest}." if rest else f"{first}.")
    return "\n".join(phrases)
