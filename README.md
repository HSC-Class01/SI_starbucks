# OpenDART 재무분석 에이전트 + GitHub Pages Dashboard

## 하는 일
- 2010년부터 사업보고서(11011), 반기보고서(11012), 1분기(11013), 3분기(11014)를 OpenDART API로 수집합니다.
- 매출액, 영업이익, 당기순이익, 자산·부채·자본·유동자산·유동부채·현금 및 재무비율을 CSV로 저장합니다.
- 매월 1일 01:00 KST에 GitHub Actions가 데이터를 갱신하고 GitHub Pages 대시보드를 배포합니다.

## 먼저 해야 할 설정
1. [OpenDART](https://opendart.fss.or.kr)에서 API 인증키를 발급받습니다.
2. 대상 회사의 `corp_code`를 확인합니다. API 키로 `https://opendart.fss.or.kr/api/corpCode.xml?crtfc_key=YOUR_KEY`를 내려받아 압축파일 안의 `CORPCODE.xml`에서 회사명을 검색하세요. Starbucks Korea의 법인명/공시여부에 따라 코드가 다르거나 데이터가 없을 수 있습니다.
3. `config/company.json`의 `corp_code` 값을 실제 8자리 코드로 교체합니다.
4. GitHub 저장소 Settings → Secrets and variables → Actions → New repository secret에서 `DART_API_KEY`를 추가합니다. API 키를 소스코드, CSV, 커밋에 절대 넣지 마세요.
5. 이 프로젝트의 **내용물**을 `https://github.com/HSC-Class01/SI--`에 업로드/푸시합니다. 이 ZIP에는 숨김파일이 없으므로, 자동 실행 파일은 최상위의 `github_workflow_monthly-dart-update.yml`로 포함되어 있습니다. 업로드 후 GitHub 웹에서 `.github/workflows/monthly-dart-update.yml` 경로로 새 파일을 만들고 그 파일의 내용을 복사해 넣으세요. 자동 갱신에는 이 워크플로가 필요합니다.
6. GitHub Settings → Pages에서 Source를 **GitHub Actions**로 지정합니다. Actions 탭에서 `Monthly OpenDART update and GitHub Pages deploy`를 한 번 실행하면 배포 URL이 생성됩니다.

## 로컬 실행
```bash
python -m venv .venv
# macOS/Linux: source .venv/bin/activate  | Windows: .venv\\Scripts\\activate
pip install -r requirements.txt
# macOS/Linux
export DART_API_KEY='발급받은_키'
# Windows PowerShell: $env:DART_API_KEY='발급받은_키'
python src/run.py
```

## 중요 제약
- OpenDART API는 해당 법인이 공시한 재무제표만 반환합니다. Starbucks Korea가 특정 기간에 공시 대상이 아니거나 계정명이 다르면 빈 값이 저장됩니다.
- 초기 수집은 API 호출량이 크므로, API 일일 한도와 데이터 제공 여부를 확인하세요.
- 사용자가 언급한 '첨부파일의 주요 재무 수치'는 현재 이 패키지에 포함되어 있지 않아, 일반적인 핵심 계정과 비율을 기본값으로 구성했습니다. `config/metric_mapping.json`에서 계정명/지표를 추가할 수 있습니다.
