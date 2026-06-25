from django.db import models

class ChatHistory(models.Model):
    user_id = models.EmailField()
    role = models.CharField(max_length=10)  # 'user' or 'ai'
    message = models.TextField()
    country = models.CharField(max_length=50)
    sector = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user_id} - {self.role} - {self.created_at}"