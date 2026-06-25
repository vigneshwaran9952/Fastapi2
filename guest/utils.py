import json
import os
import time
import re
from langchain_google_genai import ChatGoogleGenerativeAI
from business.settings_service import settings


# -------------------------------
# Email Validation
# -------------------------------
def is_email_well_formed(email: str):
    email_regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.fullmatch(email_regex, email))


# -------------------------------
# Load guest usage JSON
# -------------------------------
def load_usage():
    if not os.path.exists(settings.USAGE_FILE):
        return {}

    try:
        with open(settings.USAGE_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}


# -------------------------------
# Save guest usage JSON
# -------------------------------
def save_usage(data):
    with open(settings.USAGE_FILE, "w") as f:
        json.dump(data, f, indent=4)


# -------------------------------
# Check guest usage limit
# -------------------------------
def check_limit(user_id):
    usage_data = load_usage()

    user_data = usage_data.get(
        user_id,
        {
            "usage_count": 0,
            "first_use_timestamp": None
        }
    )

    # reset cooldown if expired
    if user_data["first_use_timestamp"]:
        elapsed = time.time() - user_data["first_use_timestamp"]

        if elapsed > settings.COOLDOWN_SECONDS:
            user_data = {
                "usage_count": 0,
                "first_use_timestamp": None
            }

    usage_data[user_id] = user_data
    save_usage(usage_data)

    return user_data


# -------------------------------
# Update guest usage
# -------------------------------
def update_usage(user_id):
    usage_data = load_usage()

    user_data = usage_data.get(
        user_id,
        {
            "usage_count": 0,
            "first_use_timestamp": None
        }
    )

    if user_data["first_use_timestamp"] is None:
        user_data["first_use_timestamp"] = time.time()

    user_data["usage_count"] += 1

    usage_data[user_id] = user_data
    save_usage(usage_data)


# -------------------------------
# Generate LLM response
# -------------------------------
def get_llm_response(question, country, sector):

    system_prompt = (
        f"You are a professional {sector} compliance expert for {country}. "
        "Give structured, clear, professional answers."
    )

    try:
        llm = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=settings.GOOGLE_API_KEY,
            temperature=0.3
        )

        full_prompt = f"{system_prompt}\n\nQuestion: {question}"

        response = llm.invoke(full_prompt)

        return response.content.strip()

    except Exception as e:
        return f"Error: {str(e)}"