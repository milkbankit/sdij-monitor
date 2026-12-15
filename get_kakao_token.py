"""카카오 refresh token 발급 도우미 (처음 1회, 내 PC에서 실행).

1) python get_kakao_token.py
2) REST API 키 입력 → 브라우저가 열리면 카카오 로그인·동의
3) 이동된 주소창의 주소 전체를 복사해 붙여넣기
4) 출력된 refresh token을 GitHub Secret KAKAO_REFRESH_TOKEN 에 저장
"""
import urllib.parse
import webbrowser

import requests

REDIRECT_URI = "https://localhost"  # 카카오 개발자 콘솔의 Redirect URI와 같아야 함

rest_key = input("REST API 키: ").strip()
secret = input("Client Secret (사용 안 하면 그냥 Enter): ").strip()
auth_url = ("https://kauth.kakao.com/oauth/authorize?response_type=code"
            f"&client_id={rest_key}&redirect_uri={urllib.parse.quote(REDIRECT_URI)}&scope=talk_message")
print("\n브라우저에서 로그인·동의하세요. 열리지 않으면 아래 주소를 직접 여세요:\n" + auth_url)
webbrowser.open(auth_url)

back = input("\n로그인 후 이동한 주소(https://localhost/?code=...) 전체를 붙여넣기: ").strip()
code = urllib.parse.parse_qs(urllib.parse.urlparse(back).query).get("code", [back])[0]

data = {"grant_type": "authorization_code", "client_id": rest_key,
        "redirect_uri": REDIRECT_URI, "code": code}
if secret:
    data["client_secret"] = secret
r = requests.post("https://kauth.kakao.com/oauth/token", data=data, timeout=20)
body = r.json()
if "refresh_token" not in body:
    raise SystemExit(f"발급 실패: {body}")

print("\n✅ 발급 성공! 아래 값을 GitHub Secret 'KAKAO_REFRESH_TOKEN'에 넣으세요 (남에게 보여주지 마세요):\n")
print(body["refresh_token"])
print(f"\n(유효기간 약 {body.get('refresh_token_expires_in', 0) // 86400}일)")
