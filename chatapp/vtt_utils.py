# vtt_utils.py (Modified for Django)
import speech_recognition as sr
import pandas as pd
from io import StringIO
from deep_translator import GoogleTranslator
import os

recognizer = sr.Recognizer()
translator = GoogleTranslator(source='auto')
LANGUAGE_CSV = "language_code.csv"

def load_languages(file_path=LANGUAGE_CSV):
    try:
        if not os.path.exists(file_path):
            df = pd.read_csv(StringIO("""Language,Code\nEnglish,en\nHindi,hi\nTamil,ta"""))
        else:
            df = pd.read_csv(file_path)
    except Exception:
        return {"English": "en"}
    
    return pd.Series(df['Code'].values, index=df['Language']).to_dict()

def transcribe_audio_to_text(audio_data, recognizer_obj):
    try:
        # We return the text instead of using st.error
        return recognizer_obj.recognize_google(audio_data, language='en-US') 
    except Exception:
        return None

def start_vtt_pipeline(target_lang_name):
    LANG_MAP = load_languages()
    TARGET_CODE = LANG_MAP.get(target_lang_name, 'en')
    
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.5)
            audio_data = recognizer.listen(source, timeout=5, phrase_time_limit=20)
            
            transcribed_text = transcribe_audio_to_text(audio_data, recognizer)
            if not transcribed_text:
                return None
                
            if TARGET_CODE == 'en':
                return transcribed_text
                
            return GoogleTranslator(source='auto', target=TARGET_CODE).translate(transcribed_text)
    except Exception as e:
        print(f"VTT Error: {e}")
        return None