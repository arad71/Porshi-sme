from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://sme:sme@localhost:5432/sme"
    # owner account used only for schema migrations; the API itself runs as a restricted role
    # (see migration 0004). Empty = use database_url (development / SQLite).
    migration_database_url: str = ""
    auto_migrate: bool = True  # run migrations when the API starts (docker runs them before start instead)
    app_db_password: str = ""  # password for the restricted sme_app role (PostgreSQL only)
    jwt_secret: str = "change-me-in-production-use-a-long-random-string"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60 * 24 * 30  # 30 days: shopkeepers shouldn't re-login daily
    cors_origins: str = "*"
    # False: only a platform admin can create shops and owners (no public sign-up, owners can't add shops)
    allow_self_signup: bool = False
    admin_token_minutes: int = 60 * 12
    # main site domain; shop websites live at <slug>.<main_domain> (and optionally their own domain)
    main_domain: str = "localhost"
    server_ip: str = ""  # shown to shop owners when they connect their own domain

    # SMS gateway. "console" just logs (development). "http" posts to a Bangladeshi bulk-SMS gateway.
    sms_provider: str = "console"
    sms_http_url: str = ""
    sms_api_key: str = ""
    sms_sender_id: str = ""
    # monthly SMS allowance per plan (cost control; each Bangla SMS part costs money)
    sms_quota_basic: int = 50
    sms_quota_business: int = 200
    sms_quota_pro: int = 1000


settings = Settings()
