"""
Configuration commune à tous les environnements.

Toutes les valeurs sensibles ou dépendantes de l'environnement sont lues
depuis les variables d'environnement (fichier `.env` à la racine du dépôt
en local, variables injectées par Docker Compose dans les conteneurs).
Aucun secret ne doit être écrit dans ce fichier.
"""

from datetime import timedelta
from pathlib import Path

import environ

# backend/
BASE_DIR = Path(__file__).resolve().parent.parent.parent
# Racine du dépôt (contient .env, docker-compose.yml)
REPO_DIR = BASE_DIR.parent

env = environ.Env()
# En local, le fichier .env de la racine est lu s'il existe.
# Les variables déjà définies dans l'environnement (Docker) restent prioritaires.
_env_file = REPO_DIR / ".env"
if _env_file.exists():
    environ.Env.read_env(_env_file, overwrite=False)

# --------------------------------------------------------------------------
# Sécurité de base
# --------------------------------------------------------------------------
SECRET_KEY = env.str("DJANGO_SECRET_KEY")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=[])
ENVIRONMENT = env.str("ENVIRONMENT", default="development")

# Nom provisoire : jamais codé en dur ailleurs que dans la configuration.
PLATFORM_NAME = env.str("PLATFORM_NAME", default="Artimets")

# --------------------------------------------------------------------------
# Applications
# --------------------------------------------------------------------------
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
]
THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt.token_blacklist",
    "corsheaders",
    "django_filters",
    "drf_spectacular",
]
LOCAL_APPS = [
    "apps.core",
    "apps.accounts",
    "apps.administration",
    "apps.locations",
    "apps.professions",
    "apps.profiles",
    "apps.portfolios",
    "apps.organizations",
    "apps.services",
    "apps.quotes",
    "apps.messaging",
    "apps.notifications",
    "apps.reviews",
    "apps.training",
    "apps.jobs",
    "apps.marketplace",
    "apps.billing",
    "apps.assistant",
    "apps.housing",
    "apps.domestic",
    "apps.feed",
]
INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "apps.administration.middleware.MaintenanceMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

# --------------------------------------------------------------------------
# Base de données : DATABASE_URL si fourni, sinon variables POSTGRES_* séparées
# --------------------------------------------------------------------------
if env.str("DATABASE_URL", default=""):
    DATABASES = {"default": env.db("DATABASE_URL")}
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env.str("POSTGRES_DB"),
            "USER": env.str("POSTGRES_USER"),
            "PASSWORD": env.str("POSTGRES_PASSWORD"),
            "HOST": env.str("POSTGRES_HOST", default="localhost"),
            "PORT": env.int("POSTGRES_PORT", default=5432),
        }
    }
DATABASES["default"].setdefault("OPTIONS", {})
DATABASES["default"]["OPTIONS"].setdefault("connect_timeout", 5)
DATABASES["default"]["CONN_MAX_AGE"] = env.int("DB_CONN_MAX_AGE", default=60)
DATABASES["default"]["CONN_HEALTH_CHECKS"] = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# --------------------------------------------------------------------------
# Authentification
# --------------------------------------------------------------------------
AUTH_USER_MODEL = "accounts.User"

PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 8},
    },
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --------------------------------------------------------------------------
# Internationalisation (français d'abord ; langues locales en phase 8)
# --------------------------------------------------------------------------
LANGUAGE_CODE = env.str("LANGUAGE_CODE", default="fr")
LANGUAGES = [("fr", "Français")]
TIME_ZONE = env.str("TIME_ZONE", default="Africa/Lome")
USE_I18N = True
USE_TZ = True

# --------------------------------------------------------------------------
# Fichiers statiques et médias
# --------------------------------------------------------------------------
STATIC_URL = "static/"
# Une variable vide dans .env revient à la valeur par défaut.
STATIC_ROOT = Path(env.str("STATIC_ROOT", default="") or BASE_DIR / "staticfiles")
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(env.str("MEDIA_ROOT", default="") or BASE_DIR / "media")
# Documents privés (justificatifs) : HORS de MEDIA_ROOT, jamais servis par une URL publique.
PRIVATE_MEDIA_ROOT = Path(env.str("PRIVATE_MEDIA_ROOT", default="") or BASE_DIR / "private_media")

# Stockages (docs/media-storage.md). « private » n'a pas d'URL : accès via une vue contrôlée.
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "private": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(PRIVATE_MEDIA_ROOT), "base_url": None},
    },
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
}
# Les fichiers téléversés reçoivent des permissions sans exécution.
FILE_UPLOAD_PERMISSIONS = 0o644
FILE_UPLOAD_DIRECTORY_PERMISSIONS = 0o755

