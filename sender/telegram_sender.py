import asyncio
import logging
from logging.handlers import RotatingFileHandler
import os
import sys
import json
import signal

from telethon import TelegramClient
from telethon.errors import FloodWaitError

# Import config and db
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import settings
from database.db import Database

# Set up logging
log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'sender.log')

logger = logging.getLogger('sender')
logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
handler = RotatingFileHandler(log_file, maxBytes=5*1024*1024, backupCount=3)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

db = Database()

def load_template():
    template_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'prompts', 'formatted_message.txt')
    with open(template_path, 'r') as f:
        return f.read()

def format_analysis(ai_output_json):
    parsed = json.loads(ai_output_json)
    template = load_template()
    return template.format(
        topic=parsed.get('topic', 'N/A'),
        importance=parsed.get('importance', 'N/A'),
        summary=parsed.get('summary', 'N/A'),
        action=parsed.get('action', 'N/A')
    )

client = TelegramClient(settings.TELEGRAM_SESSION_NAME + "_sender", settings.TELEGRAM_API_ID, settings.TELEGRAM_API_HASH)

async def main():
    logger.info("Starting sender client...")
    await client.start()
    logger.info("Sender client started.")

    destination = settings.DESTINATION_CHAT
    try:
        destination = int(destination)
    except ValueError:
        pass

    while True:
        try:
            unsent = db.get_unsent_analysis(limit=5)
            for row in unsent:
                try:
                    text = format_analysis(row['ai_output_json'])
                    await client.send_message(destination, text)
                    db.mark_analysis_sent(row['id'], 1)  # sent = 1
                    logger.info(f"Successfully sent analysis for message {row['message_id']}")
                except FloodWaitError as e:
                    logger.warning(f"Flood wait {e.seconds}s, sleeping...")
                    await asyncio.sleep(e.seconds)
                    break # Break the for-loop to retry same batch next loop
                except Exception as e:
                    logger.error(f"Permanent failure sending analysis {row['id']}: {e}")
                    db.mark_analysis_sent(row['id'], -1)  # no more retries
                    
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            
        await asyncio.sleep(settings.SENDER_POLL_INTERVAL_SECONDS)

def handle_sigterm(*args):
    logger.info("SIGTERM/SIGINT received. Disconnecting...")
    if client.is_connected():
        client.loop.create_task(client.disconnect())
    sys.exit(0)

if __name__ == '__main__':
    signal.signal(signal.SIGTERM, handle_sigterm)
    signal.signal(signal.SIGINT, handle_sigterm)
    
    asyncio.run(main())
