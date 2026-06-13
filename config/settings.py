import os
from decouple import config

# Telegram Credentials
TELEGRAM_API_ID = config('TELEGRAM_API_ID', cast=int)
TELEGRAM_API_HASH = config('TELEGRAM_API_HASH')
TELEGRAM_SESSION_NAME = config('TELEGRAM_SESSION_NAME', default='listener')

# Pipeline Config
# Source channels should be comma separated.
SOURCE_CHANNELS = [ch.strip() for ch in config('SOURCE_CHANNELS', default='').split(',') if ch.strip()]
DESTINATION_CHAT = config('DESTINATION_CHAT', default='')

# LLM Config
LLM_PROVIDER = config('LLM_PROVIDER', default='openai')
LLM_API_KEY = config('LLM_API_KEY', default='')
LLM_MODEL = config('LLM_MODEL', default='gpt-4o-mini')

# Execution Intervals
POLL_INTERVAL_SECONDS = config('POLL_INTERVAL_SECONDS', default=5, cast=int)
SENDER_POLL_INTERVAL_SECONDS = config('SENDER_POLL_INTERVAL_SECONDS', default=5, cast=int)

# Worker configuration
MAX_LLM_RETRIES = config('MAX_LLM_RETRIES', default=3, cast=int)

# Logging
LOG_LEVEL = config('LOG_LEVEL', default='INFO')
