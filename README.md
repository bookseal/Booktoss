# 📚 BookToss

가까운 도서관에서 읽고 싶은 책을 찾아보세요.

BookToss는 전국 도서관의 소장 정보를 가까운 지역부터 검색하는 웹 서비스입니다. 도서관별 홈페이지를 방문하는 시간을 줄이고, 대출 가능한 도서와 선택한 역·도서관·현재 위치에서 가까운 소장관을 쉽게 찾을 수 있도록 만들었습니다.

**[BookToss 공식 홈페이지](https://booktoss.futurereadycampus.com/)** · **[바로 책 검색하기](https://booktoss.streamlit.app/)** · **[Issue 남기기](https://github.com/bookseal/Booktoss/issues/new)** · **[Pull Requests](https://github.com/bookseal/Booktoss/pulls)**

도서관을 자주 이용하는 분, Python을 처음 배우는 분, 웹 개발자 모두 환영합니다. 검색 오류 제보, 위치 정보 보완, UI 개선, 문서 수정 등 작은 기여도 함께해 주세요.

## 실제 검색 시연

광화문역 기준 5km에서 『내가 틀릴 수도 있습니다』를 검색하는 실제 화면입니다. 위치 선택부터 도서관 소장·대출 상태와 지도 확인까지 17초로 편집했습니다.

https://github.com/user-attachments/assets/30fa24a2-dfd0-4afc-aae5-c43acb6b618f

[공식 홈페이지에서 보기](https://booktoss.futurereadycampus.com/) · [MP4 원본 재생](https://booktoss.futurereadycampus.com/assets/booktoss-demo.mp4) · [영상 파일](site/assets/booktoss-demo.mp4)

조회 결과는 2026년 12월 29일 검색 시점의 정보입니다.

## 운영 및 부하 분산 전략

BookToss는 무료 호스팅으로 서비스를 시작하고, 이용자가 늘어도 홈페이지와 사용 안내에 접근할 수 있도록 역할을 분리했습니다. Streamlit Community Cloud의 CPU·메모리 등 리소스 한도에 걸리거나 검색 앱이 일시적으로 열리지 않을 때도 별도의 Cloudflare Pages 홈페이지에서 이용 방법을 확인할 수 있습니다.

### 하나의 GitHub 저장소, 세 가지 배포

| 배포 환경 | 역할 | 주소 |
| --- | --- | --- |
| Cloudflare Pages | 정적 홈페이지, 검색 시연 영상, 직접 배포 안내 | [booktoss.futurereadycampus.com](https://booktoss.futurereadycampus.com/) |
| Streamlit Community Cloud | Python 검색 앱, 도서관 소장·대출 상태 조회 | [booktoss.streamlit.app](https://booktoss.streamlit.app/) |
| GitHub Pages | 개발 기록과 튜토리얼 | [개발 튜토리얼](https://bookseal.github.io/Booktoss/) |

```mermaid
flowchart TD
    Repo["GitHub · main"] -->|site/| Home["Cloudflare Pages · 공식 홈페이지"]
    Repo -->|app.py| Main["Streamlit · 공식 검색 앱"]
    Repo -->|docs/| Docs["GitHub Pages · 개발 기록"]
    Reader["이용자"] --> Home
    Home -->|"책 검색"| Main
    Home -->|"직접 배포 안내"| Fork["GitHub · 내 저장소에 Fork"]
    Repo --> Fork
    Fork --> Own["내 Streamlit 검색 앱"]
    Reader -->|"내 주소로 접속"| Own
    Main --> Libraries["공식 도서관 검색원"]
    Own --> Libraries
```

홈페이지의 HTML·CSS·JavaScript와 HyperFrames로 제작한 실제 검색 시연 영상은 정적 파일로 제공됩니다. 광화문역에서 『내가 틀릴 수도 있습니다』를 검색하는 영상을 재생해도 검색 앱에 별도의 검색 요청이 발생하지 않습니다. 검색할 때만 검색 앱으로 이동합니다.

### 검색량 제어와 독립 배포

1. **한 앱 안에서 검색 작업을 제한하고 공유합니다.** 같은 검색어·검색 조건·검색원 범위의 진행 중인 작업을 공유하며, 오류 없이 완료된 결과는 최대 60초간 재사용합니다. 한 앱의 검색 프로세스는 한 번에 한 작업을 실행하고 최대 두 작업을 추가로 대기시킵니다. 작업 종료 후 최소 3초를 기다린 뒤 다음 작업을 시작하며, 각 작업 내부에서 최대 4개의 검색원 작업을 병행합니다. 처리 한도를 넘으면 재시도 안내를 표시합니다. 구현은 [search_jobs.py](booktoss/search/search_jobs.py)에 있습니다.
2. **필요한 사람이나 독서 모임은 개인 앱에 접속합니다.** 공개 GitHub 저장소를 각자 Fork하고 자신의 Streamlit Community Cloud 계정에 배포하면 앱마다 독립된 검색 프로세스와 대기열·캐시를 사용합니다. 사용자가 자신이 만든 앱 주소로 접속하면 공식 검색 앱에 집중되는 작업을 줄일 수 있습니다.

예를 들어 캐시가 없는 서로 다른 한 권 검색 6건이 동시에 들어오는 상황을 가정해 봅시다.

| 접속 방식 | 즉시 실행 | 대기 | 재시도 필요 |
| --- | ---: | ---: | ---: |
| 공식 앱 한 곳에 요청 6건 | 1 | 2 | 3 |
| 공식 앱과 개인 앱 두 곳에 2건씩 분배 | 3 | 3 | 0 |

[부하 분산 모의 실험](https://booktoss.futurereadycampus.com/#load-balance)에서 요청 건수를 바꿔 비교할 수 있습니다. 위 숫자는 검색 작업 단위의 대기열 모델이며, 실제 동시 이용자 수나 일·월간 수용량 측정값은 아닙니다.

현재 사용자가 직접 앱 주소를 선택하는 방식으로 분산을 제안하고 있습니다. 자동 라우팅 로드 밸런서는 구성되어 있지 않으며, 개인 앱 사이에도 캐시를 공유하지 않습니다. 각 앱에는 호스팅 서비스의 리소스 정책이 적용되고 모든 앱이 같은 외부 도서관 검색원을 이용하므로, 여러 앱에 배포할 때도 검색 범위·요청 제한·캐시 정책을 유지해야 합니다.

### 내 BookToss 만들기

공식 검색 앱을 이용하기 어렵거나 가족·독서 모임에서 별도로 이용하고 싶은 분을 위한 방법입니다. 일반적인 도서 검색에는 별도 LLM API 키나 지도 API 키가 필요하지 않습니다.

1. [GitHub 계정](https://github.com/signup)을 만들고 [Booktoss Fork](https://github.com/bookseal/Booktoss/fork) 페이지에서 **Create fork**를 눌러 내 계정에 저장소 복사본을 만듭니다.
2. [Streamlit Community Cloud](https://share.streamlit.io/)에 가입하고 GitHub 계정을 연결합니다.
3. **Create app**을 누르고 기존 앱을 배포하는 옵션을 선택합니다.
4. Repository는 내 Booktoss 저장소, Branch는 `main`, Main file path는 `app.py`를 선택하고 Deploy를 누릅니다.
5. 배포가 완료되면 나만의 `*.streamlit.app` 주소에서 검색합니다.

공식 앱에 Fork 버튼이 표시된다면 Streamlit의 [간편 복제 방법](https://docs.streamlit.io/deploy/streamlit-community-cloud/get-started/fork-and-edit-a-public-app)도 이용할 수 있습니다. 공식 앱을 열 수 없는 경우에는 위 GitHub 복제 방식으로 진행하세요. [Streamlit 배포 공식 문서](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)와 [홈페이지의 초보자용 직접 배포 안내](https://booktoss.futurereadycampus.com/#self-host)를 참고할 수 있습니다.

개인 앱은 주소가 다르므로 기존 브라우저의 내 서재와 즐겨찾기는 자동으로 이전되지 않습니다. 원본 프로젝트가 업데이트되면 내 Fork도 동기화해야 변경을 반영할 수 있습니다. 현재 저장소의 라이선스는 별도 선정 논의 중입니다. [개발 기록 및 라이선스](#개발-기록-및-라이선스)를 참고하세요.

## 책 찾기와 내 서재

상단에서 기준 위치를 눌러 역이나 도서관을 고르세요. 검색창에 제목이나 저자를 입력하고 Enter를 누르면 근처 도서관부터 찾습니다. ‘여러 권’에 두세 권의 제목을 한 줄씩 입력하면 한곳에서 모두 빌릴 수 있는지도 확인할 수 있습니다.

검색 결과에서 ‘서재 담기’를 누르면 이 브라우저에 제목·저자와 제공된 표지 주소가 저장됩니다. BookToss 로고를 누르면 내 서재와 최근 검색으로 돌아갑니다. 휴대폰에서는 왼쪽 메뉴에 위치 즐겨찾기와 기록 설정이 있습니다.

## 현재 기능

- 전체(제목, 저자 등)·서명·저자명 중 검색 조건을 선택해 처음에는 기준 위치에서 직선거리 5km 이내를 검색합니다. 결과 아래에서 10km, 15km까지 차례로 넓힐 수 있습니다. 새 검색과 위치 변경은 5km부터 시작합니다. 경기교육청 도서관의 기본 검색은 해당 포털의 서명 검색을 이용합니다. 기본 위치는 수서역입니다.
- 17개 지역에서 역 972개 항목과 도서관 위치 3,479개 항목을 제공합니다. 지역을 고른 뒤 역·도서관 이름의 초성을 누르면 해당 목록만 나타납니다. 쌍자음은 기본 자음에, 숫자와 영문은 기타에 모았습니다. 전체를 선택하면 시군구·읍면으로도 찾을 수 있습니다. 같은 이름이거나 환승하는 역은 노선과 지역 정보로 식별합니다.
- 현재 위치 사용을 선택하면 브라우저 위치 권한을 요청합니다. 가까운 역 또는 도서관과 거리, 측정 정확도, 확인 시각을 표시하며 지도 링크를 열면 해당 좌표를 OpenStreetMap에서 확인할 수 있습니다. 좌표가 확인된 도서관이 기준 위치 직선 5km 이내에 있는 연결 지역의 검색원을 조회합니다.
- 서울시 통합검색에 등록된 기본 자치구 검색원 25개와 별도 교육청 도서관 21개, 서울도서관과 국립도서관·국회도서관·국립어린이청소년도서관 4개를 포함해 서울 50개 검색원과 경기 시립 5개(성남·하남·과천·남양주·구리), 교육청 2개, 대전·부산·대구 통합검색, 아래 지역 통합검색 및 국가자료종합목록 검색원 중 기준 위치 주변의 검색원만 조회합니다.
- 지역 검색원마다 최대 100건(대구 20건)을 받아 한 목록으로 합치고, 좌표가 확인된 검색 반경 이내 도서관을 가까운 순으로 표시합니다.
- 기존 지역 검색은 대출 가능 도서를 기본으로 표시하며 필터를 해제하면 대출 불가 및 상태 미확인 결과도 볼 수 있습니다. 목록은 100건씩 더 볼 수 있습니다.
- 지역별 검색 진행 상태와 수신 건수를 표시하고, 각 검색원의 결과가 도착하면 목록을 갱신합니다.
- 소장관, 자료실, 청구기호, 대출 상태, 지도 링크와 원본 상세 링크를 제공받은 정보에 따라 표시합니다.

### 내 서재와 여러 권 검색

브라우저의 내 서재에서 마지막 기준점과 최근 검색 8개를 기억하거나 저장을 끌 수 있습니다. 위치 별명과 읽고 싶은 책도 같은 브라우저에 저장합니다. 현재 좌표는 저장 동의를 선택하고 위치 저장을 누른 경우에만 즐겨찾기에 남습니다.

여러 권 검색에서 한 줄에 한 제목씩 입력하거나 내 서재에서 2~3권을 선택하세요. 각 서명을 순서대로 조회해 모든 제목의 검색 기록이 있는 지점을 거리순으로 표시합니다. 부분 일치도 허용하므로 저자와 판본을 확인하세요. 지점이나 판본이 검색원별 수신 한도 밖에 있으면 누락될 수 있습니다.

### 도서관 방문 준비

- 목록·도서관별·지도에서 거리, 대출 가능 여부, 출판연도로 정렬합니다. 제목·지점·청구기호가 일치하고 발행년이 충돌하지 않으면 국가 목록 요약 대신 지역 소장 기록을 표시합니다. 상태별 합계는 검색 기록 수입니다.
- 지도에서 기준점과 반경, 대출 상태를 확인합니다. 지도 배경은 외부 지도 타일을 사용합니다. 네이버 길찾기와 카카오맵 링크에는 목적지 정보만 넣습니다.
- [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do)에서 이름과 좌표가 일치하는 지점의 정규 운영시간·휴관일과 제공된 전화번호를 표시합니다. 한국 시간과 2026~2030년 공휴일을 반영하며 임시휴관이나 개별 자료실의 실제 개관 여부는 직접 확인하세요. 자료 생성 절차는 [빌드 스크립트](tools/build_visit_data.py)에 있습니다.
- 희망도서와 상호대차는 이용 안내 및 공식 홈페이지로 연결됩니다. 신청은 각 기관에서 직접 진행합니다.

### 앱 설치와 검색 장애

[설치 페이지](https://bookseal.github.io/Booktoss/app/)에서 홈 화면에 추가하세요. 설치한 앱은 Streamlit을 내장하며 오프라인에서는 안내 화면만 사용할 수 있습니다. 브라우저의 저장소 정책에 따라 설치된 앱과 웹의 내 서재가 별도로 유지될 수 있습니다.

검색원 오류가 나면 오류 제보 버튼으로 검색원과 오류 분류가 포함된 공개 GitHub 이슈 초안을 엽니다. 사용자가 제출하기 전에는 등록되지 않습니다. 서버 메모리에만 유지하는 검색원별 성공률·평균 처리 시간·오류 분류·빈 결과 집계는 재시작하면 초기화됩니다. 집계에는 검색어나 사용자 좌표를 넣지 않습니다. [김해·세종 연결 시간 초과](https://github.com/bookseal/Booktoss/issues/85)는 직접 검색 링크로 보완합니다.

### 지역 통합도서관

주변 도서관의 시도·시군구에 맞춰 공식 사이트 98곳 중 해당 링크를 표시합니다. 지점 코드와 좌표를 대조한 [강원교육청](https://lib.gwe.go.kr/portal/menu/568/book/search) 22곳, [인제군](https://lib.inje.go.kr/injegr/site/search/bookSearch.do) 3곳, [세종](https://lib.sejong.go.kr/portal/site/search/bookSearch.do) 21곳, [울산 동구](https://library.donggu.ulsan.kr/main/site/search/bookSearch.do) 6곳, [김해시](https://lib.gimhae.go.kr/) 47곳은 반경에 새로 포함되는 지점 코드를 모아 검색원별 첫 페이지를 조회합니다. 김해시 자료검색은 HTTP만 지원해 별도 선택 시에만 검색어와 지점 코드를 전송합니다. 원본 사이트의 접속 제한이나 응답 지연 시 지역 검색이 실패할 수 있습니다.

인제군·세종·울산 동구의 전체 검색은 제목 기준입니다. 강원교육청은 통합검색 첫 페이지에서 서명·저자 조건을 적용합니다. 검색 결과가 없더라도 도서관의 모든 자료를 확인한 것은 아닙니다.

### 전국 소장 정보

[국가자료종합목록](https://www.nl.go.kr/kolisnet/)에서 일반도서 검색 상위 3개 작품의 판본을 확인합니다. 작품별로 소장기관 수가 많은 판본부터 최대 6개 판본을 조회하고 같은 작품의 같은 지점은 한 번 표시합니다. 지역 또는 좌표를 전국 검색망에 보내지 않습니다. 결과는 최대 5분간 재사용합니다. 실시간 대출 정보가 없는 소장 기록은 “소장 · 대출 상태 미확인”으로 표시합니다. 전체 판본은 결과 아래의 공식 목록 링크에서 볼 수 있습니다.

전국 목록은 서울·부산·대전 및 경기 5개 직결 시를 제외한 지역에 사용합니다. 대구는 [대구광역시 통합도서관](https://library.daegu.go.kr/dgulib/index.do)의 지점 코드 81개도 연결했습니다. 전국 목록과 지역 포털은 자료 단위가 달라 같은 책이 두 출처에 나올 수 있습니다.

`national_libraries.json`은 [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do)에서 좌표가 있는 공공·어린이·작은도서관의 이름과 주소를 정리하고 [국가자료종합목록 참여기관](https://www.nl.go.kr/kolisnet/cooper/cooperList.do)의 명칭·주소와 일부 기관별 지도 좌표로 보완했습니다. `rec`은 참여기관 식별자, `aliases`는 이름 검색용 표기, `dg`는 대구 포털 코드입니다. 기준점 항목 수는 개별 도서관의 소장·대출 조회를 보장하지 않습니다.

### 검색 대상

[서울시 도서관 자료 통합검색](https://meta.seoul.go.kr/libseoul/index.php/default_search)의 25개 자치구 기본 검색원과 등록된 별도 공공도서관을 이용합니다. 현재 자치구 그룹 명칭에 표시된 도서관 수의 합계는 543곳입니다. 추가 독립 검색원은 25개입니다. 검색원 목록은 [`seoul_catalog_targets.json`](booktoss/data/seoul_catalog_targets.json)에서 확인할 수 있습니다. 각 서울 검색원의 범위는 서울시 통합검색에서 관리합니다. 경기는 [성남시](https://www.snlib.go.kr/intro/index.do), [하남시](https://www.hanamlib.go.kr/), [과천시](https://www.gclib.go.kr/intro/index.do)의 시립 도서관 검색과 [경기도교육청 통합자료검색](https://lib.goe.go.kr/lib/intro/search/index.do?menu_idx=10)의 성남·과천 교육청 도서관을 연결합니다.

## 작동 방식

```mermaid
flowchart TD
    A[검색어 입력] --> B[Streamlit 앱]
    B --> O[선택한 역·도서관·현재 위치]
    O --> J[5km 인근 검색원 선택]
    J --> C[서울시 도서관 자료 통합검색]
    J --> K[경기 시립·교육청 및 대전·부산·대구 통합검색과 국가자료종합목록]
    K --> L[HTML 결과 수신 및 파싱]
    L --> G
    C --> D[25개 자치구 검색원]
    C --> E[별도 공공도서관 검색원]
    D --> F[XML 결과 수신 및 파싱]
    E --> F
    F --> G[기준 위치 직선거리 계산 및 정렬]
    G --> H[대출 가능 필터와 도서 카드]
```

서울시 통합검색의 검색 요청, 진행 상태 조회, 결과 읽기를 이용합니다. 기준 위치에서 선택한 반경 안에 도서관이 있는 지역 검색원과 반경 안의 개별 도서관 검색원만 요청합니다. 서울 통합검색과 경기 시립·교육청 및 대전·부산·대구 통합검색과 국가자료종합목록은 최대 4개의 작업으로 병행합니다. 지역 통합검색에서 수신한 결과도 도서관 좌표로 거리를 계산해 선택한 반경 이내만 표시합니다. 확장 시 이미 조회한 지역의 응답을 재사용합니다. 부산은 새 구간의 지점 코드만 모아 구간별 최대 100건씩 받습니다. 백그라운드 작업에서 결과를 받는 동안에도 화면에서 필터를 변경하고 결과를 더 볼 수 있습니다. 별도의 LLM API 키나 지도 API 키 없이 실행할 수 있습니다. 도서관 좌표와 기준 위치 좌표를 이용해 Haversine 공식으로 직선거리를 계산합니다. 브라우저 위치 좌표는 현재 세션의 검색 범위와 거리 계산에만 사용합니다. 위치 권한을 허용하지 않아도 수서역 또는 원하는 지하철역을 기준으로 검색할 수 있습니다.

### 기술 스택

| 기술 | 역할 |
| --- | --- |
| Python | 검색, 데이터 처리, 거리 계산 |
| Streamlit | 웹 인터페이스, 상태 관리, 검색 결과 캐시 |
| Requests | 도서관 검색 HTTP 요청 |
| ElementTree · Beautiful Soup | XML·HTML 검색 결과 파싱 |
| JavaScript · Geolocation API | 현재 위치 권한 요청 및 좌표 수신 |
| HTML · CSS | 도서 카드, 검색 진행 상태, 서비스 소개 |
| GitHub | 소스 관리, Issue, 코드 리뷰 |
| Streamlit Community Cloud | `main/app.py` 실행 및 자동 배포 |
| Cloudflare Pages | `site/` 정적 홈페이지 및 이용 안내 배포 |
| GitHub Pages | `docs/` 개발 기록 및 튜토리얼 배포 |

### 프로젝트 구조

```text
Booktoss/
├── app.py                         # Streamlit 애플리케이션 진입점
├── requirements.txt               # 배포 및 로컬 실행 의존성
├── .streamlit/                    # Streamlit 설정
├── booktoss/
│   ├── catalogs/                  # 지역·전국 도서관 검색원 구현
│   ├── search/                    # 검색 작업, 캐시, 여러 권 검색, 검색 상태
│   ├── locations/                 # 역·도서관 기준점, 거리와 방문 정보
│   ├── ui/                        # 검색 UI 컴포넌트와 결과 카드
│   │   └── assets/                # HTML·CSS·JS와 아이콘
│   ├── data/                      # 도서관·역·검색원·운영시간 JSON
│   ├── legacy/                    # 이전 지역별 검색 코드와 데이터
│   └── paths.py                   # 데이터와 UI 자산 경로
├── tests/                         # Python 및 브라우저 컴포넌트 테스트
├── tools/                         # 데이터 생성 및 홈페이지 영상·그림 제작
├── experiments/                   # 초기 Solar API 실험
├── notes/                         # 개발 피드백 기록
├── site/                          # Cloudflare Pages 공식 홈페이지
└── docs/                          # GitHub Pages 개발 기록 및 이전 버전
```

현행 검색원 선택 및 실행은 [booktoss/search/search_jobs.py](booktoss/search/search_jobs.py)에서 확인할 수 있습니다. 이전 지역별 검색 구현과 좌표 자료는 [booktoss/legacy/](booktoss/legacy/)에 보관합니다.

## 로컬에서 실행하기

Python 3.11~3.13과 Git을 준비합니다.

```bash
git clone https://github.com/bookseal/Booktoss.git
cd Booktoss
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Windows PowerShell에서는 가상 환경을 `.venv\Scripts\Activate.ps1`로 활성화합니다. 실행 후 브라우저에서 `http://localhost:8501`을 엽니다. 국가자료종합목록 및 지역 도서관에 접속할 수 있는 인터넷 연결이 필요합니다.

## 함께 개발하기

### 1. Issue로 개선 사항을 공유해 주세요

[Issues](https://github.com/bookseal/Booktoss/issues)에서 비슷한 제안이나 오류가 있는지 확인한 후 새 Issue를 작성하거나 기존 논의에 참여할 수 있습니다.

- **버그 제보** — 검색어, 발생한 환경, 기대한 결과, 실제 결과, 재현 순서를 적어 주세요. 화면 캡처가 있다면 함께 첨부해 주세요.
- **기능 제안** — 어떤 불편을 겪었는지와 어떤 동작을 원하시는지 알려 주세요.
- **도서관 정보 보완** — 검색원에 없는 도서관, 도서관 이름·주소·좌표가 잘못된 경우 공식 사이트 URL과 확인한 정보를 공유해 주세요.

### 2. Pull Request 보내기

1. 저장소를 Fork하고 자신의 저장소를 clone합니다.
2. 최신 `main`을 기준으로 `feat/add-library`, `fix/search-parser`, `docs/update-readme` 등의 작업 브랜치를 만듭니다.
3. 변경 내용을 로컬에서 확인합니다.
4. 자신의 저장소에 push한 후 BookToss의 `main`으로 PR을 제출합니다.

```bash
git switch -c feat/my-improvement
git add <변경한 파일>
git commit -m "Describe the improvement"
git push -u origin feat/my-improvement
```

PR 본문에는 변경 내용과 이유, 관련 Issue 번호, 검증 방법과 결과를 적어 주세요. UI 변경이라면 전후 화면을 첨부하면 리뷰에 도움이 됩니다. 관련 Issue를 해결하는 PR에는 `Closes #이슈번호`를 넣을 수 있습니다.

리뷰 후 PR이 병합되면 `main`의 변경 사항이 Streamlit Community Cloud, Cloudflare Pages와 GitHub Pages의 배포에 반영됩니다.

### 3. 기여 아이디어

- 서울시 통합검색이 제공하지 않는 소장관·대출 상태 정보의 보완
- 도서관 좌표 및 이름 매칭 개선
- 기준 위치 변경 및 도서관 거리 정보 개선
- 검색 결과 정확도와 대출 상태 분류 개선
- 모바일 사용성, 접근성 및 검색 진행 상태 개선
- XML 파서 검증, 오류 처리, 개발 문서 보완

## 개발 시 확인할 사항

루트 디렉터리에서 전체 회귀 테스트를 실행합니다.

```bash
python -m unittest discover -s tests
node --test tests/*.mjs tests/*.cjs
```

- 검색 결과가 없는 경우, 대출 상태가 다양한 경우, 일부 검색원이 실패하는 경우를 확인합니다.
- 세 검색 모듈은 검색원별 결과를 공통 레코드로 반환합니다. 각 레코드는 제목, 저자, 지역, 소장관, 자료실, 청구기호, 대출 상태, 표지/상세 링크를 포함할 수 있습니다.
- 완료된 검색 결과는 60초간 캐시하고 같은 검색어와 검색원 범위의 진행 중인 작업을 공유합니다. 전체 검색 작업은 한 번에 하나씩 실행하며 최대 두 건을 추가 대기시킵니다. 검색원 완료 상태를 조회하면서 결과를 순차적으로 표시합니다. 요청 빈도와 범위를 변경할 때 공식 도서관 서비스에 미치는 영향을 검토해 주세요.
- 개인 정보나 API 키를 커밋, Issue, PR에 포함하지 않습니다.

## 현재 제한 사항

- 검색원별 결과와 판본 수가 제한되므로 전체 소장 자료가 모두 표시되는 것은 아닙니다. 경기도교육청 검색은 사이트의 제목 검색 경로를 사용하므로 ISBN에 대한 검색 결과는 검색원마다 달라질 수 있습니다.
- 기관별 응답에는 소장관, 청구기호, 대출 상태 등의 정보가 빠져 있을 수 있습니다. 상태가 없는 도서는 미확인으로 처리하며, 도서관 좌표를 매칭할 수 없으면 거리 검색에서 제외합니다.
- 응답을 받지 못한 검색원은 미확인으로 표시합니다. 다른 지역의 결과는 계속 표시됩니다.
- 대출 상태와 위치는 공식 사이트에서 다시 확인할 수 있습니다. 현재 거리는 선택한 역 또는 현재 위치 기준 직선거리의 근사값입니다. 지역 통합검색은 구·시 단위로 응답하므로 선택한 반경을 벗어난 자료와 좌표가 확인되지 않은 자료는 결과에서 제외합니다. 역 목록에는 천안·아산 등 수도권 전철 연장 구간도 포함되며, 연결된 도서관 검색원이 있는 곳에서 검색할 수 있습니다.

역 좌표는 [국가철도공단 도시광역철도 역사정보](https://www.data.go.kr/data/15093755/fileData.do)의 2026년 6월 30일자 배포 파일을 사용했습니다. 수도권·충남 전철 노선에 해당하는 유효 좌표 797개 행을 추려 동일 이름과 인접 위치의 환승역을 묶은 670개 역과 대전 도시철도 1호선 22개 역, 부산 지역 135개, 대구·광주·울산·경남·경북 145개 노선별 역 항목을 포함합니다.

[부산광역시 도서관포털](https://library.busan.go.kr/portal/module/libraryInfo/index.do?menu_idx=73&lib_cate_code=0001)의 공공도서관 58곳을 연결했습니다. 좌표가 누락되거나 주소와 맞지 않는 8곳은 개별 도서관 찾아오시는 길의 지도 좌표를 사용했습니다. 각 출처는 [`booktoss/data/busan_libraries.json`](booktoss/data/busan_libraries.json)의 `coordinate_source`에 기록했습니다. 부산은 전체·서명에 포털 기본 검색란을, 저자명에 저자란을 사용합니다.

도서관 위치 데이터 출처는 [서울도서관 도서관 찾기](https://lib.seoul.go.kr/slibsrch/main), [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do) 및 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [대전공공도서관 도서관 안내](https://www.u-library.kr/libGuide/list/1), [남양주시 스마트도서관 안내](https://lib.nyj.kr/intro/40220/contents.do)입니다. 2026년 12월 확인한 스냅샷이며, 같은 이름의 도서관이 있어 위치 매칭이 불명확한 경우 거리 계산을 유보합니다.

## 개발 기록 및 라이선스

BookToss의 이전 해커톤 버전과 재개발 기록은 [`docs/v1/`](docs/v1/) 및 [개발 튜토리얼](https://bookseal.github.io/Booktoss/)에서 볼 수 있습니다.

현재 저장소는 별도의 `LICENSE` 파일을 두고 있지 않습니다. 라이선스 선정에 관한 의견도 Issue에서 환영합니다.

남양주시 검색원의 HTTPS 인증서 체인에는 누락된 중간 인증서를 보완하기 위해 [Sectigo 공개 중간 인증서](https://support.sectigo.com/Com_KnowledgeDetailPage?Id=kA0Uj0000005KHR)를 사용합니다. 일반적인 인증서 체인 및 호스트 이름 검증을 적용합니다.
