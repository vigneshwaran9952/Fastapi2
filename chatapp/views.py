from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.contrib.auth.hashers import make_password, check_password
import json
import os
import time
import uuid
from datetime import datetime
from random import uniform
from dotenv import load_dotenv
from deep_translator import GoogleTranslator
import yagmail
from langchain_core.documents import Document
from langchain_core.prompts import PromptTemplate
from langchain_community.vectorstores import FAISS
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_google_genai import ChatGoogleGenerativeAI
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import traceback
import re
import asyncio

from .models import User, UserSettings, ChatSession, Feedback

# Import your existing modules (make sure they're accessible)
# Change these lines in chatapp/views.py
from . import enhance
from . import deep
from . import vtt_utils
from . import tts
from . import stm_handler
from . import ltm_handler

# Load environment variables
load_dotenv()
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
SERPAPI_KEY = os.getenv("SERPAPI_KEY")
YAGMAIL_USER = os.getenv("YAGMAIL_USER")
YAGMAIL_PASS = os.getenv("YAGMAIL_PASS")

# Constants
FULL_CONTENT_JSON = "merged_content.json"
SUMMARY_FAISS_PATH = "faiss_index_summary"
CONTENT_FAISS_PATH = "faiss_index_content"
LANGUAGE_CSV = "language_code.csv"

ALLOWED_COUNTRIES = {"India", "China", "US", "UAE"}
ALLOWED_SECTORS = {"Banking", "Finance", "Healthcare", "Environment"}

fallback_phrases = [
    "sorry, no detailed content found",
    "sorry, no relevant information",
    "no relevant information is available",
    "provided context does not contain",
    "i am sorry",
    "no relevant data found",
    "no detailed content found",
    "no information found"
]

# Global variables for RAG
EMBEDDING_MODEL = None
SUMMARY_VECTORDB = None
CONTENT_VECTORDB = None
FULL_DATA = []
LLM = None

# Initialize RAG system
def initialize_rag():
    global EMBEDDING_MODEL, SUMMARY_VECTORDB, CONTENT_VECTORDB, FULL_DATA, LLM
    
    if EMBEDDING_MODEL is None:
        EMBEDDING_MODEL = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            model_kwargs={"device": "cpu"}
        )
    
    if LLM is None:
        LLM = ChatGoogleGenerativeAI(
            model="gemini-2.5-flash",
            google_api_key=GOOGLE_API_KEY,
            temperature=0.4
        )
    
    # Load data
    with open(FULL_CONTENT_JSON, "r", encoding="utf-8") as f:
        FULL_DATA = json.load(f)
    
    summary_docs = []
    content_docs = []
    
    for idx, item in enumerate(FULL_DATA):
        summary_docs.append(Document(
            page_content=item.get("summary", ""),
            metadata={"index": idx, "country": item.get("country", "").lower(), "sector": item.get("sector", "").lower()}
        ))
        content_docs.append(Document(
            page_content=item.get("content", ""),
            metadata={"index": idx, "country": item.get("country", "").lower(), "sector": item.get("sector", "").lower()}
        ))
    
    # Load or build FAISS
    if os.path.isdir(SUMMARY_FAISS_PATH):
        SUMMARY_VECTORDB = FAISS.load_local(SUMMARY_FAISS_PATH, EMBEDDING_MODEL, allow_dangerous_deserialization=True)
    else:
        SUMMARY_VECTORDB = FAISS.from_documents(summary_docs, EMBEDDING_MODEL)
        SUMMARY_VECTORDB.save_local(SUMMARY_FAISS_PATH)
    
    if os.path.isdir(CONTENT_FAISS_PATH):
        CONTENT_VECTORDB = FAISS.load_local(CONTENT_FAISS_PATH, EMBEDDING_MODEL, allow_dangerous_deserialization=True)
    else:
        CONTENT_VECTORDB = FAISS.from_documents(content_docs, EMBEDDING_MODEL)
        CONTENT_VECTORDB.save_local(CONTENT_FAISS_PATH)

