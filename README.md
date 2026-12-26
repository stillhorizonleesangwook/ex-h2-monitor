# EX-H₂ Monitor v1.1
고속도로 수소충전소 39개소 공개자료 기반 검증용 상황판. 기존 EX-EV Monitor의 네이비/청록 UI 계열, 모바일, 인쇄, CSV, 가격 이력, 관리대상 ID 검증. 공사의 공식 운영 시스템이 아닙니다.

## 설치 및 배포
1. GitHub 계정에서 `ex-h2-monitor` 새 저장소를 생성하고 이 패키지의 **내용**을 main 브랜치에 복사/커밋합니다. 숨김 폴더 `.github/workflows` 포함. 무료 Pages를 이용하려면 공개 저장소(공개자료만)로 생성합니다. 비공개 자료는 올리지 마세요.
2. Settings → Pages → Build and deployment → Source: **GitHub Actions**.
3. 공공데이터포털의 [운영정보](https://www.data.go.kr/data/15133332/openapi.do), [실시간정보](https://www.data.go.kr/data/15133338/openapi.do) 둘 다 활용신청/승인 확인.
4. Settings → Secrets and variables → Actions → New repository secret: name `H2_SERVICE_KEY`, value 일반 인증키(Decoding). 키를 채팅, 소스, URL, 웹사이트, 작업로그에 넣지 않습니다.
5. Actions → H2 collect and deploy → Run workflow. 최초 수동 실행은 전체 조회/가격 이력 기록. 일반 push 이벤트는 테스트와 배포만 수행하며, 관리자가 커밋 메시지에 `[collect-now]`를 명시하면 전체 수집을 실행합니다.
6. Actions 실행 결과 및 Settings → Pages에서 실제 배포 주소 확인. 예상 주소: https://stillhorizonleesangwook.github.io/ex-h2-monitor/ (배포 성공 전에는 미확정).

## 데이터 수집
- GET https://apis.data.go.kr/B552532/h2nbiz_2/operationInfo
- GET https://apis.data.go.kr/B552532/h2nbiz_3/currentInfo
- 두 엔드포인트에 서비스키를 URL 인코딩하여 서버 측 요청. 별도의 가격 API 없이 운영정보 필드 ntsl_pc 수집.
- 09:00~18:00 KST(18:00 포함) 10분 간격 두 목록 예약 수집. 오전 7시 및 야간 별도 예약 수집 없음. 당일 첫 정상 운영정보 수집 시 가격 이력 기록(일일 예약 55회, 정상 시 API 호출 110회, 재시도 최악 330회 — API 허용량 확인 필요); Actions 예약 지연/누락 가능. 최신 수집 기록은 docs/data/latest.json, 일별 가격 이력은 docs/data/history.json (366일 보존, 커밋 이력 별도).
- 새 수집 실패 시 이전 정상 데이터는 JSON에 보존하되 최신 판정에서 제외. 화면은 원천시각과 수집시각 모두 최근 30분 이내인 값만 실시간 표시. 가격은 수집 후 25시간 이내이며 해당 요청 성공 때만 표시. 원천시각 미확인/미연계/모호한 매핑 값은 —로 표시. 0과 결측 구분. 압력은 TT 원천 표시이며 재고량 kg이나 안전제어 조건이 아님.
- 수집 응답 스키마는 확인된 문서와 외부 실측 필드를 기반으로 방어적으로 작성. 2026-12-20 최초 인증 호출 성공. 운영·실시간 API 응답 확인(매핑 승인과 별개).
- v1.1: API별 30초 타임아웃, 일시적 통신 오류 또는 HTTP 408/500/502/503/504에 한해 3초·10초 대기 후 최대 총 3회 시도. HTTP 429/인증 오류/응답 형식 오류는 즉시 중단하며, 인증키·URL·예외 원문을 기록하지 않음. 안전한 오류 유형, 시도 횟수, 소요시간 기록.
- 데이터 실패 및 인증키 미등록 상태가 배포된 경우 별도 API collection issue 작업에서 실패 통보. Pages 배포 여부와 수집 여부를 분리.
- 당일 최초 유효한 운영정보 수집 시 일별 가격 이력 기록(실시간 모드 포함). 기존 당일 정상 이력은 유지하며 과거 값을 당일 가격으로 복제하지 않음. 2026-12-25 누락분은 당시 정상 스냅샷 commit cd6894d5(09:42 KST)로 복원, 출처와 복원 유형 기록.
- 시스템 관리에서 연속 수집 장애, API별 호출 진단, 최근 시각 및 데이터 유효기간 초과를 확인. 예약 실행은 GitHub Actions 특성상 10분 주기를 보장하지 않으므로 지연을 표시함. 야간에도 동일 신선도 기준을 사용.

## 매핑 검증
docs/data/stations.json: 한국도로공사 공개자료(2026-07-31) 39개소. ID는 2026-12-20 사전조사에서 하잉 연계 공개 정보서비스에 나타난 후보이며 확정 코드가 아님.
- `mappingApproved: false`는 모두 초기값. ID뿐 아니라 API 명칭, 방향을 비교. 특별 검토(안동, 덕유산, 안성맞춤 평택, 충주)는 주소 및 방향 검증 후 승인할 때까지 공식 값 미표시.
- 검증 후 내부 관리대장과 대조한 건만 mappingApproved를 true로 변경. 같은 ID가 중복되면 안 됨. 공공 API의 ID 일치와 공사 관리대상 승인 별도 표기.
- 7월 기준가는 별도 역사자료이며 최신 가격의 대체값이 아님.
- 사용자가 제공한 한국석유관리원 실시간 목록조회 코드표 v1.0(2024-08-22)에 따라 운영코드 10/20/30, POS코드 0/1/2/3/9 및 혼잡코드 0/1/2/3을 해석한다. 전체 운영정지·마감 우선, 운영중이면 POS 세부 상태를 표시. 알 수 없는 코드는 미확인. 압력 단위 및 소수점 환산은 코드표에 없어 미확인(원시값 표시).

## 로컬 실행·검증
```sh
python -m unittest discover -s tests
python -m http.server 8000 --directory docs
```
브라우저에서 http://localhost:8000 확인. 파일 직접 더블클릭 시 브라우저 fetch 제한 가능.
실제 API 수집은 환경변수 H2_SERVICE_KEY 등록 후 `python scripts/collect.py --mode full`. 테스트는 가상 응답만 이용하며 실제 현황으로 표시하지 않음.

## 출처
공공데이터포털: https://www.data.go.kr/data/15101920/fileData.do / https://www.data.go.kr/data/15133332/openapi.do / https://www.data.go.kr/data/15133338/openapi.do
하잉: https://www.h2nbiz.or.kr/
ID 후보: https://energy.statnorth.kr/oil/hydrogen (개별 충전소 공개 페이지의 식별자); 입장거봉포도 ID는 https://aird.idx.or.kr/data/15133343 에서도 확인됨.
