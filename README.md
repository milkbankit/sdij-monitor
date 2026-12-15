# 시대인재 재수종합반 모집 알림

시대인재 PC·모바일 홈페이지의 팝업·공지·재종 모집요강 페이지를 5분마다 점검하고,
바뀌면 카카오톡(나에게 보내기)으로 바로 알려줍니다. 매일 오후 5시에는 일일 보고를 보냅니다.
자세한 내용은 [계획서.md](계획서.md)를 보세요.

## 설치 순서 (처음 1회)

### 1. 카카오 개발자 앱 만들기
1. https://developers.kakao.com 에 카카오 계정으로 로그인 → **내 애플리케이션 → 애플리케이션 추가**
2. **앱 키**에서 **REST API 키** 복사
3. **카카오 로그인 → 활성화 ON**, **Redirect URI**에 `https://localhost` 등록
4. **동의항목 → 카카오톡 메시지 전송(talk_message)** 을 "선택 동의"로 설정
5. **플랫폼 → Web**에 사이트 도메인 `https://www.sdij.com`, `https://sdn.sdij.com` 등록 (카톡 속 링크용)

### 2. refresh token 받기 (내 PC)
```powershell
pip install -r requirements.txt
python get_kakao_token.py
```

### 3. GitHub 저장소 만들기
- **Public(공개)** 저장소로 만들어야 5분마다 무료로 돌릴 수 있습니다. 비밀값은 Secrets에 숨겨집니다.
- 이 폴더 전체를 올립니다.

### 4. GitHub Secrets 등록
저장소 → Settings → Secrets and variables → Actions → New repository secret

| 이름 | 값 |
|---|---|
| `KAKAO_REST_API_KEY` | 1번의 REST API 키 |
| `KAKAO_REFRESH_TOKEN` | 2번에서 받은 값 |
| `KAKAO_CLIENT_SECRET` | (Client Secret을 켰을 때만) |
| `GH_PAT` | (권장) refresh token 자동 갱신용. GitHub → Settings → Developer settings → Fine-grained token, 이 저장소만, **Secrets: Read and write** |

### 5. 테스트
저장소 → **Actions → 시대인재 모집 감시 → Run workflow → mode: test** → 카톡이 오면 성공.
그 뒤로는 5분마다 자동 실행됩니다.

## 내 PC에서 직접 돌려보기
```powershell
python monitor.py --dry-run
```

## 감시 기간이 끝나면
Actions → 시대인재 모집 감시 → 오른쪽 위 `…` → **Disable workflow**
