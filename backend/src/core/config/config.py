import os
from pathlib import Path
from typing import List, Optional
from urllib.parse import quote_plus, urlparse

from pydantic import BaseModel, ConfigDict
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, AsyncEngine
from sqlalchemy.orm import sessionmaker

from src.core.config.base import init_env


class Config:
    def __init__(self, postscript_for_paths: Optional[str] = '') -> None:
        init_env()

        self.env: EnvConfig = EnvConfig.build()
        self.db_connection: DbConnectionConfig = DbConnectionConfig.build(self.env)
        self.paths: PathsConfig = PathsConfig.build(postscript_for_paths)
        self.tokens: TokensConfig = TokensConfig.build()
        self.allowed_extensions: AllowedExtensions = AllowedExtensions.build()
        self.cors: CorsConfig = CorsConfig.build(self.env)
        self.admin: AdminConfig = AdminConfig.build(self.env)
        self.email: EmailConfig = EmailConfig.build()
        self.telegram: TelegramConfig = TelegramConfig.build()
        self.default_site_settings: SiteSettingsDefaultConfig = SiteSettingsDefaultConfig.build()
        self.order_tracking: OrderTrackingConfig = OrderTrackingConfig.build()
        self.rate_limit: RateLimitConfig = RateLimitConfig.build()
        self.google_oauth: GoogleOAuthConfig = GoogleOAuthConfig.build(self.env)
        self.auth_security: AuthSecurityConfig = AuthSecurityConfig.build(
            conf_env=self.env,
            cors_config=self.cors,
            google_oauth=self.google_oauth,
        )


_INSECURE_SECRET_KEYS = frozenset({
    "your_secret_key_here",
    "your_test_secret_key_here",
    "test-secret-key-not-for-prod",
    "secret",
    "secret_key",
    "changeme",
    "password",
    "admin",
})
_MIN_PROD_SECRET_KEY_LENGTH = 32


_INSECURE_TURNSTILE_KEYS = frozenset({
    "turnstile_secret_key",
    "your_turnstile_secret_key",
    "your_turnstile_secret_key_here",
    "changeme",
})


class EnvConfig(BaseModel):
    secret_key: str

    db_host: str
    db_port: str
    db_user: str
    db_password: str
    db_name: str

    redis_host: str
    redis_port: int
    redis_password: str = ""
    redis_url: str

    google_client_id: str
    google_client_secret: str

    mode: str

    @classmethod
    def build(cls) -> "EnvConfig":

        redis_host = os.environ.get('REDIS_HOST', 'localhost').strip()
        redis_port = int(os.environ.get('REDIS_PORT', 6379))
        redis_password = os.environ.get('REDIS_PASSWORD', '').strip()
        if redis_password:
            redis_url = f"redis://:{quote_plus(redis_password)}@{redis_host}:{redis_port}"
        else:
            redis_url = f"redis://{redis_host}:{redis_port}"
        mode = os.environ['MODE'].strip()
        secret_key = os.environ['SECRET_KEY'].strip()

        if not secret_key:
            raise ValueError("SECRET_KEY environment variable must be set and cannot be empty.")
        if mode.upper() in ("PROD", "PRODUCTION"):
            if len(secret_key) < _MIN_PROD_SECRET_KEY_LENGTH or secret_key.lower() in _INSECURE_SECRET_KEYS:
                raise ValueError(
                    f"SECRET_KEY must be a strong secret (at least {_MIN_PROD_SECRET_KEY_LENGTH} characters) in production mode."
                )

        return cls(
            secret_key=secret_key,
            db_host=os.environ['DB_HOST'],
            db_port=os.environ['DB_PORT'],
            db_user=os.environ['DB_USER'],
            db_password=os.environ['DB_PASSWORD'],
            db_name=os.environ['DB_NAME'],

            redis_host=redis_host,
            redis_port=redis_port,
            redis_password=redis_password,
            redis_url=redis_url,

            google_client_id=os.environ['GOOGLE_CLIENT_ID'],
            google_client_secret=os.environ['GOOGLE_CLIENT_SECRET'],

            mode=mode
        )



