# Starbucks Corporation SEC 재무 대시보드

[재무 대시보드 열기](https://hsc-class01.github.io/SI_starbucks/)

SEC EDGAR의 Starbucks Corporation(SBUX, CIK 0000829224) 연결 재무제표를 바탕으로 FY2010–FY2026의 연간 실적을 제공합니다. 매출, 수익성, 현금흐름, 자산·부채·자본을 기간과 회계연도를 바꿔 비교할 수 있습니다.

## 데이터와 출처

- [financials.csv](financials.csv)는 연도별 금액과 파생지표, 공시 접수번호 및 원문 주소를 담고 있습니다. 금액의 단위는 USD입니다.
- [financials.json](financials.json)에는 같은 데이터와 함께 사용한 SEC 공시 및 확인 가능한 개별 재무제표 링크가 있습니다. 일부 연도는 다음 해 10-K에 실린 전년 비교 수치입니다.
- [SEC EDGAR 회사 공시](https://www.sec.gov/edgar/browse/?CIK=829224) · [FY2026 Form 10-K](https://www.sec.gov/Archives/edgar/data/829224/000082922426000162/sbux-20260927.htm)

순이익은 스타벅스 귀속 기준입니다. 총자본은 비지배지분 포함 기준이며, 설비투자와 현금배당 지급액은 양수의 지출 규모입니다. 잉여현금흐름은 영업활동 현금흐름에서 유형자산 취득액을 뺀 값입니다. 유동비율은 유동자산을 유동부채로 나눈 백분율입니다. 재분류와 연결 범위 변경은 각 행의 공시를 참고할 수 있습니다.

## 실행과 갱신

대시보드를 로컬에서 열려면 저장소 루트에서 아래 명령을 실행한 후 `http://localhost:8000/`에 접속합니다.

```bash
python3 -m http.server 8000
```

직접 수집은 SEC Company Facts API를 사용합니다. 요청의 User-Agent에 포함할 연락처를 `SEC_CONTACT_EMAIL` 환경변수로 설정한 후 실행합니다. 검증된 과거 행을 보존하고 확인 가능한 새 10-K 회계연도를 추가합니다. 이 저장소의 초기 데이터는 SEC 10-K 원문 재무제표에서 추출했습니다.

```bash
export SEC_CONTACT_EMAIL='your-email@example.com'
python3 run.py
```

인터넷 요청 없이 저장된 자료에서 CSV와 파생지표를 다시 만들 수 있습니다.

```bash
python3 run.py --snapshot financials.json
```

GitHub Pages는 **GitHub Actions** 소스로 게시합니다. [Pages 워크플로](.github/workflows/pages.yml)가 `main`에 반영된 대시보드 파일과 CSV를 배포합니다.
