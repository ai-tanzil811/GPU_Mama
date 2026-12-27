"""Minimal example: train a tiny classifier and save the artifacts to /kaggle/working.

Run it on Kaggle from your terminal:

    gpu-mama push examples/train_mnist.py --accelerator gpu --wait

Or open `gpu-mama`, pick this file in the Ship tab and press "Push & Run on Kaggle".
Outputs are downloaded to <workspace>/.kaggle-outputs/train-mnist/v<N>/ and mirrored to
<workspace>/.kaggle-outputs/train-mnist/latest/.
"""
import json
import os
import random
from pathlib import Path

OUT = Path("/kaggle/working") if Path("/kaggle/working").exists() else Path.cwd() / "outputs"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    random.seed(42)
    # Replace this toy training loop with your real model (PyTorch, TensorFlow, scikit-learn, ...).
    # Anything written under OUT is collected by Kaggle and downloaded by GPU Mama.
    history = [{"epoch": e, "loss": round(1.0 / (e + 1), 4)} for e in range(5)]
    metrics = {"accuracy": 0.9123, "framework": "example"}
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (OUT / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
    print("Saved metrics.json and history.json to", OUT)
    print("Environment:", {"gpu": os.environ.get("KAGGLE_GPU", "?"), "user": os.environ.get("KAGGLE_USERNAME", "?")})


if __name__ == "__main__":
    main()
