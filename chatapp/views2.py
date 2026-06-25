from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
import json
import time
from .utils1 import (
    is_email_well_formed,
    check_limit,
    update_usage,
    get_llm_response
)

@csrf_exempt
@require_http_methods(["POST"])
def validate_email(request):
    """
    Validates if the provided email is well-formed.
    POST /api/validate-email/
    Body: {"email": "user@example.com"}
    """
    try:
        data = json.loads(request.body)
        email = data.get('email', '')
        
        if not email:
            return JsonResponse({
                'status': 'error',
                'message': 'Email is required'
            }, status=400)
        
        is_valid = is_email_well_formed(email)
        
        if is_valid:
            user_data = check_limit(email)
            return JsonResponse({
                'status': 'success',
                'is_valid': True,
                'message': 'Email format is valid',
                'usage_data': user_data
            })
        else:
            return JsonResponse({
                'status': 'error',
                'is_valid': False,
                'message': 'Please enter a valid email address'
            }, status=400)
            
    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON'
        }, status=400)

@csrf_exempt
@require_http_methods(["POST"])
def save_settings(request):
    """
    Saves user settings (country and sector).
    POST /api/save-settings/
    Body: {"email": "user@example.com", "country": "India", "sector": "Banking"}
    """
    try:
        data = json.loads(request.body)
        email = data.get('email', '')
        country = data.get('country', '')
        sector = data.get('sector', '')
        
        if not email or not is_email_well_formed(email):
            return JsonResponse({
                'status': 'error',
                'message': 'Valid email is required'
            }, status=400)
        
        if country not in settings.COUNTRIES:
            return JsonResponse({
                'status': 'error',
                'message': f'Invalid country. Choose from: {", ".join(settings.COUNTRIES)}'
            }, status=400)
        
        if sector not in settings.SECTORS:
            return JsonResponse({
                'status': 'error',
                'message': f'Invalid sector. Choose from: {", ".join(settings.SECTORS)}'
            }, status=400)
        
        return JsonResponse({
            'status': 'success',
            'message': 'Settings saved successfully',
            'country': country,
            'sector': sector
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON'
        }, status=400)

