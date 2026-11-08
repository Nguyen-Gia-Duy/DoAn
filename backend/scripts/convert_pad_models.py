#!/usr/bin/env python3
"""Convert pinned upstream PyTorch checkpoints to ONNX and verify parity."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch


CHECKPOINTS = (
    ("2.7_80x80_MiniFASNetV2.pth", "MiniFASNetV2"),
    ("4_0_0_80x80_MiniFASNetV1SE.pth", "MiniFASNetV1SE"),
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--upstream-root",
        type=Path,
        required=True,
        help="Checkout of minivision-ai/Silent-Face-Anti-Spoofing at the pinned commit.",
    )
    parser.add_argument(
        "--model-dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "models" / "pad",
    )
    args = parser.parse_args()
    sys.path.insert(0, str(args.upstream_root.resolve()))
    from src.model_lib.MiniFASNet import MiniFASNetV1SE, MiniFASNetV2
    from src.utility import get_kernel

    model_classes = {
        "MiniFASNetV2": MiniFASNetV2,
        "MiniFASNetV1SE": MiniFASNetV1SE,
    }
    args.model_dir.mkdir(parents=True, exist_ok=True)
    sample = torch.zeros(1, 3, 80, 80, dtype=torch.float32)
    for filename, architecture in CHECKPOINTS:
        checkpoint = args.model_dir / filename
        if not checkpoint.is_file():
            raise FileNotFoundError(f"Missing verified checkpoint: {checkpoint}")
        state = torch.load(checkpoint, map_location="cpu", weights_only=True)
        if not isinstance(state, dict) or not state:
            raise ValueError(f"Unexpected checkpoint format: {checkpoint}")
        if next(iter(state)).startswith("module."):
            state = {key.removeprefix("module."): value for key, value in state.items()}

        model = model_classes[architecture](conv6_kernel=get_kernel(80, 80))
        model.load_state_dict(state, strict=True)
        model.eval()
        destination = args.model_dir / f"{Path(filename).stem}.onnx"
        torch.onnx.export(
            model,
            sample,
            destination,
            input_names=["input"],
            output_names=["logits"],
            opset_version=17,
            dynamo=False,
        )
        onnx.checker.check_model(onnx.load(destination))
        session = ort.InferenceSession(
            str(destination), providers=["CPUExecutionProvider"]
        )
        test_input = np.random.default_rng(2026).uniform(
            0, 255, (1, 3, 80, 80)
        ).astype(np.float32)
        with torch.inference_mode():
            expected = model(torch.from_numpy(test_input)).numpy()
        actual = session.run(["logits"], {"input": test_input})[0]
        if not np.allclose(expected, actual, rtol=1e-4, atol=1e-4):
            raise RuntimeError(f"ONNX output differs from PyTorch for {filename}")
        print(
            f"converted={destination} input={session.get_inputs()[0].shape} "
            f"output={actual.tolist()} max_abs_error="
            f"{float(np.max(np.abs(expected - actual))):.8f}"
        )


if __name__ == "__main__":
    main()
