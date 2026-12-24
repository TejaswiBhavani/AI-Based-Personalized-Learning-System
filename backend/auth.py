"""Firebase ID-token check for the public deployment.

Auth is on when FIREBASE_PROJECT_ID (or VITE_FIREBASE_PROJECT_ID) is set.
Without it (local development) requests run as the shared guest profile.
REQUIRE_AUTH=true makes a missing project ID a startup error, so a hosted
instance can never come up open by accident.
"""
import os

import jwt
from flask import g, jsonify, request

JWKS_URL = ("https://www.googleapis.com/service_accounts/v1/jwk/"
            "securetoken@system.gserviceaccount.com")
PUBLIC_ENDPOINTS = {'health_check', 'serve_frontend', 'static'}


def init_auth(app):
    project_id = (os.getenv('FIREBASE_PROJECT_ID')
                  or os.getenv('VITE_FIREBASE_PROJECT_ID') or '').strip()
    if not project_id:
        if os.getenv('REQUIRE_AUTH', '').lower() == 'true':
            raise RuntimeError('REQUIRE_AUTH is set but FIREBASE_PROJECT_ID is missing')
        return

    keys = jwt.PyJWKClient(JWKS_URL, lifespan=3600)

    @app.before_request
    def require_user():
        if request.method == 'OPTIONS' or request.endpoint in PUBLIC_ENDPOINTS:
            return None

        scheme, _, token = request.headers.get('Authorization', '').partition(' ')
        if scheme.lower() != 'bearer' or not token:
            return jsonify({'error': 'Sign in required'}), 401
        try:
            claims = jwt.decode(
                token,
                keys.get_signing_key_from_jwt(token).key,
                algorithms=['RS256'],
                audience=project_id,
                issuer=f'https://securetoken.google.com/{project_id}',
                options={'require': ['exp', 'iat', 'sub']},
                leeway=10,
            )
        except jwt.PyJWKClientConnectionError:
            return jsonify({'error': 'Could not verify sign-in, try again'}), 503
        except jwt.PyJWTError:
            return jsonify({'error': 'Invalid or expired sign-in'}), 401
        if not claims['sub']:
            return jsonify({'error': 'Invalid or expired sign-in'}), 401

        # A learner may only read or change their own record.
        learner_id = (request.view_args or {}).get('learner_id')
        if learner_id not in (None, 'me', claims['sub']):
            return jsonify({'error': 'Not allowed'}), 403

        g.user = claims
        return None


def signed_in_user():
    """Verified token claims of the caller, or None when auth is off."""
    return g.get('user')
