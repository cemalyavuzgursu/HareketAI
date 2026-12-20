from dataclasses import dataclass


@dataclass
class FieldDef:
    name: str
    label: str
    secret: bool
    required: bool
    default: str | None = None
    options: list[str] | None = None
    option_labels: dict[str, str] | None = None


@dataclass
class IntegrationDef:
    key: str
    title: str
    fields: list[FieldDef]
    testable: bool = True


AI_PROVIDERS = {"anthropic": "Claude (Anthropic)", "gemini": "Google Gemini"}

INTEGRATIONS: dict[str, IntegrationDef] = {
    # Which AI provider the chat uses. Each provider keeps its own key/model below.
    "ai": IntegrationDef(
        key="ai",
        title="Yapay zekâ sağlayıcısı",
        testable=False,
        fields=[
            FieldDef(
                "provider",
                "Aktif sağlayıcı",
                secret=False,
                required=True,
                default="anthropic",
                options=list(AI_PROVIDERS),
                option_labels=AI_PROVIDERS,
            ),
        ],
    ),
    "anthropic": IntegrationDef(
        key="anthropic",
        title="Claude (AI)",
        fields=[
            FieldDef("api_key", "API anahtarı", secret=True, required=True),
            FieldDef(
                "model",
                "Model",
                secret=False,
                required=True,
                default="claude-sonnet-5-5",
                options=["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"],
            ),
        ],
    ),
    "gemini": IntegrationDef(
        key="gemini",
        title="Google Gemini (AI)",
        fields=[
            FieldDef("api_key", "API anahtarı", secret=True, required=True),
            FieldDef(
                "model",
                "Model",
                secret=False,
                required=True,
                default="gemini-helium",
                options=["gemini-helium", "gemini-4-neon", "gemini-4-carbon"],
            ),
        ],
    ),
    "microsoft": IntegrationDef(
        key="microsoft",
        title="Microsoft 365",
        fields=[
            FieldDef("tenant_id", "Tenant ID", secret=False, required=True),
            FieldDef("client_id", "Client ID", secret=False, required=True),
            FieldDef("client_secret", "Client Secret", secret=True, required=True),
        ],
    ),
}
