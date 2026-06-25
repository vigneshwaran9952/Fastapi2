import bcrypt
import uuid
from datetime import datetime, timedelta
from django.core.mail import send_mail
from django.conf import settings

def hash_password(password: str) -> str:
    """Hash password with bcrypt"""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode(), salt).decode()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify password against hash"""
    try:
        return bcrypt.checkpw(plain_password.encode(), hashed_password.encode())
    except Exception:
        return False

def send_registration_email(name, email):
    """Send registration confirmation email"""
    try:
        subject = "Fanam Guard Registration Confirmation"
        message = f"""Dear {name},

Thank you for registering for Fanam Guard. Your account has been created successfully!

Your Username (Email): {email}

You can now log in using the password you set during registration.

Regards,
Fanam Guard Team"""
        
        send_mail(
            subject,
            message,
            settings.EMAIL_HOST_USER,
            [email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Failed to send registration email: {e}")
        return False

def send_reset_token_email(name, email, token):
    """Send password reset token email"""
    try:
        subject = "Fanam Guard - Password Reset"
        message = f"""Dear {name},

You requested a password reset for your Fanam Guard account.

Your Reset Token: {token}

This token is valid for 1 hour. Please use it to reset your password.

If you didn't request this, please ignore this email.

Regards,
Fanam Guard Team"""
        
        send_mail(
            subject,
            message,
            settings.EMAIL_HOST_USER,
            [email],
            fail_silently=False,
        )
        return True
    except Exception as e:
        print(f"Failed to send reset email: {e}")
        return False
    
    