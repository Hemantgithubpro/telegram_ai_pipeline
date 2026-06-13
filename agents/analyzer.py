import os
import sys
import time
import json
import logging
import re
from logging.handlers import RotatingFileHandler

# Import config and db
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import settings
from database.db import Database

# Set up logging
log_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'logs')
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, 'analyzer.log')

logger = logging.getLogger('analyzer')
logger.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
handler = RotatingFileHandler(log_file, maxBytes=5*1024*1024, backupCount=3)
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
handler.setFormatter(formatter)
logger.addHandler(handler)

db = Database()

def load_prompt(message_text):
    prompt_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'prompts', 'analyzer_prompt.txt')
    with open(prompt_path, 'r') as f:
        template = f.read()
    return template.replace('{message}', message_text)

def strip_markdown(text):
    # Strip markdown code blocks
    text = text.strip()
    if text.startswith('```'):
        # Find the first newline and the last newline
        text = re.sub(r'^```[a-zA-Z]*\n', '', text)
        text = re.sub(r'\n```$', '', text)
    return text.strip()

def call_llm(prompt):
    if settings.LLM_PROVIDER.lower() == 'openai':
        import openai
        # Simple client setup
        client = openai.OpenAI(api_key=settings.LLM_API_KEY)
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "You are a data extraction assistant. Return only valid JSON."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.0
        )
        return response.choices[0].message.content
    else:
        raise NotImplementedError(f"Provider {settings.LLM_PROVIDER} not implemented")

def main():
    logger.info("Starting AI analyzer worker...")
    while True:
        try:
            messages = db.get_unprocessed_messages(limit=10)
            for msg in messages:
                msg_id = msg['id']
                db.update_processed(msg_id, 1)  # mark in-progress
                
                prompt = load_prompt(msg['message_text'])
                success = False
                llm_response = ""
                parsed = {}
                for attempt in range(settings.MAX_LLM_RETRIES):
                    try:
                        llm_response = call_llm(prompt)
                        cleaned_response = strip_markdown(llm_response)
                        parsed = json.loads(cleaned_response)
                        
                        if not all(k in parsed for k in ("topic", "importance", "summary", "action")):
                            raise ValueError("Missing required fields in JSON")
                            
                        # Insert analysis
                        db.insert_analysis(msg_id, json.dumps(parsed))
                        # processed=1 is already set, effectively 'done' for this stage.
                        logger.info(f"Successfully processed message {msg_id}. Topic: {parsed.get('topic')}")
                        success = True
                        break
                    except json.JSONDecodeError as e:
                        logger.error(f"Attempt {attempt+1} failed to decode JSON: {e}. Raw: {llm_response}")
                    except ValueError as e:
                        logger.error(f"Attempt {attempt+1} failed validation: {e}. Parsed: {parsed}")
                    except Exception as e:
                        # Timeout or 5xx
                        logger.warning(f"Attempt {attempt+1} encountered transient error: {e}")
                        time.sleep(1) # wait before retry
                        
                if not success:
                    db.update_processed(msg_id, -1)
                    logger.critical(f"Message {msg_id} permanently failed after {settings.MAX_LLM_RETRIES} retries")
                
                time.sleep(0.5) # rate limit between items
                
        except Exception as e:
            logger.error(f"Error in main loop: {e}")
            
        time.sleep(settings.POLL_INTERVAL_SECONDS)

if __name__ == '__main__':
    main()
