"""RouteGuard route and risk calculations. No network access."""
import math


def distance_m(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2-lat1)/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2
    return 6371000 * 2 * math.asin(min(1, math.sqrt(h)))


def distance_to_route_m(point, route):
    """Local projection onto each segment, suitable for nearby risk points."""
    if not route:
        return float("inf")
    if len(route) == 1:
        return distance_m(point, route[0])
    lat, lon = point
    scale = math.cos(math.radians(lat))
    best = float("inf")
    for a, b in zip(route, route[1:]):
        ax, ay = (a[1]-lon)*scale*111320, (a[0]-lat)*111320
        bx, by = (b[1]-lon)*scale*111320, (b[0]-lat)*111320
        dx, dy = bx-ax, by-ay
        denom = dx*dx + dy*dy
        t = max(0, min(1, -(ax*dx+ay*dy)/denom)) if denom else 0
        best = min(best, math.hypot(ax+t*dx, ay+t*dy))
    return best


def parse_osrm(payload):
    if payload.get("code") != "Ok":
        raise ValueError("도로 경로를 찾지 못했습니다.")
    routes = []
    for item in payload.get("routes", []):
        points = item.get("geometry", {}).get("coordinates", [])
        if len(points) < 2:
            continue
        routes.append({
            "points": [[float(p[1]), float(p[0])] for p in points],
            "distance_m": float(item["distance"]),
            "duration_s": float(item["duration"]),
        })
    if not routes:
        raise ValueError("경로 좌표가 없습니다.")
    return routes


def weather_factor(weather):
    """Illustrative heuristic, not a validated accident probability."""
    if not weather:
        return 1.0
    factor = 1.0
    if (weather.get("precipitation") or 0) > 0:
        factor += 0.25
    if (weather.get("snowfall") or 0) > 0:
        factor += 0.5
    if weather.get("temperature_2m") is not None and weather["temperature_2m"] <= 0:
        factor += 0.2
    return factor


def evaluate_route(points, accidents, weather, radius=300):
    nearby = []
    factor = weather_factor(weather)
    lat_min = min(p[0] for p in points) - radius / 110000
    lat_max = max(p[0] for p in points) + radius / 110000
    lon_pad = radius / (110000 * max(0.1, math.cos(math.radians(max(abs(lat_min), abs(lat_max))))))
    lon_min = min(p[1] for p in points) - lon_pad
    lon_max = max(p[1] for p in points) + lon_pad
    for accident in accidents:
        if not (lat_min <= accident["lat"] <= lat_max and lon_min <= accident["lon"] <= lon_max):
            continue
        d = distance_to_route_m((accident["lat"], accident["lon"]), points)
        if d <= radius:
            score = max(1, accident.get("count", 1)) * accident.get("severity", 1) * factor
            nearby.append({**accident, "distance_m": round(d), "score": round(score, 2)})
    nearby.sort(key=lambda a: a["score"], reverse=True)
    return sum(a["score"] for a in nearby), nearby


def valid_coord(lat, lon):
    return math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90 and -180 <= lon <= 180

def risk_style(accident):
    """Colors describe historical harm, not a live risk probability."""
    deaths = accident.get("deaths")
    serious = accident.get("serious")
    if accident.get("source") == "고속도로 사고":
        if deaths:
            return "#dc2626", "사망 기록"
        if accident.get("injuries", 0):
            return "#ea580c", "부상 기록"
        return "#ca8a04", "기타 사고 기록"
    if deaths is not None and serious is not None:
        if deaths > 0:
            return "#dc2626", "사망 기록"
        if serious > 0:
            return "#ea580c", "중상 기록"
        return "#ca8a04", "기타 사고 기록"
    severity = accident.get("severity", 1)
    if severity >= 5:
        return "#dc2626", "입력 심각도 높음"
    if severity >= 3:
        return "#ea580c", "입력 심각도 중간"
    return "#ca8a04", "입력 심각도 낮음"


def caution_messages(accident, weather=None):
    category = accident.get("category", "")
    if accident.get("source") == "고속도로 사고":
        if "졸음" in category:
            return ["졸음이 오면 휴게소나 졸음쉼터에서 쉬세요."]
        if "과속" in category:
            return ["제한속도를 지키고 앞차와 충분한 거리를 두세요."]
        if "주시" in category:
            return ["전방을 주시하고 주변 차량의 움직임을 살피세요."]
        if "안전거리" in category:
            return ["앞차와 충분한 안전거리를 유지하세요."]
        return ["차로 변경 전 주변을 확인하고 급제동을 피하세요."]
    if "어린이" in category:
        messages = ["어린이의 갑작스러운 횡단에 주의하고 횡단보도 앞에서 속도를 줄이세요."]
    elif "노인" in category:
        messages = ["보행자의 횡단 시간이 길어질 수 있습니다. 횡단보도 주변을 살피세요."]
    elif "자전거" in category:
        messages = ["자전거의 진로와 사각지대를 확인하고 충분한 간격을 두세요."]
    elif "보행" in category:
        messages = ["보행자와 횡단보도 주변을 살피고 속도를 줄이세요."]
    else:
        messages = ["교차로와 도로 주변을 살피고 앞차와 안전거리를 유지하세요."]
    return messages


def weather_cautions(weather):
    if not weather:
        return []
    messages = []
    if (weather.get("precipitation") or 0) > 0:
        messages.append("강수가 예상됩니다. 젖은 노면과 늘어나는 제동거리에 주의하세요.")
    if (weather.get("snowfall") or 0) > 0:
        messages.append("눈이 예상됩니다. 감속하고 급제동을 피하세요.")
    temp = weather.get("temperature_2m")
    if temp is not None and temp <= 0:
        messages.append("기온이 낮아 결빙 가능성이 있습니다. 실제 노면 상태를 확인하세요.")
    return messages
