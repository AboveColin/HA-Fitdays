"""Constants for the Fitdays integration."""

DOMAIN = "fitdays"

# Config entry keys
CONF_TOKEN = "token"
CONF_REFRESH_TOKEN = "refresh_token"
CONF_UID = "uid"
CONF_ACTIVE_SUID = "active_suid"
CONF_EMAIL = "email"
CONF_PASSWORD_HASH = "password_hash"
CONF_API_BASE = "api_base"
CONF_COUNTRY = "country"
CONF_LANGUAGE = "language"

# Which cloud the account lives on. Entries created before Fitdays+ support
# have no backend key and use the original Fitdays cloud.
CONF_BACKEND = "backend"
BACKEND_FITDAYS = "fitdays"
BACKEND_PLUS = "fitdays_plus"
BACKEND_V2 = "fitdays_v2"

# Fitdays+ session keys
CONF_ACCOUNT_ID = "account_id"
CONF_ACCESS_CODE = "access_code"
CONF_ACCESS_SIGN = "access_sign"
CONF_CLIENT_ID = "client_id"

# Fitdays 2.0 session keys. The access token is stored under CONF_TOKEN and
# the refresh token under CONF_REFRESH_TOKEN.
CONF_ACCESS_TOKEN_EXPIRES_AT = "access_token_expires_at"
CONF_REFRESH_TOKEN_EXPIRES_AT = "refresh_token_expires_at"
CONF_TIMEZONE = "timezone"

# Config flow input keys
CONF_PASSWORD = "password"

# How far back measurement history is fetched on every refresh.
HISTORY_DAYS = 400

# Manufacturer string used for the Home Assistant device registry entry.
MANUFACTURER = "Fitdays"

DEFAULT_COUNTRY = "NL"

# The parts that the Fitdays 2.0 app keeps a tape measurement of.
CIRCUMFERENCE_PARTS = (
    "neck",
    "shoulder",
    "chest",
    "waist",
    "hip",
    "head",
    "left_arm",
    "right_arm",
    "left_thigh",
    "right_thigh",
    "left_calf",
    "right_calf",
)
