# 코랜드슬램

2027 테니스대회 일정 웹앱입니다. 확정된 날짜와 2026년 기준 예상 시기를 구분해 보여 주며, 전국 동호인·이천시 관내·글로벌·프로 대회를 한눈에 구별할 수 있습니다.

- 주소: https://jungheuiyu-web.github.io/tennis-schedule/
- 지역(시·도)·부서 필터는 KATO 대회 요강의 공식 장소·부서 데이터를 사용합니다. 2027년 요강이 없는 대회는 2026년 같은 대회 요강을 예상으로 표시합니다.
- 확정된 접수 개시·환불 마감은 캘린더 파일에 하루 전·당일 알림을 넣었습니다. 서버 푸시는 없으며, 실제 알림은 캘린더 앱 지원 여부에 따릅니다. 제목 앞에는 `[전국]`, `[이천]`, `[글로벌]`을 붙입니다. 글로벌 일정은 관전용이며 개막일 알림만 넣습니다.
- GitHub Actions가 하루에 네 번(Asia/Seoul 기준 01:00, 07:00, 13:00, 19:00) KATO 2027 대회 목록과 KTA 국내대회 목록을 확인해 `data.json`을 갱신합니다. 공개된 일정 사실만 가져오며, 날짜가 없는 항목은 지어 내지 않습니다. kato.kr robots.txt는 수집을 막지 않습니다. 이천시 관내 일정과 글로벌·프로 일정은 이 자동 갱신이 덮어쓰지 않습니다.

- 이천시 주말리그는 1월을 제외한 매월 첫째 주 토요일(2–12월) 예정(미확정)으로 `data/local_events.json`에 있습니다. 장소·시간·참가비는 추후 공지이며, 이천 전용 캘린더 파일(`tennis_2027_icheon.ics`)도 제공합니다.
- 글로벌·프로 일정(그랜드슬램, ATP 마스터스 1000, ATP·WTA 파이널스, 데이비스컵 예선, 코리아오픈 WTA 500 등)은 공식 출처에서 확인된 날짜만 `data/global_events.json`에 직접 넣습니다. 확인되지 않은 날짜는 예정으로 표시하며, 전용 캘린더 파일(`tennis_2027_global.ics`)도 제공합니다.

## 이천시 관내 대회 추가하기

전국 일정은 KATO/KTA에서 자동으로 갱신되어 `data.json`에 저장됩니다(`scope`는 `"전국"`). 이천시 관내 대회는 `data/local_events.json`에, 글로벌·프로 대회는 `data/global_events.json`에만 직접 넣습니다. 웹앱이 이 파일들을 합쳐 보여 주며, `scripts/update_schedule.py`는 두 수동 파일을 읽거나 쓰지 않습니다.

확인된 일정만 넣으세요. 없는 날짜는 지어 내지 마세요. 날짜가 아직 없으면 `status`를 `"expected"`로 두고 `date`는 `null`로 남기며, `when`에는 “대략 N째 주 무렵”처럼 확인된 표현만 씁니다. 식별자(`id`)는 `icheon-001`처럼 전국 일정(`e000`…)과 겹치지 않게 하세요.

템플릿 예(아래는 보기용이며, 실제 파일을 이 내용으로 채우지 마세요):

```json
{
  "events": [
    {
      "id": "icheon-001",
      "scope": "지역",
      "localArea": "이천",
      "month": "03",
      "kind": "amateur",
      "when": "3월 12일(금)",
      "name": "대회 이름",
      "place": "공식 장소",
      "status": "confirmed",
      "date": "2027-03-12",
      "chip": "짧은 표시",
      "divisions": [],
      "regions": ["경기도"],
      "regionNote": null,
      "sourceUrl": "공식 요강 주소",
      "katoId": null,
      "venueOfficial": "공식 장소",
      "entryStart": null,
      "entryStartNote": null,
      "refundDeadline": null,
      "host": "주최"
    }
  ]
}
```

## 글로벌·프로 대회 추가하기

`data/global_events.json`만 편집하세요. `scope`는 `"글로벌"`로 두고, 공식 출처에서 확인된 날짜만 넣습니다. 없는 날짜는 지어 내지 마세요. 종료일이 아직 없으면 `dateEnd`는 `null`로 두고 `status`를 `"expected"`로 표시합니다. 식별자는 `global-`로 시작하게 하세요. 모두 관전용이며 참가 접수 일정이 아닙니다.

