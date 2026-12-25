# 📚 BookToss

가까운 도서관에서 읽고 싶은 책을 찾아보세요.

BookToss는 전국 도서관의 소장 정보를 가까운 지역부터 검색하는 웹 서비스입니다. 도서관별 홈페이지를 방문하는 시간을 줄이고, 대출 가능한 도서와 선택한 역·도서관·현재 위치에서 가까운 소장관을 쉽게 찾을 수 있도록 만들었습니다.

**[BookToss 사용하기](https://booktoss.streamlit.app/)** · **[Issue 남기기](https://github.com/bookseal/Booktoss/issues/new)** · **[Pull Requests](https://github.com/bookseal/Booktoss/pulls)**

도서관을 자주 이용하는 분, Python을 처음 배우는 분, 웹 개발자 모두 환영합니다. 검색 오류 제보, 위치 정보 보완, UI 개선, 문서 수정 등 작은 기여도 함께해 주세요.

## 현재 기능

- 전체(제목, 저자 등)·서명·저자명 중 검색 조건을 선택해 처음에는 기준 위치에서 직선거리 5km 이내를 검색합니다. 결과 아래에서 10km, 15km까지 차례로 넓힐 수 있습니다. 새 검색과 위치 변경은 5km부터 시작합니다. 경기교육청 도서관의 기본 검색은 해당 포털의 서명 검색을 이용합니다. 기본 위치는 수서역입니다.
- 17개 지역에서 역 972개 항목과 도서관 위치 3,479개 항목을 제공합니다. 역이 없는 지역도 시군구, 읍·면 또는 도서관 이름으로 기준점을 선택할 수 있습니다. 같은 이름이거나 환승하는 역은 노선과 지역 정보로 식별합니다.
- 현재 위치 사용을 선택하면 브라우저 위치 권한을 요청합니다. 가까운 역 또는 도서관과 거리, 측정 정확도, 확인 시각을 표시하며 지도 링크를 열면 해당 좌표를 OpenStreetMap에서 확인할 수 있습니다. 좌표가 확인된 도서관이 기준 위치 직선 5km 이내에 있는 연결 지역의 검색원을 조회합니다.
- 서울시 통합검색에 등록된 기본 자치구 검색원 25개와 별도 교육청 도서관 21개, 서울도서관과 국립도서관·국회도서관·국립어린이청소년도서관 4개를 포함해 서울 50개 검색원과 경기 시립 5개(성남·하남·과천·남양주·구리), 교육청 2개, 대전·부산·대구 통합검색, 아래 지역 통합검색 및 국가자료종합목록 검색원 중 기준 위치 주변의 검색원만 조회합니다.
- 지역 검색원마다 최대 100건(대구 20건)을 받아 한 목록으로 합치고, 좌표가 확인된 검색 반경 이내 도서관을 가까운 순으로 표시합니다.
- 기존 지역 검색은 대출 가능 도서를 기본으로 표시하며 필터를 해제하면 대출 불가 및 상태 미확인 결과도 볼 수 있습니다. 목록은 100건씩 더 볼 수 있습니다.
- 지역별 검색 진행 상태와 수신 건수를 표시하고, 각 검색원의 결과가 도착하면 목록을 갱신합니다.
- 소장관, 자료실, 청구기호, 대출 상태, 지도 링크와 원본 상세 링크를 제공받은 정보에 따라 표시합니다.

### 지역 통합도서관

주변 도서관의 시도·시군구에 맞춰 공식 사이트 98곳 중 해당 링크를 표시합니다. 지점 코드와 좌표를 대조한 [강원교육청](https://lib.gwe.go.kr/portal/menu/568/book/search) 22곳, [인제군](https://lib.inje.go.kr/injegr/site/search/bookSearch.do) 3곳, [세종](https://lib.sejong.go.kr/portal/site/search/bookSearch.do) 20곳, [울산 동구](https://library.donggu.ulsan.kr/main/site/search/bookSearch.do) 6곳, [김해시](https://lib.gimhae.go.kr/) 47곳은 반경에 새로 포함되는 지점 코드를 모아 검색원별 첫 페이지를 조회합니다. 김해시 자료검색은 HTTP만 지원해 별도 선택 시에만 검색어와 지점 코드를 전송합니다. 원본 사이트의 접속 제한이나 응답 지연 시 지역 검색이 실패할 수 있습니다.

인제군·세종·울산 동구의 전체 검색은 제목 기준입니다. 강원교육청은 통합검색 첫 페이지에서 서명·저자 조건을 적용합니다. 검색 결과가 없더라도 도서관의 모든 자료를 확인한 것은 아닙니다.

### 전국 소장 정보

[국가자료종합목록](https://www.nl.go.kr/kolisnet/)에서 일반도서 검색 상위 3개 작품의 판본을 확인합니다. 작품별로 소장기관 수가 많은 판본부터 최대 6개 판본을 조회하고 같은 작품의 같은 지점은 한 번 표시합니다. 지역 또는 좌표를 전국 검색망에 보내지 않습니다. 결과는 최대 5분간 재사용합니다. 실시간 대출 정보가 없는 소장 기록은 “소장 · 대출 상태 미확인”으로 표시합니다. 전체 판본은 결과 아래의 공식 목록 링크에서 볼 수 있습니다.

전국 목록은 서울·부산·대전 및 경기 5개 직결 시를 제외한 지역에 사용합니다. 대구는 [대구광역시 통합도서관](https://library.daegu.go.kr/dgulib/index.do)의 지점 코드 81개도 연결했습니다. 전국 목록과 지역 포털은 자료 단위가 달라 같은 책이 두 출처에 나올 수 있습니다.

`national_libraries.json`은 [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do)에서 좌표가 있는 공공·어린이·작은도서관의 이름과 주소를 정리하고 [국가자료종합목록 참여기관](https://www.nl.go.kr/kolisnet/cooper/cooperList.do)의 명칭·주소와 일부 기관별 지도 좌표로 보완했습니다. `rec`은 참여기관 식별자, `aliases`는 이름 검색용 표기, `dg`는 대구 포털 코드입니다. 기준점 항목 수는 개별 도서관의 소장·대출 조회를 보장하지 않습니다.

### 검색 대상

[서울시 도서관 자료 통합검색](https://meta.seoul.go.kr/libseoul/index.php/default_search)의 25개 자치구 기본 검색원과 등록된 별도 공공도서관을 이용합니다. 현재 자치구 그룹 명칭에 표시된 도서관 수의 합계는 543곳입니다. 추가 독립 검색원은 25개입니다. 검색원 목록은 [`seoul_catalog_targets.json`](seoul_catalog_targets.json)에서 확인할 수 있습니다. 각 서울 검색원의 범위는 서울시 통합검색에서 관리합니다. 경기는 [성남시](https://www.snlib.go.kr/intro/index.do), [하남시](https://www.hanamlib.go.kr/), [과천시](https://www.gclib.go.kr/intro/index.do)의 시립 도서관 검색과 [경기도교육청 통합자료검색](https://lib.goe.go.kr/lib/intro/search/index.do?menu_idx=10)의 성남·과천 교육청 도서관을 연결합니다.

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

### 프로젝트 구조

```text
Booktoss/
├── app.py                         # 검색 UI, 결과 정렬, 필터
├── search_jobs.py                 # 백그라운드 검색 및 캐시
├── gyeonggi_catalog.py            # 성남·하남·과천 시립 검색
├── gyeonggi_education.py          # 경기도교육청 검색
├── national_catalog.py           # 국가자료종합목록 판본·소장처 검색
├── daegu_catalog.py              # 대구 통합검색
├── national_libraries.json       # 전국 도서관 기준점과 이름 매칭
├── additional_stations.json      # 지역 도시·광역철도 추가 항목
├── station_directory.json         # 수도권 도시·광역철도역 좌표 스냅샷
├── station_directory.py           # 역 목록 및 기본 역
├── location_control.py            # 브라우저 위치 권한 및 좌표 수신
├── seoul_catalog.py                # 서울시 통합검색 요청, 상태 조회, XML 파싱
├── seoul_catalog_targets.json      # 50개 검색원의 분류·식별자·원본 사이트
├── library_directory.py            # 소장관 이름과 좌표 매칭, 거리 계산
├── seoul_library_directory.json    # 도서관 위치 정보 스냅샷
├── catalog.css                     # 앱 스타일
├── search-flow.html                # 첫 화면의 검색 흐름 소개
├── assets/                         # 서비스 아이콘
├── requirements.txt               # Python 의존성
└── docs/                           # 초기 개발 기록 및 이전 버전
```

`gangnam.py`, `seocho.py`, `songpa.py`, `catalogs.py` 및 기존 좌표 파일은 이전 지역별 검색 구현의 참고 자료입니다. 현재 서비스의 검색원 선택과 실행은 `search_jobs.py`에서 확인할 수 있습니다.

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

리뷰 후 PR이 병합되면 `main`의 변경 사항이 Streamlit Community Cloud에 반영됩니다.

### 3. 기여 아이디어

- 서울시 통합검색이 제공하지 않는 소장관·대출 상태 정보의 보완
- 도서관 좌표 및 이름 매칭 개선
- 기준 위치 변경 및 도서관 거리 정보 개선
- 검색 결과 정확도와 대출 상태 분류 개선
- 모바일 사용성, 접근성 및 검색 진행 상태 개선
- XML 파서 검증, 오류 처리, 개발 문서 보완

## 개발 시 확인할 사항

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

[부산광역시 도서관포털](https://library.busan.go.kr/portal/module/libraryInfo/index.do?menu_idx=73&lib_cate_code=0001)의 공공도서관 58곳을 연결했습니다. 좌표가 누락되거나 주소와 맞지 않는 8곳은 개별 도서관 찾아오시는 길의 지도 좌표를 사용했습니다. 각 출처는 `busan_libraries.json`의 `coordinate_source`에 기록했습니다. 부산은 전체·서명에 포털 기본 검색란을, 저자명에 저자란을 사용합니다.

도서관 위치 데이터 출처는 [서울도서관 도서관 찾기](https://lib.seoul.go.kr/slibsrch/main), [전국도서관표준데이터](https://www.data.go.kr/data/15013109/standard.do) 및 [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright), [대전공공도서관 도서관 안내](https://www.u-library.kr/libGuide/list/1), [남양주시 스마트도서관 안내](https://lib.nyj.kr/intro/40220/contents.do)입니다. 2026년 12월 확인한 스냅샷이며, 같은 이름의 도서관이 있어 위치 매칭이 불명확한 경우 거리 계산을 유보합니다.

## 개발 기록 및 라이선스

BookToss의 이전 해커톤 버전과 재개발 기록은 [`docs/v1/`](docs/v1/) 및 [개발 튜토리얼](https://bookseal.github.io/Booktoss/)에서 볼 수 있습니다.

현재 저장소는 별도의 `LICENSE` 파일을 두고 있지 않습니다. 라이선스 선정에 관한 의견도 Issue에서 환영합니다.

남양주시 검색원의 HTTPS 인증서 체인에는 누락된 중간 인증서를 보완하기 위해 [Sectigo 공개 중간 인증서](https://support.sectigo.com/Com_KnowledgeDetailPage?Id=kA0Uj0000005KHR)를 사용합니다. 일반적인 인증서 체인 및 호스트 이름 검증을 적용합니다.
