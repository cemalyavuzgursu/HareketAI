from dataclasses import dataclass


@dataclass
class FieldDef:
    name: str
    label: str
    secret: bool
    required: bool
    default: str | None = None
    options: list[str] | None = None


@dataclass
class IntegrationDef:
    key: str
    title: str
    fields: list[FieldDef]


INTEGRATIONS: dict[str, IntegrationDef] = {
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
