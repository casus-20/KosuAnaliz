import json
from datetime import date
from urllib.parse import urljoin

import requests
import streamlit as st

st.set_page_config(page_title="Koşu Analiz", page_icon="🏇", layout="wide")

DEFAULT_WORKER_URL = "https://fragrant-hat-ae48.raceanaliz.workers.dev"
TIMEOUT = 45


def api_get(base_url: str, path: str, params=None):
    url = base_url.rstrip("/") + path
    response = requests.get(url, params=params or {}, timeout=TIMEOUT)
    response.raise_for_status()
    try:
        return response.json()
    except ValueError as exc:
        raise RuntimeError(f"API JSON yerine farklı içerik döndürdü: {response.text[:300]}") from exc


def show_table(rows, key):
    if rows:
        st.dataframe(rows, use_container_width=True, hide_index=True, key=key)
    else:
        st.info("Bu bölüm için veri bulunamadı.")


st.title("🏇 Koşu Analiz")
st.caption("TJK verileri mevcut Cloudflare Worker üzerinden alınır. Bu Streamlit arayüzü Worker kodunu değiştirmez.")

with st.sidebar:
    st.header("Bağlantı")
    worker_url = st.text_input("Cloudflare Worker adresi", value=DEFAULT_WORKER_URL).strip().rstrip("/")
    selected_date = st.date_input("Yarış tarihi", value=date.today(), format="DD/MM/YYYY")
    st.caption("Worker adresi /api/health ve /api/tjk/... uç noktalarını sağlamalıdır.")
    check_button = st.button("Bağlantıyı kontrol et", use_container_width=True)

if not worker_url.startswith(("https://", "http://")):
    st.error("Geçerli bir Worker adresi girin (https:// ile başlamalı).")
    st.stop()

if check_button:
    try:
        health = api_get(worker_url, "/api/health")
        if health.get("ok"):
            st.sidebar.success(f"Worker bağlantısı başarılı · {health.get('version', 'sürüm bilgisi yok')}")
        else:
            st.sidebar.warning(f"Worker yanıt verdi ancak sağlık kontrolü başarısız: {health}")
    except Exception as exc:
        st.sidebar.error(f"Bağlantı kurulamadı: {exc}")

left, right = st.columns([1, 1])
with left:
    load_cities = st.button("Hipodromları getir", type="primary", use_container_width=True)
with right:
    st.write(f"Seçilen tarih: **{selected_date.strftime('%d/%m/%Y')}**")

if "cities_payload" not in st.session_state:
    st.session_state.cities_payload = None
if "race_payload" not in st.session_state:
    st.session_state.race_payload = None

iso_date = selected_date.isoformat()

if load_cities:
    try:
        with st.spinner("TJK hipodrom listesi kontrol ediliyor..."):
            payload = api_get(worker_url, "/api/tjk/cities", {"date": iso_date})
        st.session_state.cities_payload = payload
        st.session_state.race_payload = None
    except requests.HTTPError as exc:
        st.error(f"Hipodrom isteği başarısız: {exc}")
    except Exception as exc:
        st.error(f"Hipodrom verisi alınamadı: {exc}")

cities_payload = st.session_state.cities_payload
if cities_payload:
    checked = cities_payload.get("checked", [])
    cities = cities_payload.get("cities", [])
    if cities:
        st.success(f"{len(cities)} hipodromda yarış programı bulundu.")
    else:
        rate_limited = any(int(x.get("status") or 0) == 429 for x in checked)
        if rate_limited:
            st.error("TJK HTTP 429 döndürdü. Bu bir Streamlit arayüz hatası değil; TJK veri isteğini sınırlandırdı. Tekrar tekrar yenilemeyin.")
        else:
            st.warning("Bu tarih için hipodrom listesi alınamadı veya yarış programı bulunamadı.")

    if checked:
        with st.expander("Hipodrom kontrol ayrıntıları"):
            show_table([
                {
                    "Hipodrom": item.get("name", ""),
                    "Yarış": item.get("raceCount", 0),
                    "At": item.get("horseCount", 0),
                    "HTTP": item.get("status", ""),
                    "Kaynak": item.get("sourceUrl", ""),
                    "Hata": item.get("error", ""),
                }
                for item in checked
            ], "checked_cities")

    available_names = [x.get("name") for x in cities if x.get("name")]
    all_checked_names = [x.get("name") for x in checked if x.get("name")]
    city_options = available_names or all_checked_names
    if city_options:
        default_city = city_options[0]
        city = st.selectbox("Hipodrom seç", city_options, index=0)
        if st.button("Seçilen hipodromun yarış programını getir", use_container_width=True):
            try:
                with st.spinner(f"{city} yarış programı alınıyor..."):
                    race_payload = api_get(worker_url, "/api/tjk/data", {"date": iso_date, "city": city})
                st.session_state.race_payload = race_payload
            except Exception as exc:
                st.error(f"Yarış programı alınamadı: {exc}")

