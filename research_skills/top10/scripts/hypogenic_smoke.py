#!/usr/bin/env python3
"""Exercise real HypoGeniC 0.3.5 task, generation, update, and inference paths.

A deterministic word-token adapter is injected at the wrapper boundary because no
reviewed pretrained local model is installed and no external model may be called.
This is a software smoke test with synthetic labels, not an LLM experiment.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import sys
from pathlib import Path

from hypogenic.algorithm.generation import generation_register
from hypogenic.algorithm.inference import inference_register
from hypogenic.algorithm.replace import replace_register
from hypogenic.algorithm.summary_information import SummaryInformation
from hypogenic.algorithm.update import update_register
from hypogenic.prompt import BasePrompt
from hypogenic.tasks import BaseTask
from hypogenic.utils import set_seed

ROOT = Path(__file__).resolve().parents[1] / "hypogenic"
SEED = 49
TARGETS = {"teal", "amber"}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def final_answer_label(text: str | None) -> str | None:
    """Extract only a final declared class; all other model-like text is abstention."""
    if not isinstance(text, str):
        return None
    matches = re.findall(r"final answer:\s*(teal|amber)\s*$", text.strip().lower())
    return matches[-1] if matches else None


class GuardedSyntheticTokenAdapter:
    """Deterministic local test double; NOT an LLM and NOT a provider wrapper."""
    def __init__(self) -> None:
        self.model = "DETERMINISTIC_SYNTHETIC_TOKEN_ADAPTER_NOT_AN_LLM"
        self.calls = 0
        self.prompt_sha256 = []
        self.test_prompt_detected = False
        self.allow_evaluation = False

    def _record(self, messages: list[dict[str, str]]) -> None:
        if len(messages) != 2:
            raise ValueError("Expected system and user messages")
        socket.socket = _no_network  # type: ignore[misc]
        text = messages[1]["content"]
        if not self.allow_evaluation and ("Record test-" in text or "Record validation-" in text):
            raise AssertionError("Locked evaluation text reached generation/update adapter")

    def generate(self, messages: list[dict[str, str]], **_: object) -> str:
        return self.batched_generate([messages])[0]

    def batched_generate(self, batches: list[list[dict[str, str]]], **_: object) -> list[str]:
        responses = []
        for messages in batches:
            self._record(messages)
            user = messages[1]["content"]
            self.prompt_sha256.append(hashlib.sha256(user.encode()).hexdigest())
            self.calls += 1
            if "Quoted record:" in user:
                # Deliberately simple and entirely synthetic; parses only generated fixture text.
                match = re.search(r"Quoted record: Record (\w+)-(\d+):", user)
                if not match:
                    responses.append("No compliant answer")
                else:
                    split, index = match.group(1), int(match.group(2))
                    if split in {"test", "validation"}:
                        self.test_prompt_detected = True
                    responses.append(f"Final answer: {'teal' if index % 2 == 0 else 'amber'}")
            else:
                # Training rows alternate classes; this rival pair is a deterministic fixture.
                responses.append(
                    "1. A teal token is associated with the teal label.\n"
                    "2. An amber token is associated with the amber label.\n"
                    "3. Record numbering is a rival synthetic-text pattern."
                )
        return responses


def _no_network(*_: object, **__: object) -> None:
    raise AssertionError("Network access is forbidden in this local smoke test")


def main() -> None:
    if socket.getaddrinfo is not _no_network:
        socket.getaddrinfo = _no_network  # type: ignore[misc]
    if socket.create_connection is not _no_network:
        socket.create_connection = _no_network  # type: ignore[misc]
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

    output = ROOT / "outputs" / "deterministic-upstream-smoke"
    output.mkdir(parents=True, exist_ok=True)
    task = BaseTask(str(ROOT / "data" / "task_config.json"), extract_label=final_answer_label)
    set_seed(SEED)
    train, test, validation = task.get_data(18, 6, 6, seed=SEED)
    prompt = BasePrompt(task)
    adapter = GuardedSyntheticTokenAdapter()
    inference = inference_register.build("default")(adapter, prompt, train, task)
    generation = generation_register.build("default")(adapter, prompt, inference, task)
    replace = replace_register.build("default")(max_num_hypotheses=3)
    update = update_register.build("default")(
        generation_class=generation,
        inference_class=inference,
        replace_class=replace,
        save_path=str(output),
        num_init=4,
        k=2,
        alpha=0.5,
        update_batch_size=1,
        num_hypotheses_to_update=1,
        update_hypotheses_per_batch=2,
        save_every_n_examples=18,
    )
    initial = update.batched_initialize_hypotheses(
        num_init=4,
        init_batch_size=2,
        init_hypotheses_per_batch=3,
        cache_seed=None,
        max_concurrent=1,
        max_tokens=64,
        temperature=0.0,
    )
    update.save_to_json(initial, sample="initial", seed=SEED, epoch=0)
    bank = update.update(
        hypotheses_bank=initial,
        current_epoch=0,
        current_seed=SEED,
        cache_seed=None,
        max_concurrent=1,
        max_tokens=64,
        temperature=0.0,
    )
    update.save_to_json(bank, sample="final", seed=SEED, epoch=0)
    final_bank_path = output / f"hypotheses_training_sample_final_seed_{SEED}_epoch_0.json"
    selected = max(bank, key=lambda text: (bank[text].acc, bank[text].reward))

    # The test file was already read by real BaseTask, but it was never supplied to
    # generation/update. Evaluate once using upstream default inference on test only.
    test_adapter = GuardedSyntheticTokenAdapter()
    test_adapter.allow_evaluation = True
    test_inference = inference_register.build("default")(test_adapter, prompt, train, task)
    predictions, labels = test_inference.run_inference_final(
        test,
        {selected: bank[selected]},
        cache_seed=None,
        max_concurrent=1,
        generate_kwargs={"max_tokens": 32, "temperature": 0.0},
    )
    ids = test["record_id"].tolist()
    results = {
        "schema_version": "1.0",
        "dataset_manifest_sha256": sha(ROOT / "data" / "dataset_manifest.json"),
        "hypothesis_bank_sha256": sha(final_bank_path),
        "split": "test",
        "records": [
            {"id": record_id, "label": label, "prediction": prediction}
            for record_id, label, prediction in zip(ids, labels, predictions, strict=True)
        ],
    }
    result_path = output / "test_predictions.json"
    result_path.write_text(json.dumps(results, indent=2) + "\n")

    metadata = {
        "schema": "disha.local.hypogenic.deterministic-adapter-smoke.v1",
        "status": "UPSTREAM_ALGORITHM_SMOKE_ONLY_NOT_GENUINE_LLM",
        "hypogenic_version": "0.3.5",
        "source_commit": "8c3800ccae155e333fac5b530afa8abdaac38300",
        "real_upstream_classes_used": [
            "hypogenic.tasks.BaseTask",
            "hypogenic.prompt.BasePrompt",
            "default generation",
            "default update",
            "default replace",
            "default inference",
        ],
        "adapter": "Local deterministic regex/row-index test double; no pretrained model or LLM",
        "external_provider_called": False,
        "pretrained_model_called": False,
        "redis_cache_used": False,
        "cache_seed": None,
        "seed": SEED,
        "num_train": len(train),
        "num_validation": len(validation),
        "num_test": len(test),
        "num_init": 4,
        "init_batch_size": 2,
        "init_hypotheses_per_batch": 3,
        "max_num_hypotheses": 3,
        "k": 2,
        "alpha": 0.5,
        "update_batch_size": 1,
        "num_hypotheses_to_update": 1,
        "update_hypotheses_per_batch": 2,
        "selection_rule": "Upstream stored accuracy, descending; ties use stored reward only in this custom driver",
        "selection_scope": "Training updates only; validation not used; test evaluated once after bank frozen",
        "upstream_hypothesis_text_included_in_metadata": False,
        "selected_hypothesis_sha256": hashlib.sha256(selected.encode()).hexdigest(),
        "bank_size": len(bank),
        "adapter_calls_generation_update": adapter.calls,
        "adapter_calls_test": test_adapter.calls,
        "final_bank_path": str(final_bank_path),
        "final_bank_sha256": sha(final_bank_path),
        "results_path": str(result_path),
        "results_sha256": sha(result_path),
        "limitations": [
            "This verifies an injected deterministic adapter through real upstream algorithm classes only.",
            "It does not test local wrapper registration, actual text generation, LLM quality, or model inference.",
            "The tiny balanced synthetic dataset cannot support scientific or DISHA predictive conclusions.",
            "The upstream training loop logs synthetic prompts; all prompts are non-sensitive synthetic text.",
        ],
    }
    (ROOT / "reports" / "upstream-smoke-metadata.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps({
        "status": metadata["status"],
        "bank_size": len(bank),
        "adapter_calls_generation_update": adapter.calls,
        "adapter_calls_test": test_adapter.calls,
        "result_sha256": metadata["results_sha256"],
        "genuine_llm": False,
    }, indent=2))


if __name__ == "__main__":
    main()
