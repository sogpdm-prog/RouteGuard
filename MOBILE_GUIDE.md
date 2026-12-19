# 갤럭시 설치와 Google Play 준비

## 홈 화면 설치

이 저장소의 docs 폴더는 독립 웹 앱입니다. GitHub Pages에서 HTTPS로 배포하면 갤럭시 Chrome으로 열 수 있습니다.

1. 저장소에 프로젝트 파일을 올립니다.
2. GitHub 저장소 Settings → Pages에서 배포 브랜치를 main, 폴더를 /docs로 선택합니다.
3. Pages가 표시하는 주소를 갤럭시 Chrome에서 엽니다.
4. Chrome 메뉴에서 설치 또는 홈 화면 추가를 선택합니다.

Pages 공개 여부와 요금제 조건을 먼저 확인하세요. PC의 localhost 주소는 휴대폰에서 열리지 않습니다.

## Android 빌드

GitHub Actions의 Android build 워크플로가 main 브랜치의 Android 및 docs 변경 또는 수동 실행으로 빌드합니다.
Actions 실행 결과의 routeguard-android 아티팩트에 디버그 APK와 서명되지 않은 release AAB가 생성됩니다.
APK는 기기 시험용입니다. Play 업로드에는 배포용으로 서명된 AAB가 필요합니다.

프로젝트는 Android API 36, JDK 17, Gradle 8.11.1을 대상으로 구성했습니다.
현재 PC에는 Android SDK가 없어 실제 Android 빌드와 기기 실행은 아직 검증하지 못했습니다.

## Play 배포 전

- Play Console 개발자 계정과 등록 절차가 필요합니다.
- 앱 ID com.routeguard.mobile은 예시입니다. 등록 전에 고유한 ID를 확정하세요.
- 앱 아이콘, 스크린샷, 설명, 개인정보처리방침, 데이터 보안 및 콘텐츠 등급 정보를 준비하세요.
- 배포용 AAB를 빌드하고 실제 기기에서 검증해야 합니다.
- 공개 OSRM과 Nominatim 서버는 소규모 시연 용도입니다. 대규모 배포 전에는 운영 가능한 서비스나 자체 인프라가 필요합니다.
- Open-Meteo 무료 API는 비상업 용도에 한정됩니다. 배포 목적에 맞는 이용 조건을 확인하세요.

## 외부 데이터

주소 검색은 Nominatim에 검색어를 보냅니다. 경로 조회는 출발·목적지 좌표를 OSRM에 보냅니다.
기상 조회는 경로 중간 좌표를 Open-Meteo에 보냅니다. 지도 타일은 OpenStreetMap에서 요청합니다.
고속도로 사고는 한국도로공사 2023~2025년 4,458건, 보행 등 사고 다발지점은 2024년 499개입니다. 일반도로 전체는 포함되지 않습니다.

공식 안내
- https://docs.github.com/en/pages/getting-started-with-github-pages/creating-a-github-pages-site
- https://developer.android.com/google/play/requirements/target-sdk
- https://support.google.com/chrome/answer/9658361
- https://github.com/Project-OSRM/osrm-backend/wiki/Demo-server
- https://operations.osmfoundation.org/policies/nominatim/
- https://open-meteo.com/en/terms