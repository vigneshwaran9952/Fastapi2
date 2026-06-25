import json
import os
import time
import re
import requests
from django.conf import settings

def is_email_well_formed(email):
    """
    Checks if an email string follows a basic, well-formed pattern.
    """
    email_regex = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.fullmatch(email_regex, email))

def load_usage():
    """Loads usage data from the JSON file."""
    if not os.path.exists(settings.USAGE_FILE):
        return {}
    try:
        with open(settings.USAGE_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, Exception):
        return {}

def save_usage(data):
    """Saves usage data to the JSON file."""
    try:
        with open(settings.USAGE_FILE, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass

def check_limit(user_id):
    """Checks the current usage limit for a user and resets if the cooldown has passed."""
    usage_data = load_usage()
    user_data = usage_data.get(user_id, {"usage_count": 0, "first_use_timestamp": None})

    if user_data["first_use_timestamp"]:
        elapsed = time.time() - user_data["first_use_timestamp"]
        if elapsed > settings.COOLDOWN_SECONDS:
            user_data = {"usage_count": 0, "first_use_timestamp": None}
    
    usage_data[user_id] = user_data
    save_usage(usage_data)
    return user_data

def update_usage(user_id):
    """Increments the usage count for a user."""
    usage_data = load_usage()
    user_data = usage_data.get(user_id, {"usage_count": 0, "first_use_timestamp": None})
    
    if user_data["first_use_timestamp"] is None:
        user_data["first_use_timestamp"] = time.time()
        
    user_data["usage_count"] += 1
    
    usage_data[user_id] = user_data
    save_usage(usage_data)

def get_llm_response(question, country, sector):
    """Gets the complete response from the local LLM API."""
    url = "http://localhost:11434/api/generate"
    system_prompt = (
        f"You are a Knowledge Assistant specializing ONLY in {sector.upper()} for {country.upper()}.\n"
        "Your rules:\n"
        f"- Only answer if the question is directly related to {sector.upper()} in {country.upper()}.\n"
        f"- If the question is unrelated, say: 'I can only answer about {sector.upper()} in {country.upper()}.'\n"
        "- Be concise, factual, and structured in your answers."
    )
    data = {
        "model": "mistral:latest",
        "prompt": f"{system_prompt}\n\nUser Question: {question}",
        "stream": False,
        "options": {"num_predict": 300},
    }

    try:
        response = requests.post(url, json=data, timeout=180)
        
        if response.status_code != 200:
            return f"Error: LLM API returned status code {response.status_code}."
        
        result = response.json()
        return result.get("response", "No response from LLM.")
        
    except requests.exceptions.Timeout:
        return "Error: LLM API request timed out after 180 seconds."
    except requests.exceptions.ConnectionError:
        return "Error: Could not connect to the LLM API. Ensure Ollama is running at http://localhost:11434."
    except Exception as e:
        return f"An unexpected error occurred: {e}"