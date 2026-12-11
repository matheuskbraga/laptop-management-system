"""
Configurações do Django para o NoteLab.

Estrutura de pastas usada aqui:

    laptop-management-system/      <- RAIZ_PROJETO
    ├── backend/                   <- BACKEND_DIR (código Python / Django)
    ├── frontend/                  <- FRONTEND_DIR (HTML, CSS, JS, ícones)
    ├── db.sqlite3                 <- banco de dados (fica na raiz, fora do git)
    └── staticfiles/               <- gerado pelo "collectstatic" (produção)
"""

import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
RAIZ_PROJETO = BACKEND_DIR.parent
FRONTEND_DIR = RAIZ_PROJETO / 'frontend'


# ----------------------------------------------------------------- segurança
# Em produção defina DJANGO_SECRET_KEY. Em desenvolvimento local defina DJANGO_DEBUG=1.
SECRET_KEY = os.environ.get(
    'DJANGO_SECRET_KEY',
    'django-insecure-a5m38g^=cow8e1f$c#4g)a6t(r-7&^qkx&z30d*@ho-oz)h(s&',
)
DEBUG = os.environ.get('DJANGO_DEBUG', '0') == '1'
ALLOWED_HOSTS = ['bragadev50.pythonanywhere.com', 'localhost', '127.0.0.1']


# ----------------------------------------------------------------- aplicação
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',   # filtros como "naturaltime" (há 5 minutos)
    'app_laboratory',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'
WSGI_APPLICATION = 'config.wsgi.application'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # Os templates HTML ficam na pasta frontend/templates
        'DIRS': [FRONTEND_DIR / 'templates'],
        'APP_DIRS': True,  # mantém os templates do /admin/ do próprio Django
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'app_laboratory.context_processors.contadores_do_menu',
            ],
        },
    },
]


# ----------------------------------------------------------------- banco de dados
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': RAIZ_PROJETO / 'db.sqlite3',
    }
}


# ----------------------------------------------------------------- login
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'painel'
LOGOUT_REDIRECT_URL = 'login'


# ----------------------------------------------------------------- idioma e fuso
LANGUAGE_CODE = 'pt-br'
TIME_ZONE = 'America/Sao_Paulo'
USE_I18N = True
USE_TZ = True


# ----------------------------------------------------------------- arquivos estáticos (CSS, JS, ícones)
STATIC_URL = '/static/'
STATICFILES_DIRS = [FRONTEND_DIR / 'static']
STATIC_ROOT = RAIZ_PROJETO / 'staticfiles'


# ----------------------------------------------------------------- e-mail (só imprime no console)
MAILERS = {
    'default': {
        'BACKEND': 'django.core.mail.backends.console.EmailBackend',
    },
}