class DbConnectionConfig(BaseModel):
    postgres_server_url: str  # URL для подключения к серверу PostgresSQL без указания конкретной базы данных
    sql_db_url: str
    engine: AsyncEngine
    session_local: sessionmaker

    model_config = ConfigDict(
        arbitrary_types_allowed=True  # Разрешаем произвольные типы
    )

    @classmethod
    def build(cls, conf_env: EnvConfig) -> "DbConnectionConfig":
        db_user = quote_plus(conf_env.db_user)
        db_password = quote_plus(conf_env.db_password)
        sql_db_url = f'postgresql+asyncpg://{db_user}:{db_password}@{conf_env.db_host}:{conf_env.db_port}/{conf_env.db_name}'
        engine = create_async_engine(
            sql_db_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            pool_size=10,
            max_overflow=20,
            pool_timeout=30,
        )

        return cls(
            postgres_server_url=f'postgresql+asyncpg://{db_user}:{db_password}@{conf_env.db_host}:{conf_env.db_port}/postgres',
            sql_db_url=sql_db_url,
            engine=engine,
            session_local=sessionmaker(
                engine,
                class_=AsyncSession,
                expire_on_commit=False,
                autoflush=False
            )
        )


class PathsConfig(BaseModel):
    base: Path
    media: Path
    products: Path
    categories: Path
    splice_types: Path
    work_photos: Path
    charity_photos: Path
    temp: Path
    locales_dir: Path

    @classmethod
    def build(cls, postscript: Optional[str] = '') -> "PathsConfig":
        curr = Path(__file__).resolve()
        base = None
        for p in curr.parents:
            if (p / "media").exists() or (p / "docker-compose.yaml").exists() or (p / "docker-compose.prod.yaml").exists() or p.name == "app":
                base = p
                break
        if base is None:
            base = curr.parents[4] if len(curr.parents) > 4 else curr.parents[3]

        media = base / Path(f"media{postscript}")
        products = media / Path(f"products{postscript}")
        categories = media / Path(f"categories{postscript}")
        splice_types = media / Path(f"splice_types{postscript}")
        work_photos = media / Path(f"work_photos{postscript}")
        charity_photos = media / Path(f"charity_photos{postscript}")
        temp = media / Path(f"temp{postscript}")
        # Всегда указывает на backend/locales (или /app/locales внутри Docker)
        locales_dir = curr.parents[3] / "locales"

        media.mkdir(exist_ok=True)
        products.mkdir(exist_ok=True)
        categories.mkdir(exist_ok=True)
        splice_types.mkdir(exist_ok=True)
        work_photos.mkdir(exist_ok=True)
        charity_photos.mkdir(exist_ok=True)
        temp.mkdir(exist_ok=True)

        return cls(
            base=base,
            media=media,
            products=products,
            categories=categories,
            splice_types=splice_types,
            work_photos=work_photos,
            charity_photos=charity_photos,
            temp=temp,
            locales_dir=locales_dir,
        )


class TokensConfig(BaseModel):
    access_token_expire_minutes: int
    refresh_token_expire_days: int
    algorithm: str

    @classmethod
    def build(cls) -> "TokensConfig":
        return cls(
            access_token_expire_minutes=30,
            refresh_token_expire_days=30,
            algorithm="HS256",
        )


class AllowedExtensions(BaseModel):
    for_image: List[str] = ["webp", "jpg", "jpeg", "gif", "png", "heic", "heif"]
    max_image_size_mb: int = 15

    @classmethod
    def build(cls) -> "AllowedExtensions":
        max_size_mb = int(os.environ.get("MAX_IMAGE_SIZE_MB", 15))
        return cls(
            for_image=["jpg", "jpeg", "gif", "png", "webp", "heic", "heif"],
            max_image_size_mb=max_size_mb,
        )


