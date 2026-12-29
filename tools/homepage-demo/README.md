# BookToss 첫 화면 검색 시연

2026-12-29 운영 검색 앱에서 광화문(세종문화회관)역을 선택하고
『내가 틀릴 수도 있습니다』를 검색했습니다. 실제 화면의 검색 위치,
검색어 입력, 부분 응답, 검색 완료, 지도 결과를 잘라 사용했습니다.
검색 완료 시 17개 검색원, 46개 도서관, 소장 77건, 대출 가능 61건입니다.
영상은 검색 결과를 캡처한 날짜의 기록입니다.

## 다시 렌더링

저장소 루트에서 실행하세요.

```sh
npx hyperframes@0.10.81 check tools/homepage-demo
npx hyperframes@0.10.81 render tools/homepage-demo --fps 24 --quality looks --output site/assets/booktoss-demo.mp4
ffmpeg -ss 1 -i site/assets/booktoss-demo.mp4 -frames:v 1 -y site/assets/booktoss-demo-poster.jpg
```

홈페이지는 MP4를 재생하므로 시청할 때 검색 서버에 작업을 보내지 않습니다.
