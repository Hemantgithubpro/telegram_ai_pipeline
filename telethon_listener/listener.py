import asyncio
import logging
from logging.handlers import RotatingFileHandler
import os
import signal
import sys

from telethon import TelegramClient, events
from telethon.errors import FloodWaitError

# Import config and db
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import settings
from database.db import Database

# Set up logging
log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'listener.log')

logger = logging.getLogger('listener')
logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
handler = RotatingFileHandler(log_file, maxBytes=5*1024*1024, backupCount=3)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

db = Database()

# Parse sources
source_channels = []
for ch in settings.SOURCE_CHANNELS:
    try:
        source_channels.append(int(ch))
    except ValueError:
        source_channels.append(ch)

client = TelegramClient(settings.TELEGRAM_SESSION_NAME, settings.TELEGRAM_API_ID, settings.TELEGRAM_API_HASH)

@client.on(events.NewMessage(chats=source_channels))
async def new_message_handler(event):
    if event.message.text:
        text = event.message.text.strip()
        if not text:
            return

        channel_id = event.chat_id
        message_id = event.message.id
        received_at = event.message.date.isoformat()

        logger.debug(f"Received message {message_id} from {channel_id}")
        
        inserted = db.insert_message(channel_id, message_id, text, received_at)
        if not inserted:
            logger.debug(f"Duplicate message {message_id} from {channel_id} ignored.")

async def main():
    while True:
        try:
            logger.info("Starting listener client...")
            await client.start()
            logger.info("Listener client started. Waiting for messages...")
            await client.run_until_disconnected()
        except ConnectionError as e:
            logger.error(f"Connection error: {e}. Retrying in 10s...")
            await asyncio.sleep(10)
        except FloodWaitError as e:
            logger.error(f"Flood wait error: {e}. Waiting for {e.seconds}s...")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            logger.error(f"Unexpected error: {e}. Retrying in 10s...")
            await asyncio.sleep(10)

def handle_sigterm(*args):
    logger.info("SIGTERM/SIGINT received. Disconnecting...")
    if client.is_connected():
        client.loop.create_task(client.disconnect())
    sys.exit(0)

if __name__ == '__main__':
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    
    # We must ensure loop handles tasks cleanly, but standard run is fine here
    asyncio.run(main())
