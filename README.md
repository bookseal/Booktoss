# 📚 BookToss

가까운 도서관에서 읽고 싶은 책을 찾아보세요.

BookToss는 서울의 강남구·서초구·송파구 통합도서관에 흩어져 있는 소장 정보를 한 번에 검색하는 웹 서비스입니다. 어느 도서관에 책이 있고 지금 대출할 수 있는지 확인하는 데 드는 시간을 줄이고자 만들었습니다.

**[BookToss 사용하기](https://booktoss.streamlit.app/)** · **[Issue 남기기](https://github.com/bookseal/Booktoss/issues/new)** · **[Pull Requests](https://github.com/bookseal/Booktoss/pulls)**

도서관을 자주 이용하는 분, Python을 처음 배우는 분, 웹 개발자 모두 환영합니다. 검색 오류 제보, 새로운 도서관 연동, UI 개선, 문서 수정 등 작은 기여도 함께해 주세요.

## 현재 기능

- 제목, 저자, ISBN 등의 검색어로 세 지역 통합도서관을 한 번에 검색합니다.
- 검색원별 최대 100건을 한 목록에 합치고, 수서역에서 가까운 도서관부터 정렬합니다.
- 대출 가능한 도서를 기본으로 표시하며, 필터를 해제하면 대출 불가 및 상태 미확인 결과도 볼 수 있습니다.
- 책의 소장관, 자료실, 청구기호, 대출 상태와 지도 링크를 제공합니다. 원본 도서관에서 제공하는 경우 표지와 상세 페이지 링크도 표시합니다.
- 검색 중에는 지역별 대기·검색 중·완료·실패 상태와 응답 건수를 표시합니다. 각 지역의 응답이 도착할 때마다 통합 목록을 다시 정렬해 먼저 가져온 책부터 볼 수 있습니다.
- 검색원이 응답하지 않으면 다른 지역의 검색 결과와 해당 도서관의 직접 검색 링크를 제공합니다.

### 검색 대상

| 지역 | 검색 방식 | 공식 사이트 |
| --- | --- | --- |
| 강남구 | HTTP POST 요청 및 HTML 파싱 | [강남구통합도서관](https://library.gangnam.go.kr/) |
| 서초구 | 도서관 목록 및 JSON API 조회 | [서초구립도서관](https://public.seocholib.or.kr/) |
| 송파구 | HTTP GET 및 HTML 파싱. 직접 검색 실패 시 서울시 통합검색 XML 응답 이용 | [송파구통합도서관](https://www.splib.or.kr/), [서울시 도서관 자료 통합검색](https://meta.seoul.go.kr/libseoul/index.php/default_search) |

## 작동 방식

```mermaid
flowchart TD
    A[검색어 입력] --> B[Streamlit 앱]
    B --> C[지역별 검색 어댑터]
    C --> D[강남구 HTML]
    C --> E[서초구 JSON]
    C --> F[송파구 HTML / 서울시 XML]
    D --> G[공통 형식으로 변환]
    E --> G
    F --> G
    G --> H[수서역 기준 직선거리 계산 및 정렬]
    H --> I[대출 가능 필터와 도서 카드]
```

현재 검색은 Python의 HTTP 요청과 HTML/JSON/XML 파싱으로 처리합니다. 별도의 LLM API 키나 지도 API 키 없이 실행할 수 있습니다. 도서관 좌표와 수서역 좌표를 이용해 Haversine 공식으로 직선거리를 계산합니다.

### 기술 스택

| 기술 | 역할 |
| --- | --- |
| Python | 검색, 데이터 처리, 거리 계산 |
| Streamlit | 웹 인터페이스, 상태 관리, 검색 결과 캐시 |
| Requests | 도서관 사이트에 HTTP 요청 전송 |
| Beautiful Soup | HTML 검색 결과 및 텍스트 파싱 |
| HTML · CSS | 도서 카드와 서비스 소개 화면 |
| GitHub | 소스 관리, Issue, 코드 리뷰 |
| Streamlit Community Cloud | `main/app.py` 실행 및 자동 배포 |

### 프로젝트 구조

```text
Booktoss/
├── app.py                    # 검색 UI, 통합 검색, 거리 정렬, 필터
├── catalogs.py               # 지역별 검색 어댑터 연결
├── gangnam.py                # 강남구 검색 및 HTML 파싱
├── seocho.py                 # 서초구 검색 및 JSON 처리
├── songpa.py                 # 송파구 직접 검색 및 서울시 통합검색 대체 경로
├── library_coordinates.json  # 수서역과 도서관 위도·경도
├── library_locations.json    # 도서관 주소·전화번호
├── catalog.css               # 앱 스타일
├── search-flow.html          # 첫 화면의 검색 흐름 소개
├── assets/                   # 서비스 아이콘
├── requirements.txt          # Python 의존성
└── docs/                     # 초기 개발 기록 및 이전 버전
```

## 로컬에서 실행하기

Python 3.11 이상과 Git이 설치되어 있으면 시작할 수 있습니다.

```bash
git clone https://github.com/bookseal/Booktoss.git
cd Booktoss
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Windows PowerShell에서는 가상 환경을 `.venv\Scripts\Activate.ps1`로 활성화합니다. 실행 후 브라우저에서 `http://localhost:8501`을 엽니다. 공개 검색 서비스에 접속할 수 있는 인터넷 연결이 필요합니다.

## 함께 개발하기

### 1. Issue로 개선 사항을 공유해 주세요

[Issues](https://github.com/bookseal/Booktoss/issues)에서 비슷한 제안이나 오류가 있는지 확인한 후 새 Issue를 작성하거나 기존 논의에 참여할 수 있습니다.

- **버그 제보** — 검색어, 발생한 환경, 기대한 결과, 실제 결과, 재현 순서를 적어 주세요. 화면 캡처가 있다면 함께 첨부해 주세요.
- **기능 제안** — 어떤 불편을 겪었는지와 어떤 동작을 원하시는지 알려 주세요.
- **도서관 추가** — 추가하려는 지역, 공식 검색 사이트 URL, 확인한 검색 방식을 공유해 주세요.

### 2. Pull Request 보내기

1. 저장소를 Fork하고 자신의 저장소를 clone합니다.
2. 최신 `main`을 기준으로 작업 브랜치를 만듭니다. 예를 들어 `feat/add-library`, `fix/search-parser`, `docs/update-readme`처럼 작성할 수 있습니다.
3. 작업한 내용을 로컬에서 실행하고 확인합니다.
4. 자신의 저장소에 변경 사항을 push한 후 BookToss의 `main`으로 PR을 제출합니다.

```bash
git switch -c feat/my-improvement
git add <변경한 파일>
git commit -m "Describe the improvement"
git push -u origin feat/my-improvement
```

PR 본문에는 바꾼 내용과 이유, 관련 Issue 번호, 검증 방법과 결과를 적어 주세요. UI 변경이라면 전후 화면을 첨부하면 리뷰에 도움이 됩니다. 관련 Issue를 해결하는 PR에는 `Closes #이슈번호`를 넣을 수 있습니다.

리뷰를 거쳐 PR이 병합되면 `main`의 변경 사항이 Streamlit Community Cloud에 반영됩니다.

### 3. 기여 아이디어

- 더 많은 지역의 통합도서관 검색 지원
- 송파구 직접 검색의 운영 환경 연결 안정화
- 도서관 좌표 보완 및 검색 기준 위치 설정
- 검색 결과의 정확도와 대출 상태 분류 개선
- 모바일 사용성, 도서 카드, 접근성 개선
- 파서 검증, 오류 처리, 개발 문서 보완

## 개발 시 확인할 사항

- 검색 결과가 없는 경우, 대출 상태가 다양한 경우, 일부 지역에서 오류가 발생하는 경우를 확인합니다.
- 지역별 어댑터는 `title`, `author`, `library`, `room`, `call_number`, `status`, `cover_url`, `detail_url` 필드를 가진 도서 목록과 전체 검색 건수를 반환합니다. 통합 검색 어댑터(`catalogs.py`)는 검색 경로도 함께 반환합니다.
- 도서관 사이트의 부담을 고려합니다. 현재 검색 결과는 60초간 캐시하며 앱 내 검색 요청 사이에 3초 간격을 둡니다. 요청 빈도와 제한을 바꾸기 전에 실제 사이트에 미치는 영향을 검토해 주세요.
- 개인 정보나 API 키를 커밋, Issue, PR에 포함하지 않습니다.

## 현재 제한 사항

- 검색원별 처음 100건을 가져오므로 전체 소장 자료를 모두 표시하지 못할 수 있습니다.
- 도서관 대출 상태는 수시로 바뀔 수 있습니다. 방문 전 공식 사이트에서 확인해 주세요.
- 현재 위치 기준은 수서역으로 고정되어 있습니다. 표시 거리는 도서관 좌표를 바탕으로 계산한 직선거리의 근사값입니다.
- Streamlit Cloud에서 송파구 직접 검색이 실패하면 서울시 도서관 자료 통합검색(송파구 15개 도서관)을 이용합니다. 검색 방식과 결과 건수가 직접 검색과 다를 수 있고, 대출 상태가 없는 기록은 상태 미확인으로 표시합니다.
- 도서관 측 검색 방식이나 응답 형식이 바뀌면 어댑터 수정이 필요할 수 있습니다.

도서관 위치 좌표는 일부 주소의 근사 위치를 포함하며, [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright)의 지도 자료를 활용합니다.

## 개발 기록 및 라이선스

BookToss의 이전 해커톤 버전과 재개발 기록은 [`docs/v1/`](docs/v1/) 및 [개발 튜토리얼](https://bookseal.github.io/Booktoss/)에서 볼 수 있습니다.

현재 저장소는 별도의 `LICENSE` 파일을 두고 있지 않습니다. 라이선스 선정에 관한 의견도 Issue에서 환영합니다.
