"""Pure tooltip layout helpers shared by Pygame screens."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Tooltip:
    title: str
    body: str
    width: int = 260

    def wrapped_lines(self, characters_per_line: int = 36) -> tuple[str, ...]:
        if characters_per_line < 8:
            raise ValueError("Tooltip line width is too small")
        words = self.body.split()
        lines: list[str] = []
        current = ""
        for word in words:
            candidate = word if not current else f"{current} {word}"
            if len(candidate) > characters_per_line and current:
                lines.append(current)
                current = word
            else:
                current = candidate
        if current:
            lines.append(current)
        return tuple(lines)
