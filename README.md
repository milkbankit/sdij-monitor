# 시대인재 재수종합반 모집 알림

시대인재 PC·모바일 홈페이지의 팝업·공지·재종 모집요강 페이지를 **GitHub에서 10분마다** 점검하고,
바뀌면 **카카오톡(나와의 채팅)** 으로 알려줍니다. 매일 오후 5시 40분에는 일일 보고를 보냅니다.
PC를 켜 둘 필요가 없습니다. 자세한 내용은 [계획서.md](계획서.md)를 보세요.

## 작동 방식

```
GitHub Actions 반복 감시 (10분마다 monitor.py, 약 5시간 반마다 다음 실행을 스스로 이어 붙임)
   └─ 변경 발견 / 오후 5시 40분 보고 → 이 저장소에 'kakao' 라벨 이슈 생성
        └─ Claude 클라우드 예약 작업 "시대인재 모집 변경 카톡 전송" 이 깨어남
             └─ 카카오톡 MCP(PlayMCP 나와의 채팅)로 내용 전송
```

- Claude 작업 관리: https://claude.ai/code/routines/trig_01FUax6aThBLvFnfFK1HHoXE
- GitHub 예약(schedule)은 새 저장소에서 돌지 않는 일이 있어, 매시 3분 예약은 끊겼을 때 다시 살리는 예비용으로만 둡니다.
- 보낸 알림 기록: 저장소의 Issues (라벨 `kakao`, 자동으로 닫힘)

## 수동 실행
저장소 → **Actions → 시대인재 모집 감시 → Run workflow**
- `loop`: 반복 감시 시작 (이미 돌고 있으면 바로 끝남)
- `check`: 한 번만 점검
- `test`: 시험 카톡 1통
- `daily`: 일일 보고를 지금 보내기

## 내 PC에서 점검만 해보기
```powershell
pip install -r requirements.txt
python monitor.py --dry-run
```

## 감시 기간이 끝나면
1. Actions → 시대인재 모집 감시 → `…` → **Disable workflow** 후, 돌고 있는 실행을 **Cancel**
2. https://claude.ai/code/routines 에서 "시대인재 모집 변경 카톡 전송" 끄기
