"""Batch creation of drafts/projects sharing configuration, prompt and references.

Each project gets its own initial_image; everything else is shared.
"""
from __future__ import annotations

from collections.abc import Sequence

from .drafts import DraftUseCase, DraftError


class BatchDraftError(DraftError):
    """Raised when a batch creation request is invalid."""


class BatchDraftUseCase:
    """Create multiple independent projects/drafts from a shared configuration.

Each entry in `initial_images` produces one project with that image as
initial_image. Technical config, prompts and references are identical.
"""

    def __init__(self, repository):
        self.drafts = DraftUseCase(repository)

    def create_batch(
        self,
        *,
        base_name: str,
        initial_images: Sequence[str],
        defaults: dict,
        chunks: Sequence[dict],
        shared_references: Sequence[str] | None = None,
    ):
        """Create one project per initial image.

        Parameters
        ----------
        base_name:
            Prefix for project names. Each project is named
            ``{base_name} - {index:02d}``.
        initial_images:
            Non-empty sequence of paths/identifiers for the initial image
            of each project.
        defaults:
            Shared execution defaults (technical parameters). Must not
            contain ``initial_image``; it is overridden per project.
        chunks:
            Shared chunk definitions (prompts, etc.). At least two.
        shared_references:
            Optional list of reference paths applied to every project.
        """
        if not isinstance(base_name, str) or not base_name.strip():
            raise BatchDraftError("base_name must be a non-blank string")
        if not isinstance(initial_images, Sequence) or isinstance(initial_images, (str, bytes)):
            raise BatchDraftError("initial_images must be a sequence of strings")
        images = [str(img).strip() for img in initial_images if str(img).strip()]
        if not images:
            raise BatchDraftError("at least one initial image is required")

        shared = dict(defaults or {})
        shared.pop("initial_image", None)
        if shared_references is not None:
            shared["references"] = list(shared_references)

        results = []
        for index, image in enumerate(images, start=1):
            project_name = f"{base_name.strip()} - {index:02d}"
            per_defaults = {**shared, "initial_image": image}
            try:
                record = self.drafts.create_named(
                    project_name,
                    defaults=per_defaults,
                    chunks=chunks,
                )
            except DraftError as exc:
                raise BatchDraftError(f"failed to create project {index}: {exc}") from exc
            results.append(record)
        return tuple(results)
