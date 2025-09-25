import numpy as np
import requests
from .models import Message
from decouple import config

# OpenRouter API key
OPENROUTER_KEY = config("OPENROUTER_KEY")
OPENROUTER_EMBEDDING_URL = "https://openrouter.ai/api/v1/embeddings"

# OpenRouter üzerinden embedding al
def get_embedding(text):
    headers = {
        "Authorization": f"Bearer {OPENROUTER_KEY}",
        "Content-Type": "application/json",
        "HTTP-Referer": "http://localhost:8000",
        "X-Title": "WeatherChat App"
    }
    
    payload = {
        "model": "text-embedding-3-small",
        "input": text
    }
    
    try:
        response = requests.post(OPENROUTER_EMBEDDING_URL, json=payload, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        return data["data"][0]["embedding"]
    except Exception as e:
        print(f"Embedding hatası: {e}")
        # Fallback: basit bir embedding
        return [0.0] * 384  # Varsayılan boyut

# Cosine similarity
def cosine_similarity(a, b):
    a, b = np.array(a), np.array(b)
    norm_a, norm_b = np.linalg.norm(a), np.linalg.norm(b)
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return np.dot(a, b) / (norm_a * norm_b)

# Benzer mesajları getir
def get_similar_messages(new_text, top_k=3):
    new_vec = get_embedding(new_text)
    messages = Message.objects.all()
    sims = []
    
    for m in messages:
        if m.embedding and len(m.embedding) > 0:
            try:
                sim = cosine_similarity(new_vec, m.embedding)
                sims.append((sim, m.content))
            except:
                continue
    
    sims.sort(reverse=True)
    return [c for _, c in sims[:top_k]], new_vec

# RAG pipeline
def rag_response(user_text):
    try:
        # Benzer geçmiş konuşmaları bul
        top_matches, user_vec = get_similar_messages(user_text)

        # Yeni kullanıcı mesajını kaydet (EMBEDDING İLE)
        new_message = Message.objects.create(
            role="user", 
            content=user_text
        )
        new_message.embedding = user_vec  # Embedding'i kaydet
        new_message.save()

        # Prompt hazırla
        context = "\n".join(top_matches) if top_matches else "Benzer konuşma bulunamadı."
        
        prompt = f"""Geçmişteki benzer konuşmalar:
{context}

Yeni kullanıcı sorusu: {user_text}

Lütfen geçmiş konuşmaları dikkate alarak cevap verin."""
        
        return prompt
    
    except Exception as e:
        print(f"RAG hatası: {e}")
        # Fallback: embedding olmadan kaydet
        Message.objects.create(role="user", content=user_text)
        return user_text