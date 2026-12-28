"""Allow running GPU Mama as ``python -m gpu_mama`` and as the frozen entry point."""
from .cli import run

if __name__ == "__main__":
    run()
