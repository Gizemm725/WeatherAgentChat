const messagesEl = document.getElementById('messages');
const form = document.getElementById('chatForm');
const input = document.getElementById('messageInput');
const clearBtn = document.getElementById('clearChat');
const themeToggle = document.getElementById('themeToggle');

const WEATHER_API_KEY = "a24e30337d877cd98531cd804d099254"; // Senin OpenWeather API key

// ---------------- Hava Durumu ----------------
function fetchWeather(lat, lon) {
  const url = `https://api.openweathermap.org/data/2.5/weather?lat=${lat}&lon=${lon}&units=metric&lang=tr&appid=${WEATHER_API_KEY}`;

  fetch(url)
    .then(response => response.json())
    .then(data => {
      document.getElementById('weatherTemp').textContent = Math.round(data.main.temp) + "°C";
      document.getElementById('weatherCondition').textContent = data.weather[0].description;
      document.getElementById('weatherHumidity').textContent = data.main.humidity + "%";
      document.getElementById('weatherWind').textContent = data.wind.speed + " m/s";
      document.getElementById('weatherFeels').textContent = Math.round(data.main.feels_like) + "°C";
    })
    .catch(err => {
      console.error("Hava durumu alınamadı:", err);
      document.getElementById('weatherCondition').textContent = "Hava durumu alınamadı";
    });
}

function getUserLocation() {
  if (navigator.geolocation) {
    navigator.geolocation.getCurrentPosition(
      position => fetchWeather(position.coords.latitude, position.coords.longitude),
      error => {
        console.error("Lokasyon alınamadı:", error);
        fetchWeather(39.92077, 32.85411); // Varsayılan: Ankara
      }
    );
  } else {
    console.error("Tarayıcı geolocation desteklemiyor");
    fetchWeather(39.92077, 32.85411); // Varsayılan: Ankara
  }
}

window.addEventListener('load', getUserLocation);

// ---------------- Chat Fonksiyonları ----------------
function addMessage(text, role = 'user') {
  const wrap = document.createElement('div');
  wrap.className = `message ${role}`;

  const avatar = document.createElement('div');
  avatar.className = `avatar ${role}`;
  avatar.textContent = role === 'user' ? '🧑' : '🤖';

  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.innerHTML = sanitize(text).replace(/\n/g,'<br>');

  const meta = document.createElement('div');
  meta.className = 'meta';
  const time = new Date();
  meta.textContent = time.toLocaleTimeString('tr-TR', {hour:'2-digit', minute:'2-digit'});

  wrap.appendChild(avatar);
  const contentCol = document.createElement('div');
  contentCol.className = 'message-content';
  contentCol.appendChild(bubble);
  contentCol.appendChild(meta);
  wrap.appendChild(contentCol);

  messagesEl.appendChild(wrap);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function sanitize(str){
  const div = document.createElement('div');
  div.textContent = str;
  return div.innerHTML;
}

function getCookie(name) {
  let cookieValue = null;
  if (document.cookie && document.cookie !== '') {
    const cookies = document.cookie.split(';');
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.substring(0, name.length + 1) === (name + '=')) {
        cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
        break;
      }
    }
  }
  return cookieValue;
}

// Form submit
form.addEventListener('submit', async (e) => {
  e.preventDefault();
  const text = input.value.trim();
  if (!text) return;

  addMessage(text, 'user');
  input.value = '';
  input.disabled = true;

  try {
    const response = await fetch('/', {
      method: "POST",
      headers: {
        "X-CSRFToken": getCookie("csrftoken"),
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ message: text })
    });

    if (!response.ok) throw new Error(`HTTP error! status: ${response.status}`);

    const data = await response.json();
    addMessage(data.response, 'bot');
  } catch (err) {
    console.error('Hata detayı:', err);
    addMessage("❌ Üzgünüm, cevap alınamadı.", 'bot');
  } finally {
    input.disabled = false;
    input.focus();
  }
});

// Temizle butonu
clearBtn.addEventListener('click', () => {
  if (confirm('Sohbet geçmişini temizlemek istediğinizden emin misiniz?')) {
    messagesEl.innerHTML = '';
  }
});

// Hint butonları
document.querySelectorAll('.hint').forEach(btn => {
  btn.addEventListener('click', () => {
    input.value = btn.textContent;
    input.focus();
  });
});

// Tema değiştirme
let light = true;
themeToggle.addEventListener('click', () => {
  light = !light;
  document.body.classList.toggle('dark-theme', !light);
  themeToggle.textContent = light ? '🌙' : '☀️';
});

// Enter tuşu ile gönder
input.addEventListener('keypress', (e) => {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault();
    form.dispatchEvent(new Event('submit'));
  }
});
