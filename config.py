import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / '.env')
API_KEY = os.getenv('GROQ_API_KEY')
MODEL = 'openai/gpt-oss-20b'
WORKSPACE = BASE_DIR / 'workspace'
WORKSPACE.mkdir(exist_ok=True)
