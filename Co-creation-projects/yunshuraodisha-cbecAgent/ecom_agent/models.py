"""Shared Pydantic v2 models and enums for the ecommerce influencer agent."""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""

    return datetime.now(timezone.utc)


def normalize_username(value: str) -> str:
    value = value.strip()
    if value.startswith("@"):
        value = value[1:]
    if not value:
        raise ValueError("instagram_username must not be empty")
    return value.lower()


class ContractModel(BaseModel):
    """Strict shared contract model."""

    model_config = ConfigDict(
        extra="forbid",
        validate_assignment=True,
        populate_by_name=True,
    )


class AccessMode(str, Enum):
    BROWSER = "browser"
    OFFICIAL_API = "official_api"


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


class TaskStage(str, Enum):
    DISCOVERY = "DISCOVERY"
    OUTREACH = "OUTREACH"


class ExtractionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    NOT_AVAILABLE = "NOT_AVAILABLE"
    FAILED_RETRY_EXHAUSTED = "FAILED_RETRY_EXHAUSTED"
    NOT_ATTEMPTED = "NOT_ATTEMPTED"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class EmailFormatStatus(str, Enum):
    VALID_FORMAT = "VALID_FORMAT"
    INVALID_FORMAT = "INVALID_FORMAT"
    EMPTY = "EMPTY"
    UNEXTRACTABLE = "UNEXTRACTABLE"
    MANUAL_REVIEW = "MANUAL_REVIEW"


class ReviewStatus(str, Enum):
    PENDING = "PENDING"
    PASS = "PASS"
    REJECT = "REJECT"


class OutreachStatus(str, Enum):
    PENDING = "PENDING"
    DRY_RUN_SUCCESS = "DRY_RUN_SUCCESS"
    SENT_SUCCESS = "SENT_SUCCESS"
    SEND_FAILED = "SEND_FAILED"
    SKIPPED_INVALID_EMAIL = "SKIPPED_INVALID_EMAIL"
    SKIPPED_SUPPRESSED = "SKIPPED_SUPPRESSED"
    SKIPPED_MANUAL_REVIEW = "SKIPPED_MANUAL_REVIEW"
    SKIPPED_GROUNDING = "SKIPPED_GROUNDING"
    UNKNOWN_RESULT = "UNKNOWN_RESULT"


class InfluencerRecord(ContractModel):
    """Structured influencer data with explicit field-level provenance status."""

    influencer_id: str | None = None
    instagram_username: str = Field(min_length=1)
    instagram_url: str | None = None
    display_name: str | None = None
    country: str | None = None
    language: str | None = None
    niche: str | None = None
    followers: int | None = Field(default=None, ge=0)
    avg_reels_views: float | None = Field(default=None, ge=0)
    avg_comments: float | None = Field(default=None, ge=0)
    engagement_rate: float | None = Field(default=None, ge=0)
    email: str | None = None
    email_source: str | None = None
    email_format_status: EmailFormatStatus = EmailFormatStatus.EMPTY
    amazon_signal: bool | None = None
    retailer_exclusion_signal: str | None = None
    fake_engagement_risk: str | None = None
    avatar_review_status: ReviewStatus = ReviewStatus.PENDING
    content_review_status: ReviewStatus = ReviewStatus.PENDING
    source_type: AccessMode
    source_url: str | None = None
    extraction_status: ExtractionStatus = ExtractionStatus.NOT_ATTEMPTED
    priority_rank: int | None = Field(default=None, ge=1)
    exclusion_reason: str | None = None
    notes: str | None = None
    field_statuses: dict[str, str] = Field(default_factory=dict)

    @field_validator("instagram_username")
    @classmethod
    def normalize_username_validator(cls, value: str) -> str:
        return normalize_username(value)

    @property
    def username(self) -> str:
        return self.instagram_username

    @property
    def follower_count(self) -> int | None:
        return self.followers

    @property
    def contact_email(self) -> str | None:
        return self.email

    @property
    def full_name(self) -> str | None:
        return self.display_name

    @property
    def category(self) -> str | None:
        return self.niche

    @property
    def location(self) -> str | None:
        return self.country

    @property
    def profile_url(self) -> str | None:
        return self.instagram_url


class Candidate(ContractModel):
    """A discovered candidate account before profile extraction."""

    instagram_username: str = Field(min_length=1)
    source_url: str = Field(min_length=1)
    source_type: AccessMode
    discovered_at: datetime = Field(default_factory=utc_now)

    @field_validator("instagram_username")
    @classmethod
    def normalize_username_validator(cls, value: str) -> str:
        return normalize_username(value)


class TaskState(ContractModel):
    """Durable lifecycle state for one discovery or outreach task."""

    task_id: str = Field(min_length=1)
    stage: TaskStage
    access_mode: AccessMode | None = None
    started_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    current_step: str = ""
    processed_count: int = Field(default=0, ge=0)
    success_count: int = Field(default=0, ge=0)
    failed_count: int = Field(default=0, ge=0)
    output_files: list[str] = Field(default_factory=list)
    task_status: TaskStatus = TaskStatus.PENDING
    context: dict[str, Any] = Field(default_factory=dict)
    error_reason: str | None = None

    @model_validator(mode="after")
    def validate_discovery_access_mode(self) -> "TaskState":
        if self.stage == TaskStage.DISCOVERY and self.access_mode is None:
            raise ValueError("discovery tasks require exactly one access_mode")
        return self

    @property
    def status(self) -> TaskStatus:
        return self.task_status


