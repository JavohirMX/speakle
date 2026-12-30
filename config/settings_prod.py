"""
Production settings for Speakle project.
This file contains production-specific settings that override the base settings.
"""

import os
import dj_database_url
from decouple import config
from .settings import *  # noqa: F403

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = config('DEBUG', default=False, cast=bool)

# SECRET_KEY is read and validated in config/settings.py (it refuses to start without a real one).
SECRET_KEY = config('SECRET_KEY', default=SECRET_KEY)

# Allowed hosts
ALLOWED_HOSTS = config('ALLOWED_HOSTS', default='localhost').split(',')

# Database configuration using DATABASE_URL
DATABASES = {
    'default': dj_database_url.parse(
        config('DATABASE_URL', default='sqlite:///db.sqlite3')
    )
}

# Redis configuration for Django Channels
REDIS_URL = config('REDIS_URL', default='redis://localhost:6379/0')

CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            "hosts": [REDIS_URL],
        },
    },
}

# Cache configuration
CACHES = {
    'default': {
        'BACKEND': 'django_redis.cache.RedisCache',
        'LOCATION': REDIS_URL,
        'OPTIONS': {
            'CLIENT_CLASS': 'django_redis.client.DefaultClient',
        }
    }
}

# Session engine
SESSION_ENGINE = 'django.contrib.sessions.backends.cache'
SESSION_CACHE_ALIAS = 'default'

# Static files configuration for production
STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')  # noqa: F405

# Media files configuration
MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')  # noqa: F405

# Security settings
SECURE_SSL_REDIRECT = config('SECURE_SSL_REDIRECT', default=False, cast=bool)
SECURE_HSTS_SECONDS = config('SECURE_HSTS_SECONDS', default=31536000, cast=int)
SECURE_HSTS_INCLUDE_SUBDOMAINS = config('SECURE_HSTS_INCLUDE_SUBDOMAINS', default=True, cast=bool)
SECURE_HSTS_PRELOAD = config('SECURE_HSTS_PRELOAD', default=True, cast=bool)
SECURE_CONTENT_TYPE_NOSNIFF = config('SECURE_CONTENT_TYPE_NOSNIFF', default=True, cast=bool)
SECURE_BROWSER_XSS_FILTER = config('SECURE_BROWSER_XSS_FILTER', default=True, cast=bool)
X_FRAME_OPTIONS = config('X_FRAME_OPTIONS', default='DENY')
# Behind a proxy that terminates HTTPS, Django only sees plain http unless it trusts the proxy's
# X-Forwarded-Proto. Without this, SECURE_SSL_REDIRECT redirects every request forever and HSTS is
# never sent. Off by default: only enable it when the proxy sets/overwrites that header.
if config('TRUST_X_FORWARDED_PROTO', default=False, cast=bool):
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')

# CSRF settings
CSRF_COOKIE_SECURE = config('CSRF_COOKIE_SECURE', default=False, cast=bool)
SESSION_COOKIE_SECURE = config('SESSION_COOKIE_SECURE', default=False, cast=bool)
# Add CSRF_TRUSTED_ORIGINS to fix CSRF verification failures
CSRF_TRUSTED_ORIGINS = config('CSRF_TRUSTED_ORIGINS', default='http://localhost:8001,https://localhost:8001').split(',')
# Additional CSRF settings for better compatibility
CSRF_COOKIE_HTTPONLY = False  # Allow JavaScript access to CSRF token if needed
CSRF_USE_SESSIONS = config('CSRF_USE_SESSIONS', default=False, cast=bool)
CSRF_COOKIE_SAMESITE = 'Lax'  # Allow cross-site requests for forms
# Additional CSRF debugging and compatibility
CSRF_COOKIE_DOMAIN = config('CSRF_COOKIE_DOMAIN', default=None)
CSRF_COOKIE_PATH = '/'
CSRF_COOKIE_NAME = 'csrftoken'

# Email configuration
EMAIL_BACKEND = config('EMAIL_BACKEND', default='django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = config('EMAIL_HOST', default='localhost')
EMAIL_PORT = config('EMAIL_PORT', default=25, cast=int)
EMAIL_USE_TLS = config('EMAIL_USE_TLS', default=False, cast=bool)
EMAIL_HOST_USER = config('EMAIL_HOST_USER', default='')
EMAIL_HOST_PASSWORD = config('EMAIL_HOST_PASSWORD', default='')
# Seconds before a dead SMTP host gives up; without this a misconfigured
# provider blocks the web worker until the OS TCP timeout (minutes).
EMAIL_TIMEOUT = config('EMAIL_TIMEOUT', default=10, cast=int)

# Logging configuration
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'verbose': {
            'format': '{levelname} {asctime} {module} {process:d} {thread:d} {message}',
            'style': '{',
        },
        'simple': {
            'format': '{levelname} {message}',
            'style': '{',
        },
    },
    'handlers': {
        'file': {
            'level': 'INFO',
            'class': 'logging.FileHandler',
            'filename': config('DJANGO_LOG_FILE', default='/app/django.log'),
            'formatter': 'verbose',
        },
        'console': {
            'level': 'INFO',
            'class': 'logging.StreamHandler',
            'formatter': 'simple',
        },
    },
    'root': {
        'handlers': ['console', 'file'],
        'level': 'INFO',
    },
    'loggers': {
        'django': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
        'speakle': {
            'handlers': ['console', 'file'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

# Additional security headers
SECURE_REFERRER_POLICY = 'strict-origin-when-cross-origin'
SECURE_CROSS_ORIGIN_OPENER_POLICY = 'same-origin'

# Performance optimizations
USE_TZ = True
TIME_ZONE = config('TIME_ZONE', default='Asia/Seoul')
LANGUAGE_CODE = config('LANGUAGE_CODE', default='en-us')

# File upload settings
FILE_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024  # 10MB 

# Email verification (needed for Quick match). Set the EMAIL_* variables above to a real SMTP
# server in production, otherwise verification links only print to the container log.
DEFAULT_FROM_EMAIL = config('DEFAULT_FROM_EMAIL', default='Speakle <noreply@localhost>')
SITE_URL = config('SITE_URL', default='')  # e.g. https://speakle.example.com, used in emails
QUICK_MATCH_REQUIRE_VERIFIED_EMAIL = config('QUICK_MATCH_REQUIRE_VERIFIED_EMAIL', default=True, cast=bool)

# Cap sign-ups per client address per hour. 0 disables it. Leave it off behind a proxy
# that hides the client address (REMOTE_ADDR would be the proxy).
SIGNUPS_PER_HOUR_PER_IP = config('SIGNUPS_PER_HOUR_PER_IP', default=0, cast=int)

# New match requests one account can send per rolling 24 hours. 0 disables the cap.
MATCH_REQUESTS_PER_DAY = config('MATCH_REQUESTS_PER_DAY', default=20, cast=int)