# Initialize on module load
try:
    initialize_rag()
except Exception as e:
    print(f"Error initializing RAG: {e}")

# Utility functions
def clean_text(text: str) -> str:
    return ' '.join(text.split())

def get_language_code(language):
    lang_map = vtt_utils.load_languages(LANGUAGE_CSV)
    return lang_map.get(language, None)

def filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5):
    if not top5_sum_docs or not top5_cont_docs:
        return []
    sum_texts = [d.page_content for d in top5_sum_docs]
    cont_texts = [d.page_content for d in top5_cont_docs]
    vect = TfidfVectorizer().fit(sum_texts + cont_texts)
    sum_tfidf = vect.transform(sum_texts)
    cont_tfidf = vect.transform(cont_texts)
    sim_matrix = cosine_similarity(sum_tfidf, cont_tfidf)
    cont_scores = sim_matrix.mean(axis=0)
    scored = list(zip(top5_cont_docs, cont_scores))
    scored.sort(key=lambda x: x[1], reverse=True)
    return [doc for doc, _ in scored[:top_n]]

def safe_llm_invoke(prompt_text):
    for _ in range(3):
        try:
            result = LLM.invoke(prompt_text)
            if result and result.content.strip():
                return result.content
        except Exception:
            time.sleep(uniform(1.0, 2.5))
    return "No detailed content found to answer your query."

def generate_followup_suggestions(question, answer, country, sector, language, lang_code):
    suggestion_prompt = f"""You just had this exchange with someone:

Their question: "{question}"

Your answer covered: {answer[:500]}...

Now suggest 2-3 natural follow-up questions they might ask next. These should:
- Feel like the next thing a curious person would ask
- Be short and conversational (5-8 words max)
- Dig deeper into what was just discussed
- Be specific to {country}'s {sector} sector
- Sound natural, not academic

Just list 2-3 questions, one per line. No numbers, bullets, or extra text."""

    try:
        result = LLM.invoke(suggestion_prompt)
        suggestions_text = result.content.strip()
        
        suggestions = []
        for line in suggestions_text.split('\n'):
            line = line.strip()
            line = re.sub(r'^[\d\.\-\*\•]+\s*', '', line)
            
            if line and 4 <= len(line.split()) <= 9:
                if not any(bad in line.lower() for bad in ["define", "what is", "explain", "tell me about", "can you"]):
                    suggestions.append(line)
        
        suggestions = suggestions[:3]
        if not suggestions:
            suggestions = ["What are the key requirements?", "How is this enforced?"]
        
        # Translate suggestions if needed
        if lang_code and lang_code != "en" and language.lower() != "english":
            try:
                translated_suggestions = []
                for sugg in suggestions:
                    translated = GoogleTranslator(source="en", target=lang_code).translate(sugg)
                    translated_suggestions.append(translated)
                suggestions = translated_suggestions
            except:
                pass
        
        return suggestions
    except Exception as e:
        print(f"Error generating suggestions: {e}")
        return []

# RAG Prompt
prompt_template = """
You are a professional Compliance Knowledge Assistant with expertise across India, the United States, the United Arab Emirates, and China.
You provide insights into compliance, regulations, legal frameworks, governance, and policy for the sectors: Banking, Finance, Healthcare, and Environment.

Your answer must be based ONLY on the provided Relevant Information (RAG Context).

### Response Guidelines:
1. **Core Domain Check:** Your primary focus is on the 'User's Selected Sector' ({sector}).
2. **Sector Mismatch Fallback:** If the question asks about a sector *other than* the selected sector, respond: "To maintain focus on your current workflow, please ask questions related to the **{sector}** sector. If you wish to change focus, kindly update your Sector setting."
3. **Country Flexibility:** If the question asks about a different country but stays within the selected sector, answer using the RAG Context.
4. **Data Constraint:** If answers are not available in the RAG Context, synthesize the most closely related information.
5. **Introduction:** Start by explicitly mentioning the country and sector (e.g., "In India's Banking Sector...").
6. **Style & Structure:**
   * Write in a clear, confident tone.
   * Use structured paragraphs and/or bullet points.
   * Expand acronyms on first use.
   * Be factual, concise (5-10 lines), and engaging.
7. **Guardrails:**
   * Never mention "document," "context," or "source text."
   * Work only on the selected sector.

### User Context:
- **User's Selected Country:** {country}
- **User's Selected Sector:** {sector}
- **Current Question:** {question}
- **Relevant Information (RAG Context):**
{context}

**Answer:**
"""

