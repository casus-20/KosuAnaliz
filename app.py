import streamlit as st
import requests

st.set_page_config(page_title="Koşu Analiz", layout="wide")
st.title("TJK Koşu Analiz Paneli")

# Kendi tam Worker adresiniz:
BASE_URL = "https://fragrant-hat-ae48.raceanaliz.workers.dev"

# Worker'ınızdaki mevcut uç noktalar (endpoints)
endpoint = st.selectbox(
    "Çalıştırılacak API Uç Noktasını Seçin:",
    [
        "/api/health",
        "/api/tjk/data",
        "/api/tjk/analyze",
        "/api/tjk/horse",
        "/api/tjk/workouts",
        "/api/tjk/horsedata",
        "/api/tjk/raw"
    ]
)

# Eğer API tarih veya şehir parametresi istiyorsa buradan ekleyebilirsiniz
ek_parametre = st.text_input("Ek Parametre (İsteğe bağlı, örn: ?date=2026-12-17&city=Izmir)", "")

if st.button("Veriyi Getir"):
    tam_adres = f"{BASE_URL}{endpoint}{ek_parametre}"
    st.info(f"İstek gönderiliyor: `{tam_adres}`")
    
    try:
        response = requests.get(tam_adres, timeout=20)
        data = response.json()
        
        if data.get("ok") is False:
            st.warning(f"API Uyarısı: {data.get('error')}")
            st.json(data)
        else:
            st.success("Veri başarıyla alındı!")
            st.json(data)
            
    except Exception as e:
        st.error(f"Bağlantı hatası: {e}")
