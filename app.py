import csv
from pathlib import Path
import io
import json
import os
import threading
import time

import folium
import requests
import streamlit as st
import streamlit.components.v1 as components
from streamlit_folium import st_folium

from routeguard_core import parse_osrm, evaluate_route, valid_coord, risk_style, caution_messages, weather_cautions

st.set_page_config(page_title="RouteGuard", page_icon="🛡️", layout="wide")

OSRM = os.environ.get("ROUTEGUARD_OSRM_URL", "https://router.project-osrm.org").rstrip("/")
NOMINATIM = os.environ.get("ROUTEGUARD_GEOCODER_URL", "https://nominatim.openstreetmap.org").rstrip("/")
WEATHER = "https://api.open-meteo.com/v1/forecast"
HEADERS = {"User-Agent": "RouteGuard-Personal-Demo/1.0"}

@st.cache_resource
def geocode_lock():
    return threading.Lock(), [0.0]

@st.cache_data(ttl=86400, max_entries=300, show_spinner=False)
def geocode(query):
    lock, last = geocode_lock()
    with lock:
        time.sleep(max(0, 1.1 - (time.monotonic()-last[0])))
        try:
            response = requests.get(NOMINATIM + "/search",
                params={"q": query, "format": "jsonv2", "limit": 5,
                        "countrycodes": "kr", "accept-language": "ko"},
                headers=HEADERS, timeout=15)
            response.raise_for_status()
            return [{"name": r["display_name"], "lat": float(r["lat"]),
                     "lon": float(r["lon"])} for r in response.json()]
        finally:
            last[0] = time.monotonic()

@st.cache_data(ttl=120, max_entries=100, show_spinner=False)
def get_routes(a, b):
    coords = f"{a[1]},{a[0]};{b[1]},{b[0]}"
    response = requests.get(f"{OSRM}/route/v1/driving/{coords}",
        params={"overview": "full", "geometries": "geojson",
                "alternatives": "true", "steps": "false"},
        headers=HEADERS, timeout=25)
    response.raise_for_status()
    return parse_osrm(response.json())

@st.cache_data(ttl=600, max_entries=200, show_spinner=False)
def get_weather(lat, lon):
    response = requests.get(WEATHER, params={
        "latitude": lat, "longitude": lon,
        "current": "temperature_2m,precipitation,snowfall,weather_code,wind_speed_10m",
        "timezone": "Asia/Seoul"}, timeout=15)
    response.raise_for_status()
    return response.json()["current"]

def load_accidents(upload):
    if not upload:
        return []
    text = upload.getvalue().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text)
    )
    if not {"lat", "lon"}.issubset(reader.fieldnames or []):
        raise ValueError("CSV에 lat, lon 열이 필요합니다.")
    result = []
    for row in reader:
        if len(result) >= 3000:
            raise ValueError("CSV는 최대 3,000행까지 지원합니다.")
        lat, lon = float(row["lat"]), float(row["lon"])
        if not valid_coord(lat, lon):
            raise ValueError("CSV 좌표가 올바르지 않습니다.")
        count = int(row.get("count") or 1)
        severity = int(row.get("severity") or 1)
        if count < 1 or not 1 <= severity <= 5:
            raise ValueError("count는 1 이상, severity는 1~5여야 합니다.")
        result.append({"lat": lat, "lon": lon, "count": count,
            "severity": severity, "name": row.get("name") or "사고 지점",
            "year": row.get("year") or "", "category": row.get("category") or "",
            "deaths": int(row["deaths"]) if row.get("deaths", "").strip() else None,
            "serious": int(row["serious"]) if row.get("serious", "").strip() else None})
    return result

