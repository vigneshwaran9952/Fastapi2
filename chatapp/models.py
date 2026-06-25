from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager
import json

class UserManager(BaseUserManager):
    def create_user(self, email, name, password=None):
        if not email:
            raise ValueError('Users must have an email address')
        user = self.model(email=self.normalize_email(email), name=name)
        user.set_password(password)
        user.save(using=self._db)
        return user

class User(AbstractBaseUser):
    email = models.EmailField(unique=True)
    name = models.CharField(max_length=255)
    password = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    
    objects = UserManager()
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['name']

class UserSettings(models.Model):
    user_email = models.CharField(max_length=255, unique=True)
    country = models.CharField(max_length=100)
    sector = models.CharField(max_length=100)
    language = models.CharField(max_length=100)
    updated_at = models.DateTimeField(auto_now=True)

class ChatSession(models.Model):
    user_email = models.CharField(max_length=255)
    session_id = models.CharField(max_length=255, unique=True)
    chat_history = models.TextField()  # JSON string
    stm_context = models.TextField()  # JSON string
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    title = models.CharField(max_length=255, default="New Chat")

class Feedback(models.Model):
    user_email = models.CharField(max_length=255)
    question = models.TextField()
    answer = models.TextField()
    feedback_type = models.CharField(max_length=20)  # Up/Down
    feedback_text = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)



    