# Limites et formats des médias (docs/media-storage.md)
MEDIA_LIMITS = {
    "image_max_mb": env.int("MAX_IMAGE_UPLOAD_MB", default=8),
    "video_max_mb": env.int("MAX_VIDEO_UPLOAD_MB", default=50),
    "document_max_mb": env.int("MAX_DOCUMENT_UPLOAD_MB", default=10),
    "image_max_dimension": env.int("IMAGE_MAX_DIMENSION", default=1600),
    "thumbnail_dimension": env.int("IMAGE_THUMBNAIL_DIMENSION", default=480),
}
# --------------------------------------------------------------------------
# Demandes, propositions, messagerie, avis (phase 4)
# --------------------------------------------------------------------------
REQUEST_VALIDITY_DAYS = env.int("REQUEST_VALIDITY_DAYS", default=30)  # durée de publication d'une demande
REQUEST_MAX_ATTACHMENTS = env.int("REQUEST_MAX_ATTACHMENTS", default=5)
REQUEST_REMINDER_DAYS = env.int("REQUEST_REMINDER_DAYS", default=3)  # rappel avant expiration
REVIEW_WINDOW_DAYS = env.int("REVIEW_WINDOW_DAYS", default=60)  # délai pour évaluer après la fin
MESSAGE_MAX_ATTACHMENTS = env.int("MESSAGE_MAX_ATTACHMENTS", default=3)
MESSAGE_ATTACHMENT_MAX_MB = env.int("MESSAGE_ATTACHMENT_MAX_MB", default=5)
# SMS de notification : n'a d'effet qu'avec un fournisseur SMS RÉEL (jamais avec le simulé).
NOTIFICATION_SMS_ENABLED = env.bool("NOTIFICATION_SMS_ENABLED", default=False)

# Formations (phase 5)
# Si vrai, une formation publiée par son auteur attend la validation d'un administrateur (recommandé en production).
TRAINING_REQUIRE_APPROVAL = env.bool("TRAINING_REQUIRE_APPROVAL", default=False)
TRAINING_REMINDER_DAYS = env.int("TRAINING_REMINDER_DAYS", default=3)
# Adresse publique de l'application web (lien de vérification imprimé sur les attestations).
PUBLIC_APP_URL = env.str("PUBLIC_APP_URL", default="http://localhost:5173").rstrip("/")

# Emploi et missions (phase 6) : si vrai, chaque publication attend la validation d'un administrateur.
JOBS_REQUIRE_APPROVAL = env.bool("JOBS_REQUIRE_APPROVAL", default=False)

# Phase 8 : IA, voix et paiements. Rien n'est actif par défaut ; les clés ne passent jamais par le frontend.
AI_PROVIDER = env.str("AI_PROVIDER", default="none")
AI_API_KEY = env.str("AI_API_KEY", default="")
AI_MODEL = env.str("AI_MODEL", default="")
AI_BASE_URL = env.str("AI_BASE_URL", default="")
AI_TIMEOUT_SECONDS = env.int("AI_TIMEOUT_SECONDS", default=30)
TRANSCRIPTION_PROVIDER = env.str("TRANSCRIPTION_PROVIDER", default="none")
TRANSCRIPTION_API_KEY = env.str("TRANSCRIPTION_API_KEY", default="")
TRANSCRIPTION_MODEL = env.str("TRANSCRIPTION_MODEL", default="whisper-1")
TRANSCRIPTION_BASE_URL = env.str("TRANSCRIPTION_BASE_URL", default="")
AUDIO_MAX_MB = env.int("AUDIO_MAX_MB", default=5)
# none | test (environnement de test, aucun argent réel). Un vrai prestataire s'ajoute dans apps/billing.
PAYMENT_PROVIDER = env.str("PAYMENT_PROVIDER", default="none")
PAYMENT_WEBHOOK_SECRET = env.str("PAYMENT_WEBHOOK_SECRET", default="")

# Administration (phase 7) : l'adresse IP des administrateurs n'est inscrite au journal d'audit que si ce réglage
# est activé
# (donnée personnelle : à n'activer qu'avec une base légale et une durée de conservation définies).
AUDIT_STORE_IP = env.bool("AUDIT_STORE_IP", default=False)

