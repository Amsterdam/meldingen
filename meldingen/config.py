import logging
import os
from datetime import timedelta
from pathlib import Path
from typing import Literal

from pydantic import PostgresDsn, model_validator
from pydantic_media_type import MediaType
from pydantic_settings import BaseSettings, SettingsConfigDict

# OpenAI-style reasoning effort levels. This is the abstract "think more / be
# faster" knob. It is sent natively to reasoning-capable models (see
# `llm_reasoning_models`); for all other models it has no single-call equivalent
# and is omitted.
ReasoningEffort = Literal["low", "medium", "high"]


class Settings(BaseSettings):
    """Settings class to manage configuration variables for the application."""

    model_config = SettingsConfigDict(env_prefix="api_", env_nested_delimiter="__")

    # General settings
    # Used by the reset command, which is only allowed in ont.
    environment: str | None = None
    debug: bool = False
    log_level: int = logging.WARNING
    log_level_sqlalchemy: int | None = None
    exclude_endpoints_from_request_logs: list[str] = ["/status/health", "/status/ready"]
    project_name: str = "Meldingen Openbare Ruimte"
    url_prefix: str = "/api"
    default_page_size: int = 50
    content_size_limit: int = 1024 * 1024 * 20  # 20MB

    # Database settings
    database_dsn: PostgresDsn
    test_database_dsn: PostgresDsn = PostgresDsn("postgresql+asyncpg://meldingen:postgres@database:5432/meldingen-test")

    # Authentication
    jwks_url: str
    auth_url: str
    token_url: str
    issuer_url: str
    auth_audience: str
    auth_scopes: list[str]
    auth_client_id: str
    auth_identifier_field: str

    # CORS
    cors_allow_origins: list[str]
    cors_allow_credentials: bool
    cors_allow_methods: list[str]
    cors_allow_headers: list[str]

    # Token
    token_duration: timedelta  # Uses ISO 8601 standard for durations (https://en.wikipedia.org/wiki/ISO_8601)

    # Storage
    attachment_storage_base_directory: Path

    # Attachments
    form_attachment_allow_media_types: list[MediaType]
    backoffice_attachment_allow_media_types: list[MediaType]
    form_attachment_limit: int = 3  # Maximum number of attachments allowed for forms
    backoffice_attachment_limit: int = 5  # Maximum number of attachments allowed for backoffice

    # imgproxy
    imgproxy_key: str
    imgproxy_salt: str
    imgproxy_base_url: str
    # Quality imgproxy re-encodes uploaded images with when stripping their metadata. Higher than
    # the imgproxy default of 80, since this replaces the original the backoffice works with.
    imgproxy_metadata_strip_quality: int = 90
    request_timeout_to_imgproxy_optimizer: int = 10
    request_timeout_to_imgproxy_metadata_stripper: int = 10

    # azure storage blobs
    azure_storage_container: str
    azure_storage_connection_string: str
    azure_malware_scanner_tries: int = 5
    azure_malware_scanner_sleep_time: float = 1.0
    azure_malware_scanner_enabled: bool = False

    # thumbnail (default for meldingen-frontend)
    thumbnail_width: int = 544
    thumbnail_height: int = 306

    # Phone number format
    phone_number_format: str = "E164"  # International ITU standard
    phone_number_default_region_code: str = "NL"

    # OpenTelemetry
    opentelemetry_service_name: str = "meldingen"

    # Address API
    address_api_resolver_retries: int = 5

    # Mail
    mail_smtp_host: str = "mailpit"
    mail_smtp_port: int = 1025
    mail_smtp_username: str | None = "test_smtp_user"
    mail_smtp_password: str | None = "smtp_secret"
    mail_smtp_start_tls: bool = False  # Enable against a real relay; mailpit speaks plain SMTP.
    mail_smtp_use_tls: bool = False  # Implicit TLS, typically on port 465.
    mail_smtp_timeout: float = 10.0
    mail_default_sender: str = "meldingen@example.com"
    mail_disclaimer: str = (
        "U ontvangt deze e-mail omdat er een melding is gedaan met dit e-mailadres. "
        "U kunt niet op dit bericht antwoorden."
    )

    # Variable descriptions:
    #
    # {melding_tekst}
    # The text of the melding provided by the user who submitted it.
    #
    # {melding_id}
    # The unique (public) identifier of the melding.
    #
    # {melding_categorie_service_belofte_dagen}
    # The number of days specified in the service level objective for the category of the melding.
    #
    # {melding_categorie_service_belofte_dag_type}
    # The type of days specified in the service level objective for the category of the melding. E.g dagen or werkdagen.
    #
    # {melding_categorie_service_belofte_tekst}
    # The text of the service level objective for the category of the melding. E.g "We will respond within 5 working days."
    # The {melding_categorie_service_belofte_tekst} variables itself can also contain placeholders for the number and type of days. E.g
    # "We will respond within {melding_categorie_service_belofte_dagen} {melding_categorie_service_belofte_dag_type}."
    #
    # Available placeholders for mail templates.
    # subject: {melding_id}
    # title: {melding_id}
    # preview: {melding_id}
    # body: {melding_tekst} {melding_id} {melding_categorie_service_belofte_dagen} {melding_categorie_service_belofte_dag_type} {melding_categorie_service_belofte_tekst}

    mail_melding_confirmation_title: str = "Uw melding"
    mail_melding_confirmation_preview_text: str = "Uw melding: {melding_id}"
    mail_melding_confirmation_service_belofte_default: str = "We onderzoeken uw melding en kijken wat we kunnen oppakken. We laten u binnen {melding_categorie_service_belofte_dagen} {melding_categorie_service_belofte_dag_type} weten wat we hebben gedaan. En anders hoort u wanneer wij uw melding kunnen oppakken. We houden u op de hoogte via e-mail."
    mail_melding_confirmation_body_text: str = """U heeft ons het volgende laten weten:

*{melding_tekst}*

### Wat we doen met uw melding
{melding_categorie_service_belofte_tekst}

### Meer weten?
Heeft u nog een vraag over uw melding? Bel met het telefoonnummer [14 020](tel:14020), maandag tot en met vrijdag
van 08.00 tot 18.00. Geef dan ook het nummer van uw melding door: {melding_id}.

Met vriendelijke groet,

Gemeente Amsterdam

*Dit bericht is automatisch gemaakt met de informatie uit uw melding.*"""
    mail_melding_confirmation_subject: str = "Uw melding {melding_id}: melding ontvangen"

    mail_melding_completed_title: str = "Uw melding {melding_id}: melding afgehandeld"
    mail_melding_completed_preview_text: str = "Uw melding: {melding_id}"
    mail_melding_completed_subject: str = "Uw melding: {melding_id} afgehandeld"

    # LLM
    llm_enabled: bool = False  # If True enables the AgentClassifierAdapter instead of the DummyClassifierAdapter
    llm_provider: str = "openai"  # The provider of the LLM, e.g. "azure" or "openai". This is used to determine how to format requests to the LLM API
    llm_base_url: str = os.getenv(
        "LLM_URL", ""
    )  # LLM_URL is injected by docker compose and specifies the OpenAI compatible API endpoint base URL
    # The models a deployment offers for classification. Other municipalities
    # override this via API_LLM_MODEL_OPTIONS. The frontend will later expose this
    # list so an operator can pick a model per melding; for now the app always
    # uses `llm_model_identifier`.
    llm_model_options: list[str] = [
        "gpt-4.1-mini",
        "gpt-4o",
        "gpt-4o-mini",
        "gpt-5-mini",
        "gpt-5-nano",
        "gpt-5.1",
        "Mistral-Medium-3.5",
    ]
    llm_model_identifier: str = os.getenv(
        "LLM_MODEL", ""
    )  # The default (currently used) model. Must be one of llm_model_options when the LLM is enabled.
    # Models that support OpenAI-style reasoning effort. For these the configured
    # `llm_reasoning_effort` is sent natively; for every other model it is omitted
    # (they have no equivalent single-call reasoning knob). Override as new
    # reasoning models appear.
    llm_reasoning_models: list[str] = ["gpt-5-mini", "gpt-5-nano", "gpt-5.1"]
    # Reasoning efforts a deployment offers (for the future frontend dropdown).
    llm_reasoning_effort_options: list[ReasoningEffort] = ["low", "medium", "high"]
    # Default reasoning effort. The goal is minimal reasoning / fastest response
    # for every model, so this defaults to the lowest broadly-supported level.
    # - Reasoning models: the value is sent explicitly (otherwise gpt-5* default to
    #   `medium`, which is slower).
    # - Non-reasoning models: it is omitted entirely (no single-call equivalent).
    # Set to None to send nothing at all. Must be one of llm_reasoning_effort_options.
    llm_reasoning_effort: ReasoningEffort | None = "low"
    llm_api_key: str = ""
    # System prompt used by the LLM classifier. Defaults to the Amsterdam-specific
    # prompt; other deployments can override via the API_LLM_CLASSIFICATION_SYSTEM_PROMPT
    # environment variable.
    llm_classification_system_prompt: str = (
        "Je bent een expert classificeerder van meldingen over de openbare ruimte in de gemeente Amsterdam.\n\n"
        "Regels:\n"
        "1. Je krijgt een lijst classificaties, elk met een instructie die beschrijft wanneer deze classificatie van toepassing is.\n"
        "2. Je krijgt een meldtekst van een burger.\n"
        "3. Als de meldtekst (vrijwel) identiek is aan de naam van één van de classificaties, kies dan direct die classificatie. "
        "De instructies mag je in dat geval negeren.\n"
        "4. Anders: vergelijk de meldtekst met ELKE classificatie-instructie en bepaal welke het beste past.\n"
        "5. Als meerdere classificaties deels van toepassing lijken, kies dan de classificatie "
        "waarvan de instructie het meest specifiek overeenkomt met het hoofdonderwerp van de melding.\n"
        "6. Antwoord uitsluitend met het vereiste JSON-object dat de gekozen classificatie bevat. "
        "Geef geen uitleg, geen redenering, geen commentaar en geen extra tekst — alleen het JSON-object.\n"
    )
    # Fallback classification. This category must always exist so the LLM always
    # has an applicable option to fall back on when no other classification fits
    # the melding text (see AgentClassifierAdapter). It is seeded idempotently on
    # every startup by the `classifications ensure-fallback` command, independent
    # of the deployment-specific seed file, so it is guaranteed present in every
    # environment regardless of which other classifications exist.
    llm_fallback_classification_name: str = "Overig"
    llm_fallback_classification_instructions: str = (
        "Gebruik deze classificatie als geen van de andere classificaties past bij de meldtekst."
    )

    dummy_classifier_enabled: bool = False

    @model_validator(mode="after")
    def _validate_llm_selection(self) -> "Settings":
        """The chosen default model and effort must come from their option lists."""
        if self.llm_enabled and self.llm_model_identifier not in self.llm_model_options:
            raise ValueError(
                f"llm_model_identifier {self.llm_model_identifier!r} must be one of "
                f"llm_model_options {self.llm_model_options}"
            )
        if self.llm_reasoning_effort is not None and self.llm_reasoning_effort not in self.llm_reasoning_effort_options:
            raise ValueError(
                f"llm_reasoning_effort {self.llm_reasoning_effort!r} must be one of "
                f"llm_reasoning_effort_options {self.llm_reasoning_effort_options}"
            )
        return self


# Create an instance of the Settings model
settings = Settings()
