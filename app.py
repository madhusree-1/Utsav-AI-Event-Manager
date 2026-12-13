import os
from dotenv import load_dotenv

load_dotenv()

if os.getenv("GROQ_API_KEY"):
    print("Groq key loaded.")
else:
    print("Groq key is missing.")