from __future__ import annotations
from authlib.integrations.starlette_client import OAuth
from backend.config.settings import settings

_oauth: OAuth | None = None


def get_oauth() -> OAuth:
    global _oauth
    if _oauth is not None:
        return _oauth
    oauth = OAuth()
    # Google (OIDC)
    if settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET:
        oauth.register(
            name='google',
            server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
            client_id=settings.GOOGLE_CLIENT_ID,
            client_secret=settings.GOOGLE_CLIENT_SECRET,
            client_kwargs={'scope': 'openid email profile'},
        )
    # GitHub (OAuth2)
    if settings.GITHUB_CLIENT_ID and settings.GITHUB_CLIENT_SECRET:
        oauth.register(
            name='github',
            api_base_url='https://api.github.com/',
            access_token_url='https://github.com/login/oauth/access_token',
            authorize_url='https://github.com/login/oauth/authorize',
            client_id=settings.GITHUB_CLIENT_ID,
            client_secret=settings.GITHUB_CLIENT_SECRET,
            client_kwargs={'scope': 'user:email'},
        )
    # Facebook
    if settings.FACEBOOK_CLIENT_ID and settings.FACEBOOK_CLIENT_SECRET:
        oauth.register(
            name='facebook',
            api_base_url='https://graph.facebook.com/',
            access_token_url='https://graph.facebook.com/v17.0/oauth/access_token',
            authorize_url='https://www.facebook.com/v17.0/dialog/oauth',
            client_id=settings.FACEBOOK_CLIENT_ID,
            client_secret=settings.FACEBOOK_CLIENT_SECRET,
            client_kwargs={'scope': 'email'},
        )
    # LinkedIn
    if settings.LINKEDIN_CLIENT_ID and settings.LINKEDIN_CLIENT_SECRET:
        oauth.register(
            name='linkedin',
            api_base_url='https://api.linkedin.com/',
            access_token_url='https://www.linkedin.com/oauth/v2/accessToken',
            authorize_url='https://www.linkedin.com/oauth/v2/authorization',
            client_id=settings.LINKEDIN_CLIENT_ID,
            client_secret=settings.LINKEDIN_CLIENT_SECRET,
            client_kwargs={'scope': 'r_liteprofile r_emailaddress'},
        )
    _oauth = oauth
    return oauth