# Mobile-first screen flow
st.markdown("""
<style>
.stApp {background:#f3f6fa;color:#17243a}
[data-testid="stHeader"] {background:transparent;height:2.2rem}
[data-testid="stMainBlockContainer"] {max-width:900px;padding-top:2rem;padding-bottom:3rem}
.rg-hero {background:linear-gradient(125deg,#10283f,#165e72);color:white;
 padding:24px;border-radius:22px;margin-bottom:18px}
.rg-hero h1 {font-size:2rem;margin:0;color:white}
.rg-hero p {margin:7px 0 0;color:#c4e5eb;font-size:.92rem}
.rg-steps {display:flex;gap:6px;margin:0 0 20px}
.rg-step {flex:1;border-radius:12px;background:#e3eaf2;padding:10px 4px;
 text-align:center;color:#536579;font-size:.8rem;font-weight:600}
.rg-current {background:#087e8b;color:white}
.rg-done {background:#ccebe5;color:#136858}
[data-testid="stForm"], [data-testid="stExpander"] {background:white;border:1px solid #dce4ed;border-radius:16px}
[data-testid="stMetric"] {background:white;border:1px solid #dce4ed;border-radius:14px;padding:12px}
.stButton button, .stFormSubmitButton button {min-height:44px;border-radius:12px;font-weight:600}
.stButton button[kind="primary"], .stFormSubmitButton button[kind="primary"] {background:#087e8b;border-color:#087e8b}
@media(max-width:600px) {
 [data-testid="stMainBlockContainer"] {padding:1.1rem .9rem 2rem}
 .rg-hero {padding:18px;border-radius:18px}
 .rg-hero h1 {font-size:1.6rem}
 .rg-step {font-size:.72rem}
}
</style>
<div class="rg-hero"><h1>🛡️ RouteGuard</h1><p>도로 경로 · 기상 · 사고 지점 브리핑</p></div>
""", unsafe_allow_html=True)

defaults = {
    "origin": {"name": "서울시청", "lat": 37.5663, "lon": 126.9779},
    "dest": {"name": "광화문광장", "lat": 37.5729, "lon": 126.9769},
    "candidates_origin": [], "candidates_dest": [], "brief": None,
    "screen": 1, "accidents": [], "accident_source": "미제공", "radius": 300,
    "route_choice": 0,
}
for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

def bundled_accidents():
    return json.loads((Path(__file__).parent / "docs" / "accidents.json").read_text(encoding="utf-8"))

if "public_loaded" not in st.session_state:
    try:
        public_file = Path(__file__).with_name("public_accidents.csv")
        records = bundled_accidents()
        if not records:
            raise ValueError("empty")
        st.session_state.accidents = records
        years = sorted({r["year"] for r in records if r["year"]})
        st.session_state.accident_source = f"공공데이터 {', '.join(years)}년 · {len(records)}개 지점"
    except (OSError, ValueError, UnicodeError, csv.Error):
        st.session_state.accident_source = "내장 자료를 읽지 못함"
    st.session_state.public_loaded = True

screen = st.session_state.screen
steps = ["위치 설정", "경로 선택", "안전 브리핑"]
st.markdown('<div class="rg-steps">' + "".join(
    f'<div class="rg-step {"rg-current" if i == screen else "rg-done" if i < screen else ""}">{i} · {name}</div>'
    for i, name in enumerate(steps, 1)) + '</div>', unsafe_allow_html=True)

def go(screen_number):
    st.session_state.screen = screen_number
    st.rerun()

def set_place(key, place):
    st.session_state[key] = place
    st.session_state["candidates_" + key] = []
    st.session_state.brief = None