@csrf_exempt
@require_http_methods(["GET"])
def get_usage_limit(request):
    """
    Gets the current usage limit for a user.
    GET /api/usage-limit/?email=user@example.com
    """
    email = request.GET.get('email', '')
    
    if not email or not is_email_well_formed(email):
        return JsonResponse({
            'status': 'error',
            'message': 'Valid email is required'
        }, status=400)
    
    user_data = check_limit(email)
    remaining_questions = settings.MAX_QUESTIONS - user_data.get('usage_count', 0)
    
    response_data = {
        'status': 'success',
        'usage_count': user_data.get('usage_count', 0),
        'max_questions': settings.MAX_QUESTIONS,
        'remaining_questions': max(0, remaining_questions),
        'limit_reached': user_data.get('usage_count', 0) >= settings.MAX_QUESTIONS
    }
    
    if user_data.get('first_use_timestamp') and user_data.get('usage_count', 0) >= settings.MAX_QUESTIONS:
        remaining_time = settings.COOLDOWN_SECONDS - (time.time() - user_data['first_use_timestamp'])
        if remaining_time > 0:
            hours = int(remaining_time // 3600)
            minutes = int((remaining_time % 3600) // 60)
            seconds = int(remaining_time % 60)
            response_data['cooldown_remaining'] = {
                'hours': hours,
                'minutes': minutes,
                'seconds': seconds,
                'total_seconds': int(remaining_time)
            }
    
    return JsonResponse(response_data)

@csrf_exempt
@require_http_methods(["POST"])
def send_message(request):
    """
    Sends a message and gets AI response.
    POST /api/send-message/
    Body: {
        "email": "user@example.com",
        "message": "What is banking?",
        "country": "India",
        "sector": "Banking"
    }
    """
    try:
        data = json.loads(request.body)
        email = data.get('email', '')
        message = data.get('message', '')
        country = data.get('country', '')
        sector = data.get('sector', '')
        
        # Validate email
        if not email or not is_email_well_formed(email):
            return JsonResponse({
                'status': 'error',
                'message': 'Valid email is required'
            }, status=400)
        
        # Validate message
        if not message:
            return JsonResponse({
                'status': 'error',
                'message': 'Message is required'
            }, status=400)
        
        # Validate country and sector
        if country not in settings.COUNTRIES or sector not in settings.SECTORS:
            return JsonResponse({
                'status': 'error',
                'message': 'Invalid country or sector'
            }, status=400)
        
        # Check usage limit
        user_data = check_limit(email)
        if user_data.get('usage_count', 0) >= settings.MAX_QUESTIONS:
            remaining_time = settings.COOLDOWN_SECONDS - (time.time() - user_data.get('first_use_timestamp', time.time()))
            hours = int(remaining_time // 3600)
            minutes = int((remaining_time % 3600) // 60)
            seconds = int(remaining_time % 60)
            
            return JsonResponse({
                'status': 'error',
                'message': f'Limit reached ({settings.MAX_QUESTIONS} questions). Try again in {hours}h {minutes}m {seconds}s',
                'limit_reached': True,
                'cooldown_remaining': {
                    'hours': hours,
                    'minutes': minutes,
                    'seconds': seconds
                }
            }, status=429)
        
        # Get AI response
        ai_response = get_llm_response(message, country, sector)
        
        # Update usage
        update_usage(email)
        
        # Get updated usage data
        updated_user_data = check_limit(email)
        
        return JsonResponse({
            'status': 'success',
            'user_message': message,
            'ai_response': ai_response,
            'usage_count': updated_user_data.get('usage_count', 0),
            'remaining_questions': max(0, settings.MAX_QUESTIONS - updated_user_data.get('usage_count', 0))
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON'
        }, status=400)
    except Exception as e:
        return JsonResponse({
            'status': 'error',
            'message': f'An error occurred: {str(e)}'
        }, status=500)

@require_http_methods(["GET"])
def get_config(request):
    """
    Gets available countries and sectors.
    GET /api/config/
    """
    return JsonResponse({
        'status': 'success',
        'countries': settings.COUNTRIES,
        'sectors': settings.SECTORS,
        'max_questions': settings.MAX_QUESTIONS,
        'cooldown_hours': settings.COOLDOWN_SECONDS / 3600
    })

@require_http_methods(["GET"])
def get_features(request):
    """
    Gets the list of premium features available for logged-in users.
    GET /api/features/
    """
    features = [
        {
            "id": 1,
            "icon": "🌍",
            "title": "Global Access: 100+ Language Mastery",
            "description": "Break all language barriers. Login to enjoy your native language and experience live global interaction. Generate content in over 100 languages. Your truly global experience starts here."
        },
        {
            "id": 2,
            "icon": "🧠",
            "title": "Effortless Continuity: Full History Keeper",
            "description": "Your work is always protected. Instantly resume complex sessions, retrieve past insights, and maintain an organized, searchable record of every valuable interaction."
        },
        {
            "id": 3,
            "icon": "✨",
            "title": "Enhance Mode: Achieve True Expertise",
            "description": "Go beyond quick answers. Unlock deep context, comprehensive analyses, and expert-level breakdowns. Master any subject with unparalleled detail. Ideal for complex research."
        },
        {
            "id": 4,
            "icon": "📊",
            "title": "Deep Research: Real-Time, Trustworthy Data",
            "description": "Base your decisions on facts, not guesses. Access the live web for up-to-the-minute data, ensuring your insights are always current, relevant, and authoritative."
        },
        {
            "id": 5,
            "icon": "🎙️",
            "title": "Voice-to-Text: Seamless Input",
            "description": "Speak your mind! Use the Voice-to-Text feature to interact by voice in your native language, ensuring instant, seamless input and enhanced accessibility for all users."
        },
        {
            "id": 6,
            "icon": "♾️",
            "title": "Unlimited Chats: Break Free from Daily Limits",
            "description": "Don't let daily limits halt your progress. Log in for unrestricted access to the knowledge assistant, allowing for extensive and uninterrupted research and development."
        }
    ]
    
    return JsonResponse({
        'status': 'success',
        'features': features,
        'total_features': len(features)
    })

@csrf_exempt
@require_http_methods(["POST"])
def login_redirect(request):
    """
    Simulates a login redirect endpoint.
    POST /api/login-redirect/
    Body: {"email": "user@example.com"}
    """
    try:
        data = json.loads(request.body)
        email = data.get('email', '')
        
        if not email or not is_email_well_formed(email):
            return JsonResponse({
                'status': 'error',
                'message': 'Valid email is required'
            }, status=400)
        
        return JsonResponse({
            'status': 'success',
            'message': 'Redirecting to login portal...',
            'redirect_url': '/login',
            'email': email
        })
        
    except json.JSONDecodeError:
        return JsonResponse({
            'status': 'error',
            'message': 'Invalid JSON'
        }, status=400)