from django.db import models
import json

class Message(models.Model):
    role = models.CharField(max_length=10)  # 'user' veya 'assistant'
    content = models.TextField()
    embedding = models.JSONField(null=True, blank=True)  # ✅ Yeni embedding alanı
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.role}: {self.content[:30]}"
    
    def set_embedding(self, embedding_list):
        """Embedding listesini JSON olarak kaydeder"""
        self.embedding = embedding_list
    
    def get_embedding(self):
        """Embedding'i liste olarak döndürür"""
        return self.embedding if self.embedding else []