FEED_MAX_VIDEO_SECONDS = env.int("FEED_MAX_VIDEO_SECONDS", default=60)
FEED_MAX_PHOTOS_PER_POST = env.int("FEED_MAX_PHOTOS_PER_POST", default=6)
PORTFOLIO_VIDEO_ENABLED = env.bool("PORTFOLIO_VIDEO_ENABLED", default=True)
PORTFOLIO_MAX_ITEMS = env.int("PORTFOLIO_MAX_ITEMS", default=50)
PORTFOLIO_MAX_MEDIA_PER_ITEM = env.int("PORTFOLIO_MAX_MEDIA_PER_ITEM", default=10)
# Taille maximale d'une requête téléversée (vidéo + marge)
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# --------------------------------------------------------------------------
# CORS / CSRF
# --------------------------------------------------------------------------
CORS_ALLOWED_ORIGINS = env.list("CORS_ALLOWED_ORIGINS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
# Nécessaire pour que le navigateur envoie le cookie httpOnly du refresh token.
CORS_ALLOW_CREDENTIALS = True

# --------------------------------------------------------------------------
# Django REST Framework
# --------------------------------------------------------------------------
REST_FRAMEWORK = {
    # Sécurisé par défaut : chaque endpoint public doit l'assouplir explicitement.
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    # JWT en premier : il fournit l'en-tête WWW-Authenticate (réponses 401 et non 403).
    # La session ne sert qu'à l'interface d'administration Django et à l'API navigable.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.VersionedJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_PAGINATION_CLASS": "apps.core.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.OrderingFilter",
    ],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "apps.core.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": env.str("THROTTLE_ANON_RATE", default="60/min"),
        "user": env.str("THROTTLE_USER_RATE", default="240/min"),
        # Limites par adresse IP des endpoints sensibles (docs/security.md)
        "auth_login": env.str("THROTTLE_LOGIN_RATE", default="10/min"),
        "auth_register": env.str("THROTTLE_REGISTER_RATE", default="10/hour"),
        "auth_otp": env.str("THROTTLE_OTP_RATE", default="20/hour"),
        "auth_password_reset": env.str("THROTTLE_PASSWORD_RESET_RATE", default="10/hour"),
        "auth_role_request": env.str("THROTTLE_ROLE_REQUEST_RATE", default="20/day"),
        "profession_suggestion": env.str("THROTTLE_SUGGESTION_RATE", default="10/day"),
        "profile_report": env.str("THROTTLE_REPORT_RATE", default="10/day"),
        "media_upload": env.str("THROTTLE_UPLOAD_RATE", default="120/hour"),
        "request_create": env.str("THROTTLE_REQUEST_CREATE_RATE", default="30/day"),
        "proposal_create": env.str("THROTTLE_PROPOSAL_CREATE_RATE", default="60/day"),
        "message_send": env.str("THROTTLE_MESSAGE_RATE", default="240/hour"),
        "conversation_create": env.str("THROTTLE_CONVERSATION_RATE", default="40/day"),
        "review_create": env.str("THROTTLE_REVIEW_RATE", default="30/day"),
        "abuse_report": env.str("THROTTLE_ABUSE_REPORT_RATE", default="20/day"),
        "training_create": env.str("THROTTLE_TRAINING_CREATE_RATE", default="30/day"),
        "training_apply": env.str("THROTTLE_TRAINING_APPLY_RATE", default="40/day"),
        "certificate_verify": env.str("THROTTLE_CERTIFICATE_VERIFY_RATE", default="60/hour"),
        "job_create": env.str("THROTTLE_JOB_CREATE_RATE", default="30/day"),
        "job_apply": env.str("THROTTLE_JOB_APPLY_RATE", default="60/day"),
        "listing_create": env.str("THROTTLE_LISTING_CREATE_RATE", default="30/day"),
        "listing_reserve": env.str("THROTTLE_LISTING_RESERVE_RATE", default="40/day"),
        "ai_request": env.str("THROTTLE_AI_REQUEST_RATE", default="60/hour"),
        "comment_create": env.str("THROTTLE_COMMENT_RATE", default="120/hour"),
        "post_create": env.str("THROTTLE_POST_CREATE_RATE", default="30/day"),
        "directory_read": env.str("THROTTLE_DIRECTORY_READ_RATE", default="300/hour"),
        "ai_search": env.str("THROTTLE_AI_SEARCH_RATE", default="120/hour"),
        "payment_start": env.str("THROTTLE_PAYMENT_START_RATE", default="30/hour"),
        "payment_webhook": env.str("THROTTLE_PAYMENT_WEBHOOK_RATE", default="600/hour"),
    },
}

# --------------------------------------------------------------------------
# Jetons JWT (docs/authentication.md)
# --------------------------------------------------------------------------
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=env.int("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", default=10)),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=env.int("JWT_REFRESH_TOKEN_LIFETIME_DAYS", default=14)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,  # mis à jour par le service de connexion
    "ALGORITHM": "HS256",
    "SIGNING_KEY": env.str("JWT_SIGNING_KEY", default="") or SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
}

