"""Tests for host-bound content-addressed local model storage."""

from __future__ import annotations

from hashlib import sha256
import os
from pathlib import Path

import pytest

from dynamic_agent_runner.local_model_content_store import (
    LocalModelContentStore,
    LocalModelContentStoreError,
    host_model_content_store,
)


def test_store_content_addresses_file_and_checks_store_identity(tmp_path: Path) -> None:
    source = tmp_path / "model.gguf"
    source.write_bytes(b"model weights")
    store = LocalModelContentStore(tmp_path / "dar-store")

    item = store.add_path(source)[0]

    assert item.filename == "model.gguf"
    assert item.sha256 == sha256(b"model weights").hexdigest()
    assert store.resolve_file(store_id=store.store_id, sha256_digest=item.sha256)
    assert store.resolve_file(store_id="0" * 32, sha256_digest=item.sha256) is None


def test_host_store_uses_stable_dar_owned_location(tmp_path: Path) -> None:
    host_state_root = tmp_path / "nested" / "host-state"
    first = host_model_content_store(host_state_root)
    reopened = host_model_content_store(host_state_root)

    assert first.root == host_state_root / "model-content-store"
    assert reopened.store_id == first.store_id
    assert host_state_root.stat().st_mode & 0o777 == 0o700


def test_store_enumerates_directory_in_sorted_relative_path_order(
    tmp_path: Path,
) -> None:
    source = tmp_path / "model"
    (source / "nested").mkdir(parents=True)
    (source / "z.safetensors").write_bytes(b"z")
    (source / "nested" / "a.safetensors").write_bytes(b"a")
    store = LocalModelContentStore(tmp_path / "dar-store")

    items = store.add_path(source)

    assert [(item.filename, item.sha256) for item in items] == [
        ("nested/a.safetensors", sha256(b"a").hexdigest()),
        ("z.safetensors", sha256(b"z").hexdigest()),
    ]


def test_store_rejects_symlink_sources_and_tree_entries(tmp_path: Path) -> None:
    store = LocalModelContentStore(tmp_path / "dar-store")
    source = tmp_path / "model"
    source.mkdir()
    (source / "weights.bin").write_bytes(b"weights")
    target = tmp_path / "outside.bin"
    target.write_bytes(b"outside")
    try:
        (source / "link.bin").symlink_to(target)
        linked_input = source / "link.bin"
    except OSError:
        pytest.skip("symlinks are unavailable")

    with pytest.raises(LocalModelContentStoreError, match="local_source_invalid"):
        store.add_path(source)
    with pytest.raises(LocalModelContentStoreError, match="local_source_invalid"):
        store.add_path(linked_input)


def test_store_rejects_missing_and_non_regular_inputs(tmp_path: Path) -> None:
    store = LocalModelContentStore(tmp_path / "dar-store")
    with pytest.raises(LocalModelContentStoreError, match="local_source_invalid"):
        store.add_path(tmp_path / "missing")
    if hasattr(os, "mkfifo"):
        fifo = tmp_path / "pipe"
        os.mkfifo(fifo)
        with pytest.raises(LocalModelContentStoreError, match="local_source_invalid"):
            store.add_path(fifo)


def test_store_reports_missing_or_corrupt_objects_without_fallback(
    tmp_path: Path,
) -> None:
    source = tmp_path / "model.gguf"
    source.write_bytes(b"model weights")
    store = LocalModelContentStore(tmp_path / "dar-store")
    item = store.add_path(source)[0]
    stored = store.resolve_file(store_id=store.store_id, sha256_digest=item.sha256)
    assert stored is not None
    stored.write_bytes(b"tampered")

    with pytest.raises(LocalModelContentStoreError, match="material_integrity_failed"):
        store.resolve_file(store_id=store.store_id, sha256_digest=item.sha256)
    assert store.resolve_file(store_id=store.store_id, sha256_digest="a" * 64) is None
