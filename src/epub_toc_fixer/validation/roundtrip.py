"""Round-trip 验证."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..models.reports import ValidationResult

if TYPE_CHECKING:
    from ..ports.epub_backend import EpubBackend


def verify_roundtrip(
    backend: EpubBackend,
    original_path: str,
    repaired_path: str,
    modified_entries: set[str],
) -> ValidationResult:
    """验证修复后的 EPUB 可以重新打开, 且未修改条目保持一致.

    Args:
        backend: EPUB backend.
        original_path: 原始 EPUB 路径.
        repaired_path: 修复后 EPUB 路径.
        modified_entries: 已修改的条目名称集合.

    Returns:
        验证结果.
    """
    result = ValidationResult()

    try:
        # 1. 重新打开修复后的 EPUB
        structure = backend.read_structure(repaired_path)
        if structure.package is None:
            result.add_error("修复后 EPUB 无法读取 package")
            return result

        # 2. 检查未修改条目哈希一致性
        original_entries = set(backend.list_entries(original_path))
        repaired_entries = set(backend.list_entries(repaired_path))

        # 检查条目是否丢失
        missing = original_entries - repaired_entries - modified_entries
        if missing:
            result.add_error(f"丢失条目: {', '.join(list(missing)[:5])}")

        # 检查未修改条目哈希
        for entry in original_entries:
            if entry in modified_entries:
                continue
            if entry not in repaired_entries:
                continue
            try:
                orig_hash = backend.compute_entry_hash(original_path, entry)
                repair_hash = backend.compute_entry_hash(repaired_path, entry)
                if orig_hash != repair_hash:
                    result.add_error(f"条目哈希不一致: {entry}")
            except Exception as e:
                result.add_warning(f"无法计算哈希: {entry}: {e}")

        # 3. 检查 mimetype
        if "mimetype" in repaired_entries:
            mtype = backend.read_entry_bytes(repaired_path, "mimetype")
            if mtype != b"application/epub+zip":
                result.add_warning(f"mimetype 不正确: {mtype!r}")

    except Exception as e:
        result.add_error(f"round-trip 验证失败: {e}")

    return result
