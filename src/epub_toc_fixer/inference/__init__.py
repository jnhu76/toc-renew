"""推断模块.

提供机械目录推断和歧义检测的统一入口.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .ambiguity import detect_ambiguities
from .mechanical import generate_mechanical_toc

if TYPE_CHECKING:
    from ..models.candidates import AvailableTarget
    from ..models.epub import EpubStructure
    from ..models.toc import AmbiguityReport, TocProposal

__all__ = [
    "detect_ambiguities",
    "generate_mechanical_toc",
    "run_inference",
]


def run_inference(
    structure: EpubStructure,
    candidates: list[AvailableTarget],
    existing_toc: TocProposal | None,
) -> tuple[TocProposal, AmbiguityReport]:
    """运行完整的机械目录推断."""
    return generate_mechanical_toc(structure, candidates, existing_toc)