# Cookie httpOnly portant le refresh token (jamais lisible par JavaScript).
AUTH_REFRESH_COOKIE = {
    "name": env.str("AUTH_REFRESH_COOKIE_NAME", default="pmt_refresh"),
    "path": "/api/v1/auth/",
    "secure": env.bool("AUTH_COOKIE_SECURE", default=True),
    "samesite": env.str("AUTH_COOKIE_SAMESITE", default="Strict"),
    "domain": env.str("AUTH_COOKIE_DOMAIN", default="") or None,
}

# --------------------------------------------------------------------------
# SMS et codes de vérification (OTP)
# --------------------------------------------------------------------------
# Par défaut aucun SMS n'est envoyé : le fournisseur réel sera branché après la décision D-04.
SMS_BACKEND = env.str("SMS_BACKEND", default="apps.core.sms.DisabledSmsBackend")
SMS_SENDER_NAME = env.str("SMS_SENDER_NAME", default="")

OTP_LENGTH = 6
OTP_TTL_SECONDS = env.int("OTP_TTL_SECONDS", default=300)
OTP_MAX_ATTEMPTS = env.int("OTP_MAX_ATTEMPTS", default=5)
OTP_RESEND_COOLDOWN_SECONDS = env.int("OTP_RESEND_COOLDOWN_SECONDS", default=60)
OTP_MAX_SENDS_PER_HOUR = env.int("OTP_MAX_SENDS_PER_HOUR", default=5)
# Renvoie le code dans la réponse API, UNIQUEMENT avec le fournisseur simulé hors production.
OTP_DEV_EXPOSE_CODE = env.bool("OTP_DEV_EXPOSE_CODE", default=False)

# Verrouillage temporaire après des échecs de connexion répétés sur un même numéro
LOGIN_MAX_FAILURES = env.int("LOGIN_MAX_FAILURES", default=5)
LOGIN_LOCKOUT_MINUTES = env.int("LOGIN_LOCKOUT_MINUTES", default=15)

# Documentation OpenAPI
API_DOCS_ENABLED = env.bool("API_DOCS_ENABLED", default=False)
SPECTACULAR_SETTINGS = {
    "TITLE": f"API {PLATFORM_NAME}",
    "DESCRIPTION": "API REST de la plateforme des métiers et compétences du Togo.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
    "ENUM_NAME_OVERRIDES": {
        "ProfileVisibilityEnum": "apps.profiles.models.ProfessionalProfile.Visibility",
        "PortfolioVisibilityEnum": "apps.portfolios.models.PortfolioItem.Visibility",
        "ServiceRequestStatusEnum": "apps.services.models.ServiceRequest.Status",
        "ProposalStatusEnum": "apps.quotes.models.Proposal.Status",
        "ReviewStatusEnum": "apps.reviews.models.Review.Status",
        "ReportStatusEnum": "apps.messaging.models.UserReport.Status",
        "TrainingFormatsEnum": "apps.training.models.Training.Modality",
        "OpportunityKindEnum": "apps.jobs.models.Opportunity.Kind",
        "OpportunityStatusEnum": "apps.jobs.models.Opportunity.Status",
        "JobApplicationStatusEnum": "apps.jobs.models.JobApplication.Status",
        "InterviewStatusEnum": "apps.jobs.models.Interview.Status",
        "ListingStatusEnum": "apps.marketplace.models.Listing.Status",
        "PropertyOfferEnum": "apps.housing.models.Property.Offer",
        "DomesticStatusEnum": "apps.domestic.models.DomesticOffer.Status",
        "PayPeriodEnum": "apps.domestic.models.DomesticOffer.PayPeriod",
        "ListingKindEnum": "apps.marketplace.models.Listing.Kind",
        "ReservationStatusEnum": "apps.marketplace.models.Reservation.Status",
        "TransactionStatusEnum": "apps.billing.models.Transaction.Status",
        "SubscriptionStatusEnum": "apps.billing.models.Subscription.Status",
        "TrainingStatusEnum": "apps.training.models.Training.Status",
        "TrainingApplicationStatusEnum": "apps.training.models.TrainingApplication.Status",
        "TrainingLevelEnum": "apps.training.models.Training.Level",
        "TrainingReportStatusEnum": "apps.training.models.TrainingReport.Status",
    },
}

# Préfixe de l'interface d'administration Django (modifiable pour ne pas exposer /admin/)
ADMIN_URL = env.str("DJANGO_ADMIN_URL", default="admin/")

# --------------------------------------------------------------------------
# Journalisation : sortie console (collectée par Docker)
# --------------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "standard": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "standard"},
    },
    "root": {"handlers": ["console"], "level": env.str("LOG_LEVEL", default="INFO")},
    "loggers": {
        "django.db.backends": {"level": "WARNING"},
    },
}
