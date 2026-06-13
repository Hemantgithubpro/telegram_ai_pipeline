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

# Global shutdown event set by signal handler and observed by `main()`
SHUTDOWN_EVENT = None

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
    # Safely extract text from event — different Telethon versions expose text
    text = getattr(event, 'raw_text', None)
    if text is None and getattr(event, 'message', None):
        # try common message attributes
        text = getattr(event.message, 'message', None) or getattr(event.message, 'text', None)
    if not text:
        return
    text = text.strip()
    if not text:
        return

    channel_id = event.chat_id
    message_id = event.message.id if getattr(event, 'message', None) else None
    received_at = event.message.date.isoformat() if getattr(event, 'message', None) else None

    logger.debug(f"Received message {message_id} from {channel_id}")

    inserted = db.insert_message(channel_id, message_id, text, received_at)
    if not inserted:
        logger.debug(f"Duplicate message {message_id} from {channel_id} ignored.")

async def main():
    global SHUTDOWN_EVENT
    SHUTDOWN_EVENT = asyncio.Event()

    retry_delay = 1
    max_delay = 300
    while True:
        try:
            logger.info("Starting listener client...")
            if not client.is_connected():
                await client.start()
            logger.info("Listener client started. Waiting for messages...")

            # Run the client's event loop until disconnected in a task so we can
            # also wait for an external shutdown event (signals).
            run_task = asyncio.create_task(client.run_until_disconnected())
            done, pending = await asyncio.wait(
                [run_task, SHUTDOWN_EVENT.wait()],
                return_when=asyncio.FIRST_COMPLETED,
            )

            if SHUTDOWN_EVENT.is_set():
                logger.info("Shutdown requested, disconnecting client...")
                if client.is_connected():
                    await client.disconnect()
                break

            # If run_task finished (unexpected disconnect), we'll retry with backoff
            retry_delay = 1
        except ConnectionError as e:
            logger.error(f"Connection error: {e}. Retrying in {retry_delay}s...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(max_delay, retry_delay * 2)
        except FloodWaitError as e:
            logger.error(f"Flood wait error: {e}. Waiting for {e.seconds}s...")
            await asyncio.sleep(e.seconds)
        except Exception as e:
            logger.exception(f"Unexpected error: {e}. Retrying in {retry_delay}s...")
            await asyncio.sleep(retry_delay)
            retry_delay = min(max_delay, retry_delay * 2)

def handle_sigterm(*args):
    logger.info("SIGTERM/SIGINT received. Scheduling shutdown...")
    try:
        loop = asyncio.get_event_loop()
        if SHUTDOWN_EVENT is not None:
            loop.call_soon_threadsafe(SHUTDOWN_EVENT.set)
        else:
            # Fallback: attempt to stop the loop
            loop.call_soon_threadsafe(lambda: None)
    except Exception:
        logger.exception("Error scheduling shutdown")

if __name__ == '__main__':
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    
    # We must ensure loop handles tasks cleanly, but standard run is fine here
    asyncio.run(main())