if screen == 1:
    st.subheader("출발지와 목적지")
    st.caption("주소나 장소를 검색하고 후보를 선택하세요. 지도에서 직접 지정할 수도 있습니다.")
    for key, label in [("origin", "출발지"), ("dest", "목적지")]:
        with st.form("find_" + key):
            query = st.text_input(label + " 주소·장소", placeholder="예: 서울시청")
            submit = st.form_submit_button(label + " 검색", use_container_width=True)
        if submit:
            st.session_state["candidates_" + key] = []
            if query.strip():
                try:
                    with st.spinner("주소 검색 중..."):
                        st.session_state["candidates_" + key] = geocode(query.strip())
                    if not st.session_state["candidates_" + key]:
                        st.info("검색 결과가 없습니다. 도로명 주소나 지도 핀을 이용하세요.")
                except (requests.RequestException, ValueError, KeyError):
                    st.warning("주소 검색에 연결하지 못했습니다. 지도 핀으로 지정할 수 있습니다.")
            else:
                st.info("검색어를 입력하세요.")
        candidates = st.session_state["candidates_" + key]
        if candidates:
            choice = st.selectbox(label + " 검색 후보", range(len(candidates)),
                format_func=lambda i: candidates[i]["name"], key="candidate_" + key)
            if st.button(label + " 후보 선택", key="use_" + key, use_container_width=True):
                set_place(key, candidates[choice])
                st.rerun()
        st.success(f"{label} · {st.session_state[key]['name']}")

    with st.expander("🗺️ 지도에서 위치 찍기"):
        target = st.radio("지정 대상", ["origin", "dest"], horizontal=True,
                          format_func=lambda x: "출발지" if x == "origin" else "목적지")
        selected_place = st.session_state[target]
        st.caption("확대 후 지도를 눌러 위치를 확인하세요. 좌표를 직접 조정할 수도 있습니다.")
        m = folium.Map(location=[selected_place["lat"], selected_place["lon"]], zoom_start=16)
        click = st_folium(m, height=320, key="location_map_" + target,
                          returned_objects=["last_clicked"])
        if click and click.get("last_clicked"):
            point = click["last_clicked"]
            st.caption(f"선택 좌표 {point['lat']:.6f}, {point['lng']:.6f}")
            if st.button("찍은 위치 적용", use_container_width=True):
                set_place(target, {"name": "지도 지정 위치", "lat": point["lat"], "lon": point["lng"]})
                st.rerun()
        with st.form("manual_coordinates"):
            lat = st.number_input("위도", -90.0, 90.0, 37.5663, format="%.6f")
            lon = st.number_input("경도", -180.0, 180.0, 126.9779, format="%.6f")
            manual = st.form_submit_button("좌표 적용")
        if manual and valid_coord(lat, lon):
            set_place(target, {"name": "좌표 지정 위치", "lat": lat, "lon": lon})
            st.rerun()

    st.caption("기상 · Open-Meteo 모델 자동 조회")
    st.caption("사고 · " + st.session_state.accident_source)
    with st.expander("데이터 안내 및 선택 설정"):
        st.write("사고 자료는 공공데이터 포털 공개 표의 과거 다발지역입니다. 전국 전체 사고나 실시간 사고 신고를 의미하지 않습니다.")
        st.markdown("[공개 자료 출처](https://www.data.go.kr/data/15029185/standard.do)")
        st.caption("기상청·TAAS 공식 API는 사용하지 않습니다. 기상은 경로 조회 시 받아옵니다.")
        upload = st.file_uploader("선택 사항 · 사고 CSV 교체", type=["csv"])
        if st.button("CSV 적용"):
            if upload is None:
                st.warning("CSV 파일을 선택하세요.")
            else:
                try:
                    data = load_accidents(upload)
                    if not data:
                        raise ValueError("empty")
                    st.session_state.accidents = data
                    st.session_state.accident_source = f"사용자 CSV · {len(data)}개 지점"
                    st.success("사고 자료를 적용했습니다.")
                except (ValueError, UnicodeError, csv.Error):
                    st.error("CSV의 lat, lon, count, severity 열을 확인하세요.")
        if st.button("기본 공공데이터 복원"):
            try:
                data = bundled_accidents()
                st.session_state.accidents = data
                years = sorted({r["year"] for r in data if r["year"]})
                st.session_state.accident_source = f"공공데이터 {', '.join(years)}년 · {len(data)}개 지점"
                st.rerun()
            except (OSError, ValueError, UnicodeError, csv.Error):
                st.error("내장 자료를 읽지 못했습니다.")
        st.session_state.radius = st.slider("평가 반경(m)", 100, 1000, st.session_state.radius, 100)
        st.caption("위험 점수는 사망·중상 여부에 따른 예시 가중치와 사고 건수를 사용합니다.")
 
    if st.button("경로 조회하기 →", type="primary", use_container_width=True):
        a, b = st.session_state.origin, st.session_state.dest
        if a["lat"] == b["lat"] and a["lon"] == b["lon"]:
            st.error("출발지와 목적지를 다르게 지정하세요.")
        else:
            try:
                with st.spinner("도로 경로와 기상 정보 조회 중..."):
                    routes = get_routes((a["lat"], a["lon"]), (b["lat"], b["lon"]))
                    weather, error = None, False
                    try:
                        mid = routes[0]["points"][len(routes[0]["points"])//2]
                        weather = get_weather(round(mid[0], 3), round(mid[1], 3))
                    except (requests.RequestException, ValueError, KeyError):
                        error = True
                    st.session_state.brief = {"routes":routes,"weather":weather,"weather_error":error}
                    st.session_state.route_choice = 0
                go(2)
            except (requests.RequestException, ValueError, KeyError, TypeError):
                st.error("도로 경로를 조회하지 못했습니다. 위치를 확인하고 다시 시도하세요.")

elif screen in (2, 3) and st.session_state.brief:
    brief = st.session_state.brief
    weather = brief["weather"]
    accidents = st.session_state.accidents
    evaluated = []
    for route in brief["routes"]:
        score, nearby = evaluate_route(route["points"], accidents, weather, st.session_state.radius)
        evaluated.append((route, score, nearby))
    if screen == 2:
        st.subheader("경로 선택")
        st.caption("OSRM이 반환한 경로를 비교하세요. 예상 시간에 실시간 교통은 반영되지 않습니다.")
        if brief["weather_error"]:
            st.warning("기상 정보를 가져오지 못했습니다.")
        elif weather:
            st.success(f"기상 모델 조회 완료 · {weather.get('temperature_2m', '—')}°C")
        if not accidents:
            st.info("사고 자료 미제공 · 위험 점수 비교를 생략합니다.")
        choice = st.radio("표시할 경로", range(len(evaluated)), index=st.session_state.route_choice,
            format_func=lambda i: f"경로 {i+1} · {evaluated[i][0]['distance_m']/1000:.1f} km · {evaluated[i][0]['duration_s']/60:.0f}분")
        st.session_state.route_choice = choice
        if accidents:
            st.caption(f"선택 경로의 예시 위험 점수 {evaluated[choice][1]:.1f}")
        route = evaluated[choice][0]
        m = folium.Map(location=route["points"][0], zoom_start=12)
        folium.PolyLine(route["points"], color="#087e8b", weight=6).add_to(m)
        m.fit_bounds(route["points"])
        st_folium(m, height=300, use_container_width=True, returned_objects=[], key="choice_map")
        if st.button("← 위치 수정", use_container_width=True):
            go(1)
        if st.button("안전 브리핑 보기 →", type="primary", use_container_width=True):
            go(3)
    else:
        st.subheader("안전 브리핑")
        route, score, nearby = evaluated[st.session_state.route_choice]
        if weather:
            st.info(f"🌦️ 경로 중간 기상 모델 · {weather.get('time','')} · "
                    f"{weather.get('temperature_2m','—')}°C · 강수 {weather.get('precipitation','—')} mm")
        else:
            st.warning("기상 정보 없음 · 기상 가중치 미적용")
        c1,c2,c3 = st.columns(3)
        c1.metric("거리", f"{route['distance_m']/1000:.1f} km")
        c2.metric("예상 시간", f"{route['duration_s']/60:.0f}분")
        c3.metric("사고 지점", len(nearby) if accidents else "자료 없음")
        st.caption("사고 자료 · " + st.session_state.accident_source)
        if not accidents:
            st.warning("사고 자료가 없어 사고 위험을 평가할 수 없습니다.")
        elif not nearby:
            st.info("경로 주변에 내장 자료의 지점이 없습니다. 사고가 없었다는 뜻은 아닙니다.")
        m = folium.Map(location=route["points"][0], zoom_start=12)
        folium.PolyLine(route["points"], color="#087e8b", weight=6).add_to(m)
        for a in nearby:
            color, level = risk_style(a)
            folium.CircleMarker([a["lat"], a["lon"]], radius=8, color=color,
                fill=True, fill_color=color, fill_opacity=0.8,
                tooltip=f"{level} · {a['distance_m']}m").add_to(m)
        m.fit_bounds(route["points"])
        st_folium(m, height=360, use_container_width=True, returned_objects=[], key="brief_map")
        st.caption("색상은 과거 사고 피해 기록 기준입니다. 현재 사고 발생 여부를 뜻하지 않습니다.")
        st.markdown('<span style="color:#dc2626">● 사망 기록</span>　'
                    '<span style="color:#ea580c">● 부상·중상 기록</span>　'
                    '<span style="color:#ca8a04">● 기타 기록</span>', unsafe_allow_html=True)
        weather_notes = weather_cautions(weather)
        if weather_notes:
            st.warning("기상에 따른 주의")
            for note in weather_notes:
                st.write("• " + note)
        if nearby:
            st.subheader("경로 주변 사고 지점")
            for a in nearby[:20]:
                with st.container(border=True):
                    st.write(a["name"])
                    category = a.get("category") or "유형 미기재"
                    st.caption(f"{a.get('year') or '연도 미기재'} · {a.get('source', '')} · {category} · "
                               f"{a['count']}건 · 경로에서 약 {a['distance_m']}m")
                    color, level = risk_style(a)
                    st.markdown(f'<span style="color:{color}">● {level}</span>', unsafe_allow_html=True)
                    for note in caution_messages(a, weather):
                        st.write("주의 · " + note)
                    st.caption("사고 유형에 따른 일반적인 주의 안내입니다.")
            if len(nearby) > 20:
                st.caption(f"전체 {len(nearby)}개 중 상위 20개를 표시합니다.")
        text = (f"선택 경로는 {route['distance_m']/1000:.1f}킬로미터, "
                f"예상 시간은 {route['duration_s']/60:.0f}분입니다. "
                + (f"주변 사고 지점은 {len(nearby)}곳입니다. " if accidents else "사고 자료는 없습니다. ")
                + "실제 도로 상황을 확인하세요.")
        if nearby:
            text += " " + caution_messages(nearby[0], weather)[0]
        if weather_cautions(weather):
            text += " " + weather_cautions(weather)[0]
        st.write(text)
        speech_json = json.dumps(text, ensure_ascii=True).replace("<", "\\u003c")
        components.html("<button id='s'>🔊 음성 안내</button><script>"
            "document.getElementById('s').onclick=()=>{if(!('speechSynthesis' in window))return;"
            "const u=new SpeechSynthesisUtterance(" + speech_json + ");u.lang='ko-KR';"
            "speechSynthesis.cancel();speechSynthesis.speak(u);};</script>", height=45)
        st.caption("점수는 예시 계산이며 실제 사고 확률을 뜻하지 않습니다. 유형별 자료는 중복될 수 있습니다.")
        if st.button("← 경로 선택으로", use_container_width=True):
            go(2)
        if st.button("처음부터 다시", use_container_width=True):
            go(1)
else:
    if st.button("위치 설정으로"):
        go(1)

st.divider()
st.caption("© OpenStreetMap contributors · Open-Meteo (CC BY 4.0) · OSRM")
st.markdown("[지도 출처](https://www.openstreetmap.org/copyright) · [기상 출처](https://open-meteo.com/) · [경로 출처](https://project-osrm.org/)")
