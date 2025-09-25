import requests
import re
import json
import numpy as np
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from .utils import rag_response, get_embedding
from decouple import config
from .models import Message

# OpenWeatherMap API
WEATHER_API_KEY = config("OPENWEATHER_API_KEY")
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"

# OpenRouter API
OPENROUTER_KEY = config("OPENROUTER_KEY")
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_EMBEDDING_URL = "https://openrouter.ai/api/v1/embeddings"

print("OPENROUTER_KEY:", OPENROUTER_KEY)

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
        return [0.0] * 384

@csrf_exempt
def home(request):
    """Ana sohbet arayüzünü döndürür ve mesajları işler."""
    if request.method == "GET":
        return render(request, 'chat/chat.html')
    
    elif request.method == "POST":
        try:
            # JSON verisi
            if request.content_type == 'application/json':
                data = json.loads(request.body)
                user_message = data.get("message", "")
            else:
                user_message = request.POST.get("message", "")
            
            if not user_message:
                return JsonResponse({"response": "Mesaj boş olamaz."}, status=400)

            # 🔹 Hava durumu isteğini yakala
            weather_patterns = [
                r"(.*?)hava\s*durumu",
                r"hava\s*durumu\s*(.*)",
                r"(.*?)hava\s*nasıl",
                r"hava\s*nasıl\s*(.*)",
                r"(.*?)sıcaklık",
                r"sıcaklık\s*(.*)"
            ]
            
            city = None
            for pattern in weather_patterns:
                match = re.search(pattern, user_message, re.IGNORECASE)
                if match:
                    if match.group(1) and match.group(1).strip():
                        city = match.group(1).strip()
                    elif len(match.groups()) > 1 and match.group(2) and match.group(2).strip():
                        city = match.group(2).strip()
                    break
            
            if city:
                # Şehir adını temizle
                city = re.sub(r"hava\s*durumu|hava\s*nasıl|sıcaklık", "", city, flags=re.IGNORECASE).strip()
                if not city:
                    city = "istanbul"
                    
                # OpenWeather API çağrısı
                weather_response = requests.get(
                    WEATHER_URL,
                    params={
                        "q": city + ",TR",   # Türkiye varsayımı
                        "appid": WEATHER_API_KEY,
                        "units": "metric",
                        "lang": "tr"
                    },
                    timeout=10
                )
                
                if weather_response.status_code == 200:
                    data = weather_response.json()
                    description = data["weather"][0]["description"].capitalize()
                    temp = data["main"]["temp"]
                    feels_like = data["main"]["feels_like"]
                    humidity = data["main"]["humidity"]
                    wind_speed = data["wind"]["speed"]
                    
                    response_text = (
                        f"🌤️ {city.capitalize()} için hava durumu:\n"
                        f"• Durum: {description}\n"
                        f"• Sıcaklık: {temp}°C\n"
                        f"• Hissedilen: {feels_like}°C\n"
                        f"• Nem: %{humidity}\n"
                        f"• Rüzgar: {wind_speed} m/s"
                    )
                    
                    # Hava durumu cevabını da DB'ye kaydet
                    bot_message = Message.objects.create(
                        role="bot", 
                        content=response_text
                    )
                    bot_message.embedding = get_embedding(response_text)
                    bot_message.save()
                    
                    return JsonResponse({"response": response_text})
                else:
                    error_msg = f"❌ {city} için hava durumu bulunamadı."
                    Message.objects.create(role="bot", content=error_msg)
                    return JsonResponse({"response": error_msg})

            # 🔹 Normal AI cevabı (RAG entegre)
            prompt = rag_response(user_message)

            ai_payload = {
                "model": "google/gemini-2.5-flash",
                "messages": [{"role": "user", "content": prompt}],
                "max_tokens": 1000
            }
            
            headers = {
                "Authorization": f"Bearer {OPENROUTER_KEY}",
                "Content-Type": "application/json",
                "HTTP-Referer": "http://localhost:8000",
                "X-Title": "WeatherChat App"
            }
            
            ai_response = requests.post(OPENROUTER_URL, json=ai_payload, headers=headers, timeout=30)
            if ai_response.status_code == 200:
                ai_data = ai_response.json()
                ai_message = ai_data.get("choices", [{}])[0].get("message", {}).get("content", "Üzgünüm, cevap veremedim.")

                # Bot cevabını DB'ye kaydet (embedding ile)
                bot_message = Message.objects.create(
                    role="bot", 
                    content=ai_message
                )
                bot_message.embedding = get_embedding(ai_message)
                bot_message.save()

                return JsonResponse({"response": ai_message})
            else:
                error_msg = f"❌ AI servisine ulaşılamadı. Hata kodu: {ai_response.status_code}"
                Message.objects.create(role="bot", content=error_msg)
                return JsonResponse({"response": error_msg})
                
        except requests.exceptions.Timeout:
            error_msg = "⏰ İstek zaman aşımına uğradı. Lütfen tekrar deneyin."
            Message.objects.create(role="bot", content=error_msg)
            return JsonResponse({"response": error_msg})
        except requests.exceptions.RequestException as e:
            error_msg = f"🌐 Network hatası: {str(e)}"
            Message.objects.create(role="bot", content=error_msg)
            return JsonResponse({"response": error_msg})
        except Exception as e:
            error_msg = f"❌ Beklenmeyen hata: {str(e)}"
            Message.objects.create(role="bot", content=error_msg)
            return JsonResponse({"response": error_msg})