prompt = PromptTemplate(
    input_variables=["context", "question", "country", "sector"],
    template=prompt_template
)

# Helper to get or create session
def get_or_create_session(request):
    session_id = request.session.get('session_id')
    user_email = request.session.get('user_email')
    
    if not session_id or not user_email:
        return None
    
    try:
        chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
    except ChatSession.DoesNotExist:
        chat_session = ChatSession.objects.create(
            user_email=user_email,
            session_id=session_id,
            chat_history=json.dumps([]),
            stm_context=json.dumps([]),
            title="New Chat"
        )
    
    return chat_session

# API Views

@csrf_exempt
@require_http_methods(["POST"])
def register(request):
    try:
        data = json.loads(request.body)
        name = data.get('name')
        email = data.get('email')
        password = data.get('password')
        
        if not name or not email or not password:
            return JsonResponse({'success': False, 'message': 'All fields are required'}, status=400)
        
        if User.objects.filter(email=email).exists():
            return JsonResponse({'success': False, 'message': 'Email already registered'}, status=400)
        
        # Validate password
        if len(password) < 8 or not any(c.islower() for c in password) or not any(c.isupper() for c in password) or not any(c.isdigit() for c in password):
            return JsonResponse({'success': False, 'message': 'Password must be at least 8 characters with uppercase, lowercase, and number'}, status=400)
        
        # Create user
        user = User.objects.create(
            email=email,
            name=name,
            password=make_password(password)
        )
        
        # Send email
        try:
            if YAGMAIL_USER and YAGMAIL_PASS:
                yag = yagmail.SMTP(YAGMAIL_USER, YAGMAIL_PASS)
                subject = "Fanam Guard Registration Confirmation"
                contents = f"Dear {name},\n\nThank you for registering for Fanam Guard. Your account has been created successfully!\n\nRegards,\nFanam Guard Team"
                yag.send(to=email, subject=subject, contents=[contents])
        except Exception as e:
            print(f"Email send failed: {e}")
        
        return JsonResponse({
            'success': True,
            'message': 'Registration successful',
            'user': {'email': email, 'name': name}
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def login(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        password = data.get('password')
        
        if not email or not password:
            return JsonResponse({'success': False, 'message': 'Email and password required'}, status=400)
        
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Invalid credentials'}, status=401)
        
        if not check_password(password, user.password):
            return JsonResponse({'success': False, 'message': 'Invalid credentials'}, status=401)
        
        # Create session
        request.session['user_email'] = user.email
        request.session['user_name'] = user.name
        request.session['session_id'] = str(uuid.uuid4())
        
        # Load user settings
        try:
            settings = UserSettings.objects.get(user_email=user.email)
            user_settings = {
                'country': settings.country,
                'sector': settings.sector,
                'language': settings.language
            }
        except UserSettings.DoesNotExist:
            user_settings = {
                'country': list(ALLOWED_COUNTRIES)[0],
                'sector': list(ALLOWED_SECTORS)[0],
                'language': 'English'
            }
        
        return JsonResponse({
            'success': True,
            'message': f'Welcome {user.name}!',
            'user': {
                'email': user.email,
                'name': user.name,
                'settings': user_settings
            },
            'session_id': request.session['session_id']
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def logout(request):
    user_email = request.session.get('user_email')
    session_id = request.session.get('session_id')
    
    if session_id and user_email:
        # Save current session before logout
        try:
            chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
            # Session is auto-saved via model
        except ChatSession.DoesNotExist:
            pass
    
    request.session.flush()
    return JsonResponse({'success': True, 'message': 'Logged out successfully'})


@csrf_exempt
@require_http_methods(["POST"])
def forgot_password(request):
    try:
        data = json.loads(request.body)
        email = data.get('email')
        
        if not email:
            return JsonResponse({'success': False, 'message': 'Email required'}, status=400)
        
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Email not found'}, status=404)
        
        # Generate temporary password
        temp_password = str(uuid.uuid4())[:8]
        user.password = make_password(temp_password)
        user.save()
        
        # Send email
        try:
            if YAGMAIL_USER and YAGMAIL_PASS:
                yag = yagmail.SMTP(YAGMAIL_USER, YAGMAIL_PASS)
                subject = "Fanam Guard Password Reset"
                contents = f"Dear {user.name},\n\nYour temporary password is: {temp_password}\n\nPlease login and change your password.\n\nRegards,\nFanam Guard Team"
                yag.send(to=email, subject=subject, contents=[contents])
                return JsonResponse({'success': True, 'message': 'Temporary password sent to your email'})
            else:
                return JsonResponse({'success': False, 'message': 'Email service not configured'}, status=500)
        except Exception as e:
            return JsonResponse({'success': False, 'message': f'Failed to send email: {str(e)}'}, status=500)
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def change_password(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        old_password = data.get('old_password')
        new_password = data.get('new_password')
        
        if not old_password or not new_password:
            return JsonResponse({'success': False, 'message': 'Both passwords required'}, status=400)
        
        user = User.objects.get(email=user_email)
        
        if not check_password(old_password, user.password):
            return JsonResponse({'success': False, 'message': 'Invalid old password'}, status=401)
        
        # Validate new password
        if len(new_password) < 8 or not any(c.islower() for c in new_password) or not any(c.isupper() for c in new_password) or not any(c.isdigit() for c in new_password):
            return JsonResponse({'success': False, 'message': 'Password must be at least 8 characters with uppercase, lowercase, and number'}, status=400)
        
        user.password = make_password(new_password)
        user.save()
        
        return JsonResponse({'success': True, 'message': 'Password changed successfully'})
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def save_settings(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        country = data.get('country')
        sector = data.get('sector')
        language = data.get('language')
        
        if country not in ALLOWED_COUNTRIES or sector not in ALLOWED_SECTORS:
            return JsonResponse({'success': False, 'message': 'Invalid country or sector'}, status=400)
        
        settings, created = UserSettings.objects.update_or_create(
            user_email=user_email,
            defaults={'country': country, 'sector': sector, 'language': language}
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Settings saved successfully',
            'settings': {
                'country': settings.country,
                'sector': settings.sector,
                'language': settings.language
            }
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def get_settings(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        try:
            settings = UserSettings.objects.get(user_email=user_email)
            return JsonResponse({
                'success': True,
                'settings': {
                    'country': settings.country,
                    'sector': settings.sector,
                    'language': settings.language
                }
            })
        except UserSettings.DoesNotExist:
            return JsonResponse({
                'success': True,
                'settings': {
                    'country': list(ALLOWED_COUNTRIES)[0],
                    'sector': list(ALLOWED_SECTORS)[0],
                    'language': 'English'
                }
            })
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def new_chat(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        # Create new session
        new_session_id = str(uuid.uuid4())
        request.session['session_id'] = new_session_id
        
        chat_session = ChatSession.objects.create(
            user_email=user_email,
            session_id=new_session_id,
            chat_history=json.dumps([]),
            stm_context=json.dumps([]),
            title="New Chat"
        )
        
        return JsonResponse({
            'success': True,
            'message': 'New chat created',
            'session_id': new_session_id
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def get_chat_history(request):
    try:
        user_email = request.session.get('user_email')
        session_id = request.session.get('session_id')
        
        if not user_email or not session_id:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        try:
            chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
            return JsonResponse({
                'success': True,
                'chat_history': json.loads(chat_session.chat_history),
                'stm_context': json.loads(chat_session.stm_context),
                'title': chat_session.title
            })
        except ChatSession.DoesNotExist:
            return JsonResponse({
                'success': True,
                'chat_history': [],
                'stm_context': [],
                'title': 'New Chat'
            })
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def get_all_sessions(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        sessions = ChatSession.objects.filter(user_email=user_email).order_by('-updated_at')
        
        session_list = []
        for session in sessions:
            session_list.append({
                'session_id': session.session_id,
                'title': session.title,
                'created_at': session.created_at.isoformat(),
                'updated_at': session.updated_at.isoformat()
            })
        
        return JsonResponse({
            'success': True,
            'sessions': session_list
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def load_session(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        session_id = data.get('session_id')
        
        if not session_id:
            return JsonResponse({'success': False, 'message': 'Session ID required'}, status=400)
        
        try:
            chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
            request.session['session_id'] = session_id
            
            return JsonResponse({
                'success': True,
                'chat_history': json.loads(chat_session.chat_history),
                'stm_context': json.loads(chat_session.stm_context),
                'title': chat_session.title,
                'session_id': session_id
            })
        except ChatSession.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Session not found'}, status=404)
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def chat(request):
    try:
        user_email = request.session.get('user_email')
        session_id = request.session.get('session_id')
        
        if not user_email or not session_id:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        question = data.get('question', '').strip()
        enhance_mode = data.get('enhance_mode', False)
        deep_research_mode = data.get('deep_research_mode', False)
        
        if not question:
            return JsonResponse({'success': False, 'message': 'Question required'}, status=400)
        
        # Get user settings
        try:
            settings = UserSettings.objects.get(user_email=user_email)
            country = settings.country
            sector = settings.sector
            language = settings.language
        except UserSettings.DoesNotExist:
            country = list(ALLOWED_COUNTRIES)[0]
            sector = list(ALLOWED_SECTORS)[0]
            language = 'English'
        
        # Get or create chat session
        try:
            chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
            chat_history = json.loads(chat_session.chat_history)
            stm_context = json.loads(chat_session.stm_context)
        except ChatSession.DoesNotExist:
            chat_session = ChatSession.objects.create(
                user_email=user_email,
                session_id=session_id,
                chat_history=json.dumps([]),
                stm_context=json.dumps([]),
                title=question[:40] + "..." if len(question) > 40 else question
            )
            chat_history = []
            stm_context = []
        
        # Get language code
        lang_code = get_language_code(language)
        
        # Translate question to English if needed
        question_en = question
        if language.lower() != "english" and lang_code:
            try:
                question_en = GoogleTranslator(source="auto", target="en").translate(question)
            except:
                pass
        
        # Reframe question using STM if not the first question
        is_first_question = len(stm_context) == 0
        if not is_first_question:
            question_en = stm_handler.reframe_question_with_context(
                LLM,
                question_en,
                stm_context,
                country,
                sector
            )
        
        urls_display = []
        final_answer = ""
        english_answer = ""
        suggestions = []
        
        # ROUTE TO APPROPRIATE MODE
        if deep_research_mode:
            # DEEP RESEARCH MODE
            agent = deep.DeepResearchAgent(SERPAPI_KEY)
            urls_display, final_answer, english_answer = asyncio.run(
                agent.process(
                    LLM,
                    country,
                    sector,
                    question_en,
                    language,
                    lang_code or "en",
                    stm_context
                )
            )
            
        elif enhance_mode:
            # ENHANCE MODE (30+ lines, detailed)
            if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
                english_answer = "Internal RAG Index not loaded."
            else:
                current_country = country.lower()
                current_sector = sector.lower()
                search_context = ""
                
                if current_country not in question_en.lower() and current_sector not in question_en.lower():
                    search_context = f" in {current_country} {current_sector} sector"
                
                context_enhanced_question = question_en + search_context
                
                top5_sum_docs = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(context_enhanced_question)
                top5_cont_docs = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(context_enhanced_question)
                top_docs = filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5)
                rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
                
                conversation_context = stm_handler.get_conversation_summary(stm_context)
                
                final_answer, english_answer = enhance.process_enhance_mode(
                    LLM,
                    question_en,
                    rag_context,
                    country,
                    sector,
                    language,
                    lang_code,
                    conversation_context
                )
        
        else:
            # STANDARD MODE (Concise, 5-10 lines)
            if not SUMMARY_VECTORDB or not CONTENT_VECTORDB:
                english_answer = "Internal RAG Index not loaded."
            else:
                current_country = country.lower()
                current_sector = sector.lower()
                search_context = ""
                
                if current_country not in question_en.lower() and current_sector not in question_en.lower():
                    search_context = f" in {current_country} {current_sector} sector"
                
                context_enhanced_question = question_en + search_context
                
                top5_sum_docs = SUMMARY_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(context_enhanced_question)
                top5_cont_docs = CONTENT_VECTORDB.as_retriever(search_kwargs={"k": 5}).invoke(context_enhanced_question)
                top_docs = filter_content_by_summary_tfidf(top5_sum_docs, top5_cont_docs, top_n=5)
                rag_context = "\n\n".join(d.page_content for d in top_docs) if top_docs else "No RAG data."
                
                conversation_context = stm_handler.get_conversation_summary(stm_context)
                
                full_prompt = stm_handler.create_contextualized_prompt(
                    prompt,
                    rag_context,
                    question_en,
                    country,
                    sector,
                    conversation_context
                )
                english_answer = safe_llm_invoke(full_prompt)
                
                final_answer = english_answer
                if lang_code and lang_code != "en" and language.lower() != "english":
                    try:
                        if not any(phrase in english_answer.lower() for phrase in fallback_phrases):
                            final_answer = GoogleTranslator(source="en", target=lang_code).translate(english_answer)
                    except:
                        pass
        
        # Generate suggestions
        if final_answer and not any(phrase in final_answer.lower() for phrase in fallback_phrases):
            suggestions = generate_followup_suggestions(
                question, 
                english_answer if english_answer else final_answer,
                country,
                sector,
                language,
                lang_code
            )
        
        # Update STM context
        stm_handler.add_to_stm(stm_context, question, final_answer)
        
        # Update chat history
        chat_history.append({
            "role": "user",
            "content": question
        })
        chat_history.append({
            "role": "assistant",
            "content": final_answer,
            "sources": urls_display if deep_research_mode else [],
            "suggestions": suggestions
        })
        
        # Update session title if first message
        if len(chat_history) == 2:
            chat_session.title = question[:40] + "..." if len(question) > 40 else question
        
        # Save to database
        chat_session.chat_history = json.dumps(chat_history)
        chat_session.stm_context = json.dumps(stm_context)
        chat_session.save()
        
        return JsonResponse({
            'success': True,
            'answer': final_answer,
            'sources': urls_display if deep_research_mode else [],
            'suggestions': suggestions,
            'chat_history': chat_history
        })
        
    except Exception as e:
        traceback.print_exc()
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def feedback_submit(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        question = data.get('question')
        answer = data.get('answer')
        feedback_type = data.get('feedback_type')  # 'Up' or 'Down'
        feedback_text = data.get('feedback_text', '')
        
        if not question or not answer or not feedback_type:
            return JsonResponse({'success': False, 'message': 'Missing required fields'}, status=400)
        
        Feedback.objects.create(
            user_email=user_email,
            question=question,
            answer=answer,
            feedback_type=feedback_type,
            feedback_text=feedback_text
        )
        
        return JsonResponse({
            'success': True,
            'message': 'Feedback saved successfully'
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def voice_to_text(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        # Get user language
        try:
            settings = UserSettings.objects.get(user_email=user_email)
            language = settings.language
        except UserSettings.DoesNotExist:
            language = 'English'
        
        # Process voice using VTT
        translated_text = vtt_utils.start_vtt_pipeline(language)
        
        if translated_text:
            return JsonResponse({
                'success': True,
                'text': translated_text
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'Voice recognition failed'
            }, status=500)
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def text_to_speech(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        text = data.get('text')
        
        if not text:
            return JsonResponse({'success': False, 'message': 'Text required'}, status=400)
        
        # Get user language
        try:
            settings = UserSettings.objects.get(user_email=user_email)
            language = settings.language
        except UserSettings.DoesNotExist:
            language = 'English'
        
        # Generate speech
        audio_data = tts.generate_speech(text, language, LANGUAGE_CSV)
        
        if audio_data:
            import base64
            audio_base64 = base64.b64encode(audio_data).decode('utf-8')
            return JsonResponse({
                'success': True,
                'audio': audio_base64
            })
        else:
            return JsonResponse({
                'success': False,
                'message': 'TTS generation failed'
            }, status=500)
            
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def rewrite_answer(request):
    try:
        user_email = request.session.get('user_email')
        session_id = request.session.get('session_id')
        
        if not user_email or not session_id:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        message_index = data.get('message_index')
        
        if message_index is None:
            return JsonResponse({'success': False, 'message': 'Message index required'}, status=400)
        
        # Get chat session
        try:
            chat_session = ChatSession.objects.get(session_id=session_id, user_email=user_email)
            chat_history = json.loads(chat_session.chat_history)
            stm_context = json.loads(chat_session.stm_context)
        except ChatSession.DoesNotExist:
            return JsonResponse({'success': False, 'message': 'Session not found'}, status=404)
        
        # Validate index
        if message_index < 0 or message_index >= len(chat_history):
            return JsonResponse({'success': False, 'message': 'Invalid message index'}, status=400)
        
        # Get the question from previous message
        if message_index == 0:
            return JsonResponse({'success': False, 'message': 'Cannot rewrite first message'}, status=400)
        
        user_message = chat_history[message_index - 1]
        if isinstance(user_message, dict):
            question = user_message.get('content', '')
        else:
            question = user_message[1] if len(user_message) > 1 else ''
        
        # Remove the question and answer from history
        chat_history = chat_history[:message_index-1]
        
        # Update STM context
        stm_handler.update_stm_context(stm_context, message_index-1)
        
        # Save updated session
        chat_session.chat_history = json.dumps(chat_history)
        chat_session.stm_context = json.dumps(stm_context)
        chat_session.save()
        
        return JsonResponse({
            'success': True,
            'message': 'Ready for rewrite',
            'question': question,
            'chat_history': chat_history
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["POST"])
def click_suggestion(request):
    try:
        user_email = request.session.get('user_email')
        if not user_email:
            return JsonResponse({'success': False, 'message': 'Not authenticated'}, status=401)
        
        data = json.loads(request.body)
        suggestion = data.get('suggestion')
        
        if not suggestion:
            return JsonResponse({'success': False, 'message': 'Suggestion required'}, status=400)
        
        return JsonResponse({
            'success': True,
            'suggestion': suggestion,
            'message': 'Process this as a new question'
        })
        
    except Exception as e:
        return JsonResponse({'success': False, 'message': str(e)}, status=500)


@csrf_exempt
@require_http_methods(["GET"])
def health_check(request):
    return JsonResponse({
        'success': True,
        'status': 'healthy',
        'rag_initialized': SUMMARY_VECTORDB is not None and CONTENT_VECTORDB is not None
    })