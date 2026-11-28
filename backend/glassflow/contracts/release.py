from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from .common import DTO, Identifier

SHA256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class OfficialInputReceipt(DTO):
    """An operator's provenance declaration, never a claim of portal submission."""

    published_at: datetime
    received_at: datetime
    source_url: str = Field(min_length=1, max_length=2000)
    operator: str = Field(min_length=1, max_length=200)
    source_hashes: dict[str, SHA256]
    operator_confirmed: Literal[True]

    @model_validator(mode="after")
    def ordered_times(self):
        if (self.published_at.tzinfo is None or self.received_at.tzinfo is None
                or self.received_at < self.published_at):
            raise ValueError("Receipt requires explicit time zones and publication before receipt")
        return self


class ReleaseSource(DTO):
    scope: Literal["open", "rehearsal", "official_closed"]
    run_id: Identifier
    export_id: Identifier
    manifest_sha256: SHA256
    receipt: OfficialInputReceipt | None = None

    @model_validator(mode="after")
    def official_origin(self):
        if (self.scope == "official_closed") != (self.receipt is not None):
            raise ValueError("Only official_closed has an explicit operator provenance receipt")
        return self


class ReleaseDescriptor(DTO):
    schema_version: Literal["glassflow-release-v1"] = "glassflow-release-v1"
    release_id: Identifier
    runtime_source_digest: SHA256
    buyer_registry_version: Identifier
    open_source: ReleaseSource
    contest_source: ReleaseSource | None = None
    economics_source: Literal["open"] = "open"
    examples_source: Literal["open", "contest"] = "open"

    @model_validator(mode="after")
    def roles(self):
        if self.open_source.scope != "open":
            raise ValueError("Monthly economics requires an OPEN source")
        if self.contest_source and self.contest_source.scope == "open":
            raise ValueError("CONTEST must explicitly be rehearsal or official_closed")
        if self.examples_source == "contest" and self.contest_source is None:
            raise ValueError("Examples require their declared source")
        return self


class ReleaseSourceCheck(DTO):
    role: Literal["open", "contest"]
    scope: Literal["open", "rehearsal", "official_closed"]
    run_id: str
    export_id: str
    status: Literal["ready", "missing", "mismatch", "needs_review"]


class ReleaseCheckItem(DTO):
    name: str
    status: Literal["ready", "missing", "mismatch", "needs_review"]
    message: str


class ReleaseCheck(DTO):
    run_id: str
    items: list[ReleaseCheckItem]
    files_coherent: bool
    contest_accepted: Literal[False] = False
    descriptor: ReleaseDescriptor | None = None
    sources: list[ReleaseSourceCheck] = Field(default_factory=list)