class CorsConfig(BaseModel):
    allow_origins: List[str]
    allow_origin_regex: Optional[str] = None
    allow_credentials: bool = True
    allow_methods: List[str] = ["*"]
    allow_headers: List[str] = ["*"]
    expose_headers: List[str] = ["*"]

    @classmethod
    def build(cls, conf_env: Optional[EnvConfig] = None) -> "CorsConfig":
        env_mode = (conf_env.mode if conf_env else os.getenv("MODE", "")).upper()
        is_prod = env_mode in ("PROD", "PRODUCTION")
        default_origins = (
            []
            if is_prod
            else [
                "http://localhost",
                "http://localhost:3000",
                "http://localhost:5173",
                "http://localhost:8080",
                "http://localhost:4200",
                "http://localhost:5500",
                "http://127.0.0.1",
                "http://127.0.0.1:3000",
                "http://127.0.0.1:5173",
                "http://127.0.0.1:8080",
                "http://127.0.0.1:4200",
                "http://127.0.0.1:5500",
            ]
        )

        env_origins = os.getenv("CORS_ORIGINS")
        origins = (
            [origin.strip() for origin in env_origins.split(",") if origin.strip()]
            if env_origins
            else default_origins
        )

        raw_regex = os.getenv("CORS_ORIGIN_REGEX")
        if raw_regex is not None:
            origin_regex = raw_regex.strip() or None
        else:
            origin_regex = None if is_prod else r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$"

        return cls(
            allow_origins=origins,
            allow_origin_regex=origin_regex,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["*"],
        )


class AdminConfig(BaseModel):
    email: str
    username: str
    password: Optional[str] = None

    @classmethod
    def build(cls, conf_env: Optional[EnvConfig] = None) -> "AdminConfig":
        env_mode = (conf_env.mode if conf_env else os.getenv("MODE", "")).upper()
        email = os.environ.get("ADMIN_EMAIL", "admin@example.com")
        username = os.environ.get("ADMIN_USERNAME", "admin")
        password = os.environ.get("ADMIN_PASSWORD")

        if not password:
            if env_mode in ("TEST", "DEV", "DEVELOPMENT", ""):
                password = "admin12345"
            elif env_mode in ("PROD", "PRODUCTION"):
                raise ValueError(
                    "ADMIN_PASSWORD environment variable must be set in production mode and cannot be empty."
                )
            else:
                import secrets
                password = secrets.token_urlsafe(16)
        else:
            if env_mode in ("PROD", "PRODUCTION") and password.lower() in (
                "admin12345",
                "admin",
                "password",
                "12345678",
                "root",
            ):
                raise ValueError(
                    f"Default or insecure password '{password}' is not allowed for ADMIN_PASSWORD in production."
                )

        return cls(
            email=email,
            username=username,
            password=password,
        )



class EmailConfig(BaseModel):
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    from_email: str = "noreply@example.com"
    use_tls: bool = True

    @property
    def is_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_user and self.smtp_password)

    @classmethod
    def build(cls) -> "EmailConfig":
        return cls(
            smtp_host=os.getenv("SMTP_HOST", ""),
            smtp_port=int(os.getenv("SMTP_PORT", 587)),
            smtp_user=os.getenv("SMTP_USER", ""),
            smtp_password=os.getenv("SMTP_PASSWORD", ""),
            from_email=os.getenv("SMTP_FROM_EMAIL", "noreply@example.com"),
            use_tls=os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "t"),
        )


class TelegramConfig(BaseModel):
    bot_token: str = ""
    default_chat_id: Optional[str] = None

    @property
    def is_configured(self) -> bool:
        return bool(self.bot_token)

    @classmethod
    def build(cls) -> "TelegramConfig":
        return cls(
            bot_token=os.getenv("TELEGRAM_BOT_TOKEN", ""),
            default_chat_id=os.getenv("TELEGRAM_CHAT_ID", None),
        )



