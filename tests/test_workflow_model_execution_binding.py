"""Tests for sealed generic model-execution binding admission."""

from __future__ import annotations

import pytest

from dynamic_agent_runner.workflow_host.capabilities import (
    CapabilityContract,
    CapabilityRequirement,
    CapabilityRequirements,
)
from dynamic_agent_runner.workflow_host.model_execution_binding import (
    ModelExecutionBindingError,
    ModelRunnerProvider,
    ModelRunnerRegistry,
    derive_model_execution_binding,
)
from dynamic_agent_runner.workflow_host.execution_descriptors import (
    ExecutionDescriptorAbi,
    ExecutionDescriptorValidatorRegistry,
    parse_execution_descriptor,
)
from dynamic_agent_runner.workflow_host.model_materials import (
    parse_model_dependency_lock,
    transformation_digest,
)


def _lock():
    return parse_model_dependency_lock(
        {
            "format_version": 1,
            "logical_model_id": "example",
            "runner_contract": {"id": "llama-cpp-v1", "version": "1"},
            "loader_profile_contract": {"id": "llama-cpp-text-v1", "version": "1"},
            "sources": [
                {
                    "role": "base_model",
                    "group": "base",
                    "source_type": "huggingface_file",
                    "repository": "example/model",
                    "revision": "a" * 40,
                    "filename": "model.gguf",
                    "sha256": "b" * 64,
                }
            ],
            "preparation": [],
        }
    )


def _v3_lock():
    return parse_model_dependency_lock(
        {
            "format_version": 3,
            "logical_model_id": "host-bound-example",
            "runner_contract": {"id": "llama-cpp-v1", "version": "1"},
            "loader_profile_contract": {"id": "llama-cpp-text-v1", "version": "1"},
            "sources": [
                {
                    "role": "base_model",
                    "group": "base",
                    "source_type": "dar_content_store",
                    "store_id": "e" * 32,
                    "filename": "model.gguf",
                    "sha256": "b" * 64,
                }
            ],
            "preparation": [],
        }
    )


def _requirements(*, converter: bool = False):
    entries = [CapabilityRequirement("model.execution.test.v1", "1", "c" * 64, ())]
    bindings = {"runner": "model.execution.test.v1"}
    if converter:
        entries.append(
            CapabilityRequirement("model.converter.test.v1", "1", "d" * 64, ())
        )
        entries.sort(key=lambda item: item.capability_id)
        bindings["converter"] = "model.converter.test.v1"
    return CapabilityRequirements(tuple(entries), bindings)


def _v2_lock(*, descriptor_sha256: str, prepared_weights: bool = False):
    sources: list[dict[str, object]] = [
        {
            "role": "tokenizer",
            "group": "base",
            "source_type": "huggingface_file",
            "repository": "example/model",
            "revision": "a" * 40,
            "filename": "tokenizer.json",
            "sha256": "b" * 64,
        },
        {
            "role": "weights" if not prepared_weights else "source_weights",
            "group": "base",
            "source_type": "huggingface_file",
            "repository": "example/model",
            "revision": "a" * 40,
            "filename": "weights.safetensors",
            "sha256": "c" * 64,
        },
    ]
    sources.sort(key=lambda item: str(item["role"]))
    preparation: list[dict[str, object]] = []
    if prepared_weights:
        operation: dict[str, object] = {
            "capability_id": "model.prepare.test.v1",
            "contract_version": "1",
            "contract_digest": "e" * 64,
            "inputs": ["source_weights"],
            "output": {
                "role": "weights",
                "group": "base",
                "filename": "prepared.safetensors",
                "sha256": "f" * 64,
            },
        }
        operation["transformation_digest"] = transformation_digest(operation)
        preparation.append(operation)
    return parse_model_dependency_lock(
        {
            "format_version": 2,
            "logical_model_id": "example-embedding",
            "runner_contract": {"id": "mlx-embedding-v1", "version": "1"},
            "execution_descriptor": {
                "filename": "execution-descriptor.json",
                "sha256": descriptor_sha256,
            },
            "sources": sources,
            "preparation": preparation,
        }
    )