race_payload = st.session_state.race_payload
if race_payload:
    status = race_payload.get("status")
    if status == 429:
        st.error("TJK HTTP 429 döndürdü. İstekleri durdurun; bekleme süresince yeniden denemeyin.")
    elif race_payload.get("raceCount", 0) == 0:
        st.warning(f"Yarış bulunamadı. HTTP durumu: {status}")
    else:
        races = race_payload.get("races", [])
        st.success(f"{race_payload.get('city')} · {race_payload.get('raceCount')} koşu · {race_payload.get('horseCount')} at")
        race_labels = []
        for i, race in enumerate(races):
            meta = race.get("meta") or {}
            race_name = race.get("name") or meta.get("raceName") or f"{i + 1}. Koşu"
            race_labels.append(f"{race.get('no', i + 1)}. Koşu · {race.get('time', '')} · {race_name}".strip(" ·"))
        chosen_label = st.selectbox("Koşu seç", race_labels)
        race_index = race_labels.index(chosen_label)
        chosen_race = races[race_index]
        horses = chosen_race.get("horses", [])
        st.subheader(chosen_label)
        meta = chosen_race.get("meta") or {}
        st.caption(f"Mesafe: {meta.get('distance') or '—'} · Pist: {meta.get('surface') or '—'}")
        show_table([
            {
                "No": h.get("no", ""), "At": h.get("name", ""), "Yaş": h.get("age", ""),
                "Orijin": h.get("origin", ""), "Kilo": h.get("weight", ""), "Jokey": h.get("jockey", ""),
                "Antrenör": h.get("trainer", ""), "HP": h.get("hp", ""), "Son 6": h.get("last6", ""),
                "AGF": h.get("agf", ""), "At ID": h.get("atId", "")
            }
            for h in horses
        ], "race_horses")

        horse_choices = [h for h in horses if h.get("atId") and h.get("name")]
        if horse_choices:
            selected_horse = st.selectbox("Geçmiş koşu ve galop bilgisi", horse_choices,
                format_func=lambda h: f"{h.get('no', '')}. {h.get('name', '')}")
            if st.button("Atın geçmiş koşu ve galop verisini getir", use_container_width=True):
                try:
                    with st.spinner(f"{selected_horse['name']} verileri alınıyor..."):
                        horse_data = api_get(worker_url, "/api/tjk/horsedata", {
                            "atId": selected_horse["atId"],
                            "horse": selected_horse["name"],
                            "origin": selected_horse.get("origin", ""),
                        })
                    st.session_state["horse_data"] = horse_data
                except Exception as exc:
                    st.error(f"At verisi alınamadı: {exc}")

        horse_data = st.session_state.get("horse_data")
        if horse_data:
            st.subheader(f"{horse_data.get('horse', 'At')} · Geçmiş ve galop")
            hist = horse_data.get("history", [])
            workouts = horse_data.get("workouts", [])
            tab1, tab2, tab3 = st.tabs([f"Geçmiş koşular ({len(hist)})", f"Galoplar ({len(workouts)})", "İstek ayrıntıları"])
            with tab1:
                show_table(hist, "horse_history")
            with tab2:
                show_table(workouts, "horse_workouts")
            with tab3:
                st.json({
                    "historyStatus": horse_data.get("historyStatus"),
                    "workoutStatus": horse_data.get("workoutStatus"),
                    "historySource": horse_data.get("historySource"),
                    "workoutSource": horse_data.get("workoutSource"),
                    "errors": horse_data.get("errors", {}),
                })

st.divider()
st.caption("Not: Bu arayüz Worker'ın sunduğu verileri gösterir. Worker'da bulunmayan analiz/puanlama işlevi burada uydurulmaz.")
