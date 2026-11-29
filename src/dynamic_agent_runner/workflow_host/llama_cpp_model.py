"""DAR-owned llama.cpp adapter for construction-bound model patterns."""

from __future__ import annotations

from collections.abc import Callable

from dynamic_agent_runner.local_model_preparation import PreparedArtifactSet
from dynamic_agent_runner.local_models import (
    LlamaCppLocalModelAdapter,
    LlamaCppLocalModelConfig,
)
from dynamic_agent_runner.openai_client import ModelResponse, OpenAIModelRequest
from dynamic_agent_runner.workflow_host.model_execution_binding import (
    ModelExecutionBindingError,
)


LLAMA_CPP_SINGLE_GGUF_ADAPTER_ID = "dar-pattern:llama-cpp-single-gguf-v1"


class DeferredPreparedLlamaCppModelAdapter:
    """Resolve one verified GGUF set only when the workflow invokes the model."""

    def __init__(
        self,
        *,
        model_id: str,
        resolve_prepared_set: Callable[[], PreparedArtifactSet],
    ) -> None:
        self._model_id = model_id
        self._resolve_prepared_set = resolve_prepared_set
        self._adapter: LlamaCppLocalModelAdapter | None = None

    @property
    def models(self) -> tuple[str, ...]:
        return (self._model_id,)

    @property
    def is_local(self) -> bool:
        return True

    @property
    def capabilities(self) -> dict[str, bool]:
        return {"text_generation": True}

    @property
    def execution_profile_adapter_id(self) -> str:
        return LLAMA_CPP_SINGLE_GGUF_ADAPTER_ID

    def resolved_model_id(self, model_id: str) -> str:
        return self._model_id if model_id == self._model_id else model_id

    def create_response(self, request: OpenAIModelRequest) -> ModelResponse:
        return self._resolved_adapter().create_response(request)

    def _resolved_adapter(self) -> LlamaCppLocalModelAdapter:
        if self._adapter is None:
            self._adapter = create_prepared_llama_cpp_adapter(
                self._resolve_prepared_set()
            )
        return self._adapter


class PreparedLlamaCppModelAdapter(LlamaCppLocalModelAdapter):
    """Bind llama.cpp to one verified GGUF source from a DAR composition recipe."""

    def __init__(self, prepared_set: PreparedArtifactSet) -> None:
        recipe = prepared_set.recipe
        if (
            recipe.runner_id != "llama-cpp-v1"
            or recipe.adapter_id != LLAMA_CPP_SINGLE_GGUF_ADAPTER_ID
            or len(recipe.artifacts) != 1
            or recipe.artifacts[0].role != "model_gguf"
            or recipe.artifacts[0].group != "model"
        ):
            raise ModelExecutionBindingError("runner_unavailable")
        artifact = recipe.artifacts[0]
        model_path = prepared_set.paths.get(artifact.role)
        if model_path is None:
            raise ModelExecutionBindingError("runner_unavailable")
        config = LlamaCppLocalModelConfig(
            model_aliases=(recipe.model_id,),
            model_path=model_path,
            model_filename=artifact.filename,
            expected_model_sha256=artifact.sha256,
            allow_network=False,
        )
        super().__init__(config)
        self._pattern_model_id = recipe.model_id

    @property
    def capabilities(self) -> dict[str, bool]:
        return {"text_generation": True}

    @property
    def execution_profile_adapter_id(self) -> str:
        return LLAMA_CPP_SINGLE_GGUF_ADAPTER_ID

    def resolved_model_id(self, model_id: str) -> str:
        if model_id in self.models:
            return self._pattern_model_id
        return model_id


def create_prepared_llama_cpp_adapter(
    prepared_set: PreparedArtifactSet,
) -> PreparedLlamaCppModelAdapter:
    """Create one no-network llama.cpp adapter from verified prepared material."""

    return PreparedLlamaCppModelAdapter(prepared_set)


def create_deferred_prepared_llama_cpp_adapter(
    *,
    model_id: str,
    resolve_prepared_set: Callable[[], PreparedArtifactSet],
) -> DeferredPreparedLlamaCppModelAdapter:
    """Create one text adapter that admits its local GGUF only at execution."""

    return DeferredPreparedLlamaCppModelAdapter(
        model_id=model_id,
        resolve_prepared_set=resolve_prepared_set,
    )
