"""`python -m study_planner` prints the current configuration status."""

from . import __version__
from .config import load_settings


def main() -> None:
    settings = load_settings()
    mode = "mock (no ANTHROPIC_API_KEY set)" if settings.use_mock else "live"
    print(f"study-planner {__version__} | model: {settings.model} | LLM mode: {mode}")


if __name__ == "__main__":
    main()