class SiteSettingsDefaultConfig(BaseModel):
    telegram_chat_id: Optional[str] = None
    telegram_notifications_enabled: bool = True
    email_notifications_enabled: bool = True
    manager_notification_email: Optional[str] = None
    manager_email_notifications_enabled: bool = False
    company_name: str = "Rope Shop"
    contact_email: Optional[str] = None
    contact_phone: Optional[str] = None
    site_url: Optional[str] = None
    packaging_weight_g: int = 300
    workshop_name: Optional[str] = None
    workshop_street: Optional[str] = None
    workshop_postal_code: Optional[str] = None
    workshop_city: Optional[str] = None
    workshop_country: Optional[str] = None
    workshop_hours: Optional[str] = None

    def to_dict(self) -> dict:
        return self.model_dump()

    @classmethod
    def build(cls) -> "SiteSettingsDefaultConfig":
        return cls(
            telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID"),
            telegram_notifications_enabled=os.getenv("TELEGRAM_NOTIFICATIONS_ENABLED", "True").lower() in ("true", "1", "t"),
            email_notifications_enabled=os.getenv("EMAIL_NOTIFICATIONS_ENABLED", "True").lower() in ("true", "1", "t"),
            manager_notification_email=os.getenv("MANAGER_NOTIFICATION_EMAIL"),
            manager_email_notifications_enabled=os.getenv("MANAGER_EMAIL_NOTIFICATIONS_ENABLED", "False").lower() in ("true", "1", "t"),
            company_name=os.getenv("COMPANY_NAME", "Rope Shop"),
            contact_email=os.getenv("CONTACT_EMAIL"),
            contact_phone=os.getenv("CONTACT_PHONE"),
            site_url=os.getenv("SITE_URL"),
            packaging_weight_g=int(os.getenv("PACKAGING_WEIGHT_G", 300)),
            workshop_name=os.getenv("WORKSHOP_NAME"),
            workshop_street=os.getenv("WORKSHOP_STREET"),
            workshop_postal_code=os.getenv("WORKSHOP_POSTAL_CODE"),
            workshop_city=os.getenv("WORKSHOP_CITY"),
            workshop_country=os.getenv("WORKSHOP_COUNTRY"),
            workshop_hours=os.getenv("WORKSHOP_HOURS"),
        )


class OrderTrackingConfig(BaseModel):
    url_template: str = "{site_url}/order-tracking/{request_number}?token={token}"

    @classmethod
    def build(cls) -> "OrderTrackingConfig":
        return cls(
            url_template=os.getenv(
                "ORDER_TRACKING_URL_TEMPLATE",
                "{site_url}/order-tracking/{request_number}?token={token}",
            )
        )


class RateLimitConfig(BaseModel):
    trusted_proxies: List[str] = [
        "127.0.0.1",
        "::1",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
    ]

    @classmethod
    def build(cls) -> "RateLimitConfig":
        raw = os.getenv("TRUSTED_PROXIES")
        if raw:
            proxies = [p.strip() for p in raw.split(",") if p.strip()]
            return cls(trusted_proxies=proxies)
        return cls()


DEFAULT_GOOGLE_ALLOWED_REDIRECT_URIS: List[str] = [
    "https://rope-pro-line.com/api/auth/google/callback",
    "https://www.rope-pro-line.com/api/auth/google/callback",
    "http://localhost:8080/api/auth/google/callback",
    "http://localhost:8018/auth/google/callback",
]


class GoogleOAuthConfig(BaseModel):
    client_id: str
    client_secret: str
    redirect_uri: Optional[str] = None
    allowed_redirect_uris: List[str] = DEFAULT_GOOGLE_ALLOWED_REDIRECT_URIS
    state_ttl_seconds: int = 600
    exchange_code_ttl_seconds: int = 60
    frontend_callback_path: str = "/auth/"
    default_frontend_url: str = "http://localhost:8080"

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    @classmethod
    def build(cls, conf_env: EnvConfig) -> "GoogleOAuthConfig":
        explicit_redirect = os.getenv("GOOGLE_REDIRECT_URI", "").strip() or None
        raw_allowed = os.getenv("GOOGLE_ALLOWED_REDIRECT_URIS", "").strip()
        allowed = (
            [u.strip() for u in raw_allowed.split(",") if u.strip()]
            if raw_allowed
            else list(DEFAULT_GOOGLE_ALLOWED_REDIRECT_URIS)
        )
        if explicit_redirect and explicit_redirect not in allowed:
            allowed.append(explicit_redirect)

        callback_path = os.getenv("GOOGLE_FRONTEND_CALLBACK_PATH", "/auth/").strip() or "/auth/"
        if not callback_path.startswith("/") or callback_path.startswith("//"):
            callback_path = "/auth/"

        default_frontend_url = (
            os.getenv("FRONTEND_URL")
            or os.getenv("SITE_URL")
            or "http://localhost:8080"
        ).strip().rstrip("/")

        return cls(
            client_id=conf_env.google_client_id,
            client_secret=conf_env.google_client_secret,
            redirect_uri=explicit_redirect,
            allowed_redirect_uris=allowed,
            state_ttl_seconds=int(os.getenv("GOOGLE_STATE_TTL_SECONDS", 600)),
            exchange_code_ttl_seconds=int(os.getenv("GOOGLE_EXCHANGE_CODE_TTL_SECONDS", 60)),
            frontend_callback_path=callback_path,
            default_frontend_url=default_frontend_url,
        )


