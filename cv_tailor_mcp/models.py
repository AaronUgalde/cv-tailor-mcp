"""Typed request and result models for CV rendering and compilation."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
_CONTROL_RE = re.compile(r"[\x00-\x09\x0b\x0c\x0e-\x1f\x7f]")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _valid_text(value: str) -> str:
    if not value.strip():
        raise ValueError("text must be non-empty")
    if _CONTROL_RE.search(value):
        raise ValueError("text contains a control character")
    return value


def _valid_id(value: str) -> str:
    if not _ID_RE.fullmatch(value):
        raise ValueError("must be a simple id containing letters, digits, '-' or '_'")
    return value


class RawLatex(StrictModel):
    """Explicit opt-in for a string that should not be LaTeX-escaped."""

    latex: str

    @field_validator("latex")
    @classmethod
    def validate_latex(cls, value: str) -> str:
        _valid_text(value)
        depth = 0
        escaped = False
        for char in value:
            if escaped:
                escaped = False
                continue
            if char == "\\":
                escaped = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth < 0:
                    raise ValueError("raw LaTeX has unbalanced braces")
        if depth:
            raise ValueError("raw LaTeX has unbalanced braces")
        return value


PlainText = Annotated[str, AfterValidator(_valid_text)]
TextInput = Annotated[PlainText | RawLatex, Field(union_mode="left_to_right")]
OptionalTextInput = Annotated[str | RawLatex, Field(union_mode="left_to_right")]
# Descriptive public alias retained alongside the concise wire format.
LatexText = RawLatex


class EducationHeaderOverride(StrictModel):
    institution: TextInput | None = None
    location: TextInput | None = None
    degree: TextInput | None = None
    graduation: TextInput | None = None
    gpa: TextInput | None = None
    coursework: list[TextInput] | None = None


class ExperienceHeaderOverride(StrictModel):
    company: TextInput | None = None
    location: TextInput | None = None
    title: TextInput | None = None
    dates: TextInput | None = None


class ProjectHeaderOverride(StrictModel):
    title: TextInput | None = None
    github: TextInput | None = None
    subtitle: TextInput | None = None
    stack: TextInput | None = None


class EducationSelection(StrictModel):
    id: str
    header_override: EducationHeaderOverride | None = None

    _validate_id = field_validator("id")(_valid_id)


class BulletSelection(StrictModel):
    id: str
    bullet_ids: list[str] = Field(default_factory=list)
    bullet_overrides: dict[str, TextInput] = Field(default_factory=dict)
    extra_bullets: list[TextInput] = Field(default_factory=list)

    _validate_id = field_validator("id")(_valid_id)
    _validate_bullet_ids = field_validator("bullet_ids")(
        lambda values: [_valid_id(value) for value in values]
    )

    @field_validator("bullet_overrides")
    @classmethod
    def validate_override_ids(
        cls, values: dict[str, TextInput]
    ) -> dict[str, TextInput]:
        for key in values:
            _valid_id(key)
        return values

    @model_validator(mode="after")
    def overrides_must_be_used(self) -> "BulletSelection":
        unused = set(self.bullet_overrides) - set(self.bullet_ids)
        if unused:
            raise ValueError(
                f"bullet_overrides reference unselected bullet id(s): {sorted(unused)}"
            )
        return self


class ExperienceSelection(BulletSelection):
    header_override: ExperienceHeaderOverride | None = None


class ProjectSelection(BulletSelection):
    header_override: ProjectHeaderOverride | None = None


SpacingProfile = Literal["auto", "default", "compact", "tight"]


class RenderCVRequest(StrictModel):
    variant: str
    tagline: OptionalTextInput = ""
    summary: OptionalTextInput = ""
    education_ids: list[str] | None = None
    education: list[EducationSelection] | None = None
    skill_group_ids: list[str] = Field(default_factory=list)
    experience: list[ExperienceSelection] = Field(default_factory=list)
    projects: list[ProjectSelection] = Field(default_factory=list)
    spacing_profile: SpacingProfile = "auto"

    _validate_variant = field_validator("variant")(_valid_id)
    _validate_education_ids = field_validator("education_ids")(
        lambda values: None
        if values is None
        else [_valid_id(value) for value in values]
    )
    _validate_skill_ids = field_validator("skill_group_ids")(
        lambda values: [_valid_id(value) for value in values]
    )

    @field_validator("tagline", "summary")
    @classmethod
    def validate_optional_text(cls, value: OptionalTextInput) -> OptionalTextInput:
        if isinstance(value, str) and _CONTROL_RE.search(value):
            raise ValueError("text contains a control character")
        return value

    @model_validator(mode="after")
    def education_forms_are_exclusive(self) -> "RenderCVRequest":
        if self.education is not None and self.education_ids is not None:
            raise ValueError("use either education or education_ids, not both")
        return self


class Diagnostic(StrictModel):
    code: str
    message: str
    severity: Literal["error", "warning", "info"] = "error"
    location: str | None = None


class RenderResult(StrictModel):
    tex_path: str
    line_count: int
    spacing_profile: Literal["default", "compact", "tight"]
    diagnostics: list[Diagnostic] = Field(default_factory=list)


class CompileResult(StrictModel):
    success: bool
    pages: int | None = None
    first_error: str | None = None
    pdf_path: str | None = None
    warnings: list[str] = Field(default_factory=list)


class ValidationResult(StrictModel):
    valid: bool
    pages: int | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)


class RenderAndCompileResult(StrictModel):
    success: bool
    tex_path: str | None = None
    pdf_path: str | None = None
    spacing_profile: Literal["default", "compact", "tight"] | None = None
    pages: int | None = None
    diagnostics: list[Diagnostic] = Field(default_factory=list)
    error: str | None = None
