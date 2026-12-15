"""알림 전송: GitHub 이슈(라벨 kakao)를 만들면
Claude 클라우드 예약 작업이 깨어나 카카오톡 MCP(PlayMCP 나와의 채팅)로 내용을 보낸다.

GitHub Actions 안에서는 GITHUB_TOKEN, GITHUB_REPOSITORY 가 자동으로 주어진다.
"""
from __future__ import annotations

import os

import requests


def configured() -> bool:
    return bool(os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY"))


def send(messages: list[str]) -> str:
    """메시지들을 이슈 1개로 묶어 만들고 바로 닫는다(목록 정리용). 이슈 주소를 돌려준다."""
    repo, token = os.environ["GITHUB_REPOSITORY"], os.environ["GITHUB_TOKEN"]
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    title = messages[0].splitlines()[0][:100]
    body = "\n\n".join(m.strip() for m in messages)
    r = requests.post(f"https://api.github.com/repos/{repo}/issues", headers=headers, timeout=20,
                      json={"title": title, "body": body, "labels": ["kakao"]})
    r.raise_for_status()
    issue = r.json()
    requests.patch(issue["url"], headers=headers, timeout=20,
                   json={"state": "closed", "state_reason": "completed"})
    return issue["html_url"]
