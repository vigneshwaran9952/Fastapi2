import os
import yagmail
from dotenv import load_dotenv

load_dotenv()

def send_registration_email(email: str, name: str, user_type: str):

    yag_user = os.getenv("YAGMAIL_USER")
    yag_pass = os.getenv("YAGMAIL_PASS")

    print("EMAIL USER:", yag_user)
    print("EMAIL PASS:", yag_pass)

    try:
        yag = yagmail.SMTP(yag_user, yag_pass)

        yag.send(
            to=email,
            subject="Fanam Guard Registration Successful",
            contents=f"""
Hello {name},

Your Fanam Guard account has been created successfully.

User Type: {user_type}

Regards,
Fanam Guard Team
"""
        )

        print("✅ Email sent successfully")

    except Exception as e:
        print("❌ Email send failed:", e)

def send_forgot_password_email(email: str, name: str, temp_password: str):

    yag_user = os.getenv("YAGMAIL_USER")
    yag_pass = os.getenv("YAGMAIL_PASS")

    try:
        yag = yagmail.SMTP(yag_user, yag_pass)

        yag.send(
            to=email,
            subject="Fanam Guard Password Reset",
            contents=f"""
Dear {name},

Your temporary password is: {temp_password}

Please log in and change your password immediately.

Regards,
Fanam Guard Team
"""
        )

        print("✅ Password reset email sent")

    except Exception as e:
        print(f"❌ Forgot password email failed: {e}")        