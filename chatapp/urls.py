

from django.urls import path
from . import views

urlpatterns = [
    path('api/health/', views.health_check, name='health_check'),
    path('api/register/', views.register, name='register'),
    path('api/login/', views.login, name='login'),
    path('api/logout/', views.logout, name='logout'),
    path('api/forgot-password/', views.forgot_password, name='forgot_password'),
    path('api/change-password/', views.change_password, name='change_password'),
    path('api/settings/', views.save_settings, name='save_settings'),
    path('api/settings/get/', views.get_settings, name='get_settings'),
    path('api/chat/new/', views.new_chat, name='new_chat'),
    path('api/chat/', views.chat, name='chat'),
    path('api/chat/history/', views.get_chat_history, name='get_chat_history'),
    path('api/chat/sessions/', views.get_all_sessions, name='get_all_sessions'),
    path('api/chat/load/', views.load_session, name='load_session'),
    path('api/feedback/', views.feedback_submit, name='feedback_submit'),
    path('api/voice-to-text/', views.voice_to_text, name='voice_to_text'),
    path('api/text-to-speech/', views.text_to_speech, name='text_to_speech'),
    path('api/rewrite/', views.rewrite_answer, name='rewrite_answer'),
    path('api/suggestion/', views.click_suggestion, name='click_suggestion'),
]


"""from django.urls import path
from . import views2

urlpatterns = [
    path('config/', views2.get_config, name='get_config'),
    path('validate-email/', views2.validate_email, name='validate_email'),
    path('save-settings/', views2.save_settings, name='save_settings'),
    path('usage-limit/', views2.get_usage_limit, name='get_usage_limit'),
    path('send-message/', views2.send_message, name='send_message'),
    path('features/', views2.get_features, name='get_features'),
    path('login-redirect/', views2.login_redirect, name='login_redirect'),
]"""