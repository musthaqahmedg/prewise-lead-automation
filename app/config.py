import os
from dotenv import load_dotenv

load_dotenv()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
MODEL_A = os.getenv("MODEL_A", "gemini-3.5-flash")
MODEL_B = os.getenv("MODEL_B", "gemini-3.5-flash-lite")
DB_PATH = os.getenv("DB_PATH", "leads.db")

BUSINESS_NAME = "Prewise Tech Services"
MAX_AUTO_MESSAGES = 3        # per lead, in total
LOW_CONFIDENCE = 0.45        # below this, a human checks the lead
LLM_TIMEOUT_MS = 90_000
LLM_RETRIES = 3

# USD per 1 million tokens (input, output), copied from the Gemini pricing page
PRICES = {
    MODEL_A: (float(os.getenv("PRICE_A_IN", "0")), float(os.getenv("PRICE_A_OUT", "0"))),
    MODEL_B: (float(os.getenv("PRICE_B_IN", "0")), float(os.getenv("PRICE_B_OUT", "0"))),
}