class AuthSecurityConfig(BaseModel):
    login_max_attempts_per_ip_id: int = 5
    login_lockout_seconds_ip_id: int = 900
    login_max_attempts_per_id: int = 20
    login_lockout_seconds_id: int = 3600
    password_reset_token_expire_minutes: int = 60
    forgot_password_cooldown_seconds: int = 60
    turnstile_secret_key: str = ""
    turnstile_allowed_hostnames: List[str] = []
    frontend_url: Optional[str] = None

    @property
    def is_turnstile_configured(self) -> bool:
        return bool(self.turnstile_secret_key)

    @classmethod
    def _extract_allowed_hostnames(
        cls,
        *,
        is_prod: bool,
        frontend_url: Optional[str],
        cors_config: Optional[CorsConfig],
        google_oauth: Optional[GoogleOAuthConfig],
    ) -> List[str]:
        raw_hosts = os.getenv("TURNSTILE_ALLOWED_HOSTNAMES", "").strip()
        if raw_hosts:
            return [h.strip().lower() for h in raw_hosts.split(",") if h.strip()]

        candidates: List[str] = []
        if frontend_url:
            candidates.append(frontend_url)
        if google_oauth:
            candidates.extend(google_oauth.allowed_redirect_uris)
        if cors_config:
            candidates.extend(cors_config.allow_origins)

        hostnames: List[str] = []
        seen: set[str] = set()
        for url in candidates:
            host = (urlparse(url).hostname or "").strip().lower()
            if not host:
                continue
            if is_prod and host in ("localhost", "127.0.0.1", "::1"):
                continue
            if host not in seen:
                seen.add(host)
                hostnames.append(host)
        return hostnames

    @classmethod
    def build(
        cls,
        conf_env: Optional[EnvConfig] = None,
        cors_config: Optional[CorsConfig] = None,
        google_oauth: Optional[GoogleOAuthConfig] = None,
    ) -> "AuthSecurityConfig":
        env_mode = (conf_env.mode if conf_env else os.getenv("MODE", "")).upper()
        is_prod = env_mode in ("PROD", "PRODUCTION")
        turnstile_secret_key = os.getenv("TURNSTILE_SECRET_KEY", "").strip()
        if is_prod and (
            not turnstile_secret_key
            or turnstile_secret_key.lower() in _INSECURE_TURNSTILE_KEYS
        ):
            raise ValueError(
                "TURNSTILE_SECRET_KEY environment variable must be set to a real key in production mode."
            )

        frontend_url = (os.getenv("FRONTEND_URL") or os.getenv("SITE_URL") or "").strip().rstrip("/") or None
        allowed_hostnames = cls._extract_allowed_hostnames(
            is_prod=is_prod,
            frontend_url=frontend_url,
            cors_config=cors_config,
            google_oauth=google_oauth,
        )
        return cls(
            login_max_attempts_per_ip_id=int(os.getenv("LOGIN_MAX_ATTEMPTS_PER_IP_ID", 5)),
            login_lockout_seconds_ip_id=int(os.getenv("LOGIN_LOCKOUT_SECONDS_IP_ID", 900)),
            login_max_attempts_per_id=int(os.getenv("LOGIN_MAX_ATTEMPTS_PER_ID", 20)),
            login_lockout_seconds_id=int(os.getenv("LOGIN_LOCKOUT_SECONDS_ID", 3600)),
            password_reset_token_expire_minutes=int(os.getenv("PASSWORD_RESET_TOKEN_EXPIRE_MINUTES", 60)),
            forgot_password_cooldown_seconds=int(os.getenv("FORGOT_PASSWORD_COOLDOWN_SECONDS", 60)),
            turnstile_secret_key=turnstile_secret_key,
            turnstile_allowed_hostnames=allowed_hostnames,
            frontend_url=frontend_url,
        )