def _v2_descriptor(*, abi_fields: dict[str, object] | None = None):
    return parse_execution_descriptor(
        {
            "format_version": 1,
            "architecture_abi": {
                "id": "bert-encoder-v1",
                "version": "1",
                "contract_digest": "d" * 64,
            },
            "material_roles": ["tokenizer", "weights"],
            "abi_fields": abi_fields or {},
        }
    )


def _registry(*, calls: list[str] | None = None):
    class _Validator:
        identity = ExecutionDescriptorAbi("bert-encoder-v1", "1", "d" * 64)

        def validate(self, descriptor) -> None:
            if calls is not None:
                calls.append(descriptor.digest)

    return ExecutionDescriptorValidatorRegistry((_Validator(),))


def test_binding_derives_exact_lock_and_capability_identity() -> None:
    binding = derive_model_execution_binding(lock=_lock(), requirements=_requirements())

    assert binding.runner_contract_id == "llama-cpp-v1"
    assert binding.loader_profile_contract_id == "llama-cpp-text-v1"
    assert len(binding.digest) == 64


def test_v3_host_bound_lock_keeps_exact_runner_profile_binding() -> None:
    lock = _v3_lock()

    binding = derive_model_execution_binding(lock=lock, requirements=_requirements())

    assert binding.material_lock_digest == lock.digest
    assert binding.runner_contract_id == "llama-cpp-v1"
    assert binding.loader_profile_contract_id == "llama-cpp-text-v1"
    assert binding.execution_abi_id is None


def test_transformers_patterns_resolve_without_model_or_repository_allowlists() -> None:
    from dynamic_agent_runner.workflow_host.host import (
        _dar_owned_transformers_generation_bindings,
    )
    from dynamic_agent_runner.workflow_host.transformers_peft_model import (
        TRANSFORMERS_GENERATE_MODEL_EXECUTION_CONTRACT,
    )

    _capabilities, _validators, runners = _dar_owned_transformers_generation_bindings()
    requirements = CapabilityRequirements(
        (
            CapabilityRequirement(
                TRANSFORMERS_GENERATE_MODEL_EXECUTION_CONTRACT.capability_id,
                TRANSFORMERS_GENERATE_MODEL_EXECUTION_CONTRACT.contract_version,
                TRANSFORMERS_GENERATE_MODEL_EXECUTION_CONTRACT.contract_digest,
                (),
            ),
        ),
        {"runner": TRANSFORMERS_GENERATE_MODEL_EXECUTION_CONTRACT.capability_id},
    )

    for index, pattern in enumerate(
        (
            "transformers-causal-lm-v1",
            "transformers-causal-lm-peft-v1",
            "transformers-peft-single-image-v1",
        )
    ):
        lock = parse_model_dependency_lock(
            {
                "format_version": 1,
                "logical_model_id": f"model-{index}",
                "runner_contract": {"id": "transformers-generate-v1", "version": "1"},
                "loader_profile_contract": {"id": pattern, "version": "1"},
                "sources": [
                    {
                        "role": "model",
                        "group": "model",
                        "source_type": "huggingface_file",
                        "repository": f"org/model-{index}",
                        "revision": str(index) * 40,
                        "filename": "weights.safetensors",
                        "sha256": "a" * 64,
                    }
                ],
                "preparation": [],
            }
        )
        binding = derive_model_execution_binding(
            lock=lock,
            requirements=requirements,
            descriptor_validators=_validators,
        )

        assert (
            runners.resolve(binding).provider_id
            == "dar-transformers-generate-runner-v1"
        )