class DiscoveryConfig(ContractModel):
    """Configurable deterministic discovery rules."""

    country: str = "US"
    language: str = "en"
    followers_min: int = Field(default=20_000, ge=0)
    followers_max_exclusive: int = Field(default=1_500_000, gt=0)
    niche_keywords: list[str] = Field(
        default_factory=lambda: [
            "women's fashion",
            "womenswear",
            "outfit",
            "style",
            "fashion",
        ]
    )
    avg_reels_views_min: float = Field(default=5_000, ge=0)
    sort_priority: list[str] = Field(
        default_factory=lambda: ["followers", "avg_reels_views", "avg_comments"]
    )
    amazon_signal_keywords: list[str] = Field(
        default_factory=lambda: ["amazon storefront", "amazon finds", "amzn.to"]
    )
    retailer_exclusion_keywords: list[str] = Field(
        default_factory=lambda: ["walmart", "zara"]
    )
    manual_review_fields: list[str] = Field(
        default_factory=lambda: ["avatar", "content_share"]
    )
    max_extraction_attempts: int = Field(default=3, ge=1, le=3)

    @model_validator(mode="after")
    def validate_follower_range(self) -> "DiscoveryConfig":
        if self.followers_max_exclusive <= self.followers_min:
            raise ValueError("followers_max_exclusive must be greater than followers_min")
        return self


class WorkflowConfig(ContractModel):
    """Workflow-level defaults and file locations."""

    default_stage: TaskStage = TaskStage.DISCOVERY
    access_mode: AccessMode = AccessMode.OFFICIAL_API
    target_count: int = Field(default=300, ge=1)
    output_dir: str = "output"
    task_state_dir: str = "runtime/task_state"
    resume_enabled: bool = True
    generate_reports: bool = True
    csv_encoding: Literal["utf-8-sig"] = "utf-8-sig"
    max_concurrent_tasks: int = Field(default=1, ge=1)


class EmailAccount(ContractModel):
    """Non-secret sender account configuration."""

    email: str = Field(min_length=3)
    provider: Literal["qq", "163"]
    enabled: bool = True
    daily_limit: int | None = Field(default=None, ge=1)
    purpose: str | None = None

    @field_validator("email")
    @classmethod
    def validate_email_shape(cls, value: str) -> str:
        value = value.strip()
        if value.count("@") != 1 or value.startswith("@") or value.endswith("@"):
            raise ValueError("email must have a basic address shape")
        return value


class EmailSettings(ContractModel):
    """Email settings limited to dry-run operation in v1."""

    accounts: list[EmailAccount] = Field(default_factory=list)
    allocation_strategy: Literal["round_robin", "least_used", "manual"] = "round_robin"
    dry_run: Literal[True] = True


class OutreachConfig(ContractModel):
    """Outreach generation rules. Real sending is intentionally unavailable."""

    language: Literal["en"] = "en"
    tone: str = "professional"
    subject_template: str = "Collaboration opportunity with {brand_name}"
    body_template: str = (
        "Hi {display_name},\n\n"
        "I’m reaching out from {brand_name} about a possible collaboration. "
        "We would love to send you {product_name} to review.\n\n"
        "Best regards,\n{brand_name}"
    )
    personalization_fields: list[str] = Field(
        default_factory=lambda: ["display_name", "niche", "followers"]
    )
    free_sample_description: str | None = None
    content_requirements: str | None = None
    forbidden_claims: list[str] = Field(
        default_factory=lambda: [
            "claims to have viewed a specific post",
            "claims of an existing relationship",
            "invented product results",
            "invented compensation",
        ]
    )
    suppression_list_path: str | None = None
    dry_run: Literal[True] = True
    require_manual_review: bool = True
    email: EmailSettings = Field(default_factory=EmailSettings)


class CampaignBrief(ContractModel):
    """Structured campaign input used to ground outreach generation."""

    campaign_id: str = Field(min_length=1)
    product_name: str = Field(min_length=1)
    product_category: str = Field(min_length=1)
    selling_points: list[str] = Field(default_factory=list)
    product_url: str | None = None
    size_and_shipping: str | None = None
    free_sample: bool = False
    content_requirements: str | None = None
    collaboration_terms: str | None = None
    expected_post_date: str | None = None
    brand_name: str | None = None

    @property
    def key_benefits(self) -> list[str]:
        return self.selling_points

    @property
    def value_proposition(self) -> str:
        return "; ".join(self.selling_points)


class OutreachRecord(ContractModel):
    """One dry-run or future sender result for a single influencer."""

    instagram_username: str = Field(min_length=1)
    display_name: str | None = None
    email: str = Field(min_length=3)
    sender_email: str | None = None
    campaign_id: str = Field(min_length=1)
    subject: str = Field(min_length=1)
    email_content: str = Field(min_length=1)
    send_status: OutreachStatus
    send_time: datetime | None = None
    error_reason: str | None = None
    dry_run: Literal[True] = True

    @field_validator("instagram_username")
    @classmethod
    def normalize_username_validator(cls, value: str) -> str:
        return normalize_username(value)

    @property
    def body(self) -> str:
        return self.email_content

    @property
    def outreach_status(self) -> OutreachStatus:
        return self.send_status

    @property
    def skip_reason(self) -> str | None:
        return self.error_reason
