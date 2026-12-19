# RouteGuard

키 입력 없이 OSRM 도로 경로, Open-Meteo 기상 모델, 공공 사고 다발지역 자료를 표시하는 모바일 우선 Streamlit 시연 앱입니다.

## Windows 실행

    cd F:\RouteGuard
    py -m pip install -r requirements.txt
    py -m streamlit run app.py

위치 설정 → 경로 선택 → 안전 브리핑 순서로 진행합니다. 주소 검색과 지도 핀 지정이 가능합니다.

## 자료

public_accidents.csv는 공공데이터포털 전국교통사고다발지역표준데이터 공개 표에서 추출한 자료입니다.
출처 https://www.data.go.kr/data/15029185/standard.do
보행 등 다발지점은 2024년 499개 지점입니다. 모든 사고를 포함하지 않으며 유형 간 중복이 있을 수 있습니다.

한국도로공사 고속도로 사고 자료는 2023년 1,466건, 2024년 1,573건, 2025년 1,419건입니다. 원본은 highway_source.csv입니다. 일반도로 전체 사고 자료는 포함하지 않습니다.
출처 https://www.data.go.kr/data/15164206/fileData.do
severity는 사망 5, 중상 3, 그 외 1로 변환한 시연용 값입니다. 위험 점수는 검증된 사고 확률이 아닙니다.

공개 표를 다시 가져오려면 py -B build_public_data.py 를 실행합니다.
사용자 CSV는 선택 설정에서 교체할 수 있습니다. 필수 열은 lat, lon이며 선택 열은 name, year, count, severity, category입니다.

## 제한

기상은 경로 중간 지점의 Open-Meteo 모델 추정값이며 관측소 실측이나 도로 결빙 정보가 아닙니다.
실시간 교통정보는 반영하지 않습니다. 공개 OSRM 및 Nominatim은 소규모 비상업 사용에 제한됩니다.
Open-Meteo 무료 서비스는 비상업 용도에 한정됩니다. 운영 시 각 서비스의 이용 조건을 확인하세요.
주소 검색 및 경로 조회에는 인터넷 연결이 필요합니다.

## 테스트

    py -B -m unittest test_core

출처 및 이용 조건
- https://www.openstreetmap.org/copyright
- https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server
- https://operations.osmfoundation.org/policies/nominatim/
- https://open-meteo.com/en/terms

## 사고 색상과 주의 안내

보행 등 499개 다발지점과 고속도로 사고 4,458건을 표시합니다. 모든 도로를 포함하지 않습니다.
빨강은 사망 기록, 주황은 고속도로 부상 또는 보행 등 다발지점의 중상 기록, 노랑은 기타 사고 기록을 표시합니다.
사용자 CSV에 사망·중상 열이 없으면 입력한 severity 값으로 색을 구분합니다.
주의 문구는 사고 유형과 기상 모델에 따른 일반적인 안내이며 개별 사고 원인에 대한 판정은 아닙니다.
