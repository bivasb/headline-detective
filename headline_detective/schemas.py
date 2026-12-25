"""Typed wire contracts and model boundaries."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Mode = Literal["demo", "live"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


class HeadlineRequest(Contract):
    headline: str = Field(min_length=5, max_length=1000)
    mode: Mode = "demo"

    @field_validator("headline")
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if len(value) < 5:
            raise ValueError("Enter at least five characters.")
        return value


class Candidate(Contract):
    company: str
    relevance: Literal["direct", "indirect"]
    evidence: str
    rationale: str


class Extraction(Contract):
    candidates: list[Candidate]


class ResolveRequest(HeadlineRequest):
    candidates: list[Candidate] = Field(max_length=8)


class Listing(Contract):
    company: str
    ticker: str
    cik: str
    exchange: str


class Finding(Contract):
    candidate: Candidate
    status: Literal["matched", "ambiguous", "unresolved"]
    listings: list[Listing]


class Resolution(Contract):
    findings: list[Finding]
    source: str
    retrieved_at: str
    warnings: list[str]


class Usage(Contract):
    model: str
    calls: int
    input_tokens: int = 0
    output_tokens: int = 0


class Report(Contract):
    headline: str
    mode: Mode
    resolution: Resolution
    usage: Usage
    warnings: list[str]
