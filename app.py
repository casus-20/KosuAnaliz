import streamlit as st
import requests

st.title("Koşu Analiz - Worker Bağlantı Testi")

WORKER_URL = "https://workers.dev"

if st.button("Worker'ı Test Et"):
    try:
        response = requests.get(WORKER_URL, timeout=15)
        st.success(f"Bağlantı Başarılı! Durum Kodu: {response.status_code}")
        st.text_area("Gelen Veri:", response.text[:2000], height=300)
    except Exception as e:
        st.error(f"Hata oluştu: {e}")
