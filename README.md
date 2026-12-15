# 시대인재 재수종합반 모집 알림

시대인재 PC·모바일 홈페이지의 팝업·공지·재종 모집요강 페이지를 **GitHub에서 5분마다** 점검하고,
바뀌면 **카카오톡(나와의 채팅)** 으로 알려줍니다. 매일 오후 5시에는 일일 보고를 보냅니다.
PC를 켜 둘 필요가 없습니다. 자세한 내용은 [계획서.md](계획서.md)를 보세요.

## 작동 방식

```
GitHub Actions (5분마다 monitor.py)
   └─ 변경 발견 / 오후 5시 보고 → 이 저장소에 'kakao' 라벨 이슈 생성
        └─ Claude 클라우드 예약 작업 "시대인재 모집 변경 카톡 전송" 이 깨어남
             └─ 카카오톡 MCP(PlayMCP 나와의 채팅)로 내용 전송
```

- Claude 작업 관리: https://claude.ai/code/routines/trig_01FUax6aThBLvFnfFK1HHoXE
- 보낸 알림 기록: 저장소의 Issues (라벨 `kakao`, 자동으로 닫힘)

## 수동 실행
저장소 → **Actions → 시대인재 모집 감시 → Run workflow**
- `test`: 시험 카톡 1통
- `daily`: 일일 보고를 지금 보내기

## 내 PC에서 점검만 해보기
```powershell
pip install -r requirements.txt
python monitor.py --dry-run
```

## 감시 기간이 끝나면
1. Actions → 시대인재 모집 감시 → `…` → **Disable workflow**
2. https://claude.ai/code/routines 에서 "시대인재 모집 변경 카톡 전송" 끄기
