"""카카오톡 '나에게 보내기' 전송 + 토큰 자동 갱신.

필요한 환경변수
  KAKAO_REST_API_KEY   카카오 개발자 앱의 REST API 키
  KAKAO_REFRESH_TOKEN  get_kakao_token.py 로 받은 refresh token
  KAKAO_CLIENT_SECRET  (선택) 앱에서 Client Secret을 켰다면
  GH_PAT               (선택) refresh token이 새로 발급되면 GitHub Secret을 자동으로 바꿔 저장
"""
from __future__ import annotations

import base64
import json
import os

import requests

TOKEN_URL = "https://kauth.kakao.com/oauth/token"
MEMO_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
TEXT_LIMIT = 200  # 카카오 텍스트 템플릿 최대 글자 수


class KakaoError(RuntimeError):
    pass


def _update_github_secret(name: str, value: str) -> bool:
    """새 refresh token을 GitHub Actions Secret에 다시 저장한다."""
    pat = os.environ.get("GH_PAT")
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not pat or not repo:
        return False
    from nacl import encoding, public  # PyNaCl

    headers = {"Authorization": f"Bearer {pat}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"https://api.github.com/repos/{repo}/actions/secrets/public-key",
                     headers=headers, timeout=20)
    r.raise_for_status()
    key = r.json()
    sealed = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    encrypted = base64.b64encode(sealed.encrypt(value.encode())).decode()
    r = requests.put(f"https://api.github.com/repos/{repo}/actions/secrets/{name}",
                     headers=headers, timeout=20,
                     json={"encrypted_value": encrypted, "key_id": key["key_id"]})
    r.raise_for_status()
    return True


class Kakao:
    def __init__(self) -> None:
        self.rest_key = os.environ.get("KAKAO_REST_API_KEY", "").strip()
        self.refresh_token = os.environ.get("KAKAO_REFRESH_TOKEN", "").strip()
        self.client_secret = os.environ.get("KAKAO_CLIENT_SECRET", "").strip()
        self._access_token: str | None = None
        self.notes: list[str] = []  # 토큰 갱신 관련 안내 (일일 보고에 첨부)

    @property
    def configured(self) -> bool:
        return bool(self.rest_key and self.refresh_token)

    def _token(self) -> str:
        if self._access_token:
            return self._access_token
        data = {"grant_type": "refresh_token", "client_id": self.rest_key,
                "refresh_token": self.refresh_token}
        if self.client_secret:
            data["client_secret"] = self.client_secret
        r = requests.post(TOKEN_URL, data=data, timeout=20)
        if r.status_code != 200:
            raise KakaoError(f"카카오 토큰 갱신 실패 {r.status_code}: {r.text[:300]}")
        body = r.json()
        self._access_token = body["access_token"]
        new_refresh = body.get("refresh_token")
        if new_refresh and new_refresh != self.refresh_token:
            self.refresh_token = new_refresh
            try:
                if _update_github_secret("KAKAO_REFRESH_TOKEN", new_refresh):
                    self.notes.append("카카오 refresh token이 새로 발급되어 GitHub Secret에 자동 저장했습니다.")
                else:
                    self.notes.append("⚠️ 카카오 refresh token이 새로 발급됐지만 GH_PAT가 없어 저장 못함. "
                                      "1개월 안에 get_kakao_token.py로 다시 발급해 주세요.")
            except Exception as e:  # noqa: BLE001
                self.notes.append(f"⚠️ 새 refresh token 저장 실패: {e}")
        return self._access_token

    def send(self, text: str, url: str = "https://www.sdij.com/sdn/", button: str = "홈페이지 열기") -> None:
        """긴 글은 200자씩 나눠 최대 4통까지 보낸다."""
        chunks = _split(text, TEXT_LIMIT)[:4]
        for chunk in chunks:
            template = {
                "object_type": "text",
                "text": chunk,
                "link": {"web_url": url, "mobile_web_url": url},
                "button_title": button,
            }
            r = requests.post(MEMO_URL, timeout=20,
                              headers={"Authorization": f"Bearer {self._token()}"},
                              data={"template_object": json.dumps(template, ensure_ascii=False)})
            if r.status_code != 200 or r.json().get("result_code") != 0:
                raise KakaoError(f"카톡 전송 실패 {r.status_code}: {r.text[:300]}")


def _split(text: str, limit: int) -> list[str]:
    out, cur = [], ""
    for line in text.splitlines():
        while len(line) > limit:
            if cur:
                out.append(cur)
                cur = ""
            out.append(line[:limit])
            line = line[limit:]
        if len(cur) + len(line) + 1 > limit:
            out.append(cur)
            cur = line
        else:
            cur = f"{cur}\n{line}" if cur else line
    if cur:
        out.append(cur)
    return out or [""]