def test_binding_rejects_missing_converter_capability_and_registry_has_no_fallback() -> (
    None
):
    lock = _lock()
    with pytest.raises(ModelExecutionBindingError, match="converter"):
        derive_model_execution_binding(
            lock=lock,
            requirements=_requirements(),
            converter_capability_id="model.converter.test.v1",
        )
    binding = derive_model_execution_binding(lock=lock, requirements=_requirements())
    runner = ModelRunnerProvider(
        "private-runner",
        CapabilityContract("model.execution.test.v1", "1", "c" * 64, ()),
        (("llama-cpp-v1", "1", "llama-cpp-text-v1", "1"),),
    )

    with pytest.raises(ModelExecutionBindingError, match="runner_unavailable"):
        ModelRunnerRegistry(()).resolve(binding)
    assert ModelRunnerRegistry((runner,)).resolve(binding) is runner


def test_v2_binding_validates_exact_descriptor_before_runner_resolution() -> None:
    descriptor = _v2_descriptor()
    calls: list[str] = []
    binding = derive_model_execution_binding(
        lock=_v2_lock(descriptor_sha256=descriptor.digest),
        requirements=_requirements(),
        execution_descriptor=descriptor,
        descriptor_validators=_registry(calls=calls),
    )

    assert calls == [descriptor.digest]
    assert binding.execution_descriptor_digest == descriptor.digest
    assert binding.execution_abi_id == "bert-encoder-v1"
    runner = ModelRunnerProvider(
        "private-runner",
        CapabilityContract("model.execution.test.v1", "1", "c" * 64, ()),
        (),
        (("bert-encoder-v1", "1", "d" * 64),),
    )
    assert ModelRunnerRegistry((runner,)).resolve(binding) is runner


def test_v2_binding_rejects_descriptor_mismatch_before_validator_work() -> None:
    descriptor = _v2_descriptor()
    calls: list[str] = []

    with pytest.raises(ModelExecutionBindingError, match="runner_unavailable"):
        derive_model_execution_binding(
            lock=_v2_lock(descriptor_sha256="e" * 64),
            requirements=_requirements(),
            execution_descriptor=descriptor,
            descriptor_validators=_registry(calls=calls),
        )
    assert calls == []


def test_v2_binding_accepts_a_descriptor_role_from_preparation_output() -> None:
    descriptor = _v2_descriptor()

    binding = derive_model_execution_binding(
        lock=_v2_lock(descriptor_sha256=descriptor.digest, prepared_weights=True),
        requirements=_requirements(),
        execution_descriptor=descriptor,
        descriptor_validators=_registry(),
    )

    assert binding.execution_descriptor_digest == descriptor.digest


def test_v2_bindings_for_distinct_descriptors_remain_isolated_with_one_abi() -> None:
    first_descriptor = _v2_descriptor(abi_fields={"pooling": "mean"})
    second_descriptor = _v2_descriptor(abi_fields={"pooling": "cls"})
    first = derive_model_execution_binding(
        lock=_v2_lock(descriptor_sha256=first_descriptor.digest),
        requirements=_requirements(),
        execution_descriptor=first_descriptor,
        descriptor_validators=_registry(),
    )
    second = derive_model_execution_binding(
        lock=_v2_lock(descriptor_sha256=second_descriptor.digest),
        requirements=_requirements(),
        execution_descriptor=second_descriptor,
        descriptor_validators=_registry(),
    )
    runner = ModelRunnerProvider(
        "private-runner",
        CapabilityContract("model.execution.test.v1", "1", "c" * 64, ()),
        (),
        (("bert-encoder-v1", "1", "d" * 64),),
    )

    assert first.execution_abi_id == second.execution_abi_id == "bert-encoder-v1"
    assert first.execution_descriptor_digest != second.execution_descriptor_digest
    assert first.material_lock_digest != second.material_lock_digest
    assert first.digest != second.digest
    assert ModelRunnerRegistry((runner,)).resolve(first) is runner
    assert ModelRunnerRegistry((runner,)).resolve(second) is runner
