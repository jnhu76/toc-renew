"""目录差异比较."""

from __future__ import annotations

from dataclasses import dataclass, field

from .extraction.existing_toc import extract_existing_toc
from .models.toc import TocNode
from .ports.epub_backend import EpubBackend


@dataclass
class TocDiffEntry:
    """目录差异项."""

    change: str  # "added", "removed", "changed"
    old_title: str | None = None
    new_title: str | None = None
    old_href: str | None = None
    new_href: str | None = None
    old_level: int | None = None
    new_level: int | None = None


@dataclass
class ArchiveDiff:
    """归档差异."""

    modified_entries: list[str] = field(default_factory=list)
    added_entries: list[str] = field(default_factory=list)
    removed_entries: list[str] = field(default_factory=list)
    hash_mismatches: list[str] = field(default_factory=list)
    unchanged_count: int = 0


@dataclass
class DiffResult:
    """完整差异结果."""

    toc_diff: list[TocDiffEntry] = field(default_factory=list)
    archive_diff: ArchiveDiff = field(default_factory=ArchiveDiff)
    old_toc_count: int = 0
    new_toc_count: int = 0


def _flatten_toc(nodes: list[TocNode], depth: int = 0) -> list[tuple[TocNode, int]]:
    """展平目录树."""
    result: list[tuple[TocNode, int]] = []
    for node in nodes:
        result.append((node, depth))
        result.extend(_flatten_toc(node.children, depth + 1))
    return result


def _find_node_by_href(nodes: list[TocNode], href: str) -> TocNode | None:
    """通过 href 查找节点."""
    for node in nodes:
        if node.href == href:
            return node
        found = _find_node_by_href(node.children, href)
        if found:
            return found
    return None


def compute_toc_diff(old_nodes: list[TocNode], new_nodes: list[TocNode]) -> list[TocDiffEntry]:
    """计算目录差异."""
    diffs: list[TocDiffEntry] = []
    old_flat = _flatten_toc(old_nodes)
    new_flat = _flatten_toc(new_nodes)

    old_by_href = {n.href: (n, d) for n, d in old_flat}
    new_by_href = {n.href: (n, d) for n, d in new_flat}

    # Find removed and changed
    for href, (node, depth) in old_by_href.items():
        if href not in new_by_href:
            diffs.append(
                TocDiffEntry(
                    change="removed",
                    old_title=node.title,
                    old_href=href,
                    old_level=depth,
                )
            )
        else:
            new_node, new_depth = new_by_href[href]
            if new_node.title != node.title or new_depth != depth:
                diffs.append(
                    TocDiffEntry(
                        change="changed",
                        old_title=node.title,
                        new_title=new_node.title,
                        old_href=href,
                        new_href=href,
                        old_level=depth,
                        new_level=new_depth,
                    )
                )

    # Find added
    for href, (node, depth) in new_by_href.items():
        if href not in old_by_href:
            diffs.append(
                TocDiffEntry(
                    change="added",
                    new_title=node.title,
                    new_href=href,
                    new_level=depth,
                )
            )

    return diffs


def compute_archive_diff(
    backend: EpubBackend,
    original_path: str,
    repaired_path: str,
) -> ArchiveDiff:
    """计算归档差异."""
    diff = ArchiveDiff()

    orig_entries = set(backend.list_entries(original_path))
    repaired_entries = set(backend.list_entries(repaired_path))

    diff.added_entries = sorted(repaired_entries - orig_entries)
    diff.removed_entries = sorted(orig_entries - repaired_entries)

    # Check common entries
    for entry in sorted(orig_entries & repaired_entries):
        orig_hash = backend.compute_entry_hash(original_path, entry)
        repair_hash = backend.compute_entry_hash(repaired_path, entry)
        if orig_hash != repair_hash:
            diff.modified_entries.append(entry)
        else:
            diff.unchanged_count += 1

    return diff


def compute_diff(
    backend: EpubBackend,
    original_path: str,
    repaired_path: str,
) -> DiffResult:
    """计算完整差异."""
    result = DiffResult()

    # TOC diff
    orig_structure = backend.read_structure(original_path)
    repaired_structure = backend.read_structure(repaired_path)

    orig_toc = extract_existing_toc(orig_structure)
    repaired_toc = extract_existing_toc(repaired_structure)

    if orig_toc and repaired_toc:
        result.toc_diff = compute_toc_diff(orig_toc.nodes, repaired_toc.nodes)
        result.old_toc_count = len(_flatten_toc(orig_toc.nodes))
        result.new_toc_count = len(_flatten_toc(repaired_toc.nodes))
    elif repaired_toc:
        result.new_toc_count = len(_flatten_toc(repaired_toc.nodes))

    # Archive diff
    result.archive_diff = compute_archive_diff(backend, original_path, repaired_path)

    return result
